# Worker and limits (SOC 3010 term project)
I am submitting the SOC 3010 term project individually. I could not reach my teammates, so I completed my part by myself.




What I built: the component "Worker and limits" (fork, exec, output capture, timeout kill with the honest exit status, no zombies, the K limit, and SIGTERM handling). I did not build the server or the client. Because of that, my tests use a small stand-in server, and my report covers the worker only. My team number is [team number].
The worker is the program that actually runs the jobs. It connects to the
server, receives jobs, runs each one through `/bin/sh -c`, enforces the time
limit and the K-jobs-at-once limit, and sends back the result and the output.

```
./worker <server-host> <server-port> [K]        K = jobs at once, default 1
```

On start it prints `worker: connected to <host>:<port>, K=<K>`.

## Build

Needs `gcc` and `make` on Linux.

```
make            # builds ./worker in this directory
make clean
```

`make` builds only `worker` for now. When the server and client exist, add them
to `PROGRAMS` in the Makefile; the root must then contain exactly `server`,
`worker` and `client` as executables, and **no folders with those names**
(the sources are in `src/worker/`, so that rule holds).

## Try it on one machine (no server needed)

The real server is a different component. For testing there is a stand-in,
`tests/mock_server.c`. It is not part of the project's server.

```
make build/mock_server

# terminal 1: the stand-in server; it reads commands from the keyboard
build/mock_server 5055

# terminal 2
./worker 127.0.0.1 5055 2

# terminal 1, type:
run a 10 echo hello
run b 2 sleep 100
run c 10 ls /nonexistent
cancel b
quit
```

You will see `RESULT a DONE 0 6`, then the output; `b` ends as
`KILLED_TIMEOUT` after 2 s (or `CANCELLED` if you cancel it first); `c` is
`DONE 2` with the error text in its output. Test the limit with K=1: type `run a 10 sleep 5`, then at once
`run b 10 echo hi`; `b` comes back `REFUSED` because the only slot is busy.

## Run the automatic checks

```
make check          # about 20 seconds, prints PASS/FAIL per check
PORT=5099 make check   # if port 5055 is in use
```

It starts the stand-in server and a worker, runs 36 checks, and cleans up.
It covers: output and stderr capture, quoting and pipes, signals (SIGSEGV is
`KILLED SIGNAL 11`), timeout, process-group kill, cancel, K limit, big output,
zero zombies, no leaked descriptors after 100 jobs, SIGTERM within 2 s, and
server crash.

## Demo on two machines

1. On the server's machine: `ip a` and note the address (say `192.168.1.20`).
2. Start the server there on a port (say 5055).
3. On the other laptop: `./worker 192.168.1.20 5055 3`.
4. The worker connects *to* the server, so only the server's port must be
   reachable. Same Wi-Fi, and check the firewall on the server's machine.

Server and worker on the **same machine score zero** (Details 1), so do this
step for real.

## Layout

```
Makefile
src/common/   timeutil, log, conn (TCP + lines), protocol (messages)
src/worker/   main, worker (event loop), job (one job), pool (K slots), signals
tests/        mock_server.c, selfcheck.sh
docs/         protocol.md, worker-design.md  (read this one before the Q&A)
```

## Exit codes

| code | meaning |
| ---- | ------- |
| 0 | stopped by SIGTERM or SIGINT |
| 1 | lost the server |
| 2 | wrong command line |
| 3 | could not connect |

## Not done / limits (be honest about these)

* No automatic reconnect: if the server dies, the worker kills its jobs and exits.
* A job's output is limited to 4 MiB; the rest is discarded and logged.
* A background process that a job leaves behind after its shell has exited
  (`sleep 100 &` followed by `exit`) is not tracked. A timeout kills the whole
  process group while the shell is still alive.
* Sending a result can block the worker for up to 0.5 s if the server stops reading.
* The wire protocol is defined in `docs/protocol.md`. The server must speak it.
