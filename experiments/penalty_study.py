import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace

from cvrp.checker import check
from cvrp.instance import crossings, load_instance, side
from experiments.common import RESULTS, ROOT, run_algorithm

TEAM = ROOT / "data" / "team" / "clinics_seed_18741.csv"


def run(job):
    penalty, algo, seed, seconds = job
    inst = load_instance(TEAM)
    if penalty == 0:
        inst = replace(inst, kind="euclidean", dist=None)
    res = run_algorithm(inst, algo, seed, seconds)
    per_route = crossings(inst, res["routes"])
    return {"penalty": penalty, "algorithm": algo, "seed": seed, "time_limit_s": seconds,
            "cost": res["cost"], "feasible": check(inst, res["routes"], res["cost"])[0],
            "routes": len(res["routes"]), "crossing_routes": sum(c > 0 for c in per_route),
            "crossing_arcs": sum(per_route), "max_crossings_per_route": max(per_route),
            "mixed_routes": sum(len({side(inst.coords[c]) for c in r}) == 2 for r in res["routes"])}


def main():
    ap = argparse.ArgumentParser(description="Bosphorus crossings with and without the penalty (seeds 1-4).")
    ap.add_argument("--time", type=float, default=60.0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    jobs = [(p, a, s, args.time) for p in (150, 0) for a in ("MA", "TS") for s in range(1, 5)]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(run, jobs))
    with (RESULTS / "penalty_study.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
