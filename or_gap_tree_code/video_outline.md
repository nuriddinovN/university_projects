# Video outline (target 4:00, limit 3 to 5 min)

Record it yourself and speak in your own words. The timings are a guide. Check the exact video requirements in the course guidelines.

| Time | Show | Say (points, not a script) |
|---|---|---|
| 0:00–0:25 | Title slide | Who you are, the course, the problem: where does an add-on case fit into an operating room that is already booked? |
| 0:25–1:10 | Figure 2 (schedule) | Cases plus turnover; the question is "earliest free slot of d minutes". Turnover is time the room is unusable, so d includes it. A scan is O(n). |
| 1:10–1:50 | Table 1 / four-step method | Structure: red-black tree keyed by start. Fields: min_start, max_end, max_gap. Maintained from node and children only. New operations: first_fit, largest_gap. |
| 1:50–2:40 | Listing 1 and Figure 3 (tree) | Walk through max_gap recurrence (four sources of gaps). Then the worked example: pruning by max_end and max_gap, answer 13:30 after one node. |
| 2:40–3:10 | Figure 1 (rotation) | Rotations: recompute x then y, O(1). |
| 3:10–3:50 | Figure 4 (benchmark) | Queries: nodes visited about 2·log2 n, big speed-up at large n. Updates: honest result, list is faster for small n. |
| 3:50–4:20 | Section 5 (limits) | Known idea (Linux, reservation trees); small n per room-day; synthetic data; not a clinical tool. |
