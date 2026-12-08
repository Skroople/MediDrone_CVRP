import argparse
import csv
import json
import math
import statistics
from dataclasses import replace
from itertools import product

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright
from cvrp.instance import BOSPHORUS_X, crossings, load_instance, read_sol
from cvrp.plotting import draw_routes
from cvrp.tabu_search import tabu_search
from experiments.common import ALGORITHMS, RESULTS, instance_paths

COLORS = {"GA": "#ff9f1c", "MA": "#2ec4b6", "TS": "#3a86ff", "CW": "#8d99ae"}
LABELS = {"CW": "Clarke-Wright", "GA": "Genetic Algorithm", "MA": "Memetic GA (GA + local search)", "TS": "Tabu Search"}


def load_rows():
    with (RESULTS / "raw_runs.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["cost"] = float(r["cost"])
        r["feasible"] = r["feasible"] == "True"
        r["time_to_best_s"] = float(r["time_to_best_s"])
    return rows


def wilcoxon(x, y):
    diffs = [a - b for a, b in zip(x, y) if abs(a - b) > 1e-9]
    m = len(diffs)
    if m == 0:
        return 0.0, 1.0
    order = sorted(range(m), key=lambda i: abs(diffs[i]))
    ranks = [0.0] * m
    i = 0
    while i < m:
        j = i
        while j + 1 < m and abs(abs(diffs[order[j + 1]]) - abs(diffs[order[i]])) < 1e-9:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    w_plus = sum(r for r, d in zip(ranks, diffs) if d > 0)
    mean = sum(ranks) / 2
    extreme = 0
    for signs in product((0, 1), repeat=m):
        w = sum(r for r, s in zip(ranks, signs) if s)
        if abs(w - mean) >= abs(w_plus - mean) - 1e-9:
            extreme += 1
    return w_plus, extreme / 2 ** m


def summarize(rows, names):
    summary = []
    for name in names:
        for algo in ["CW"] + ALGORITHMS:
            rs = [r for r in rows if r["instance"] == name and r["algorithm"] == algo]
            if not rs:
                continue
            feas = [r for r in rs if r["feasible"]]
            costs = [r["cost"] for r in feas]
            bks = float(rs[0]["bks"]) if rs[0]["bks"] else None
            gap = (lambda c: 100 * (c - bks) / bks) if bks else (lambda c: None)
            summary.append({
                "instance": name, "n": rs[0]["n"], "algorithm": algo, "runs": len(rs), "feasible_runs": len(feas),
                "best": min(costs) if costs else None, "mean": statistics.mean(costs) if costs else None,
                "std": statistics.stdev(costs) if len(costs) > 1 else 0.0, "bks": bks,
                "best_gap_pct": gap(min(costs)) if costs else None,
                "mean_gap_pct": gap(statistics.mean(costs)) if costs else None,
                "mean_time_to_best_s": statistics.mean(r["time_to_best_s"] for r in feas) if feas else None,
                "budget_s": rs[0]["time_limit_s"],
                "optimum_hits": sum(abs(c - bks) < 1e-6 for c in costs) if bks and name.startswith("tiny") else "",
            })
    return summary


def fmt(v, digits=2):
    if v is None or v == "":
        return "-"
    return f"{v:.{digits}f}" if isinstance(v, float) else str(v)


def write_summary(summary, rows, names, extra):
    with (RESULTS / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    lines = ["# Experiment summary", "", "Cost statistics over 10 seeds (CW is deterministic, 1 run).", "",
             "| Instance | Algorithm | Budget (s) | Feasible | Best | Mean | Std | Best gap % | Mean gap % | Mean time to best (s) | Optimum hits |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        lines.append(f"| {s['instance']} | {s['algorithm']} | {s['budget_s'] or '-'} | {s['feasible_runs']}/{s['runs']} | "
                     f"{fmt(s['best'])} | {fmt(s['mean'])} | {fmt(s['std'])} | {fmt(s['best_gap_pct'])} | "
                     f"{fmt(s['mean_gap_pct'])} | {fmt(s['mean_time_to_best_s'], 3)} | {s['optimum_hits'] if s['optimum_hits'] != '' else '-'} |")
    lines += ["", "## Wilcoxon signed-rank test (exact, two-sided, paired by seed)", "",
              "| Instance | Comparison | W+ | p-value | Mean cost A | Mean cost B |", "|---|---|---|---|---|---|"]
    for name in names:
        for a, b in (("GA", "TS"), ("MA", "TS"), ("GA", "MA")):
            xa = {r["seed"]: r["cost"] for r in rows if r["instance"] == name and r["algorithm"] == a and r["feasible"]}
            xb = {r["seed"]: r["cost"] for r in rows if r["instance"] == name and r["algorithm"] == b and r["feasible"]}
            seeds = sorted(set(xa) & set(xb))
            if len(seeds) < 2:
                continue
            w, p = wilcoxon([xa[s] for s in seeds], [xb[s] for s in seeds])
            lines.append(f"| {name} | {a} vs {b} | {w:g} | {p:.4f} | {statistics.mean(xa[s] for s in seeds):.2f} | "
                         f"{statistics.mean(xb[s] for s in seeds):.2f} |")
    lines += [""] + extra
    (RESULTS / "summary.md").write_text("\n".join(lines) + "\n")


def median_curve(histories, grid):
    curves = []
    for h in histories:
        pts = [(t, c) for t, c in h if c is not None and c != float("inf")]
        vals = []
        for g in grid:
            best = [c for t, c in pts if t <= g]
            vals.append(min(best) if best else math.nan)
        curves.append(vals)
    out = []
    for i in range(len(grid)):
        col = [c[i] for c in curves if not math.isnan(c[i])]
        out.append(statistics.median(col) if len(col) == len(curves) else math.nan)
    return out


def plot_convergence(histories, rows, name, bks):
    budget = max(float(r["time_limit_s"]) for r in rows if r["instance"] == name and r["time_limit_s"])
    grid = [budget * 10 ** (k / 40 - 4) for k in range(161)]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for algo in ALGORITHMS:
        hs = [v for k, v in histories.items() if k.startswith(f"{name}|{algo}|")]
        ax.step(grid, median_curve(hs, grid), where="post", color=COLORS[algo], lw=2, label=f"{LABELS[algo]} (median of 10)")
    cw = next(r for r in rows if r["instance"] == name and r["algorithm"] == "CW")
    if cw["feasible"]:
        ax.axhline(cw["cost"], color=COLORS["CW"], ls=":", label=f"Clarke-Wright {cw['cost']:g}")
    if bks:
        ax.axhline(bks, color="black", ls="--", lw=1, label=f"BKS {bks:g}")
    ax.set_xscale("log")
    ax.set(xlabel="time [s] (log scale)", ylabel="best feasible cost", title=f"Convergence on {name} ({budget:g} s budget)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    path = RESULTS / f"fig_convergence_{name}.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def plot_gaps(rows, names):
    bench = [n for n in names if not n.startswith("clinics")]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    width = 0.25
    for k, algo in enumerate(ALGORITHMS):
        data = [[float(r["gap_pct"]) for r in rows if r["instance"] == n and r["algorithm"] == algo and r["gap_pct"]]
                for n in bench]
        pos = [i + (k - 1) * width for i in range(len(bench))]
        bp = ax.boxplot(data, positions=pos, widths=width * 0.9, patch_artist=True, manage_ticks=False)
        for patch in bp["boxes"]:
            patch.set_facecolor(COLORS[algo])
            patch.set_alpha(0.75)
        ax.plot([], [], color=COLORS[algo], lw=8, label=LABELS[algo])
    for i, n in enumerate(bench):
        cw = next(r for r in rows if r["instance"] == n and r["algorithm"] == "CW")
        if cw["gap_pct"] and cw["feasible"]:
            ax.plot([i - 0.4, i + 0.4], [float(cw["gap_pct"])] * 2, color=COLORS["CW"], ls=":", lw=1.5)
    ax.plot([], [], color=COLORS["CW"], ls=":", label="Clarke-Wright")
    ax.set_xticks(range(len(bench)), bench, rotation=15)
    ax.set(ylabel="gap to BKS / optimum [%]", title="Gap distribution over 10 seeds")
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)
    fig.tight_layout()
    path = RESULTS / "fig_gaps.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def team_analysis(rows, team_path, no_penalty_time):
    inst = load_instance(team_path)
    best = min((r for r in rows if r["instance"] == inst.name and r["feasible"] and r["algorithm"] != "CW"),
               key=lambda r: r["cost"])
    routes, _ = read_sol(RESULTS / "solutions" / f"{inst.name}_{best['algorithm']}_seed{best['seed']}.sol")
    ok, cost, _ = check(inst, routes)
    cross = crossings(inst, routes)

    plain = replace(inst, kind="euclidean", dist=None)
    plain.__post_init__()
    free = tabu_search(plain, clarke_wright(plain), seed=1, time_limit=no_penalty_time)
    free_cross = crossings(plain, free["routes"])

    fig, axes = plt.subplots(1, 2, figsize=(14, 6.6))
    draw_routes(axes[0], inst, routes, f"With penalty P = 150: best {best['algorithm']} (seed {best['seed']}), "
                                       f"cost {cost:.2f}\n{sum(c > 0 for c in cross)} of {len(routes)} routes cross")
    draw_routes(axes[1], plain, free["routes"], f"Without penalty (P = 0): TS seed 1, {no_penalty_time:g} s\n"
                                                f"{sum(c > 0 for c in free_cross)} of {len(free['routes'])} routes cross")
    axes[1].axvline(BOSPHORUS_X, color="#667788", ls="--", lw=1)
    fig.tight_layout()
    path = RESULTS / "fig_team_routes.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)

    eu = sum(x < BOSPHORUS_X for x, _ in inst.coords[1:])
    mixed = sum(1 for r in routes if len({inst.coords[c][0] < BOSPHORUS_X for c in r}) == 2)
    return [
        "## Bosphorus analysis (team instance, seed 18741)", "",
        f"- Best solution: {best['algorithm']} seed {best['seed']}, cost {cost:.2f}, {len(routes)} routes, checker {'OK' if ok else 'FAILED'}.",
        f"- Routes that cross the strait: {sum(c > 0 for c in cross)} of {len(routes)}; total crossing arcs {sum(cross)} "
        f"(each crossing route crosses {min((c for c in cross if c), default=0)}-{max(cross)} times).",
        f"- Routes that serve clinics on both sides: {mixed}. European clinics: {eu}; the depot is on the Asian side, "
        f"so every route that serves Europe must cross at least twice.",
        f"- Without the penalty (P = 0, TS seed 1, {no_penalty_time:g} s): {sum(c > 0 for c in free_cross)} of "
        f"{len(free['routes'])} routes cross, {sum(free_cross)} crossing arcs, "
        f"{sum(1 for r in free['routes'] if len({plain.coords[c][0] < BOSPHORUS_X for c in r}) == 2)} mixed routes.",
        "",
    ], path


def main():
    ap = argparse.ArgumentParser(description="Summaries, statistics and figures from results/raw_runs.csv.")
    ap.add_argument("--no-penalty-time", type=float, default=30.0)
    args = ap.parse_args()
    rows = load_rows()
    histories = json.loads((RESULTS / "histories.json").read_text())
    names = list(dict.fromkeys(r["instance"] for r in rows))
    summary = summarize(rows, names)

    figures = [plot_gaps(rows, names)]
    for name in ("A-n45-k6", "A-n80-k10"):
        if name in names:
            bks = next(float(r["bks"]) for r in rows if r["instance"] == name)
            figures.append(plot_convergence(histories, rows, name, bks))
    extra = []
    team = [p for p in instance_paths() if p.suffix == ".csv"][0]
    if any(n.startswith("clinics") for n in names):
        extra, path = team_analysis(rows, team, args.no_penalty_time)
        figures.append(path)
    write_summary(summary, rows, names, extra)
    print("Wrote results/summary.md, results/summary.csv and", ", ".join(p.name for p in figures))


if __name__ == "__main__":
    main()
