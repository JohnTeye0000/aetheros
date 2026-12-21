# Day 49 — Testing against the scheduler Linux actually uses

The biggest hole a reviewer could point at: my main baseline imitates CFS, and
Linux replaced CFS with EEVDF in 2023. So today the kernel got an EEVDF scheduler
(eligible thread with the earliest virtual deadline runs) and a hinted version
where a `cpu` hint only lengthens the slice a thread asks for. That's close to
what Linux now lets programs do with a per-task slice setting.

Six predictions written before the first run; five held. EEVDF gets the same
microsecond interactive latency as my CFS imitation, its switch count tracks the
slice request almost exactly, and the hinted version matched the hint scheduler's
switch count with ten competitors (622 vs 620) while keeping 8 us latency. The
main result survives against the modern algorithm.

The failure taught me something about EEVDF itself. I expected wrong hints to be
harmless, as they are for hfair. They weren't: an interactive program wrongly
hinted `cpu` waited 2 ms. In EEVDF, asking for a longer slice also pushes your
deadline later, so "I want long slices" automatically means "I'm not urgent".
That coupling is deliberate in EEVDF, and it means a hint can't be a pure
efficiency knob there the way it is in hfair. Still bounded, though: 2 ms against
106 ms for hints used as priority.

**Later the same day: out of sample.** I ran EEVDF on the 30 random workloads,
predictions first. Plain EEVDF held up everywhere. The hinted version didn't. Wrong
hints cost up to 35 ms with eight competitors, not the 2 ms I'd written in the
morning. Worse, with *correct* hints, two interactive programs and no I/O
program, the interactive programs waited 3-10 ms. I can't explain that yet, and I
said so in the write-up instead of guessing. Net result for the day: hfair is
still the hint design that survives, and my morning's "bounded at 2 ms" was a
one-workload number that didn't generalise.

(Explained the next day: it was a bug in my EEVDF code, not EEVDF. Devlog 050 has the trace and the fix; the corrected numbers are in RESEARCH.md F25-F26.)
