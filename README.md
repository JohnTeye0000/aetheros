# AetherOS Kernel

A small x86-64 operating-system kernel written from scratch in Rust, and the
research platform built on top of it. It boots in QEMU through a BIOS
bootloader, runs ring-3 programs in their own address spaces, and schedules them
preemptively under nine switchable CPU-scheduling policies.

The kernel started as a way to understand a computer from the moment the
bootloader hands over control. It then became the testbed for a question about
scheduling. Can information a compiler derives from a program's source, declared
to the kernel as a "hint" (`cpu`, `io` or `interactive`), help the scheduler,
and when does it make things worse? Programs written in
[PlainLang](https://github.com/JohnTeye0000/plainlang-language), my English-like
teaching language, are compiled to native x86-64 by a backend in that repo, which
attaches a hint inferred from the source.

**Paper:** [*What Should the Scheduler Know? Compiler-Derived Behavioral Hints in a From-Scratch x86-64 Operating System*](paper/paper.pdf) · DOI: [10.5281/zenodo.25498872](https://doi.org/10.5281/zenodo.25498872)
**Timeline:** June 2026 to November 2026 · **License:** MIT

![AetherOS demo recording (QEMU)](demo/demo.gif)

## Try it in two minutes

```bash
git clone https://github.com/JohnTeye0000/aetheros && cd aetheros
rustup component add rust-src llvm-tools-preview && cargo install bootimage
cargo run
```

QEMU opens with the kernel's shell. Type `help`, `run` (lists the ring-3 programs), or
`bench all hfair` to schedule a mixed workload and print CSV. `./reproduce.sh`
builds the release image and runs the 38 end-to-end checks; `./reproduce.sh full`
reruns every experiment behind the paper.

## Research summary

Full write-up with every number, method and failed prediction:
[`experiments/RESEARCH.md`](experiments/RESEARCH.md). A 4-page report is in
[`paper/paper.pdf`](paper/paper.pdf).

- Against round robin and MLFQ, correct hints cut interactive wake-up latency
  from 7-10 ms to about 2 us.
- A CFS-style fair scheduler that uses **no** hints matches that (about 3 us), and so
  does an EEVDF scheduler like Linux's current one. Measuring CPU usage already
  reveals what the hint declares.
- What hints measurably add is fewer context switches (up to 14x), and that comes
  entirely from giving long time slices to the right threads (F22).
- Used as priorities, wrong hints are harmful (106 ms). `hfair`, which lets a hint
  change only slice length, stays at about 3 us with every hint wrong.
- The compiler's classifier matched measured behaviour on 76% of 150 random
  programs, and every error underestimated CPU demand.

All experiments run under QEMU with instruction-counted time (`-icount`), so they
are reproducible but don't model caches or real hardware costs. Predictions were
committed to git before each experiment; the commit history shows the order.

## What the kernel does

**Boot and hardware.** Freestanding `no_std` binary on the `x86_64-unknown-none`
target, loaded by `bootloader` 0.9. VGA text and 16550 serial output, IDT with
exception handlers, a remapped 8259 PIC, the PIT at 1 kHz, PS/2 keyboard, CMOS
real-time clock, `cpuid` decoding, PCI enumeration, ACPI table discovery
(RSDP, RSDT/XSDT, MADT core count), HPET through memory-mapped I/O, and ATA PIO
disk access.

**Memory.** Page-table walking and mapping, a frame allocator, and an 8 MiB kernel
heap managed by a hand-written address-ordered free-list allocator that coalesces
on free. The double fault handler runs on its own IST stack, so a kernel stack
overflow is reported instead of triple-faulting.

**Processes.** Preemptive kernel threads switched by a hand-written
`switch_context`; sleep, kill and stack reclamation; wait queues for real
blocking; an idle thread. Ring-3 processes each get their own PML4. System calls
enter through both `int 0x80` and `SYSCALL/SYSRET`, and every user pointer is
validated. NX, SMEP and SMAP are enabled when the CPU supports them. SSE state is
saved and restored on every switch. Processes can spawn and wait for children and
exchange data over named channels.

**Storage.** An in-memory file system that can be saved to and restored from a
second disk in a checksummed `AFS1` format. Programs are `AXE1` files (hex-encoded
machine code plus an optional `hint=` token) that the loader validates before
running.

**Scheduling research platform.** Per-thread accounting (response time,
turnaround, CPU time, ready-wait time, every wake-up latency) with TSC timestamps.
Nine policies: `rr`, `mlfq`, `hint`, `hmlfq`, `fair`, `hfair`, `eevdf`, `heevdf`
and `hverify`, with every tuning constant settable per run. A `bench` command runs workloads and prints CSV.
An `autorun` file on the data disk runs a whole plan unattended, then powers
the VM off.

**Shell.** `help` lists every command. The main ones are `ps`, `spawn`, `kill`,
`sched`, `bench`, `run`, `exec`, `install`, `save`, `load`, `ls`, `cat`, `write`,
`mem`, `cpuinfo`, `lspci`, `acpi`, `hpet`, `disk`, `date`, `history` and
`poweroff`. `crash` and `pagefault` trigger faults on purpose to show they are
contained.

## Build and run

Requirements: the nightly Rust toolchain pinned in `rust-toolchain.toml`,
`bootimage`, and QEMU (`qemu-system-x86_64`).

```bash
rustup component add rust-src llvm-tools-preview
cargo install bootimage
cargo run                    # debug build, boots in QEMU, serial output on stdio
cargo bootimage --release    # optimized image, used for all experiments
```

The image is written to
`target/x86_64-unknown-none/{debug,release}/bootimage-aetheros_kernel.bin`.

To run the experiments (Python 3 on the host; `analyze.py`, which writes the main
report and graphs, also needs `matplotlib`):

```bash
experiments/run_all.sh target/x86_64-unknown-none/release/bootimage-aetheros_kernel.bin \
                       experiments/results/release 6
```

[`experiments/RESEARCH.md`](experiments/RESEARCH.md#how-to-reproduce) lists the
analysis commands for each study. The PlainLang workloads are checked in already
compiled. Recompiling them needs the PlainLang repo next to this one.

## Tests

```bash
cargo bootimage --release
python tests/kernel_e2e.py
```

`tests/kernel_e2e.py` boots the kernel in QEMU, runs a scripted session from the
data disk, and makes 38 checks on the serial log:
- **fault containment:** privileged instructions, writes to kernel memory,
  executing the stack and writing to its own code page all get the program killed
  while the kernel carries on
- **system calls:** pointer validation, the `SYSCALL` path, spawning a child and
  reaping it with `wait`
- **PlainLang:** a compiled program prints exactly the interpreter's results
- **SSE registers:** they survive context switches with zero corruptions under two
  policies
- **every scheduling policy:** all nine run a mixed workload to completion
- **reproducibility:** the same seed gives the same makespan
- **argument validation:** malformed `bench` arguments are rejected

The PlainLang repo's `test_axe.py` also boots the kernel and compares 232
programs' output with the interpreter.

## Repository layout

```
src/main.rs          entry point, boot sequence, panic handler
src/interrupts.rs    IDT, exceptions, PIC, timer and keyboard interrupts
src/gdt.rs           GDT, TSS, double-fault IST stack
src/memory.rs        page tables, frame allocator
src/allocator.rs     kernel heap and free-list allocator
src/scheduler.rs     threads, context switch, the nine policies, accounting
src/usermode.rs      ring 3, syscalls, address spaces, IPC, AXE1 loader, benchmark programs
src/bench.rs         `bench` command: workloads, knobs, CSV output, autorun
src/timing.rs        TSC calibration against the PIT
src/shell.rs         interactive shell
src/fs.rs, persist.rs                      in-memory file system, AFS1 save/restore
src/ata.rs, pci.rs, acpi.rs, hpet.rs,
src/rtc.rs, cpu.rs                         device and firmware drivers
src/vga_buffer.rs, serial.rs               output
src/task/            async executor from the cooperative-multitasking stage
experiments/         harness, analysis scripts, plans, results, reports, RESEARCH.md
tests/               end-to-end kernel tests (kernel_e2e.py)
demo/                demo-video recorder and the PlainLang demo program
paper/               LaTeX report and abstract
docs/devlog/         one note per milestone, 001-053
docs/boot-stage*.png a screenshot per stage
```

## Status and limitations

- Single CPU. The MADT is decoded, but there is no SMP or APIC support.
- The disk driver is PIO, without DMA. The AFS1 data disk holds at most about 1 MiB.
- The file system is flat and in memory; it persists only through `save`.
- It runs on QEMU only and hasn't been tested on physical hardware.
- `fair` approximates CFS and `eevdf` approximates EEVDF. Neither has weights, nice
  levels or groups, and `eevdf` doesn't preserve lag across sleep.
- The kernel has no unit tests, because it is a `no_std` binary. It is tested end to
  end instead (see Tests).

## Credits

The early stages (boot, VGA, interrupts, paging, heap, async executor) follow
Philipp Oppermann's [*Writing an OS in Rust*](https://os.phil-opp.com/).

I used an AI coding assistant for parts of the code, the experiment tooling and
the write-up. The research questions, design decisions and interpretation are mine.
