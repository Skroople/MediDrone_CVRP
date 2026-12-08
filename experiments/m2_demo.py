import argparse
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.instance import bks_for, load_instance, write_sol
from cvrp.plotting import draw_convergence, draw_routes
from cvrp.tabu_search import tabu_search

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def main():
    ap = argparse.ArgumentParser(description="M2 demo: Clarke-Wright and Tabu Search on one instance.")
    ap.add_argument("instance", nargs="?", default=str(ROOT / "data/cvrplib/A-n32-k5.vrp"))
    ap.add_argument("--time", type=float, default=10.0, help="TS time limit in seconds")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    inst = load_instance(args.instance)
    bks = bks_for(args.instance)
    print(f"Instance {inst.name}: n={inst.n}, Q={inst.capacity}, K={inst.vehicles}, "
          f"total demand={sum(inst.demand)}" + (f", BKS={bks:g}" if bks else ""))

    t0 = time.perf_counter()
    cw = clarke_wright(inst)
    cw_time = time.perf_counter() - t0
    cw_cost = route_cost(inst, cw)
    ts = tabu_search(inst, cw, seed=args.seed, time_limit=args.time)

    rows = [("Clarke-Wright", cw, cw_cost, cw_time, "-"),
            (f"Tabu Search (seed {args.seed})", ts["routes"], ts["cost"], ts["time"], ts["iterations"])]
    print(f"\n{'Algorithm':<24}{'Cost':>12}{'Routes':>8}{'Time [s]':>10}{'Iters':>8}{'Gap %':>8}  Checker")
    all_ok = True
    for name, routes, cost, secs, iters in rows:
        ok, _, errors = check(inst, routes, cost)
        all_ok &= ok
        gap = f"{100 * (cost - bks) / bks:.2f}" if bks else "-"
        print(f"{name:<24}{cost:>12.2f}{len(routes):>8}{secs:>10.3f}{iters:>8}{gap:>8}  "
              f"{'OK' if ok else 'FAILED ' + '; '.join(errors)}")

    print("\nTS routes:")
    for k, r in enumerate(ts["routes"], 1):
        print(f"  Route #{k}: {' '.join(map(str, r))}  (load {sum(inst.demand[c] for c in r)}/{inst.capacity})")

    RESULTS.mkdir(exist_ok=True)
    stem = f"{inst.name}_seed{args.seed}"
    write_sol(RESULTS / f"{inst.name}_cw.sol", cw, cw_cost)
    write_sol(RESULTS / f"{stem}_ts.sol", ts["routes"], ts["cost"])
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
    draw_routes(axes[0], inst, cw, f"Clarke-Wright: {cw_cost:.2f}, {len(cw)} routes")
    draw_routes(axes[1], inst, ts["routes"], f"Tabu Search: {ts['cost']:.2f}, {len(ts['routes'])} routes")
    draw_convergence(axes[2], [("Tabu Search", ts["history"], "#4f8cff")], cw_cost, bks)
    fig.tight_layout()
    fig_path = RESULTS / f"{stem}_m2.png"
    fig.savefig(fig_path, dpi=150)
    print(f"\nWrote {fig_path.relative_to(ROOT)} and .sol files to results/")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
