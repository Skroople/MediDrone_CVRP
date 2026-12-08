import argparse
import csv
import math
import random
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.genetic import genetic_algorithm, split
from cvrp.instance import Instance
from cvrp.tabu_search import tabu_search
from experiments.common import RESULTS, hardware

SIZES = [25, 50, 100, 200, 400]
DELTA_SIZES = [25, 50, 100, 200]


def random_instance(n, seed=1):
    rng = random.Random(seed)
    coords = [(500, 500)] + [(rng.randint(0, 1000), rng.randint(0, 1000)) for _ in range(n)]
    demand = [0] + [rng.randint(1, 30) for _ in range(n)]
    return Instance(f"rand-n{n}", coords, demand, 100, math.ceil(sum(demand) / 100) + 1, "cvrplib")


def timed(fn, min_time=1.0):
    reps, total = 0, 0.0
    while total < min_time:
        t0 = time.perf_counter()
        fn()
        total += time.perf_counter() - t0
        reps += 1
    return total / reps


def ts_per_iteration(inst):
    start = clarke_wright(inst)
    iters = max(3, int(4e5 / inst.n ** 2))
    res = tabu_search(inst, start, seed=1, time_limit=math.inf, max_iters=iters)
    return res["time"] / res["iterations"]


def ga_per_generation(inst):
    base = genetic_algorithm(inst, seed=1, time_limit=math.inf, max_iters=0)["time"]
    gens = max(20, int(2e5 / inst.n ** 2))
    full = genetic_algorithm(inst, seed=1, time_limit=math.inf, max_iters=gens)["time"]
    return (full - base) / gens


def relocate_neighbourhood(inst, routes, full):
    d = inst.dist
    best = math.inf
    for r1, a in enumerate(routes):
        for p, u in enumerate(a):
            for r2, b in enumerate(routes):
                if r2 == r1:
                    continue
                for s in range(len(b) + 1):
                    if full:
                        trial = [list(r) for r in routes]
                        trial[r1].pop(p)
                        trial[r2].insert(s, u)
                        value = route_cost(inst, trial)
                    else:
                        pu = a[p - 1] if p else 0
                        nu = a[p + 1] if p + 1 < len(a) else 0
                        x = b[s - 1] if s else 0
                        y = b[s] if s < len(b) else 0
                        value = (d[pu][nu] - d[pu][u] - d[u][nu]) + d[x][u] + d[u][y] - d[x][y]
                    best = min(best, value)
    return best


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def main():
    ap = argparse.ArgumentParser(description="Task 6: measured time per iteration vs n on a log-log scale.")
    ap.add_argument("--sizes", type=int, nargs="*", default=SIZES)
    args = ap.parse_args()

    rows = []
    for n in args.sizes:
        inst = random_instance(n)
        tour = list(range(1, n + 1))
        random.Random(2).shuffle(tour)
        row = {"n": n, "K": inst.vehicles,
               "ts_iteration_s": ts_per_iteration(inst),
               "ga_generation_s": ga_per_generation(inst),
               "split_unlimited_s": timed(lambda: split(inst, tour), 0.5),
               "split_fleet_limited_s": timed(lambda: split(inst, tour, inst.vehicles), 0.5)}
        if n in DELTA_SIZES:
            routes = clarke_wright(inst)
            row["relocate_delta_s"] = timed(lambda: relocate_neighbourhood(inst, routes, False), 0.5)
            row["relocate_full_s"] = timed(lambda: relocate_neighbourhood(inst, routes, True), 0.5)
        rows.append(row)
        print({k: (f"{v:.3g}" if isinstance(v, float) else v) for k, v in row.items()}, flush=True)

    RESULTS.mkdir(exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (RESULTS / "timing.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    series = [("ts_iteration_s", "TS iteration", "#3a86ff", 2),
              ("ga_generation_s", "GA generation (fleet-limited Split)", "#ff9f1c", 2),
              ("split_unlimited_s", "Split, unlimited fleet", "#8338ec", 1),
              ("split_fleet_limited_s", "Split, at most K routes", "#fb5607", 2)]
    lines = [f"# Timing (Task 6)", "", f"Hardware: {hardware()}", "",
             "| Measurement | Fitted slope | Predicted exponent |", "|---|---|---|"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for key, label, color, predicted in series:
        xs = [r["n"] for r in rows]
        ys = [r[key] for r in rows]
        b = slope(xs, ys)
        axes[0].loglog(xs, ys, "o-", color=color, label=f"{label}: slope {b:.2f}")
        lines.append(f"| {label} | {b:.2f} | {predicted} |")
    axes[0].set(xlabel="n (customers)", ylabel="seconds", title="Time per iteration (log-log)")
    axes[0].grid(alpha=0.3, which="both")
    axes[0].legend(fontsize=8)
    dr = [r for r in rows if "relocate_delta_s" in r]
    if dr:
        xs = [r["n"] for r in dr]
        for key, label, color, predicted in (("relocate_delta_s", "delta evaluation O(1) per move", "#3a86ff", 2),
                                             ("relocate_full_s", "full re-evaluation O(n) per move", "#e63946", 3)):
            ys = [r[key] for r in dr]
            b = slope(xs, ys)
            axes[1].loglog(xs, ys, "o-", color=color, label=f"{label}: slope {b:.2f}")
            lines.append(f"| Relocate neighbourhood, {label} | {b:.2f} | {predicted} |")
        axes[1].set(xlabel="n (customers)", ylabel="seconds", title="Evaluating the whole relocate neighbourhood")
        axes[1].grid(alpha=0.3, which="both")
        axes[1].legend(fontsize=8)
        lines += ["", "| n | Delta (s) | Full (s) | Speed-up |", "|---|---|---|---|"]
        lines += [f"| {r['n']} | {r['relocate_delta_s']:.4f} | {r['relocate_full_s']:.4f} | "
                  f"{r['relocate_full_s'] / r['relocate_delta_s']:.0f}x |" for r in dr]
    fig.tight_layout()
    fig.savefig(RESULTS / "fig_timing.png", dpi=160)
    (RESULTS / "timing.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
