/* job.h - ONE job on the worker, from fork to reaping.
 *
 * This is the only file that calls fork(). A job lives like this:
 *
 *     job_start()      fork; the child becomes "/bin/sh -c <command>"
 *     job_read_output  the parent collects what the child prints
 *     job_kill()       (only if needed) kill the whole process group
 *     job_reaped()     waitpid() has returned: the job is over
 *     job_outcome()    DONE, KILLED_TIMEOUT, CANCELLED or KILLED_SIGNAL?
 *     job_free()
 */
#ifndef JOB_H
#define JOB_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/types.h>

#include "protocol.h"

/* Why WE killed a job. waitpid() only says "died of signal 9"; it cannot say
 * whether the worker did it because of the timeout, because of a cancel, or
 * because the worker itself is shutting down. So we write the reason down
 * BEFORE we send the signal. */
typedef enum {
    KILL_NONE,
    KILL_TIMEOUT,
    KILL_CANCEL,
    KILL_SHUTDOWN
} KillReason;

typedef struct {
    bool       in_use;          /* slot is taken (managed by pool.c) */
    char       id[PROTO_ID_MAX + 1];
    pid_t      pid;             /* of the shell; also the process-group id */
    int        out_fd;          /* read end of the output pipe, -1 once closed */
    int64_t    deadline_ms;     /* mono_ms() value at which the timeout fires */
    KillReason reason;
    bool       kill_sent;       /* SIGKILL was sent (once is enough) */
    bool       reaped;
    int        wait_status;     /* from waitpid(), valid when reaped */
    char      *out;             /* the output collected so far */
    size_t     out_len;
    size_t     out_cap;
    bool       out_truncated;   /* output went over PROTO_MAX_OUTPUT */
} Job;

/* Start the job. Returns 0, or -1 if pipe() or fork() failed. */
int  job_start(Job *job, const JobRequest *req);

/* Read what the job has printed, at most max_reads chunks, without blocking.
 * Closes the pipe at end-of-file. */
void job_read_output(Job *job, int max_reads);

/* SIGKILL to the whole process group, once. The first reason given wins. */
void job_kill(Job *job, KillReason why);

/* waitpid() returned for this job: store the status, collect the last bytes
 * of output, close the pipe. */
void job_reaped(Job *job, int wait_status);

/* How the job ended, and the number that goes with it (exit code, or the
 * signal that killed it). Valid after job_reaped(). */
ResultKind job_outcome(const Job *job, int *value);

/* True when the timeout has passed and we have not killed the job yet. */
bool job_timed_out(const Job *job, int64_t now_ms);

void job_free(Job *job);

#endif
