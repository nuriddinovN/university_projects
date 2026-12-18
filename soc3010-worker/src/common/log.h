/* log.h - one line per event, printed as "<prefix>: <text>".
 *
 * Normal events go to standard output, errors to standard error. Every line
 * is flushed at once, so the output is complete even if the process is killed.
 *
 * Not safe to call from a signal handler (it uses stdio). */
#ifndef LOG_H
#define LOG_H

/* The word printed before every line, e.g. "worker". Call once at start. */
void log_set_prefix(const char *prefix);

void log_info(const char *fmt, ...) __attribute__((format(printf, 1, 2)));
void log_error(const char *fmt, ...) __attribute__((format(printf, 1, 2)));

#endif
