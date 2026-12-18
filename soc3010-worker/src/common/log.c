/* log.c */
#include "log.h"

#include <stdarg.h>
#include <stdio.h>

static const char *prefix = "program";

void log_set_prefix(const char *p)
{
    prefix = p;
}

void log_info(const char *fmt, ...)
{
    va_list ap;

    fprintf(stdout, "%s: ", prefix);
    va_start(ap, fmt);
    vfprintf(stdout, fmt, ap);
    va_end(ap);
    fputc('\n', stdout);
    fflush(stdout);
}

void log_error(const char *fmt, ...)
{
    va_list ap;

    fprintf(stderr, "%s: error: ", prefix);
    va_start(ap, fmt);
    vfprintf(stderr, fmt, ap);
    va_end(ap);
    fputc('\n', stderr);
    fflush(stderr);
}
