"""Score plans/eevdf_mix_*.txt (F26: EEVDF on the 30 random workloads).

    python experiments/eevdf_mix.py results/release/eevdf_mix_{a,b,c} --out report_release/eevdf_mix.md
"""
import argparse

from mix_summary import dims, load, p95

INTERACTIVE = ("wint", "wint2", "wint3")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows, summ, lat = load(a.dirs)
    procs = {}
    for r in rows:
        procs.setdefault(r["run"], []).append(r)
    cfg = {}
    for s in summ:
        ints = [r for r in procs[s["run"]] if r["prog"] in INTERACTIVE]
        samples = [v for r in ints for v in lat.get((s["run"], r["pid"]), [])]
        cfg.setdefault((s["workload"], s["policy"], s["hints"]), []).append(
            {"p95": p95(samples), "sw": int(s["ctx_switches"])})

    def m(w, p, h, k):
        v = [r[k] for r in cfg.get((w, p, h), []) if r[k] is not None]
        return sum(v) / len(v) if v else None

    mixes = sorted({k[0] for k in cfg}, key=dims)
    out = ["# EEVDF on 30 random workloads (F26)", "", "Means over 3 seeds; latency in microseconds.", ""]

    def v(name, ok, text):
        out.append(f"**{name}** [{'HELD' if ok else 'FAILED'}]: {text}")

    r1 = [w for w in mixes if m(w, "heevdf", "on", "sw") <= m(w, "eevdf", "on", "sw")]
    v("R1", len(r1) == len(mixes), f"heevdf <= eevdf in switches in {len(r1)}/{len(mixes)} mixes.")
    low = [w for w in mixes if 1 <= dims(w)[2] <= 2]
    r2 = [w for w in low if m(w, "eevdf", "on", "p95") <= 100]
    v("R2", len(r2) >= 0.9 * len(low), f"eevdf p95 <= 100 us in {len(r2)}/{len(low)} mixes with 1-2 interactive.")
    both = [w for w in mixes if dims(w)[0] > 0 and dims(w)[2] > 0]
    wrong = {w: m(w, "heevdf", "wrong", "p95") for w in both}
    over1 = [w for w in both if wrong[w] > 1000]
    v("R3", len(over1) * 3 >= len(both) and all(x < 20000 for x in wrong.values()),
      f"heevdf with wrong hints > 1 ms in {len(over1)}/{len(both)} mixes; worst {max(wrong.values()) / 1000:.1f} ms.")
    many = [w for w in mixes if dims(w)[0] >= 4]
    r4 = [w for w in many if m(w, "eevdf", "on", "sw") < m(w, "fair", "on", "sw")]
    v("R4", len(r4) == len(many), f"eevdf switches < fair's in {len(r4)}/{len(many)} mixes with >= 4 CPU-bound.")
    out += ["", "| mix | fair p95 | eevdf p95 | heevdf p95 | heevdf WRONG p95 | fair sw | eevdf sw | heevdf sw |",
            "|---|---|---|---|---|---|---|---|"]
    for w in mixes:
        cells = [m(w, "fair", "on", "p95"), m(w, "eevdf", "on", "p95"), m(w, "heevdf", "on", "p95"),
                 m(w, "heevdf", "wrong", "p95"), m(w, "fair", "on", "sw"), m(w, "eevdf", "on", "sw"),
                 m(w, "heevdf", "on", "sw")]
        out.append(f"| {w.split(':')[1]} | " + " | ".join("-" if c is None else f"{c:.0f}" for c in cells) + " |")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print("\n".join(out[:8]))


if __name__ == "__main__":
    main()
