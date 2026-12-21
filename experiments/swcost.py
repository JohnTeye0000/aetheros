"""Score plans/swcost.txt (F27): what fewer context switches are worth when a
switch has a cost.

    python experiments/swcost.py results/release/swcost --out report_release/swcost.md
"""
import argparse
import collections
import csv
import math
import os
import re

POLICIES = ("rr", "fair", "hint", "hfair16", "eevdf", "heevdf")


def load(d):
    lat = collections.defaultdict(list)
    for x in csv.DictReader(open(os.path.join(d, "latency.csv"), encoding="utf-8")):
        lat[(x["run"], x["pid"])].append(int(x["lat_us"]))
    procs = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(d, "results.csv"), encoding="utf-8")):
        procs[r["run"]].append(r)
    cfg = collections.defaultdict(list)
    for s in csv.DictReader(open(os.path.join(d, "summary.csv"), encoding="utf-8")):
        m = re.match(r"(.*?)(?:-sw(\d+))?$", s["policy"])
        pol, cost = m.group(1), int(m.group(2) or 0)
        v = sorted(x for r in procs[s["run"]] if r["prog"] == "wint" for x in lat[(s["run"], r["pid"])])
        cfg[(s["workload"], pol, cost)].append({
            "mk": int(s["makespan_us"]) / 1000, "sw": int(s["ctx_switches"]),
            "p95": v[max(0, math.ceil(0.95 * len(v)) - 1)] if v else None})
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cfg = load(a.dir)

    def m(w, p, c, k):
        v = [r[k] for r in cfg[(w, p, c)] if r[k] is not None]
        return sum(v) / len(v) if v else None

    out = ["# Context-switch cost (F27)", "", "Means over 3 seeds. Makespan in ms.", ""]

    def v(name, ok, text):
        out.append(f"**{name}** [{'HELD' if ok else 'FAILED'}]: {text}")

    c1 = []
    for w in ("cpu4", "scale10"):
        for p in ("fair", "hint"):
            for c in (50, 200):
                got = m(w, p, c, "mk") - m(w, p, 0, "mk")
                exp = m(w, p, 0, "sw") * c / 1000
                c1.append((w, p, c, got, exp, abs(got - exp) <= 0.25 * exp))
    v("C1", all(x[-1] for x in c1), "makespan growth vs switches x cost: " + "; ".join(
        f"{w}/{p}/{c}us +{g:.0f} ms (expected {e:.0f})" for w, p, c, g, e, _ in c1))
    gap = m("scale10", "fair", 200, "mk") / m("scale10", "hint", 200, "mk") - 1
    v("C2", gap >= 0.15, f"scale10 at 200 us: fair is {gap:.1%} slower than hint.")
    c3 = [(w, p, m(w, p, 200, "mk") / m(w, "hint", 200, "mk") - 1) for w in ("cpu4", "scale10")
          for p in ("hfair16", "heevdf")]
    v("C3", all(abs(x) <= 0.03 for *_, x in c3), "vs hint at 200 us: " + ", ".join(
        f"{w}/{p} {x:+.1%}" for w, p, x in c3))
    c4 = m("all", "fair", 200, "p95")
    v("C4", c4 is not None and c4 <= 400, f"`all`, fair, 200 us: interactive p95 {c4:.0f} us.")
    pen = {p: m("scale10", p, 200, "mk") - m("scale10", p, 0, "mk") for p in ("fair", "eevdf")}
    ratio = pen["eevdf"] / pen["fair"]
    v("C5", 0.20 <= ratio <= 0.45, f"scale10 penalty at 200 us: eevdf {pen['eevdf']:.0f} ms vs fair "
      f"{pen['fair']:.0f} ms ({ratio:.0%}).")
    out += ["", "| workload | policy | makespan 0 / 50 / 200 us | switches 0 / 200 us | interactive p95 at 200 us |",
            "|---|---|---|---|---|"]
    for w in ("cpu4", "scale10", "all"):
        for p in POLICIES:
            mk = " / ".join(f"{m(w, p, c, 'mk'):.0f}" for c in (0, 50, 200))
            p95 = m(w, p, 200, "p95")
            out.append(f"| {w} | {p} | {mk} | {m(w, p, 0, 'sw'):.0f} / {m(w, p, 200, 'sw'):.0f} | "
                       + ("-" if p95 is None else f"{p95:.0f} us") + " |")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
