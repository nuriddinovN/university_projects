/* conn.c */
#include "conn.h"

#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/types.h>
#include <unistd.h>

void conn_adopt(Conn *c, int fd)
{
    c->fd = fd;
    c->len = 0;
}

void conn_close(Conn *c)
{
    if (c->fd >= 0)
        close(c->fd);
    c->fd = -1;
    c->len = 0;
}

int conn_connect(Conn *c, const char *host, const char *port)
{
    struct addrinfo hints, *list, *ai;
    int fd = -1;
    int saved;

    memset(&hints, 0, sizeof hints);
    hints.ai_family = AF_UNSPEC;            /* IPv4 or IPv6, whichever works */
    hints.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host, port, &hints, &list) != 0) {
        errno = EHOSTUNREACH;
        return -1;
    }
    for (ai = list; ai != NULL; ai = ai->ai_next) {
        fd = socket(ai->ai_family, ai->ai_socktype | SOCK_CLOEXEC, ai->ai_protocol);
        if (fd == -1)
            continue;
        if (connect(fd, ai->ai_addr, ai->ai_addrlen) == 0)
            break;
        saved = errno;
        close(fd);
        errno = saved;
        fd = -1;
    }
    saved = errno;
    freeaddrinfo(list);
    errno = saved;
    if (fd == -1)
        return -1;
    conn_adopt(c, fd);
    return 0;
}

int conn_listen(const char *port, int backlog)
{
    struct sockaddr_in addr;
    int fd, yes = 1;
    long p = strtol(port, NULL, 10);

    if (p < 1 || p > 65535) {
        errno = EINVAL;
        return -1;
    }
    fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd == -1)
        return -1;
    /* Without SO_REUSEADDR a server that was just killed cannot bind its port
     * again ("Address already in use") while old connections linger in
     * TIME_WAIT. */
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
    memset(&addr, 0, sizeof addr);
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    addr.sin_port = htons((unsigned short)p);
    if (bind(fd, (struct sockaddr *)&addr, sizeof addr) == -1 ||
        listen(fd, backlog) == -1) {
        int saved = errno;
        close(fd);
        errno = saved;
        return -1;
    }
    return fd;
}

int conn_accept(int listen_fd)
{
    for (;;) {
        int fd = accept4(listen_fd, NULL, NULL, SOCK_CLOEXEC);
        if (fd != -1 || errno != EINTR)
            return fd;
    }
}

int conn_set_send_timeout(Conn *c, int ms)
{
    struct timeval tv;

    tv.tv_sec = ms / 1000;
    tv.tv_usec = (ms % 1000) * 1000;
    return setsockopt(c->fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
}

int conn_fill(Conn *c)
{
    if (c->len >= CONN_BUF_SIZE) {
        errno = EMSGSIZE;
        return -1;
    }
    for (;;) {
        ssize_t n = read(c->fd, c->buf + c->len, CONN_BUF_SIZE - c->len);

        if (n >= 0) {
            c->len += (size_t)n;
            return (int)n;
        }
        if (errno != EINTR)
            return -1;
    }
}

int conn_next_line(Conn *c, char *out, size_t out_size)
{
    char *nl = memchr(c->buf, '\n', c->len);
    size_t n, used;

    if (nl == NULL)
        return (c->len == CONN_BUF_SIZE) ? -1 : 0;   /* full and still no '\n' */
    n = (size_t)(nl - c->buf);
    if (n >= out_size)
        return -1;
    memcpy(out, c->buf, n);
    out[n] = '\0';
    used = n + 1;                                    /* the line and its '\n' */
    memmove(c->buf, c->buf + used, c->len - used);
    c->len -= used;
    return 1;
}

int conn_read_exact(Conn *c, void *out, size_t n)
{
    char *dst = out;
    size_t have = (c->len < n) ? c->len : n;

    memcpy(dst, c->buf, have);                       /* what we already hold */
    memmove(c->buf, c->buf + have, c->len - have);
    c->len -= have;
    dst += have;
    n -= have;
    while (n > 0) {
        ssize_t r = read(c->fd, dst, n);

        if (r > 0) {
            dst += r;
            n -= (size_t)r;
        } else if (r == 0 || errno != EINTR) {
            return -1;
        }
    }
    return 0;
}

int conn_send_all(Conn *c, const void *data, size_t n)
{
    const char *p = data;

    while (n > 0) {
        /* MSG_NOSIGNAL: a closed peer gives EPIPE, not a fatal SIGPIPE. */
        ssize_t w = send(c->fd, p, n, MSG_NOSIGNAL);

        if (w > 0) {
            p += w;
            n -= (size_t)w;
        } else if (w == -1 && errno != EINTR) {
            return -1;                               /* includes a send timeout */
        }
    }
    return 0;
}
