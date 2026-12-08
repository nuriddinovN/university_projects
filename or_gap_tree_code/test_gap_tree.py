"""Randomised tests: GapTree vs. the sorted-list baseline, plus invariants.
Run:  python3 test_gap_tree.py
"""
import random
from gap_tree import GapTree, SortedListSchedule


def brute_first_fit(bookings, day_start, day_end, d, t0):
    """Independent reference: try every integer start time."""
    t0 = max(t0, day_start)
    occupied = set()
    for s, e, *_ in bookings:
        occupied.update(range(s, e))
    for s in range(t0, day_end - d + 1):
        if all(m not in occupied for m in range(s, s + d)):
            return s
    return None


def run_random(seed, ops=400, day=240, check_every=1):
    rnd = random.Random(seed)
    t, base = GapTree(0, day), SortedListSchedule(0, day)
    for i in range(ops):
        r = rnd.random()
        if r < 0.45:                                   # book
            s = rnd.randrange(0, day)
            e = s + rnd.randint(1, 40)
            a, b = t.book(s, e), base.book(s, e)
            assert a == b, ("book", s, e)
        elif r < 0.65:                                 # cancel
            if base.bookings():
                s = rnd.choice(base.bookings())[0]
            else:
                s = rnd.randrange(0, day)
            assert t.cancel(s) == base.cancel(s), ("cancel", s)
        else:                                          # query
            d = rnd.randint(1, 80)
            t0 = rnd.choice([None, rnd.randrange(-5, day + 5)])
            a, b = t.first_fit(d, t0), base.first_fit(d, t0)
            c = brute_first_fit(base.bookings(), 0, day, d, -10**9 if t0 is None else t0)
            assert a == b == c, ("first_fit", d, t0, a, b, c)
        if i % check_every == 0:
            t.check()
        assert t.largest_gap() == base.largest_gap()
        assert [(a, b) for a, b, _ in t.bookings()] == base.bookings()
    return t


def test_edge_cases():
    t = GapTree(0, 100)
    assert t.first_fit(100) == 0 and t.first_fit(101) is None
    assert t.book(0, 50) and t.book(50, 100)            # touching bookings, full day
    assert t.largest_gap() == 0 and t.first_fit(1) is None
    assert not t.book(49, 60) and not t.book(-1, 5) and not t.book(90, 101)
    assert t.cancel(50) and t.first_fit(50) == 50 and t.first_fit(1, 70) == 70
    assert t.first_fit(20, 80) == 80 and t.first_fit(30, 80) is None
    assert t.first_fit(50, 10) == 50                     # t0 inside a booking
    assert t.first_fit(1, 100) is None                   # t0 at closing time
    assert not t.cancel(7) and t.check()


def test_sorted_insert_degeneracy():
    """Ascending inserts are the classic worst case for an unbalanced BST."""
    n = 5000
    t = GapTree(0, 3 * n)
    for i in range(n):
        assert t.book(3 * i, 3 * i + 2)
    t.check()
    import math
    assert t.height() <= 2 * math.log2(n + 3) + 1, t.height()
    assert t.largest_gap() == 1 and t.first_fit(2) is None
    assert t.first_fit(1) == 2


if __name__ == "__main__":
    test_edge_cases()
    test_sorted_insert_degeneracy()
    for seed in range(60):
        run_random(seed)
    for seed in range(60, 64):
        run_random(seed, ops=3000, day=2000, check_every=50)
    print("all tests passed (60 runs x 400 ops with full invariant check after every op; 4 runs x 3000 ops with a check every 50 ops)")
