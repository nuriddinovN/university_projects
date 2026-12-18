/* mock_server.c - a stand-in for the real server, so the worker can be
 * tested and demonstrated ALONE.
 *
 *     build/mock_server <port>
 *
 * It accepts one worker and then takes commands from standard input:
 *
 *     run <id> <timeout> <command...>     send  JOB <id> <timeout> <command>
 *     cancel <id>                         send  CANCEL <id>
 *     quit                                close the connection and exit
 *
 * Everything the worker reports is printed, for example:
 *
 *     RESULT t1 DONE 0 6
 *     --- output t1 (6 bytes) ---
 *     hello
 *     --- end t1 ---
 *
 * It is NOT the project's server: no queue, no job table, no policy.
 */
#include <errno.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "conn.h"
#include "log.h"
#include "protocol.h"

static void print_result(const WorkerMsg *msg, const char *out)
{
    printf("RESULT %s %s %d %zu\n", msg->id, proto_kind_name(msg->kind),
           msg->value, msg->nbytes);
    printf("--- output %s (%zu bytes) ---\n", msg->id, msg->nbytes);
    fwrite(out, 1, msg->nbytes, stdout);
    if (msg->nbytes > 0 && out[msg->nbytes - 1] != '\n')
        fputc('\n', stdout);                     /* keep the end marker on its own line */
    printf("--- end %s ---\n", msg->id);
    fflush(stdout);
}

/* One complete line from the worker. Returns 0, or -1 to stop. */
static int handle_worker_line(Conn *worker, const char *line)
{
    WorkerMsg msg;
    char *out;

    if (proto_parse_worker_msg(line, &msg) == -1) {
        log_error("bad line from the worker: %.60s", line);
        return 0;
    }
    if (msg.type == WMSG_HELLO) {
        log_info("worker said HELLO, K=%d", msg.k);
        return 0;
    }
    out = malloc(msg.nbytes + 1);
    if (out == NULL || conn_read_exact(worker, out, msg.nbytes) == -1) {
        log_error("connection ended in the middle of a RESULT");
        free(out);
        return -1;
    }
    print_result(&msg, out);
    free(out);
    return 0;
}

/* One line typed (or piped) by the user. Returns 0, or -1 for "quit". */
static int handle_command(Conn *worker, char *line)
{
    char buf[PROTO_MAX_LINE + 64];
    JobRequest job;
    char id[PROTO_ID_MAX + 1];
    int len, timeout, used;

    if (strcmp(line, "quit") == 0)
        return -1;
    if (sscanf(line, "run %63s %d %n", id, &timeout, &used) == 2) {
        memset(&job, 0, sizeof job);
        snprintf(job.id, sizeof job.id, "%s", id);
        job.timeout_s = timeout;
        snprintf(job.command, sizeof job.command, "%s", line + used);
        len = proto_format_job(buf, sizeof buf, &job);
    } else if (sscanf(line, "cancel %63s", id) == 1) {
        len = proto_format_cancel(buf, sizeof buf, id);
    } else {
        log_error("unknown command: %s", line);
        return 0;
    }
    if (len == -1 || conn_send_all(worker, buf, (size_t)len) == -1)
        log_error("could not send to the worker");
    return 0;
}

int main(int argc, char **argv)
{
    Conn worker, input;
    char line[PROTO_MAX_LINE + 2];
    int lfd, fd;

    log_set_prefix("mock");
    if (argc != 2) {
        fprintf(stderr, "usage: mock_server <port>\n");
        return 2;
    }
    lfd = conn_listen(argv[1], 1);
    if (lfd == -1) {
        log_error("cannot listen on port %s: %s", argv[1], strerror(errno));
        return 1;
    }
    log_info("listening on port %s", argv[1]);
    fd = conn_accept(lfd);
    close(lfd);
    if (fd == -1)
        return 1;
    conn_adopt(&worker, fd);
    conn_adopt(&input, STDIN_FILENO);
    log_info("worker connected");

    for (;;) {
        struct pollfd fds[2];
        int n, got;

        fds[0].fd = worker.fd;
        fds[0].events = POLLIN;
        fds[1].fd = input.fd;                    /* -1 after the input ended: skipped */
        fds[1].events = POLLIN;
        if (poll(fds, 2, -1) == -1 && errno != EINTR)
            break;

        if (fds[0].revents & (POLLIN | POLLHUP | POLLERR)) {
            n = conn_fill(&worker);
            if (n <= 0) {
                log_info("worker disconnected");
                break;
            }
            while ((got = conn_next_line(&worker, line, sizeof line)) == 1)
                if (handle_worker_line(&worker, line) == -1)
                    return 1;
            if (got < 0)
                return 1;
        }
        if (input.fd >= 0 && (fds[1].revents & (POLLIN | POLLHUP | POLLERR))) {
            n = conn_fill(&input);
            if (n <= 0)
                input.fd = -1;                   /* end of input: keep serving the worker */
            while (input.fd >= 0 || input.len > 0) {
                got = conn_next_line(&input, line, sizeof line);
                if (got != 1)
                    break;
                if (handle_command(&worker, line) == -1) {
                    log_info("quit");
                    conn_close(&worker);
                    return 0;
                }
            }
        }
    }
    conn_close(&worker);
    return 0;
}
