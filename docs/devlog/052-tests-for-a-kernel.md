# Day 52 — Tests for a kernel that can't run `cargo test`

A `no_std` kernel has no test runner, and until today its correctness was
checked mainly by running experiments on it. That's the first thing an engineer
reading the repo would notice, so it now has an end-to-end suite:
`tests/kernel_e2e.py` boots the real kernel in QEMU, feeds it a scripted session
through the data disk, and makes 36 checks on what comes out of the serial port.

The checks cover programs that should be killed (privileged instructions, writes
to kernel memory, executing the stack, writing their own code) and the kernel
surviving them. They also cover system calls, a child process reaped with `wait`,
a compiled PlainLang program, SSE registers across context switches, all eight
schedulers, the same seed giving the same result, and malformed commands being
rejected. To make the faulting programs testable, the autorun script's `exec` now
falls back to a built-in program when no file has that name.

The first run had 18 failures, all mine: I'd read the wrong columns of the CSV
lines. And one check had *passed* only because of the same mistake. The
"determinism" test compared the process count (always 4) instead of the makespan,
so it could never fail. A test that can't fail is worse than no test. Fixed,
and all 36 pass.
