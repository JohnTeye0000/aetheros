# Day 51 — Making context switches cost something

The weakest link in the research has always been the emulator. QEMU doesn't
model caches, so a context switch here is nearly free, and the one thing hints
measurably buy is fewer switches. A reviewer could fairly say: so what?

So the kernel got a `swcost=` knob. It burns N microseconds on every switch,
charged to the thread that is starting, which is roughly where real cache refill
lands. It's a crude stand-in, a uniform cost, but it lets the question be asked.

Predictions first; four of five held. At 200 us per switch, my CFS imitation
took 24% longer than the hint scheduler with ten CPU-bound programs, and the two
hint-as-slice designs stayed within about 1% of the hint scheduler. The failed
prediction was the interesting one. I assumed each policy's penalty would be its
switch count times the cost, but the fair scheduler's switch count itself went
up, from 6,572 to 8,243. Expensive switches stretch the run, and short slices then
mean even more switches.

What it means: hints' value is small on this emulator and could be large on
real hardware. Measuring that needs real hardware.

**Afterwards: a small mystery I didn't solve.** The 16x-slice version of hfair had
rare 2-4 ms delays. My first guess (wake-up granularity) failed its test. My
second (long slices spreading the CPU threads apart) half-failed: 32x slices were
no worse than 16x. What I do know: the delays hit only the last two or three
wake-ups, stay under 4 ms, and never happen with the default 4x. It's recorded as
open, with a trace as the next step.
