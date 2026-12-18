/* signals.h - turning signals into something a poll() loop can wait for.
 *
 * A signal handler may run at any moment, even in the middle of poll(), and
 * may only do very little. So the handlers here do two things only: set a
 * flag, and write one byte into a pipe ("the wake-up pipe", the self-pipe
 * trick). The event loop polls the read end of that pipe together with its
 * sockets, wakes up, and does the real work in ordinary code.
 *
 *   SIGCHLD        a child ended      -> the loop reaps it
 *   SIGTERM/SIGINT shut down, please  -> the loop kills its jobs and exits
 *   SIGPIPE        ignored (a closed socket is an error return, not a death)
 */
#ifndef SIGNALS_H
#define SIGNALS_H

#include <stdbool.h>

/* Install the handlers and create the wake-up pipe. Returns 0 or -1. */
int  signals_init(void);

/* The descriptor to put in poll(): readable when a signal arrived. */
int  signals_wake_fd(void);

/* Empty the wake-up pipe (call after poll reports it readable). */
void signals_drain(void);

/* Has SIGTERM or SIGINT arrived? (stays true) */
bool signals_shutdown_requested(void);

/* Has a child ended since the last call? (reading it clears it) */
bool signals_take_child_flag(void);

#endif
