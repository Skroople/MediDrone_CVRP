import argparse
import csv
import json
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.instance import bks_for, load_instance, write_sol
from experiments.common import ALGORITHMS, RESULTS, SEEDS, budget, hardware, instance_paths, run_job, stamp

FIELDS = ["instance", "n", "K", "algorithm", "seed", "time_limit_s", "cost", "bks", "gap_pct", "routes",
          "feasible", "time_s", "time_to_best_s", "first_feasible_s", "iterations", "diversity", "errors"]


def main():
    ap = argparse.ArgumentParser(description="Run every algorithm on every instance with 10 recorded seeds.")
    ap.add_argument("--scale", type=float, default=1.0, help="multiply all time budgets (e.g. 0.1 for a quick check)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", nargs="*", help="instance names to run (default: all)")
    args = ap.parse_args()

    RESULTS.mkdir(exist_ok=True)
    sol_dir = RESULTS / "solutions"
    sol_dir.mkdir(exist_ok=True)
    paths = [p for p in instance_paths() if not args.only or load_instance(p).name in args.only]

    rows = []
    jobs = []
    for path in paths:
        inst = load_instance(path)
        bks = bks_for(path)
        t0 = time.perf_counter()
        cw = clarke_wright(inst)
        elapsed = time.perf_counter() - t0
        cost = route_cost(inst, cw)
        ok, _, errors = check(inst, cw, cost)
        rows.append({"instance": inst.name, "n": inst.n, "K": inst.vehicles, "algorithm": "CW", "seed": "",
                     "time_limit_s": "", "cost": cost, "bks": bks or "", "routes": len(cw), "feasible": ok,
                     "time_s": elapsed, "time_to_best_s": elapsed, "first_feasible_s": elapsed, "iterations": "",
                     "diversity": "", "errors": "; ".join(errors),
                     "gap_pct": 100 * (cost - bks) / bks if bks else ""})
        write_sol(sol_dir / f"{inst.name}_CW.sol", cw, cost)
        for algo in ALGORITHMS:
            for seed in SEEDS:
                jobs.append((str(path), algo, seed, budget(inst.n) * args.scale, {}))

    total = sum(j[3] for j in jobs)
    print(f"{stamp()}  {len(jobs)} runs, {total / 60:.1f} CPU-minutes, about "
          f"{total / 60 / args.workers:.1f} minutes with {args.workers} workers")
    print(f"Hardware: {hardware()}")

    histories = {}
    bks_cache = {load_instance(p).name: bks_for(p) for p in paths}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run_job, j) for j in jobs]
        for k, fut in enumerate(as_completed(futures), 1):
            r = fut.result()
            bks = bks_cache[r["instance"]]
            r["bks"] = bks or ""
            r["gap_pct"] = 100 * (r["cost"] - bks) / bks if bks and r["feasible"] else ""
            histories[f"{r['instance']}|{r['algorithm']}|{r['seed']}"] = r["history"]
            if r["solution"]:
                write_sol(sol_dir / f"{r['instance']}_{r['algorithm']}_seed{r['seed']}.sol", r["solution"], r["cost"])
            rows.append({f: r.get(f, "") for f in FIELDS})
            gap = f"{r['gap_pct']:.2f}%" if r["gap_pct"] != "" else "-"
            print(f"[{k:>3}/{len(jobs)}] {r['instance']:<20} {r['algorithm']} seed {r['seed']:>2}: "
                  f"{r['cost']:.2f} gap {gap} {'OK' if r['feasible'] else 'INFEASIBLE'}", flush=True)

    order = {a: i for i, a in enumerate(["CW"] + ALGORITHMS)}
    names = [load_instance(p).name for p in paths]
    rows.sort(key=lambda r: (names.index(r["instance"]), order[r["algorithm"]], r["seed"] or 0))
    with (RESULTS / "raw_runs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    (RESULTS / "histories.json").write_text(json.dumps(histories))
    (RESULTS / "hardware.txt").write_text(f"{hardware()}\nworkers: {args.workers}\nbudget scale: {args.scale}\n"
                                          f"finished: {stamp()}\n")
    print(f"Wrote results/raw_runs.csv ({len(rows)} rows), results/histories.json, results/solutions/")


if __name__ == "__main__":
    main()
