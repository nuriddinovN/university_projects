/* protocol.c */
#include "protocol.h"

#include <ctype.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const struct {
    ResultKind  kind;
    const char *name;
} kinds[] = {
    { RESULT_DONE,           "DONE" },
    { RESULT_KILLED_TIMEOUT, "KILLED_TIMEOUT" },
    { RESULT_CANCELLED,      "CANCELLED" },
    { RESULT_KILLED_SIGNAL,  "KILLED_SIGNAL" },
    { RESULT_REFUSED,        "REFUSED" },
};

const char *proto_kind_name(ResultKind kind)
{
    size_t i;

    for (i = 0; i < sizeof kinds / sizeof kinds[0]; i++)
        if (kinds[i].kind == kind)
            return kinds[i].name;
    return "UNKNOWN";
}

static int kind_from_name(const char *name, ResultKind *kind)
{
    size_t i;

    for (i = 0; i < sizeof kinds / sizeof kinds[0]; i++) {
        if (strcmp(kinds[i].name, name) == 0) {
            *kind = kinds[i].kind;
            return 0;
        }
    }
    return -1;
}

int proto_valid_id(const char *id)
{
    size_t i, n = strlen(id);

    if (n == 0 || n > PROTO_ID_MAX)
        return 0;
    for (i = 0; i < n; i++)
        if (!isalnum((unsigned char)id[i]) && id[i] != '-' && id[i] != '_')
            return 0;
    return 1;
}

/* ---- writing ---------------------------------------------------------- */

static int finish(int written, size_t size)
{
    return (written < 0 || (size_t)written >= size) ? -1 : written;
}

int proto_format_hello(char *buf, size_t size, int k)
{
    return finish(snprintf(buf, size, "HELLO %d\n", k), size);
}

int proto_format_job(char *buf, size_t size, const JobRequest *job)
{
    return finish(snprintf(buf, size, "JOB %s %d %s\n",
                           job->id, job->timeout_s, job->command), size);
}

int proto_format_cancel(char *buf, size_t size, const char *id)
{
    return finish(snprintf(buf, size, "CANCEL %s\n", id), size);
}

int proto_format_result(char *buf, size_t size, const char *id,
                        ResultKind kind, int value, size_t nbytes)
{
    return finish(snprintf(buf, size, "RESULT %s %s %d %zu\n",
                           id, proto_kind_name(kind), value, nbytes), size);
}

/* ---- reading ---------------------------------------------------------- */

/* Copy the next word (up to a space or the end of the line) into out and move
 * *p past it and past the one space that follows. Returns -1 if there is no
 * word or it does not fit. Only ONE space is skipped, so what remains in *p
 * is byte for byte what was sent: that matters for the command in JOB. */
static int take_word(const char **p, char *out, size_t size)
{
    const char *s = *p;
    size_t n = 0;

    while (s[n] != '\0' && s[n] != ' ')
        n++;
    if (n == 0 || n >= size)
        return -1;
    memcpy(out, s, n);
    out[n] = '\0';
    s += n;
    if (*s == ' ')
        s++;
    *p = s;
    return 0;
}

static int parse_long(const char *s, long min, long max, long *out)
{
    char *end;
    long v;

    errno = 0;
    v = strtol(s, &end, 10);
    if (errno != 0 || end == s || *end != '\0' || v < min || v > max)
        return -1;
    *out = v;
    return 0;
}

int proto_parse_server_msg(const char *line, ServerMsg *msg)
{
    const char *p = line;
    char verb[16], word[32];
    long number;
    size_t n;

    memset(msg, 0, sizeof *msg);
    if (take_word(&p, verb, sizeof verb) == -1)
        return -1;

    if (strcmp(verb, "JOB") == 0) {
        if (take_word(&p, msg->job.id, sizeof msg->job.id) == -1 ||
            !proto_valid_id(msg->job.id))
            return -1;
        if (take_word(&p, word, sizeof word) == -1 ||
            parse_long(word, 1, PROTO_MAX_TIMEOUT_S, &number) == -1)
            return -1;
        msg->job.timeout_s = (int)number;
        n = strlen(p);                      /* the rest of the line is the command */
        if (n == 0 || n >= sizeof msg->job.command)
            return -1;
        memcpy(msg->job.command, p, n + 1);
        msg->type = MSG_JOB;
        return 0;
    }
    if (strcmp(verb, "CANCEL") == 0) {
        if (take_word(&p, msg->cancel_id, sizeof msg->cancel_id) == -1 ||
            !proto_valid_id(msg->cancel_id) || *p != '\0')
            return -1;
        msg->type = MSG_CANCEL;
        return 0;
    }
    return -1;
}

int proto_parse_worker_msg(const char *line, WorkerMsg *msg)
{
    const char *p = line;
    char verb[16], word[32];
    long number;

    memset(msg, 0, sizeof *msg);
    if (take_word(&p, verb, sizeof verb) == -1)
        return -1;

    if (strcmp(verb, "HELLO") == 0) {
        if (take_word(&p, word, sizeof word) == -1 ||
            parse_long(word, 1, 1000, &number) == -1 || *p != '\0')
            return -1;
        msg->k = (int)number;
        msg->type = WMSG_HELLO;
        return 0;
    }
    if (strcmp(verb, "RESULT") == 0) {
        if (take_word(&p, msg->id, sizeof msg->id) == -1 ||
            !proto_valid_id(msg->id))
            return -1;
        if (take_word(&p, word, sizeof word) == -1 ||
            kind_from_name(word, &msg->kind) == -1)
            return -1;
        if (take_word(&p, word, sizeof word) == -1 ||
            parse_long(word, 0, 255, &number) == -1)
            return -1;
        msg->value = (int)number;
        if (take_word(&p, word, sizeof word) == -1 ||
            parse_long(word, 0, PROTO_MAX_OUTPUT, &number) == -1 || *p != '\0')
            return -1;
        msg->nbytes = (size_t)number;
        msg->type = WMSG_RESULT;
        return 0;
    }
    return -1;
}
