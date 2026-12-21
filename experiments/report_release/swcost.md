# Context-switch cost (F27)

Means over 3 seeds. Makespan in ms.

**C1** [FAILED]: makespan growth vs switches x cost: cpu4/fair/50us +67 ms (expected 65); cpu4/fair/200us +290 ms (expected 259); cpu4/hint/50us +4 ms (expected 4); cpu4/hint/200us +18 ms (expected 17); scale10/fair/50us +352 ms (expected 329); scale10/fair/200us +1675 ms (expected 1314); scale10/hint/50us +31 ms (expected 31); scale10/hint/200us +127 ms (expected 124)
**C2** [HELD]: scale10 at 200 us: fair is 24.4% slower than hint.
**C3** [HELD]: vs hint at 200 us: cpu4/hfair16 +0.1%, cpu4/heevdf +1.2%, scale10/hfair16 -0.3%, scale10/heevdf +0.3%
**C4** [HELD]: `all`, fair, 200 us: interactive p95 3 us.
**C5** [HELD]: scale10 penalty at 200 us: eevdf 441 ms vs fair 1675 ms (26%).

| workload | policy | makespan 0 / 50 / 200 us | switches 0 / 200 us | interactive p95 at 200 us |
|---|---|---|---|---|
| cpu4 | rr | 2568 / 2582 / 2623 | 268 / 273 | - |
| cpu4 | fair | 2577 / 2644 / 2867 | 1297 / 1441 | - |
| cpu4 | hint | 2570 / 2574 / 2587 | 86 / 88 | - |
| cpu4 | hfair16 | 2572 / 2576 / 2590 | 92 / 93 | - |
| cpu4 | eevdf | 2577 / 2616 / 2741 | 770 / 814 | - |
| cpu4 | heevdf | 2574 / 2585 / 2619 | 221 / 224 | - |
| scale10 | rr | 6445 / 6480 / 6589 | 706 / 718 | 85002 us |
| scale10 | fair | 6518 / 6870 / 8193 | 6572 / 8243 | 6 us |
| scale10 | hint | 6458 / 6489 / 6585 | 620 / 630 | 4005 us |
| scale10 | hfair16 | 6466 / 6490 / 6562 | 466 / 476 | 1339 us |
| scale10 | eevdf | 6489 / 6593 / 6929 | 2031 / 2178 | 7 us |
| scale10 | heevdf | 6475 / 6507 / 6604 | 633 / 642 | 8 us |
| all | rr | 1444 / 1454 / 1484 | 201 / 204 | 10021 us |
| all | fair | 1447 / 1468 / 1533 | 420 / 429 | 3 us |
| all | hint | 1444 / 1452 / 1475 | 153 / 153 | 2 us |
| all | hfair16 | 1446 / 1454 / 1477 | 157 / 155 | 3 us |
| all | eevdf | 1448 / 1472 / 1545 | 440 / 484 | 4 us |
| all | heevdf | 1447 / 1461 / 1502 | 297 / 272 | 4 us |
