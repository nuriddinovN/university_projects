# Gap tree: an augmented red-black tree for free time slots

Code for the CIE3090 "Augmenting Data Structures" assignment (Option C). Python 3.13, standard library only
(matplotlib is needed only for `make_figures.py`).

| File | Purpose |
|---|---|
| `gap_tree.py` | Red-black tree with fields `min_start`, `max_end`, `max_gap`; `book`, `cancel`, `first_fit`, `largest_gap`; `check()` validates every invariant. Also `SortedListSchedule`, the baseline. |
| `test_gap_tree.py` | Randomised differential tests against the baseline and a per-minute brute force. |
| `benchmark.py` | Query and update timing, writes `results/benchmark.json` (about 40 s). |
| `simulate.py` | Synthetic multi-room operating-room day, writes `results/simulation.json` (a few seconds). |
| `make_figures.py` | Draws `figures/*.png` from the results. |

Run: `python3 test_gap_tree.py && python3 benchmark.py && python3 simulate.py && python3 make_figures.py`

Use `python3`, not `python3 -I`: isolated mode drops the script directory from the import path.

## API

```python
t = GapTree(0, 600)              # day window [0, 600) in minutes
t.book(0, 90)                    # booking = surgery + turnover; False if it overlaps or is outside the day
t.first_fit(55)                  # earliest start of a free 55-minute slot, or None   (O(log n))
t.first_fit(55, t0=120)          # same, but not before t0
t.largest_gap()                  # longest idle gap of the day                         (O(1))
t.cancel(0)                      # remove the booking that starts at 0
t.check()                        # raises AssertionError if any invariant is broken
```

## Limits (also stated in the report)

- Times and workloads are synthetic. No patient or hospital data was used.
- Benchmark times are from one machine that was not characterised; read them as indicative.
- In CPython a sorted list updates faster than the tree up to about n = 3·10^4 in these measurements.
- The field idea is known (Linux VMA tree, reservation trees); this is an adaptation plus an evaluation.
