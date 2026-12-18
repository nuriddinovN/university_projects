/* conn.h - a TCP connection that speaks in lines.
 *
 * TCP is a stream of bytes, not a stream of messages: one write on one side
 * is NOT one read on the other. A read can return half a line, or three
 * lines and the start of a fourth. So every connection keeps a small buffer,
 * and the caller takes complete lines out of it.
 *
 * Typical use:
 *     int n = conn_fill(&c);                 // one read() into the buffer
 *     if (n <= 0) ...                        // 0 = peer closed, -1 = error
 *     while (conn_next_line(&c, line, sizeof line) == 1)
 *         handle(line);
 *
 * Every descriptor is created with close-on-exec, so a job started with exec
 * never inherits a connection by accident.
 *
 * (Homework 2's net.h can replace this file; the worker only needs these
 * eight functions.)
 */
#ifndef CONN_H
#define CONN_H

#include <stddef.h>

#define CONN_BUF_SIZE 8192

typedef struct {
    int    fd;
    char   buf[CONN_BUF_SIZE];
    size_t len;                 /* bytes in buf that were read but not used yet */
} Conn;

/* Client side: connect to host:port. Returns 0, or -1 (errno is set). */
int  conn_connect(Conn *c, const char *host, const char *port);

/* Server side (used by the test helper, and later by the real server):
 * a listening socket with SO_REUSEADDR, so a restarted server can bind the
 * same port at once. Returns the descriptor, or -1. */
int  conn_listen(const char *port, int backlog);
int  conn_accept(int listen_fd);

/* Wrap a descriptor that already exists (for example stdin or an accepted
 * socket). */
void conn_adopt(Conn *c, int fd);
void conn_close(Conn *c);

/* Give up a send() that blocks longer than ms milliseconds. Without it, a
 * peer that stops reading could hold us forever. */
int  conn_set_send_timeout(Conn *c, int ms);

/* One read() into the buffer. Returns the number of bytes read, 0 when the
 * peer closed the connection, -1 on error or when the buffer is full. */
int  conn_fill(Conn *c);

/* Take the next complete line out of the buffer, without its '\n'.
 * Returns 1 and a string in out, 0 if there is no complete line yet,
 * -1 if the line is too long (protocol violation: close the connection). */
int  conn_next_line(Conn *c, char *out, size_t out_size);

/* Read exactly n bytes (first from the buffer, then from the socket).
 * Blocks. Returns 0, or -1 if the connection ends first. */
int  conn_read_exact(Conn *c, void *out, size_t n);

/* Send all n bytes, however many send() calls that takes. Returns 0 or -1.
 * Never raises SIGPIPE; a closed peer is simply -1. */
int  conn_send_all(Conn *c, const void *data, size_t n);

#endif
