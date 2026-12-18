/* job.c */
#include "job.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "log.h"
#include "timeutil.h"

#define READ_CHUNK 65536

/* ---- the child side ----------------------------------------------------- */

/* Runs in the child after fork(). Never returns.
 *
 * Only async-signal-safe calls and _exit() here: the child is a copy of a
 * program that may have had buffered output, and none of that must run twice. */
static void child_exec(int out_fd, const char *command)
{
    int devnull;

    /* A process group of its own, with the shell as leader. kill(-pid, ...)
     * then reaches the shell AND everything the shell started: "sleep 100; echo x"
     * is two processes, and killing only the shell would leave sleep alive. */
    setpgid(0, 0);

    /* The worker's handlers and its ignored SIGPIPE must not leak into jobs:
     * "yes | head -1" needs the default SIGPIPE to stop. */
    signal(SIGCHLD, SIG_DFL);
    signal(SIGTERM, SIG_DFL);
    signal(SIGINT, SIG_DFL);
    signal(SIGPIPE, SIG_DFL);

    /* stdin from /dev/null, so a job that reads input gets end-of-file at once
     * instead of waiting on the worker's terminal. */
    devnull = open("/dev/null", O_RDONLY);
    if (devnull >= 0 && devnull != STDIN_FILENO) {
        dup2(devnull, STDIN_FILENO);
        close(devnull);
    }

    /* stdout AND stderr into the same pipe: "ls /nonexistent" must show its
     * error in the output, in the order it happened. */
    if (dup2(out_fd, STDOUT_FILENO) == -1 || dup2(out_fd, STDERR_FILENO) == -1)
        _exit(126);

    /* Always through the shell, so quotes, pipes and "exit 3" behave as in a
     * terminal. out_fd and every other descriptor of the worker are marked
     * close-on-exec, so the job inherits only 0, 1 and 2. */
    execl("/bin/sh", "sh", "-c", command, (char *)NULL);
    _exit(127);                                  /* exec failed */
}

/* ---- starting ----------------------------------------------------------- */

int job_start(Job *job, const JobRequest *req)
{
    int fds[2];
    int flags;
    pid_t pid;

    memset(job, 0, sizeof *job);
    job->out_fd = -1;

    /* fds[0] is the read end (we keep it), fds[1] the write end (the child's). */
    if (pipe2(fds, O_CLOEXEC) == -1)
        return -1;

    fflush(NULL);                                /* no half-printed lines in the child */
    pid = fork();
    if (pid == -1) {
        int saved = errno;

        close(fds[0]);
        close(fds[1]);
        errno = saved;
        return -1;
    }
    if (pid == 0)
        child_exec(fds[1], req->command);        /* never returns */

    /* Parent. The child calls setpgid() too; whoever runs first wins, so the
     * group exists before we can possibly want to kill it. */
    setpgid(pid, pid);

    /* The parent must close the write end. If it kept it open, the pipe would
     * never reach end-of-file, and one descriptor would leak per job. */
    close(fds[1]);

    flags = fcntl(fds[0], F_GETFL);
    fcntl(fds[0], F_SETFL, flags | O_NONBLOCK);  /* reading never blocks the loop */

    snprintf(job->id, sizeof job->id, "%s", req->id);
    job->pid = pid;
    job->out_fd = fds[0];
    job->deadline_ms = mono_ms() + (int64_t)req->timeout_s * 1000;
    job->reason = KILL_NONE;
    return 0;
}

/* ---- output ------------------------------------------------------------- */

static void close_output(Job *job)
{
    if (job->out_fd >= 0) {
        close(job->out_fd);
        job->out_fd = -1;
    }
}

/* Add n bytes to the job's output, up to PROTO_MAX_OUTPUT. The pipe is still
 * read when we are over the limit (and the bytes thrown away), otherwise a
 * chatty job would block on a full pipe and never finish. */
static void append_output(Job *job, const char *data, size_t n)
{
    size_t room = PROTO_MAX_OUTPUT - job->out_len;

    if (n > room) {
        n = room;
        job->out_truncated = true;
    }
    if (n == 0)
        return;
    if (job->out_len + n > job->out_cap) {
        size_t cap = job->out_cap ? job->out_cap : 4096;
        char *bigger;

        while (cap < job->out_len + n)
            cap *= 2;
        bigger = realloc(job->out, cap);
        if (bigger == NULL) {
            job->out_truncated = true;
            return;
        }
        job->out = bigger;
        job->out_cap = cap;
    }
    memcpy(job->out + job->out_len, data, n);
    job->out_len += n;
}

void job_read_output(Job *job, int max_reads)
{
    char chunk[READ_CHUNK];
    int i;

    for (i = 0; i < max_reads && job->out_fd >= 0; i++) {
        ssize_t n = read(job->out_fd, chunk, sizeof chunk);

        if (n > 0) {
            append_output(job, chunk, (size_t)n);
        } else if (n == 0) {
            close_output(job);                   /* end-of-file: nobody writes any more */
        } else if (errno == EAGAIN || errno == EWOULDBLOCK) {
            return;                              /* nothing there right now */
        } else if (errno != EINTR) {
            close_output(job);
        }
    }
}

/* ---- killing and reaping ------------------------------------------------ */

void job_kill(Job *job, KillReason why)
{
    if (job->reaped || job->kill_sent)
        return;
    job->reason = why;                           /* write the reason down FIRST */
    job->kill_sent = true;
    /* A negative pid means "the process group with this id". */
    if (kill(-job->pid, SIGKILL) == -1 && errno != ESRCH)
        log_error("kill job %s: %s", job->id, strerror(errno));
}

void job_reaped(Job *job, int wait_status)
{
    job->reaped = true;
    job->wait_status = wait_status;
    /* The shell is gone, so everything it wrote is already in the pipe: take
     * it, then close our end. (A leftover background process may still hold
     * the write end; we do not wait for it.) */
    job_read_output(job, 16);
    close_output(job);
}

ResultKind job_outcome(const Job *job, int *value)
{
    int sig;

    if (WIFEXITED(job->wait_status)) {
        /* It ended by itself, whatever we tried: the exit code is the truth. */
        *value = WEXITSTATUS(job->wait_status);
        return RESULT_DONE;
    }
    sig = WTERMSIG(job->wait_status);
    *value = sig;
    /* Our reason counts only if our own SIGKILL is what ended the job. If it
     * died of something else first (say SIGSEGV), report that signal. */
    if (sig == SIGKILL) {
        switch (job->reason) {
        case KILL_TIMEOUT:  return RESULT_KILLED_TIMEOUT;
        case KILL_CANCEL:   return RESULT_CANCELLED;
        default:            break;               /* shutdown, or somebody else */
        }
    }
    return RESULT_KILLED_SIGNAL;
}

bool job_timed_out(const Job *job, int64_t now_ms)
{
    return !job->kill_sent && !job->reaped && now_ms >= job->deadline_ms;
}

void job_free(Job *job)
{
    close_output(job);
    free(job->out);
    memset(job, 0, sizeof *job);
    job->out_fd = -1;
}
