# Day 53 — Trust but verify

The hint scheduler's weakness has been clear since F4: believe a wrong hint and an
interactive program waits 106 ms. Today's idea is to keep believing hints but check
them. A thread that runs more than 2 ms without blocking is treated as CPU-bound,
whatever it claimed. A thread whose last burst was short is treated as
interactive. The hint only matters before the kernel has seen anything.

Seven predictions written before the first run; five held, and they're the ones
that matter. With wrong hints, the interactive program went from 106 ms to 3 us.
The PlainLang program that is interactive for half its life and CPU-heavy for the
other half, which no static hint can describe, went from 65 ms to 2 us. With
correct hints nothing got worse, and the switch count stayed the hint scheduler's.

One prediction failed and the follow-up made it more puzzling. Next to a
mislabelled bursty program, the interactive neighbour waited 1.7 ms instead of
the hint scheduler's 0.7. I guessed the 2 ms verification window was to blame,
predicted a 1 ms window would roughly halve the delay, and it got worse
(2.0 ms). So that explanation is wrong, and the write-up says the cause is open.
