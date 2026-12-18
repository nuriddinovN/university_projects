/* worker.h - the worker's event loop. */
#ifndef WORKER_H
#define WORKER_H

typedef struct {
    const char *host;   /* the server's address */
    const char *port;
    int         k;      /* at most this many jobs at once */
} WorkerConfig;

/* Exit codes of the program. */
enum {
    WORKER_EXIT_OK             = 0,   /* clean shutdown after SIGTERM/SIGINT */
    WORKER_EXIT_SERVER_LOST    = 1,   /* the server went away */
    WORKER_EXIT_USAGE          = 2,   /* wrong command line */
    WORKER_EXIT_CANNOT_CONNECT = 3    /* could not reach the server */
};

/* Connect, announce K, then serve jobs until told to stop. Returns the exit
 * code of the program. */
int worker_run(const WorkerConfig *cfg);

#endif
