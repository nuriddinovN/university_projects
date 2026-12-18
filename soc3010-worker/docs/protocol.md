# Worker protocol

The worker connects to the server over TCP. The worker connects (the server
needs no list of workers and no open firewall on the worker's laptop). After
that, both sides talk in **lines**.

A message is one line ending in `\n`. Words are separated by one space. A line
is at most 4096 bytes. TCP does not keep messages apart, so every reader keeps
a buffer and cuts it into lines (`conn_fill` and `conn_next_line` in
`src/common/conn.c`).

## Messages

| direction         | message                                        | meaning |
| ----------------- | ---------------------------------------------- | ------- |
| worker -> server  | `HELLO <K>`                                    | first message: I can run K jobs at once |
| server -> worker  | `JOB <id> <timeout> <command...>`              | run this job; the rest of the line is the command, byte for byte |
| server -> worker  | `CANCEL <id>`                                  | kill this job |
| worker -> server  | `RESULT <id> <KIND> <value> <nbytes>` + output | the job is over (see below) |

* `<id>`: letters, digits, `-` and `_`, at most 63 characters (`T12-7`).
* `<timeout>`: whole seconds, 1 to 86400. The clock starts when the job starts.
* `<command>`: handed to `/bin/sh -c` unchanged. It cannot contain a newline,
  because a newline ends the message.

### RESULT

```
RESULT <id> <KIND> <value> <nbytes>\n
<nbytes bytes of output>
```

The output can contain anything (newlines, no final newline, binary), so it is
not a line. The header says how long it is, and exactly that many bytes follow
(a *length prefix*). If a job printed nothing, `nbytes` is 0 and nothing
follows the header.

| KIND             | value                  | the server shows the client |
| ---------------- | ---------------------- | --------------------------- |
| `DONE`           | exit code              | `DONE <value>` |
| `KILLED_TIMEOUT` | 9                      | `KILLED TIMEOUT` |
| `CANCELLED`      | 9                      | `CANCELLED` |
| `KILLED_SIGNAL`  | signal number          | `KILLED SIGNAL <value>` |
| `REFUSED`        | 0                      | nothing: the job did **not** start (no free slot, duplicate id, or the worker is shutting down); queue it again |

Output is limited to 4 MiB per job (`PROTO_MAX_OUTPUT`). More is read and
thrown away so that the job never blocks on a full pipe; the worker logs
`output cut at the limit`.

## Example conversation

```
worker -> server   HELLO 2
server -> worker   JOB T12-1 10 echo hello
worker -> server   RESULT T12-1 DONE 0 6
worker -> server   hello\n                       (the 6 output bytes)
server -> worker   JOB T12-2 2 sleep 100
worker -> server   RESULT T12-2 KILLED_TIMEOUT 9 0      (2 seconds later)
server -> worker   JOB T12-3 60 sleep 30
server -> worker   CANCEL T12-3
worker -> server   RESULT T12-3 CANCELLED 9 0
```

## What the worker does when things go wrong

* A line it cannot understand is logged and ignored.
* A `JOB` when all K slots are busy is answered with `REFUSED`. The server
  counts free slots too; the worker checks anyway, because K is its promise.
* `CANCEL` for a job that already finished is ignored (the cancel arrived
  too late; the server already has, or will get, the real RESULT).
* The server disappears: the worker kills its jobs and exits with code 1.
  After a restart the server puts those jobs back in the queue, so a job that
  kept running would run twice at the same time.
* `SIGTERM` or `SIGINT`: the worker kills its jobs (`SIGKILL`), reaps them,
  reports each as `KILLED_SIGNAL 9` if the server is still there, and exits
  with code 0 within about two seconds.
