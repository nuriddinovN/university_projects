/* worker.c - the event loop.
 *
 * One thread, one loop. Each turn of the loop waits (poll) for whichever
 * comes first:
 *
 *   - a signal                      (the wake-up pipe becomes readable)
 *   - the server sent a line        (JOB or CANCEL)
 *   - a job printed something       (its output pipe becomes readable)
 *   - a job's timeout is due        (the poll timeout runs out)
 *
 * and then handles everything that happened, in a fixed order. Nothing in the
 * loop ever blocks for long, which is why one thread can serve K jobs.
 */
#include "worker.h"

#include <errno.h>
#include <limits.h>
#include <poll.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "conn.h"
#include "log.h"
#include "pool.h"
#include "protocol.h"
#include "signals.h"
#include "timeutil.h"

/* After SIGTERM (or a lost server) we have this long to kill, reap and report.
 * The task asks for "within two seconds"; sending may add SEND_TIMEOUT_MS. */
#define SHUTDOWN_GRACE_MS 1000
#define SEND_TIMEOUT_MS   500

typedef struct {
    Conn    conn;
    bool    conn_ok;              /* false once the server is gone */
    Pool    pool;
    bool    shutting_down;
    int64_t shutdown_deadline_ms;
    int     exit_code;
} Worker;

/* ---- talking to the server ---------------------------------------------- */

static void drop_connection(Worker *w, const char *why)
{
    if (!w->conn_ok)
        return;
    log_info("server connection lost (%s)", why);
    conn_close(&w->conn);
    w->conn_ok = false;
}

/* The report of one job: a header line, then the output bytes.
 * Best effort: if the server cannot be reached, we drop the report and go on.
 * A worker must never hang because nobody listens to it. */
static void send_result(Worker *w, const char *id, ResultKind kind, int value,
                        const char *out, size_t n)
{
    char header[256];
    int len;

    if (!w->conn_ok)
        return;
    len = proto_format_result(header, sizeof header, id, kind, value, n);
    if (len == -1 ||
        conn_send_all(&w->conn, header, (size_t)len) == -1 ||
        (n > 0 && conn_send_all(&w->conn, out, n) == -1))
        drop_connection(w, "could not send a report");
}

/* ---- shutting down -------------------------------------------------------- */

/* Kill every running job. They are reaped and reported by the normal loop as
 * they die; the loop ends when none is left (or when the grace time is over). */
static void begin_shutdown(Worker *w, const char *why, int exit_code)
{
    int i;

    if (w->shutting_down)
        return;
    w->shutting_down = true;
    w->exit_code = exit_code;
    w->shutdown_deadline_ms = mono_ms() + SHUTDOWN_GRACE_MS;
    log_info("shutting down (%s), killing %d job(s)", why, w->pool.running);
    for (i = 0; i < w->pool.capacity; i++) {
        Job *job = pool_job_at(&w->pool, i);

        if (job != NULL)
            job_kill(job, KILL_SHUTDOWN);
    }
}

static bool finished(const Worker *w)
{
    return w->shutting_down &&
           (w->pool.running == 0 || mono_ms() >= w->shutdown_deadline_ms);
}

/* ---- jobs ----------------------------------------------------------------- */

static const char *describe(ResultKind kind, int value, char *buf, size_t size)
{
    switch (kind) {
    case RESULT_DONE:           snprintf(buf, size, "DONE %d", value); break;
    case RESULT_KILLED_TIMEOUT: snprintf(buf, size, "KILLED TIMEOUT"); break;
    case RESULT_CANCELLED:      snprintf(buf, size, "CANCELLED"); break;
    case RESULT_KILLED_SIGNAL:  snprintf(buf, size, "KILLED SIGNAL %d", value); break;
    default:                    snprintf(buf, size, "%s", proto_kind_name(kind)); break;
    }
    return buf;
}

/* A job has been reaped: report it and give its slot back. */
static void finish_job(Worker *w, Job *job)
{
    char text[64];
    int value;
    ResultKind kind = job_outcome(job, &value);

    log_info("job %s finished: %s%s", job->id, describe(kind, value, text, sizeof text),
             job->out_truncated ? " (output cut at the limit)" : "");
    send_result(w, job->id, kind, value, job->out, job->out_len);
    pool_release(&w->pool, job);
}

/* THE REAPER. Collect every child that has ended, without waiting for the
 * ones that are still running (WNOHANG). One SIGCHLD can stand for several
 * dead children, so we loop until waitpid() has nothing more to give. */
static void reap_children(Worker *w)
{
    for (;;) {
        int status;
        pid_t pid = waitpid(-1, &status, WNOHANG);
        Job *job;

        if (pid == -1 && errno == EINTR)
            continue;
        if (pid <= 0)
            break;                               /* 0: none ended; -1: no children */
        job = pool_find_pid(&w->pool, pid);
        if (job == NULL) {
            log_error("reaped a child that is not a job (pid %d)", (int)pid);
            continue;
        }
        job_reaped(job, status);
        finish_job(w, job);
    }
}

static void check_timeouts(Worker *w)
{
    int64_t now = mono_ms();
    int i;

    for (i = 0; i < w->pool.capacity; i++) {
        Job *job = pool_job_at(&w->pool, i);

        if (job != NULL && job_timed_out(job, now)) {
            log_info("job %s: timeout, killing it", job->id);
            job_kill(job, KILL_TIMEOUT);
        }
    }
}

/* ---- messages from the server ---------------------------------------------- */

static void handle_job(Worker *w, const JobRequest *req)
{
    Job *job;

    if (w->shutting_down || pool_find_id(&w->pool, req->id) != NULL ||
        w->pool.running >= w->pool.capacity) {
        /* The server keeps count of our free slots, so this should not
         * happen. But the limit K is OUR promise: we check it ourselves. */
        log_error("job %s refused (no free slot, duplicate id, or shutting down)", req->id);
        send_result(w, req->id, RESULT_REFUSED, 0, NULL, 0);
        return;
    }
    job = pool_start(&w->pool, req);
    if (job == NULL) {
        log_error("job %s could not be started: %s", req->id, strerror(errno));
        send_result(w, req->id, RESULT_REFUSED, 0, NULL, 0);
        return;
    }
    log_info("job %s started (pid %d, timeout %d s): %s",
             job->id, (int)job->pid, req->timeout_s, req->command);
}

static void handle_cancel(Worker *w, const char *id)
{
    Job *job = pool_find_id(&w->pool, id);

    if (job == NULL) {
        log_info("cancel %s: no such running job (already finished?)", id);
        return;
    }
    log_info("job %s: cancel, killing it", id);
    job_kill(job, KILL_CANCEL);
}

static void handle_line(Worker *w, const char *line)
{
    ServerMsg msg;

    if (proto_parse_server_msg(line, &msg) == -1) {
        log_error("ignoring a message I do not understand: %.60s", line);
        return;
    }
    if (msg.type == MSG_JOB)
        handle_job(w, &msg.job);
    else
        handle_cancel(w, msg.cancel_id);
}

static void handle_server_input(Worker *w)
{
    char line[PROTO_MAX_LINE + 2];
    int n = conn_fill(&w->conn);
    int got;

    if (n == 0) {
        drop_connection(w, "the server closed the connection");
        return;
    }
    if (n < 0) {
        drop_connection(w, strerror(errno));
        return;
    }
    /* One read may hold several lines, or half of one: take what is complete. */
    while ((got = conn_next_line(&w->conn, line, sizeof line)) != 0) {
        if (got < 0) {
            drop_connection(w, "a line was too long");
            return;
        }
        handle_line(w, line);
    }
}

/* ---- the loop ---------------------------------------------------------------- */

/* How long may poll() sleep? Until the nearest timeout (or the end of the
 * shutdown grace time). -1 means "no deadline: sleep until something happens". */
static int poll_timeout_ms(const Worker *w)
{
    int64_t next = pool_next_deadline(&w->pool);
    int64_t wait;

    if (w->shutting_down && w->shutdown_deadline_ms < next)
        next = w->shutdown_deadline_ms;
    if (next == INT64_MAX)
        return -1;
    wait = next - mono_ms();
    if (wait < 0)
        wait = 0;
    return wait > INT_MAX ? INT_MAX : (int)wait;
}

static void run_once(Worker *w)
{
    struct pollfd fds[2 + POOL_MAX_K];
    Job *owner[2 + POOL_MAX_K];             /* owner[i] is the job of fds[i] */
    int nfds = 0, i;

    /* 1. What are we waiting for? */
    fds[nfds].fd = signals_wake_fd();                 /* slot 0: signals */
    fds[nfds].events = POLLIN;
    owner[nfds++] = NULL;
    fds[nfds].fd = w->conn_ok ? w->conn.fd : -1;      /* slot 1: the server (-1 = skip) */
    fds[nfds].events = POLLIN;
    owner[nfds++] = NULL;
    for (i = 0; i < w->pool.capacity; i++) {          /* slots 2..: job outputs */
        Job *job = pool_job_at(&w->pool, i);

        if (job != NULL && job->out_fd >= 0) {
            fds[nfds].fd = job->out_fd;
            fds[nfds].events = POLLIN;
            owner[nfds++] = job;
        }
    }

    /* 2. Sleep. EINTR just means a signal arrived: go and look at the flags. */
    if (poll(fds, (nfds_t)nfds, poll_timeout_ms(w)) == -1 && errno != EINTR) {
        log_error("poll: %s", strerror(errno));
        begin_shutdown(w, "poll failed", WORKER_EXIT_SERVER_LOST);
        return;
    }

    /* 3. Handle what happened. The order matters: job outputs are read BEFORE
     * reaping, because reaping frees slots and `owner` would point at them. */
    if (fds[0].revents & POLLIN)
        signals_drain();
    if (signals_shutdown_requested())
        begin_shutdown(w, "signal received", WORKER_EXIT_OK);

    for (i = 2; i < nfds; i++)
        if (fds[i].revents & (POLLIN | POLLHUP | POLLERR))
            job_read_output(owner[i], 1);

    if (signals_take_child_flag())
        reap_children(w);

    if (w->conn_ok && (fds[1].revents & (POLLIN | POLLHUP | POLLERR)))
        handle_server_input(w);

    check_timeouts(w);

    /* A worker without a server has nothing to do and cannot report: kill the
     * jobs (the server will queue them again after its restart) and leave. */
    if (!w->conn_ok)
        begin_shutdown(w, "lost the server", WORKER_EXIT_SERVER_LOST);
}

int worker_run(const WorkerConfig *cfg)
{
    Worker w;
    char hello[32];
    int len;

    memset(&w, 0, sizeof w);
    w.conn.fd = -1;

    if (signals_init() == -1 || pool_init(&w.pool, cfg->k) == -1) {
        log_error("cannot start: %s", strerror(errno));
        return WORKER_EXIT_SERVER_LOST;
    }
    if (conn_connect(&w.conn, cfg->host, cfg->port) == -1) {
        log_error("cannot connect to %s:%s: %s", cfg->host, cfg->port, strerror(errno));
        pool_destroy(&w.pool);
        return WORKER_EXIT_CANNOT_CONNECT;
    }
    w.conn_ok = true;
    conn_set_send_timeout(&w.conn, SEND_TIMEOUT_MS);

    /* The first message tells the server how many jobs we can run at once. */
    len = proto_format_hello(hello, sizeof hello, cfg->k);
    if (len == -1 || conn_send_all(&w.conn, hello, (size_t)len) == -1) {
        log_error("cannot send HELLO");
        conn_close(&w.conn);
        pool_destroy(&w.pool);
        return WORKER_EXIT_CANNOT_CONNECT;
    }
    log_info("connected to %s:%s, K=%d", cfg->host, cfg->port, cfg->k);

    while (!finished(&w))
        run_once(&w);

    if (w.pool.running > 0)
        log_error("%d job(s) could not be reaped in time", w.pool.running);
    log_info("stopped");
    conn_close(&w.conn);
    pool_destroy(&w.pool);
    return w.exit_code;
}
