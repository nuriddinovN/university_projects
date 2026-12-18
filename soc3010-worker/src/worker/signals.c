/* signals.c */
#include "signals.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <string.h>
#include <unistd.h>

static int wake_pipe[2] = { -1, -1 };            /* [0] read end, [1] write end */
static volatile sig_atomic_t child_flag;
static volatile sig_atomic_t term_flag;

/* The handler. Only async-signal-safe things: assignments to sig_atomic_t
 * variables and write(). It must also leave errno as it found it, because the
 * interrupted code may be about to look at it. */
static void on_signal(int sig)
{
    int saved_errno = errno;
    char byte = 1;
    ssize_t r;

    if (sig == SIGCHLD)
        child_flag = 1;
    else
        term_flag = 1;
    r = write(wake_pipe[1], &byte, 1);           /* wakes poll(); a full pipe is fine */
    (void)r;
    errno = saved_errno;
}

static int install(int sig, void (*handler)(int), int flags)
{
    struct sigaction sa;

    memset(&sa, 0, sizeof sa);
    sa.sa_handler = handler;
    sa.sa_flags = flags;
    sigemptyset(&sa.sa_mask);
    return sigaction(sig, &sa, NULL);
}

int signals_init(void)
{
    /* Non-blocking: the handler must never wait for room in the pipe, and the
     * drain must never wait for data. */
    if (pipe2(wake_pipe, O_CLOEXEC | O_NONBLOCK) == -1)
        return -1;

    /* SA_NOCLDSTOP: tell us when a child ENDS, not when it is stopped. */
    if (install(SIGCHLD, on_signal, SA_RESTART | SA_NOCLDSTOP) == -1 ||
        install(SIGTERM, on_signal, SA_RESTART) == -1 ||
        install(SIGINT, on_signal, SA_RESTART) == -1 ||
        install(SIGPIPE, SIG_IGN, 0) == -1)
        return -1;
    return 0;
}

int signals_wake_fd(void)
{
    return wake_pipe[0];
}

void signals_drain(void)
{
    char buf[64];

    while (read(wake_pipe[0], buf, sizeof buf) > 0)
        ;                                        /* until the pipe is empty */
}

bool signals_shutdown_requested(void)
{
    return term_flag != 0;
}

bool signals_take_child_flag(void)
{
    bool was_set = child_flag != 0;

    child_flag = 0;
    return was_set;
}
