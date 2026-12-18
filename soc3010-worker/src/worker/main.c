/* main.c - command line of the worker.
 *
 *     ./worker <server-host> <server-port> [K]
 *
 * K is how many jobs may run at once (default 1). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "log.h"
#include "pool.h"
#include "worker.h"

static int parse_number(const char *text, long min, long max, long *out)
{
    char *end;
    long v;

    if (*text == '\0')
        return -1;
    v = strtol(text, &end, 10);
    if (*end != '\0' || v < min || v > max)
        return -1;
    *out = v;
    return 0;
}

static int usage(void)
{
    fprintf(stderr, "usage: worker <server-host> <server-port> [K]\n"
                    "  K: jobs at once, 1 to %d (default 1)\n", POOL_MAX_K);
    return WORKER_EXIT_USAGE;
}

int main(int argc, char **argv)
{
    WorkerConfig cfg;
    long port, k = 1;

    log_set_prefix("worker");
    if (argc < 3 || argc > 4)
        return usage();
    if (parse_number(argv[2], 1, 65535, &port) == -1) {
        fprintf(stderr, "worker: bad port: %s\n", argv[2]);
        return usage();
    }
    if (argc == 4 && parse_number(argv[3], 1, POOL_MAX_K, &k) == -1) {
        fprintf(stderr, "worker: bad K: %s\n", argv[3]);
        return usage();
    }

    cfg.host = argv[1];
    cfg.port = argv[2];
    cfg.k = (int)k;
    return worker_run(&cfg);
}
