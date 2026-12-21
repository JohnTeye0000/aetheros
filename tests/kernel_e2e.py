"""End-to-end tests for the AetherOS kernel: boot it in QEMU, run a scripted
session through the data disk's `autorun` file, and check the serial log.

    cargo bootimage --release
    python tests/kernel_e2e.py [--bin path/to/bootimage.bin]

The kernel is a `no_std` binary, so it has no `cargo test`; this is how its
behaviour is checked instead. One boot covers fault containment, system calls,
process lifecycle, a compiled PlainLang program, SSE state across context
switches, all nine scheduling policies, argument validation and determinism.
Exit status 0 when every check passes.
"""
import argparse
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KERNEL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(KERNEL, "experiments"))
import aetherbench as ab  # noqa: E402

POLICIES = ["rr", "mlfq", "hint", "hmlfq", "fair", "hfair", "eevdf", "heevdf", "hverify"]
FAULTING = ["hlt", "poke", "nx", "selfmod"]
# Column positions in the kernel's CSV lines (see aetherbench.RESULT_FIELDS).
R_PROG, R_STATUS, R_TURNAROUND = 8, 10, 12
S_POLICY, S_SEED, S_MAKESPAN = 3, 6, 8

SCRIPT = "\n".join(
    ["echo E2E,begin"]
    + [f"exec {p}" for p in FAULTING]
    + ["exec hello", "exec badptr", "exec fast", "exec waiter", "exec nosuchprog", "exec demo.axe",
       "bench fpu rr", "bench fpu fair"]
    + [f"bench all {p}" for p in POLICIES]
    + ["bench all fair seed=7", "bench all fair seed=7",
       "bench nonsense", "bench all rr q=abc", "bench all fair levels=0",
       "echo E2E,alive", "poweroff"]) + "\n"


class Checks:
    def __init__(self):
        self.passed, self.failed = 0, []

    def check(self, name, ok, detail=""):
        if ok:
            self.passed += 1
            print(f"  ok    {name}")
        else:
            self.failed.append(name)
            print(f"  FAIL  {name}" + (f": {detail}" if detail else ""))


def prog_block(log, name):
    """(output, exit status) of one `exec`, or (None, None) if it never ran."""
    m = re.search(rf"PROG,{re.escape(name)},begin\r?\n(.*?)\r?\nPROG,{re.escape(name)},end,(\S+)", log, re.S)
    return (m.group(1), m.group(2)) if m else (None, None)


def bench_runs(log):
    """Each bench run as {"summary": [...], "results": [[...], ...]}, in order."""
    runs = {}
    for line in log.splitlines():
        f = line.strip().split(",")
        if f[0] == "RESULT":
            runs.setdefault(f[1], {"results": [], "summary": None})["results"].append(f)
        elif f[0] == "SUMMARY":
            runs.setdefault(f[1], {"results": [], "summary": None})["summary"] = f
    return [runs[k] for k in sorted(runs, key=int)]


def main():
    ap = argparse.ArgumentParser()
    rel = os.path.join(KERNEL, "target", "x86_64-unknown-none", "release", "bootimage-aetheros_kernel.bin")
    ap.add_argument("--bin", default=rel if os.path.exists(rel) else ab.DEFAULT_BIN)
    a = ap.parse_args()
    demo = os.path.join(KERNEL, "demo", "demo.axe")
    work = tempfile.mkdtemp(prefix="aetheros_e2e_")
    img, logp = os.path.join(work, "data.img"), os.path.join(work, "serial.log")
    ab.build_data_image(img, {"autorun": SCRIPT, "demo.axe": open(demo, encoding="utf-8").read()})
    print(f"booting {os.path.basename(a.bin)} in QEMU...")
    ab.run_qemu(ab.DEFAULT_QEMU, a.bin, img, logp, False, 900, stall=300)
    log = open(logp, encoding="utf-8", errors="replace").read()
    c = Checks()

    print("boot and session")
    c.check("autorun session started", "E2E,begin" in log)
    c.check("kernel still alive after every test", "E2E,alive" in log and "AUTORUN,done" in log)
    c.check("no kernel panic", "panic" not in log.lower(), "panic text in serial log")

    print("fault containment (each program must be killed, the kernel must survive)")
    for p in FAULTING:
        out, status = prog_block(log, p)
        c.check(f"{p}: killed with status -1", status == "-1", f"status {status}")
    out, status = prog_block(log, "hello")
    c.check("a normal program still runs after the faults",
            status == "0" and out is not None and "Hello from ring 3" in out, f"status {status}")
    out, status = prog_block(log, "badptr")
    c.check("write() refuses a kernel pointer", status == "0" and out is not None and "rejected" in out)

    print("system calls and process lifecycle")
    out, status = prog_block(log, "fast")
    c.check("SYSCALL/SYSRET path works", out is not None and "via the SYSCALL instruction" in out)
    out, status = prog_block(log, "waiter")
    c.check("wait() with no children returns -1", out is not None and "correctly returned -1" in out)
    c.check("spawned child runs and is reaped with status 0",
            out is not None and all(f"#{i}" in out for i in range(1, 6)) and "exit status was: 0" in out)
    out, status = prog_block(log, "nosuchprog")
    c.check("unknown program is reported, not run", status is not None and status.startswith("error:"))

    print("PlainLang compiled to x86-64")
    out, status = prog_block(log, "demo.axe")
    want = ["20! = 2432902008176640000", "2^70 = 1180591620717411303424", "0.1 + 0.2 = 0.3",
            "tick 1", "tick 2", "tick 3", "!!PLAINLANG-ERROR: You can't divide by zero."]
    c.check("demo program prints exactly the interpreter's results",
            out is not None and all(w in out for w in want), "missing lines")

    runs = bench_runs(log)
    print("SSE state across context switches")
    for i, pol in enumerate(["rr", "fair"]):
        r = runs[i] if i < len(runs) else None
        fpu = [x for x in (r["results"] if r else []) if x[R_PROG] == "fpu"]
        c.check(f"fpu under {pol}: 3 processes, 0 corruptions",
                len(fpu) == 3 and all(x[R_STATUS] == "0" for x in fpu), str([x[R_STATUS] for x in fpu]))

    print("every scheduling policy")
    for i, pol in enumerate(POLICIES):
        r = runs[2 + i] if 2 + i < len(runs) else None
        ok = r is not None and r["summary"] is not None and r["summary"][3] == pol
        res = r["results"] if r else []
        c.check(f"{pol}: 4 processes, all exit 0",
                ok and len(res) == 4 and all(x[R_STATUS] == "0" for x in res))
        if ok:
            mk = int(r["summary"][S_MAKESPAN])
            c.check(f"{pol}: no process outlives the run", all(int(x[R_TURNAROUND]) <= mk * 1.01 for x in res))

    print("determinism and validation")
    # Found by their own fields (fair, seed 7), not by position, so adding a
    # policy to the script can't make this compare two different runs.
    twins = [r for r in runs if r["summary"] and r["summary"][S_POLICY] == "fair" and r["summary"][S_SEED] == "7"]
    if len(twins) == 2:
        a1, a2 = int(twins[0]["summary"][S_MAKESPAN]), int(twins[1]["summary"][S_MAKESPAN])
        c.check("same seed twice gives the same makespan (within 0.5%)", abs(a1 - a2) <= 0.005 * a1,
                f"{a1} vs {a2}")
    else:
        c.check("same seed twice gives the same makespan (within 0.5%)", False, "runs missing")
    c.check("unknown workload rejected", "AUTORUN,error,bench nonsense" in log)
    c.check("malformed number rejected", "AUTORUN,error,bench all rr q=abc,bad q=" in log)
    c.check("out-of-range knob rejected", "AUTORUN,error,bench all fair levels=0" in log)

    print(f"\n{c.passed} passed, {len(c.failed)} failed")
    if c.failed:
        print(f"serial log kept at {logp}")
    sys.exit(1 if c.failed else 0)


if __name__ == "__main__":
    main()
