"""Synthetic OR add-on simulation.  Run: python3 simulate.py
Writes results/simulation.json.  ALL parameters are assumptions for illustration
(minutes); no patient data is used and no clinical claim is made.

Day window 0..600 (08:00-18:00).  R rooms.  Elective cases are packed into each
room until a target utilisation is reached; 10% are then cancelled.  Add-on
cases arrive uniformly in time and need a start within MAX_WAIT minutes of
arrival.  Policy "aware" books surgery + turnover (our design); policy "naive"
books surgery only, ignoring the turnover that must follow it.
"""
import json, os, random, statistics as st
from gap_tree import GapTree, SortedListSchedule

R, DAY, TURN = 6, 600, 30
ADDONS_PER_DAY, MAX_WAIT = 6, 120
DAYS = 300
UTILS = [0.5, 0.6, 0.7, 0.8, 0.9]


def elective_day(rnd, util):
    rooms = [(GapTree(0, DAY), SortedListSchedule(0, DAY)) for _ in range(R)]
    starts = []
    for tr, ls in rooms:
        used, tries, st_ = 0, 0, []
        while used < util * DAY and tries < 30:
            dur = min(240, max(45, int(rnd.lognormvariate(4.7, 0.4))))
            s = tr.first_fit(dur + TURN, rnd.randrange(0, DAY))   # scatter cases over the day
            if s is None:
                tries += 1
                continue
            assert tr.book(s, s + dur + TURN) and ls.book(s, s + dur + TURN)
            used += dur + TURN
            st_.append(s)
        for s in st_:                                    # 10% cancellations
            if rnd.random() < 0.10:
                assert tr.cancel(s) and ls.cancel(s)
        starts.append(st_)
    return rooms


def earliest(rooms, d, t0, which):
    best = None
    for i, rm in enumerate(rooms):
        impl = rm[which]
        if which == 0 and impl.largest_gap() < d:        # O(1) pruning per room
            continue
        s = impl.first_fit(d, t0)
        if s is not None and (best is None or s < best[0]):
            best = (s, i)
    return best


def run(util, seed):
    rnd = random.Random(seed)
    stats = dict(adds=0, aware_ok=0, aware_wait=[], naive_ok=0, naive_wait=[],
                 naive_squeeze=0, naive_squeeze_min=[], tree_visits=0,
                 list_scanned=0, queries=0, achieved=[])
    for _ in range(DAYS):
        rooms_a = elective_day(rnd, util)
        stats["achieved"].append(sum(e - s_ for tr, _ in rooms_a for s_, e, _l in tr.bookings()) / (R * DAY))
        # naive policy works on its own copy of the same day
        rooms_n = [(GapTree(0, DAY), SortedListSchedule(0, DAY)) for _ in range(R)]
        for (ta, la), (tn, ln) in zip(rooms_a, rooms_n):
            for s, e, _ in ta.bookings():
                tn.book(s, e); ln.book(s, e)
        arrivals = sorted(rnd.randrange(0, 540) for _ in range(ADDONS_PER_DAY))
        for arr in arrivals:
            dur = rnd.randint(30, 150)
            stats["adds"] += 1
            # ---- aware: book surgery + turnover
            for rm in rooms_a:
                rm[0].visits = 0; rm[1].scanned = 0
            a = earliest(rooms_a, dur + TURN, arr, 0)
            b = earliest(rooms_a, dur + TURN, arr, 1)
            assert (a and a[0]) == (b and b[0]), "tree and list disagree"
            stats["tree_visits"] += sum(rm[0].visits for rm in rooms_a)
            for rm in rooms_a:
                rm[1].scanned = 0
            earliest(rooms_a, dur + TURN, arr, 1)
            stats["list_scanned"] += sum(rm[1].scanned for rm in rooms_a)
            stats["queries"] += 1
            if a and a[0] - arr <= MAX_WAIT:
                s, i = a
                rooms_a[i][0].book(s, s + dur + TURN); rooms_a[i][1].book(s, s + dur + TURN)
                stats["aware_ok"] += 1; stats["aware_wait"].append(s - arr)
            # ---- naive: book surgery only
            n = earliest(rooms_n, dur, arr, 0)
            if n and n[0] - arr <= MAX_WAIT:
                s, i = n
                tn = rooms_n[i][0]
                nxt = tn._successor(tn._floor(s))        # next booking after the slot
                buffer = nxt.start - (s + dur)
                if buffer < TURN:
                    stats["naive_squeeze"] += 1
                    stats["naive_squeeze_min"].append(TURN - buffer)
                tn.book(s, s + dur); rooms_n[i][1].book(s, s + dur)
                stats["naive_ok"] += 1; stats["naive_wait"].append(s - arr)
    A = stats["adds"]
    return dict(
        util=util, achieved_util=st.mean(stats["achieved"]), add_ons=A,
        aware_placed=stats["aware_ok"] / A, aware_mean_wait=st.mean(stats["aware_wait"]) if stats["aware_wait"] else None,
        naive_placed=stats["naive_ok"] / A, naive_mean_wait=st.mean(stats["naive_wait"]) if stats["naive_wait"] else None,
        naive_turnover_violations=(stats["naive_squeeze"] / stats["naive_ok"]) if stats["naive_ok"] else None,
        naive_mean_shortfall=st.mean(stats["naive_squeeze_min"]) if stats["naive_squeeze_min"] else 0,
        tree_nodes_per_query=stats["tree_visits"] / stats["queries"],
        list_elems_per_query=stats["list_scanned"] / stats["queries"],
    )


if __name__ == "__main__":
    out = []
    print("target (achieved) | aware placed / wait | naive placed / wait | naive turnover violations / shortfall | work per query tree vs list")
    for u in UTILS:
        r = run(u, seed=int(u * 1000))
        out.append(r)
        print(f"{u:.1f} ({r['achieved_util']:.2f}) | {r['aware_placed']:.3f} / {r['aware_mean_wait']:.1f} | "
              f"{r['naive_placed']:.3f} / {r['naive_mean_wait']:.1f} | "
              f"{r['naive_turnover_violations']:.3f} / {r['naive_mean_shortfall']:.1f} | "
              f"{r['tree_nodes_per_query']:.1f} vs {r['list_elems_per_query']:.1f}")
    os.makedirs("results", exist_ok=True)
    json.dump(dict(params=dict(rooms=R, day=DAY, turnover=TURN, addons_per_day=ADDONS_PER_DAY,
                               max_wait=MAX_WAIT, days=DAYS), rows=out), open("results/simulation.json", "w"), indent=1)
