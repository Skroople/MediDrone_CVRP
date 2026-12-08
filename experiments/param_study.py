import argparse
import csv
import statistics
from concurrent.futures import ProcessPoolExecutor

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cvrp.instance import bks_for
from experiments.common import RESULTS, ROOT

INSTANCE = ROOT / "data" / "cvrplib" / "A-n80-k10.vrp"
SEEDS = [1, 2, 3, 4, 5]
TENURES = [(1, 2), (2, 5), (5, 15), (10, 30), (25, 75)]
MUTATION_RATES = [0.0, 0.1, 0.2, 0.5, 1.0]


def main():
    from experiments.common import run_job

    ap = argparse.ArgumentParser(description="Parameter study: tabu tenure and GA mutation rate on A-n80-k10.")
    ap.add_argument("--time", type=float, default=20.0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    bks = bks_for(INSTANCE)

    jobs = [(str(INSTANCE), "TS", s, args.time, {"tenure": t}) for t in TENURES for s in SEEDS]
    jobs += [(str(INSTANCE), "GA", s, args.time, {"mutation_rate": m}) for m in MUTATION_RATES for s in SEEDS]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(run_job, jobs))

    rows = []
    for job, r in zip(jobs, results):
        param = job[4]
        rows.append({"algorithm": r["algorithm"], "parameter": next(iter(param)), "value": str(next(iter(param.values()))),
                     "seed": r["seed"], "cost": r["cost"], "gap_pct": 100 * (r["cost"] - bks) / bks,
                     "feasible": r["feasible"], "diversity": r["diversity"], "iterations": r["iterations"]})
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS / "param_study.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def stats(algo, value):
        rs = [r for r in rows if r["algorithm"] == algo and r["value"] == value]
        return statistics.mean(r["gap_pct"] for r in rs), statistics.stdev(r["gap_pct"] for r in rs), rs

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.8))
    labels = [f"{a}-{b}" for a, b in TENURES]
    m, sd = zip(*[stats("TS", str(t))[:2] for t in TENURES])
    axes[0].errorbar(range(len(TENURES)), m, yerr=sd, fmt="o-", color="#3a86ff", capsize=4)
    axes[0].set_xticks(range(len(TENURES)), labels)
    axes[0].set(xlabel="tabu tenure range (drawn uniformly)", ylabel="gap to BKS [%] (mean ± std, 5 seeds)",
                title=f"Tabu Search: tenure vs gap (A-n80-k10, {args.time:g} s)")
    axes[0].grid(alpha=0.3)
    m, sd = zip(*[stats("GA", str(v))[:2] for v in MUTATION_RATES])
    div = [statistics.mean(r["diversity"] for r in stats("GA", str(v))[2]) for v in MUTATION_RATES]
    axes[1].errorbar(range(len(MUTATION_RATES)), m, yerr=sd, fmt="o-", color="#ff9f1c", capsize=4, label="gap")
    axes[1].set_xticks(range(len(MUTATION_RATES)), [str(v) for v in MUTATION_RATES])
    axes[1].set(xlabel="mutation rate", ylabel="gap to BKS [%] (mean ± std, 5 seeds)",
                title=f"GA: mutation rate vs gap and diversity (A-n80-k10, {args.time:g} s)")
    twin = axes[1].twinx()
    twin.plot(range(len(MUTATION_RATES)), div, "s--", color="#2ec4b6", label="final diversity")
    twin.set_ylabel("population diversity (broken-pairs distance)")
    axes[1].grid(alpha=0.3)
    h1, l1 = axes[1].get_legend_handles_labels()
    h2, l2 = twin.get_legend_handles_labels()
    axes[1].legend(h1 + h2, l1 + l2, fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "fig_param_study.png", dpi=160)

    lines = ["# Parameter study (A-n80-k10, BKS 1763)", "", "| Algorithm | Parameter | Value | Mean gap % | Std | Best gap % | Mean diversity |",
             "|---|---|---|---|---|---|---|"]
    for algo, values in (("TS", TENURES), ("GA", MUTATION_RATES)):
        for v in values:
            mean, std, rs = stats(algo, str(v))
            divs = [r["diversity"] for r in rs if r["diversity"] != ""]
            lines.append(f"| {algo} | {rs[0]['parameter']} | {v} | {mean:.2f} | {std:.2f} | "
                         f"{min(r['gap_pct'] for r in rs):.2f} | {statistics.mean(divs):.3f} |" if divs else
                         f"| {algo} | {rs[0]['parameter']} | {v} | {mean:.2f} | {std:.2f} | {min(r['gap_pct'] for r in rs):.2f} | - |")
    (RESULTS / "param_study.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
