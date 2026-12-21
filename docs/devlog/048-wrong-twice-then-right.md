# Day 48 — Wrong twice, then right

Graded aging had removed the hint scheduler's latency tail completely, and I
didn't know why. My first explanation said shorter aging periods and more
competitors would bring the tail back. I wrote that down before running, and
both predictions failed: still 4-6 us.

So I read the scheduler instead of guessing. Every timer tick, `on_tick` checks
whether any *waiting* thread outranks the *running* one, and a running CPU thread
always counts at its plain hint level. A CPU thread promoted one level therefore
takes the CPU within a tick, so it never waits long enough to climb to the top
and collide with the interactive program. Jump aging skips straight to the top,
and that's the collision.

That gave a sharper prediction: the tail returns only when so many threads are
promoted at once that waiting about 1 ms each takes longer than one aging period.
With 14 CPU threads: fine at 50 ms, broken at 5 ms (11.6 ms) and 2 ms (13 ms),
and switches roughly quadrupled. All four predictions held.

Two failed predictions before the right one. The failures are in the record too.
