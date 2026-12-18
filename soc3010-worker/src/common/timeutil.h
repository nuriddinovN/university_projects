/* timeutil.h - one clock for the whole project. */
#ifndef TIMEUTIL_H
#define TIMEUTIL_H

#include <stdint.h>

/* Milliseconds on the monotonic clock.
 *
 * Only differences mean anything. Unlike the wall clock, this one never jumps
 * when somebody sets the date, so a timeout cannot fire early or never. */
int64_t mono_ms(void);

#endif
