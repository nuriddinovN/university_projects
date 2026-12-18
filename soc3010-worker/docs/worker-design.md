# Worker: how it works, and how to explain it

Read this before the Q&A. The rule in Details 1 is that code you cannot
explain counts as absent, so the goal is that you can open any file below and
say what each part does and why. Line numbers are for the current files; if you
edit, find the function by name.

## 1. The picture

```
              server (another machine)
                  |   TCP, one line per message
                  |   JOB / CANCEL  ->        <-  HELLO / RESULT
                  v
 +--------------------------- worker (ONE process, ONE thread) ---------------------------+
 |                                                                                        |
 |   poll()  waits on:   [0] wake pipe   [1] server socket   [2..] one pipe per job       |
 |     ^                       ^                 |                       |                |
 |     |  signal handlers      |                 |  JOB line             |  job output    |
 |     |  (SIGCHLD, SIGTERM,   |                 v                       v                |
 |     |   SIGINT) only set    |         handle_job()  --------->  pool: K slots          |
 |     |   a flag and write    |         handle_cancel()           (struct Job each)      |
 |     |   one byte here  -----+                                                          |
 |     |                                                                                  |
 |     +--- timeout of poll() = time until the nearest job deadline                       |
 +--------------------------------------|-------------------------------------------------+
                                        | fork()  (only in job.c)
                       +----------------v-----------------+
                       | child: setpgid, stdin=/dev/null, |   one process GROUP per job
                       | stdout+stderr = pipe,            |   (shell + everything it started)
                       | exec  /bin/sh -c "<command>"     |
                       +----------------------------------+
```

One loop, no threads, no locks. Everything that can happen (a server message,
output from a job, a job ending, a signal, a deadline) wakes `poll()`, and
`run_once()` handles it and goes back to sleep.

## 2. What each file is for

| file | job | one-sentence summary |
| ---- | --- | -------------------- |
| `src/worker/main.c` | start | parses `<host> <port> [K]`, prints usage, calls `worker_run` |
| `src/worker/worker.c` | brain | the `poll()` loop; reacts to server lines, timeouts, shutdown |
| `src/worker/job.c` | one job | `fork`, the child's setup, `exec`, reading output, kill, and the result kind. The only file that calls `fork()` |
| `src/worker/pool.c` | limit | K slots; find a job by id or pid; nearest deadline |
| `src/worker/signals.c` | signals | handlers that only set a flag and write one byte to a pipe |
| `src/common/protocol.c` | messages | build and parse `HELLO`, `JOB`, `CANCEL`, `RESULT` lines |
| `src/common/conn.c` | TCP | connect, buffered line reading, send everything |
| `src/common/log.c`, `timeutil.c` | small helpers | prefixed log lines; monotonic milliseconds |
| `tests/mock_server.c`, `selfcheck.sh` | tests | a stand-in server and 36 automatic checks |

Why split like this: `worker.c` knows *when* to do things, `job.c` knows *how
one job* runs, `pool.c` knows *how many*. You can answer "where is X" by file.

## 3. Life of one job (follow this in the code)

1. **The line arrives.** `handle_server_input` (worker.c:219) cuts lines, `handle_line`
   parses it with `proto_parse_server_msg`, `handle_job` (worker.c:171) runs.
2. **The limit.** `handle_job` checks: shutting down, duplicate id, or all K slots
   busy. If so it answers `REFUSED` and nothing starts. K is the worker's own promise,
   so it checks even though the server counts too.
3. **Start.** `job_start` (job.c:62): `pipe2(fds, O_CLOEXEC)`, then `fork()`.
   * Parent: `setpgid(pid, pid)`, `close(fds[1])` (job.c:94: it keeps only the read end),
     remembers `deadline = now + timeout`.
   * Child (`child_exec`, job.c:24): `setpgid(0,0)` makes a new process group,
     signal handlers reset to default, stdin from `/dev/null`, `dup2` of the pipe
     onto stdout **and** stderr, `execl("/bin/sh","sh","-c",command)`, `_exit(127)` if exec fails.
4. **Output.** `poll()` reports the pipe readable; `job_read_output` (job.c:148) reads
   into a growing buffer (capped at 4 MiB, rest read and thrown away so the job never blocks).
5. **The end, normal.** `SIGCHLD` arrives, the handler sets a flag and writes a byte,
   `poll()` wakes, `reap_children` (worker.c:133) calls `waitpid(-1, &status, WNOHANG)`
   in a loop, finds the job by pid, `job_reaped` drains the pipe and closes it,
   `finish_job` computes the kind with `job_outcome`, sends `RESULT`, frees the slot.
6. **The end, by timeout.** `poll()`'s timeout was set to the nearest deadline
   (`poll_timeout_ms`, worker.c:247). `check_timeouts` (worker.c:154) calls
   `job_kill(job, KILL_TIMEOUT)`. The child dies, the same reaper path runs, and
   `job_outcome` turns "killed by SIGKILL with reason TIMEOUT" into `KILLED_TIMEOUT`.

## 4. The decisions, and why

**Why one thread and `poll()`, not a thread per job.**
The worker waits on many things at once (socket, pipes, signals, a clock). `poll()`
does that in one place, and with one thread there are no locks and no races on
the job table. The cost: nothing may block. That is why all job pipes are read in
the loop and why a result is sent with a 0.5 s send timeout.

**Why the signal handlers only write a byte (the self-pipe).**
A signal handler can run at any moment, even in the middle of `malloc` or `printf`,
so almost nothing is safe in it. Ours does two safe things: sets a `sig_atomic_t`
flag and `write()`s one byte to a non-blocking pipe (signals.c:17). The pipe is in
the `poll()` set, so a signal wakes the loop, and the real work happens there, in
normal code. It also removes the race "signal arrived just before I went to sleep":
the byte is waiting in the pipe.

**Why a process group and `kill(-pid, SIGKILL)`.**
The command `sleep 100; echo x` is a shell plus a child `sleep`. Killing only the
shell leaves `sleep` running. `setpgid(0,0)` makes the shell the leader of its own
group; `kill(-pid, ...)` (job.c:177) sends the signal to the whole group. The
mutation test showed this: with plain `kill(pid)` five checks fail because processes are left over.

**Why the reason is written *before* the kill.**
`job_kill` (job.c:170) sets `job->reason` first, then sends SIGKILL. When the job
is reaped, `job_outcome` (job.c:192) looks at *how it died* (signal 9) and *why we
killed it* (the reason). A timeout and a cancel both end in "signal 9"; the saved
reason is the only thing that tells them apart. The reason counts only if the job
really died of our SIGKILL: a job that exits normally is `DONE n` even if we tried
to kill it a millisecond too late, and a job that crashed with SIGSEGV first is
`KILLED_SIGNAL 11`.

**Why the parent closes the write end of the pipe (job.c:94) and `O_CLOEXEC`.**
Every `fork` copies all open descriptors. If the parent kept the write end, the pipe
would never report end-of-file, and each job would leak a descriptor. `O_CLOEXEC`
closes the descriptor automatically at `exec`, so the job inherits only 0, 1, 2 and
no other job's pipe. The test "descriptors before and after 100 jobs" proves it, and
the mutation test (parent keeps the write end) fails it with 20 versus 120.

**Why a `waitpid(-1, WNOHANG)` loop.**
Signals do not queue: two children that die together can produce one `SIGCHLD`.
So one wake-up must collect *all* dead children, and `WNOHANG` makes the loop stop
when there are no more instead of waiting for the running ones. Without it, zombies
stay (21 checks fail in the mutation test).

**Why the worker exits when the server is lost.**
After a server restart the server puts jobs that were RUNNING back in the queue
(Row 13 of Details 2). If the worker kept them running they would run twice. So it
kills them and exits with code 1.

**Why `SIGTERM` finishes in under 2 s even without the server.**
`begin_shutdown` (worker.c:79) kills every job, the loop reaps them, reports
`KILLED SIGNAL 9` if the server is reachable (best effort), and leaves. A hard
limit of 1000 ms (`SHUTDOWN_GRACE_MS`) guarantees it ends even if something hangs.

**Why the protocol is lines plus a length-prefixed output.**
TCP is a stream of bytes with no message boundaries, so the reader buffers and
cuts at `\n`. The job output may contain anything including newlines, so `RESULT`
carries a byte count and exactly that many bytes follow. Details: `docs/protocol.md`.

## 5. Q&A: likely questions and where to point

| question | answer in one line | where |
| -------- | ------------------ | ----- |
| Which line turns a timeout kill into KILLED, not DONE 0? | `job_kill` stores the reason, `job_outcome` maps (SIGKILL + KILL_TIMEOUT) to `RESULT_KILLED_TIMEOUT` | job.c:174, job.c:192 |
| How do both `sh` and `sleep` die? | the child is its own process group; `kill(-pid, SIGKILL)` | job.c:31, job.c:177 |
| Where is the timeout checked? | `poll()` sleeps until the nearest deadline; `check_timeouts` | worker.c:247, worker.c:154 |
| Where is the reaper? | `reap_children`, `waitpid(-1, WNOHANG)` in a loop | worker.c:133 |
| Why is `WNOHANG` needed? | so the loop ends when no more children have died; plain `waitpid` would block on the running ones | worker.c:137 |
| What if two children die at once? | the loop collects both; signals do not queue | worker.c:133 |
| Where is the descriptor closed? | parent `close(fds[1])` after fork; `close_output` after reaping; `O_CLOEXEC` everywhere | job.c:94, job.c:109, job.c:72 |
| Which test proves no leak? | "descriptors before and after 100 jobs" (counts `/proc/<pid>/fd`) | tests/selfcheck.sh:178 |
| I cancel a running job. Which processes notice? | `handle_cancel` -> `job_kill(KILL_CANCEL)` -> SIGKILL to the whole group: the shell and everything it started | worker.c:193 |
| What stops a K+1th job? | `handle_job` checks `running >= capacity` and answers `REFUSED` | worker.c:171 |
| What does the signal handler do? | sets a flag, writes one byte to the wake pipe, restores `errno` | signals.c:17 |
| Why not do the work in the handler? | only async-signal-safe calls are allowed there | signals.c:17 |
| What does the child do before `exec`? | new process group, default signals, stdin=/dev/null, stdout+stderr -> pipe | job.c:24 |
| Why `/bin/sh -c`? | so quotes, pipes, `&&`, `exit 3` behave as in a terminal | job.c:56 |
| What if the output is bigger than the 64 KiB pipe? | the loop keeps draining it, so the job never blocks; 4 MiB are kept | job.c:148, checks t13/t14 |
| What if the worker gets SIGTERM with no server? | kills jobs, reaps, exits within 1 s grace | worker.c:79 |
| What if a job exits 0 just as we kill it? | it is `DONE 0`: a normal exit always wins | job.c:192 |
| Why a monotonic clock? | wall-clock changes (NTP, manual) must not fire or delay timeouts | common/timeutil.c |
| What if the server sends a bad line? | logged and ignored; no crash | worker.c:205 |
| How does `K` get to the server? | first message `HELLO <K>` | worker.c:317 |

## 6. Known limits (say these yourself before they are asked)

* No reconnect after losing the server; the worker exits (code 1).
* Output limited to 4 MiB per job.
* A background process left after the shell has exited (`sleep 100 &` then `exit`)
  is outside the tracked process. The timeout kills the whole group *while the shell lives*.
* `send_result` can block up to 0.5 s if the server stops reading.
* The protocol is ours; it must match the server's code.
* Tested on Linux only; `/proc` is used by the tests.

## 7. Drills: change it live without help

If you are asked to change something during the presentation, these are the
places. Practise each once with `make check` afterwards.

1. Make timeouts report `KILLED SIGNAL 9` instead: `job_outcome`, delete the TIMEOUT case.
   (Then `make check` fails at the timeout checks. That is the test doing its job.)
2. Change the default K from 1 to 4: `main.c`.
3. Change the shutdown grace from 1000 ms to 500 ms: `SHUTDOWN_GRACE_MS` in `worker.c`.
4. Log the exit status of every job in a different format: `describe` in `worker.c`.
5. Cap output at 1 MiB: `PROTO_MAX_OUTPUT` in `protocol.h`. Which selfcheck line changes? (`t14`.)
6. Remove `close(fds[1])` in `job_start` and run `make check`: the descriptor check fails.

## 8. What is yours to say honestly

The assignment allows AI. If you are asked how you built this, say what you
actually did: what you wrote, what you generated, what you changed and tested.
The question that matters in the Q&A is not who typed it but whether you
understand it. Walk through sections 3 and 4 until you can draw the picture in
section 1 from memory and explain every row in section 5 without looking.
