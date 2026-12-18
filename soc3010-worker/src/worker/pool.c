/* pool.c */
#include "pool.h"

#include <errno.h>
#include <stdlib.h>
#include <string.h>

int pool_init(Pool *pool, int capacity)
{
    int i;

    pool->slots = calloc((size_t)capacity, sizeof *pool->slots);
    if (pool->slots == NULL)
        return -1;
    for (i = 0; i < capacity; i++)
        pool->slots[i].out_fd = -1;
    pool->capacity = capacity;
    pool->running = 0;
    return 0;
}

void pool_destroy(Pool *pool)
{
    int i;

    for (i = 0; i < pool->capacity; i++)
        job_free(&pool->slots[i]);
    free(pool->slots);
    pool->slots = NULL;
    pool->capacity = 0;
    pool->running = 0;
}

Job *pool_start(Pool *pool, const JobRequest *req)
{
    int i;

    for (i = 0; i < pool->capacity; i++) {
        Job *job = &pool->slots[i];

        if (job->in_use)
            continue;
        if (job_start(job, req) == -1)
            return NULL;
        job->in_use = true;
        pool->running++;
        return job;
    }
    errno = EBUSY;
    return NULL;
}

void pool_release(Pool *pool, Job *job)
{
    job_free(job);                               /* also clears in_use */
    pool->running--;
}

Job *pool_find_id(Pool *pool, const char *id)
{
    int i;

    for (i = 0; i < pool->capacity; i++)
        if (pool->slots[i].in_use && strcmp(pool->slots[i].id, id) == 0)
            return &pool->slots[i];
    return NULL;
}

Job *pool_find_pid(Pool *pool, pid_t pid)
{
    int i;

    for (i = 0; i < pool->capacity; i++)
        if (pool->slots[i].in_use && pool->slots[i].pid == pid)
            return &pool->slots[i];
    return NULL;
}

Job *pool_job_at(Pool *pool, int i)
{
    return pool->slots[i].in_use ? &pool->slots[i] : NULL;
}

int64_t pool_next_deadline(const Pool *pool)
{
    int64_t next = INT64_MAX;
    int i;

    for (i = 0; i < pool->capacity; i++) {
        const Job *job = &pool->slots[i];

        if (job->in_use && !job->kill_sent && job->deadline_ms < next)
            next = job->deadline_ms;
    }
    return next;
}
