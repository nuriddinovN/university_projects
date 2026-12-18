#!/usr/bin/env bash
# selfcheck.sh - runs the worker against the test server and checks, one by
# one, what the worker owner must be able to show at the fair.
#
#     make check            (or:  tests/selfcheck.sh)
#
# Needs ./worker and build/mock_server (make builds both). Uses TCP port 5055
# on 127.0.0.1; set PORT=... for another one. Takes about 30 seconds.
#
# Each line starts with PASS or FAIL. The exit code is 0 only if all pass.

set -u
trap '' PIPE            # writing to a dead test server must not kill this script
cd "$(dirname "$0")/.." || exit 2

PORT=${PORT:-5055}
WORKER=./worker
MOCK=build/mock_server
TMP=$(mktemp -d)
MOCK_PID=""
WORKER_PID=""
PASS=0
FAIL=0

# ---- helpers ----------------------------------------------------------------

cleanup() {
    exec 3>&- 2>/dev/null
    [ -n "$WORKER_PID" ] && kill -KILL "$WORKER_PID" 2>/dev/null
    [ -n "$MOCK_PID" ] && kill -KILL "$MOCK_PID" 2>/dev/null
    pkill -KILL -xf "sleep (30|40|100|101)" 2>/dev/null
    rm -rf "$TMP"
}
trap cleanup EXIT

check() {                       # check "what" command args...
    local what=$1
    shift
    if "$@"; then
        printf 'PASS  %s\n' "$what"
        PASS=$((PASS + 1))
    else
        printf 'FAIL  %s\n' "$what"
        FAIL=$((FAIL + 1))
    fi
}

# wait_for <extended-regex> <file> <seconds>: true as soon as the file matches.
wait_for() {
    local i
    for ((i = 0; i < $3 * 50; i++)); do
        grep -aEq "$1" "$2" && return 0
        sleep 0.02
    done
    return 1
}

# wait_gone <pid> <seconds>: true as soon as the process no longer exists.
wait_gone() {
    local i
    for ((i = 0; i < $2 * 50; i++)); do
        kill -0 "$1" 2>/dev/null || return 0
        sleep 0.02
    done
    return 1
}

start_session() {               # start_session <K>
    rm -f "$TMP/cmd"
    mkfifo "$TMP/cmd"
    : > "$TMP/mock.out"
    : > "$TMP/worker.out"
    "$MOCK" "$PORT" < "$TMP/cmd" > "$TMP/mock.out" 2>&1 &
    MOCK_PID=$!
    exec 3> "$TMP/cmd"                       # we type commands into fd 3
    wait_for 'listening' "$TMP/mock.out" 5
    "$WORKER" 127.0.0.1 "$PORT" "$1" > "$TMP/worker.out" 2>&1 &
    WORKER_PID=$!
    wait_for 'worker said HELLO' "$TMP/mock.out" 5
}

stop_session() {
    printf 'quit\n' >&3 2>/dev/null
    exec 3>&-
    wait_gone "$WORKER_PID" 3
    kill -KILL "$WORKER_PID" "$MOCK_PID" 2>/dev/null
    wait "$WORKER_PID" "$MOCK_PID" 2>/dev/null
    WORKER_PID=""
    MOCK_PID=""
}

run_job()   { printf 'run %s %s %s\n' "$1" "$2" "$3" >&3; }     # id timeout command
cancel_job() { printf 'cancel %s\n' "$1" >&3; }
wait_result() { wait_for "^RESULT $1 " "$TMP/mock.out" "${2:-5}"; }
result_line() { grep -a -m1 "^RESULT $1 " "$TMP/mock.out"; }
output_of()   { sed -n "/^--- output $1 /,/^--- end $1 ---/p" "$TMP/mock.out" | sed '1d;$d'; }
nothing_running() { ! pgrep -xf "$1" > /dev/null; }               # exact command line
result_is()   { [ "$(result_line "$1")" = "$2" ]; }
output_is()   { [ "$(output_of "$1")" = "$2" ]; }
output_has()  { output_of "$1" | grep -q "$2"; }
no_zombies()  { ! ps -o stat= --ppid "$1" | grep -q Z; }
fd_count()    { ls "/proc/$1/fd" | wc -l; }

# ---- session 1: K = 1 --------------------------------------------------------

echo "== session 1: worker with K=1"
start_session 1
check "worker connected and announced K=1" grep -q 'HELLO, K=1' "$TMP/mock.out"

run_job t1 10 'echo hello'
wait_result t1
check "echo hello -> DONE 0" result_is t1 'RESULT t1 DONE 0 6'
check "echo hello -> output is hello" output_is t1 'hello'

run_job t2 10 'exit 3'
wait_result t2
check "exit 3 -> DONE 3" result_is t2 'RESULT t2 DONE 3 0'

run_job t3 10 'ls /nonexistent'
wait_result t3
check "ls /nonexistent -> DONE 2" result_is t3 'RESULT t3 DONE 2 60'
check "error text (stderr) is in the output" output_has t3 'No such file'

run_job t4 10 'echo "a b" | tr a-z A-Z'
wait_result t4
check "quotes and pipes work through sh -c" output_is t4 'A B'

run_job t5 10 'printf abc'
wait_result t5
check "output without final newline is kept byte for byte (3 bytes)" result_is t5 'RESULT t5 DONE 0 3'

run_job t6 10 'cat'
wait_result t6 3
check "a job that reads stdin gets end-of-file at once" result_is t6 'RESULT t6 DONE 0 0'

run_job t7 10 'kill -SEGV $$'
wait_result t7
check "killed by somebody else -> KILLED_SIGNAL 11" result_is t7 'RESULT t7 KILLED_SIGNAL 11 0'

start=$SECONDS
run_job t8 2 'sleep 100'
wait_result t8 6
check "timeout -> KILLED_TIMEOUT" result_is t8 'RESULT t8 KILLED_TIMEOUT 9 0'
check "timeout fired after about 2 s (not at once, not late)" \
    test $((SECONDS - start)) -ge 2 -a $((SECONDS - start)) -le 4
check "nothing left of 'sleep 100'" nothing_running 'sleep 100'

run_job t9 2 'sleep 101; echo after'
wait_result t9 6
check "timeout kills the shell AND its child (process group)" result_is t9 'RESULT t9 KILLED_TIMEOUT 9 0'
check "nothing left of 'sleep 101'" nothing_running 'sleep 101'

run_job t10 60 'sleep 30'
sleep 1
cancel_job t10
wait_result t10 4
check "cancel -> CANCELLED" result_is t10 'RESULT t10 CANCELLED 9 0'
check "nothing left of 'sleep 30'" nothing_running 'sleep 30'

run_job t11 10 'sleep 2'
sleep 0.3
run_job t12 10 'echo second'
wait_result t12 2
check "second job while K=1 is busy -> REFUSED" result_is t12 'RESULT t12 REFUSED 0 0'
wait_result t11 5
check "the first job still finishes: DONE 0" result_is t11 'RESULT t11 DONE 0 0'

run_job t13 10 'head -c 100000 /dev/zero | tr "\0" x'
wait_result t13 5
check "100000 bytes of output (more than the 64 KiB pipe) arrive whole" result_is t13 'RESULT t13 DONE 0 100000'

run_job t14 20 'head -c 5000000 /dev/zero | tr "\0" y'
wait_result t14 15
check "5000000 bytes are cut at the 4 MiB limit, job still DONE" result_is t14 'RESULT t14 DONE 0 4194304'

check "no zombie children" no_zombies "$WORKER_PID"

before=$(fd_count "$WORKER_PID")
for i in $(seq 1 100); do
    run_job "f$i" 10 'echo hi'
    wait_result "f$i" 5
done
after=$(fd_count "$WORKER_PID")
check "descriptors before and after 100 jobs: $before and $after" test "$before" -eq "$after"
check "still no zombie children" no_zombies "$WORKER_PID"
stop_session

# ---- session 2: K = 2 --------------------------------------------------------

echo "== session 2: worker with K=2"
start_session 2
start=$SECONDS
run_job p1 10 'sleep 2'
run_job p2 10 'sleep 2'
wait_result p1 5
wait_result p2 5
check "two jobs run at the same time (about 2 s, not 4 s)" test $((SECONDS - start)) -le 3
check "both finished DONE 0" test "$(result_line p1)$(result_line p2)" = 'RESULT p1 DONE 0 0RESULT p2 DONE 0 0'

run_job q1 10 'sleep 2'
run_job q2 10 'sleep 2'
run_job q3 10 'sleep 2'
wait_result q3 2
check "third job while K=2 is busy -> REFUSED" result_is q3 'RESULT q3 REFUSED 0 0'
wait_result q1 5
wait_result q2 5
stop_session

# ---- session 3: SIGTERM ------------------------------------------------------

echo "== session 3: SIGTERM"
start_session 1
run_job s1 60 'sleep 30'
sleep 1
start=$(date +%s.%N)
kill -TERM "$WORKER_PID"
wait_gone "$WORKER_PID" 4
took=$(awk -v a="$start" -v b="$(date +%s.%N)" 'BEGIN { printf "%.2f", b - a }')
check "worker exits within 2 s of SIGTERM ($took s)" awk -v t="$took" 'BEGIN { exit !(t < 2) }'
wait "$WORKER_PID"; code=$?
check "worker exit code is 0" test "$code" -eq 0
wait_result s1 2
check "the running job was reported as KILLED_SIGNAL 9" result_is s1 'RESULT s1 KILLED_SIGNAL 9 0'
check "nothing left of 'sleep 30'" nothing_running 'sleep 30'
WORKER_PID=""
stop_session

# ---- session 4: the server dies -----------------------------------------------

echo "== session 4: the server is killed with kill -9"
start_session 1
run_job d1 60 'sleep 40'
sleep 1
start=$(date +%s.%N)
kill -KILL "$MOCK_PID"
{ wait "$MOCK_PID"; } 2>/dev/null            # collect it quietly (no "Killed" noise)
MOCK_PID=""
wait_gone "$WORKER_PID" 4
took=$(awk -v a="$start" -v b="$(date +%s.%N)" 'BEGIN { printf "%.2f", b - a }')
check "worker notices and exits within 2 s ($took s)" awk -v t="$took" 'BEGIN { exit !(t < 2) }'
wait "$WORKER_PID"; code=$?
check "worker exit code is 1 (server lost)" test "$code" -eq 1
check "its job was killed: nothing left of 'sleep 40'" nothing_running 'sleep 40'
WORKER_PID=""
stop_session

# ---- session 5: no server at all -----------------------------------------------

echo "== session 5: nobody listens"
"$WORKER" 127.0.0.1 "$PORT" > "$TMP/lonely.out" 2>&1
check "worker without a server exits with code 3" test $? -eq 3
check "and says so on standard error" grep -q 'cannot connect' "$TMP/lonely.out"

echo
echo "passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ]
