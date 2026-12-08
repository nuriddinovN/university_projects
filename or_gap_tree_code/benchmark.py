"""Benchmark: GapTree vs sorted-list baseline.  Run: python3 benchmark.py
Writes results/benchmark.json.  Time unit: integer minutes; synthetic data."""
import json, os, random, time, statistics as st
from gap_tree import GapTree, SortedListSchedule

SIZES = [1_000, 3_000, 10_000, 30_000, 100_000, 200_000]
Q = 1000


def make_timeline(n, rnd, big_gap_at=None, mean_gap=8, max_gap=30):
    """n back-to-back-ish bookings; every idle gap <= max_gap, except an
    optional single planted large gap of 400 min at position big_gap_at."""
    t, out = 0, []
    for i in range(n):
        dur = rnd.randint(20, 180)
        out.append((t, t + dur))
        t += dur + min(max_gap, int(rnd.expovariate(1 / mean_gap)))
        if big_gap_at is not None and i == big_gap_at:
            t += 400
    return out, t + 1000


def build(cls, bookings, horizon):
    s = cls(0, horizon)
    for a, b in bookings:
        assert s.book(a, b)
    return s


def timeit_queries(sched, queries, counter):
    ts, work = [], []
    for d, t0 in queries:
        before = getattr(sched, counter)
        t = time.perf_counter()
        sched.first_fit(d, t0)
        ts.append(time.perf_counter() - t)
        work.append(getattr(sched, counter) - before)
    return st.median(ts) * 1e6, st.mean(work)          # microseconds, nodes/elements


def main():
    res = {"sizes": SIZES, "workloads": {}, "insert": {}}
    for wl in ("W1_rare_big_gap", "W2_gaps_common", "W3_no_fit"):
        res["workloads"][wl] = {"n": [], "tree_us": [], "list_us": [], "tree_work": [], "list_work": []}
    for n in SIZES:
        rnd = random.Random(n)
        # W1: only one gap >= 300, planted at 95% of the timeline. Query d=300
        bk1, h1 = make_timeline(n, rnd, big_gap_at=int(0.95 * n))
        # W2: gaps are common (mean 60 min), queries d in [30,180]
        bk2, h2 = make_timeline(n, rnd, mean_gap=60, max_gap=400)
        # W3: every gap <= 30, query d=300 -> no slot exists
        bk3, h3 = make_timeline(n, rnd)
        for name, (bk, h), qs in (
            ("W1_rare_big_gap", (bk1, h1), [(300, None)] * Q),
            ("W2_gaps_common", (bk2, h2), [(rnd.randint(30, 180), rnd.randint(0, h2 - 1)) for _ in range(Q)]),
            ("W3_no_fit", (bk3, h3), [(300, None)] * Q),
        ):
            tree, lst = build(GapTree, bk, h), build(SortedListSchedule, bk, h)
            # sanity: identical answers
            for d, t0 in qs[:50]:
                assert tree.first_fit(d, t0) == lst.first_fit(d, t0)
            qs_run = qs if n <= 30_000 else qs[:200]     # list scan is O(n)
            tu, tw = timeit_queries(tree, qs, "visits")
            lu, lw = timeit_queries(lst, qs_run, "scanned")
            r = res["workloads"][name]
            r["n"].append(n); r["tree_us"].append(tu); r["list_us"].append(lu)
            r["tree_work"].append(tw); r["list_work"].append(lw)
            print(f"{name:16s} n={n:7d} tree {tu:8.1f}us ({tw:6.1f} nodes)   list {lu:10.1f}us ({lw:9.1f} scanned)", flush=True)
    # insert / cancel cost (honest: list insertion is a fast memmove in CPython)
    for n in SIZES:
        rnd = random.Random(7 * n)
        starts = list(range(0, 4 * n, 4))
        rnd.shuffle(starts)
        out = {}
        for nm, cls in (("tree", GapTree), ("list", SortedListSchedule)):
            s = cls(0, 4 * n + 10)
            t = time.perf_counter()
            for a in starts:
                s.book(a, a + 3)
            out[nm + "_insert_us"] = (time.perf_counter() - t) / n * 1e6
            t = time.perf_counter()
            for a in starts[: n // 2]:
                s.cancel(a)
            out[nm + "_cancel_us"] = (time.perf_counter() - t) / (n // 2) * 1e6
        res["insert"][n] = out
        print(f"insert n={n:7d} " + "  ".join(f"{k}={v:.2f}" for k, v in out.items()), flush=True)
    os.makedirs("results", exist_ok=True)
    json.dump(res, open("results/benchmark.json", "w"), indent=1)


if __name__ == "__main__":
    main()
