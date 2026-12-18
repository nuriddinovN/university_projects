# Makefile - builds the worker (and, for the self-check, a small test server).
#
#   make          build ./worker in the root
#   make check    build the test server and run tests/selfcheck.sh
#   make clean    remove everything make built
#
# When the rest of the project joins this repository, add "server" and
# "client" to PROGRAMS and give them rules like the one for worker.

CC      ?= gcc
CFLAGS  ?= -Wall -Wextra -O2 -g
CPPFLAGS += -D_GNU_SOURCE -MMD -MP -Isrc/common -Isrc/worker
BUILD   := build

PROGRAMS := worker

COMMON_SRC := src/common/conn.c src/common/log.c src/common/protocol.c src/common/timeutil.c
WORKER_SRC := src/worker/main.c src/worker/worker.c src/worker/job.c \
              src/worker/pool.c src/worker/signals.c
MOCK_SRC   := tests/mock_server.c

COMMON_OBJ := $(COMMON_SRC:%.c=$(BUILD)/%.o)
WORKER_OBJ := $(WORKER_SRC:%.c=$(BUILD)/%.o)
MOCK_OBJ   := $(MOCK_SRC:%.c=$(BUILD)/%.o)

.PHONY: all check clean

all: $(PROGRAMS)

worker: $(WORKER_OBJ) $(COMMON_OBJ)
	$(CC) $(CFLAGS) -o $@ $^

$(BUILD)/mock_server: $(MOCK_OBJ) $(COMMON_OBJ)
	$(CC) $(CFLAGS) -o $@ $^

$(BUILD)/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c -o $@ $<

check: worker $(BUILD)/mock_server
	./tests/selfcheck.sh

clean:
	rm -rf $(BUILD) $(PROGRAMS)

-include $(COMMON_OBJ:.o=.d) $(WORKER_OBJ:.o=.d) $(MOCK_OBJ:.o=.d)
