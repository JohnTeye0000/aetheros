# Day 50 — The anomaly was my bug

Yesterday's write-up ended with an unexplained result: the hinted EEVDF
scheduler made interactive programs wait 3-10 ms in some random workloads, even
with correct hints. Rather than leave it there, I added a trace to the
scheduler (off by default) that prints every runnable thread's state when a
woken thread is dispatched late.

The first trace showed the interactive programs *were* eligible and *did* have
the earliest deadlines, yet waited exactly one CPU thread's full slice. The
second trace, printed every tick, showed why: the running CPU thread's deadline
was in its own past. It had been preempted mid-request several times, and my
code renewed a request only after a slice's worth of *consecutive* ticks, so the
old deadline never got replaced. A deadline in the past looks "earlier" than
anyone else's, so nothing could preempt it.

Real EEVDF renews a request when the thread's virtual runtime reaches its
deadline. One condition changed, zero late dispatches in the trace, and both
EEVDF studies rerun (430 runs). The anomaly disappeared completely (4-7 us).
The predictions were scored again on the corrected data. That second scoring
isn't blind, and the write-up says so. The finding that survived is the real
one: in EEVDF, a wrong "long slice" hint also means "not urgent", and that
harm grows with the number of competitors (3 ms with two, 37 ms with eight).
