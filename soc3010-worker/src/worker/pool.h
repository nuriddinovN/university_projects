/* pool.h - the K job slots of this worker.
 *
 * A worker runs at most K jobs at once (K comes from the command line). The
 * pool is simply K Job structs; a job occupies one while it runs. */
#ifndef POOL_H
#define POOL_H

#include <stdint.h>

#include "job.h"

#define POOL_MAX_K 64

typedef struct {
    Job *slots;
    int  capacity;      /* K */
    int  running;       /* slots in use */
} Pool;

int  pool_init(Pool *pool, int capacity);
void pool_destroy(Pool *pool);

/* Start a job in a free slot. NULL if all K slots are busy or fork failed
 * (errno is EBUSY in the first case). */
Job *pool_start(Pool *pool, const JobRequest *req);

/* Give the slot back (frees the job's output and closes its pipe). */
void pool_release(Pool *pool, Job *job);

Job *pool_find_id(Pool *pool, const char *id);
Job *pool_find_pid(Pool *pool, pid_t pid);

/* Slot number i (0 .. capacity-1) if it is in use, otherwise NULL. */
Job *pool_job_at(Pool *pool, int i);

/* The nearest timeout among the jobs that were not killed yet, as a
 * mono_ms() value, or INT64_MAX if there is none. */
int64_t pool_next_deadline(const Pool *pool);

#endif
