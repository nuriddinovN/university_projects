/* protocol.h - the messages between the server and a worker.
 *
 * One message is one line ending in '\n'. Words are separated by one space.
 * The full description, with examples, is in docs/protocol.md.
 *
 *   worker -> server   HELLO <K>
 *                      RESULT <id> <KIND> <value> <nbytes>\n<nbytes of output>
 *   server -> worker   JOB <id> <timeout> <command...>
 *                      CANCEL <id>
 *
 * The output of a job can contain anything, including newlines and no final
 * newline, so it is not a line: RESULT announces its length and the bytes
 * follow the header line directly (a length prefix).
 *
 * This file only knows how to write and read these lines. It does not touch
 * sockets, so it can be tested alone and reused by the server.
 */
#ifndef PROTOCOL_H
#define PROTOCOL_H

#include <stddef.h>

#define PROTO_MAX_LINE   4096                /* longest line, without '\n' */
#define PROTO_ID_MAX     63                  /* longest job id */
#define PROTO_MAX_OUTPUT (4 * 1024 * 1024)   /* most output bytes in one RESULT */
#define PROTO_MAX_TIMEOUT_S 86400            /* one day */

/* How a job ended. The server turns these into the words of the client:
 *   DONE            -> "DONE <exit code>"
 *   KILLED_TIMEOUT  -> "KILLED TIMEOUT"
 *   CANCELLED       -> "CANCELLED"
 *   KILLED_SIGNAL   -> "KILLED SIGNAL <signal number>"
 *   REFUSED         -> the job did not start (no free slot): queue it again. */
typedef enum {
    RESULT_DONE,
    RESULT_KILLED_TIMEOUT,
    RESULT_CANCELLED,
    RESULT_KILLED_SIGNAL,
    RESULT_REFUSED
} ResultKind;

typedef struct {
    char id[PROTO_ID_MAX + 1];
    int  timeout_s;                          /* seconds, at least 1 */
    char command[PROTO_MAX_LINE];            /* handed to /bin/sh -c as it is */
} JobRequest;

typedef enum { MSG_JOB, MSG_CANCEL } ServerMsgType;

typedef struct {
    ServerMsgType type;
    JobRequest    job;                       /* MSG_JOB */
    char          cancel_id[PROTO_ID_MAX + 1];   /* MSG_CANCEL */
} ServerMsg;

typedef enum { WMSG_HELLO, WMSG_RESULT } WorkerMsgType;

typedef struct {
    WorkerMsgType type;
    int           k;                         /* WMSG_HELLO: free slots */
    char          id[PROTO_ID_MAX + 1];      /* WMSG_RESULT ... */
    ResultKind    kind;
    int           value;                     /* exit code or signal number */
    size_t        nbytes;                    /* output bytes that follow */
} WorkerMsg;

/* Ids are letters, digits, '-' and '_' ("T12-7"): no space, so they are
 * always one word. */
int proto_valid_id(const char *id);

const char *proto_kind_name(ResultKind kind);

/* The format functions write one line, with its '\n', into buf and return its
 * length, or -1 if it does not fit. */
int proto_format_hello(char *buf, size_t size, int k);
int proto_format_job(char *buf, size_t size, const JobRequest *job);
int proto_format_cancel(char *buf, size_t size, const char *id);
int proto_format_result(char *buf, size_t size, const char *id,
                        ResultKind kind, int value, size_t nbytes);

/* The parse functions take one line without its '\n'. They return 0 and fill
 * msg, or -1 if the line is malformed. */
int proto_parse_server_msg(const char *line, ServerMsg *msg);
int proto_parse_worker_msg(const char *line, WorkerMsg *msg);

#endif
