import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright
from cvrp.genetic import genetic_algorithm
from cvrp.instance import load_instance
from cvrp.tabu_search import tabu_search

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SEEDS = list(range(1, 11))
ALGORITHMS = ["GA", "MA", "TS"]
GA_PARAMS = {"pop_size": 30, "crossover_rate": 0.9, "mutation_rate": 0.2}
MA_LS_RATE = 0.2
TS_PARAMS = {"tenure": (5, 15), "lam": 10.0, "lam_step": 1.2}


def instance_paths():
    tiny = sorted((ROOT / "data" / "tiny").glob("*.vrp"))
    bench = [ROOT / "data" / "cvrplib" / f"{name}.vrp" for name in ("A-n32-k5", "A-n45-k6", "A-n60-k9", "A-n80-k10")]
    team = [ROOT / "data" / "team" / "clinics_seed_18741.csv"]
    return tiny + bench + team


def budget(n):
    if n <= 12:
        return 2.0
    return 30.0 if n <= 50 else 60.0


def run_algorithm(inst, algo, seed, time_limit, **overrides):
    if algo == "TS":
        params = dict(TS_PARAMS, **overrides)
        return tabu_search(inst, clarke_wright(inst), seed=seed, time_limit=time_limit, **params)
    params = dict(GA_PARAMS, ls_rate=MA_LS_RATE if algo == "MA" else 0.0)
    params.update(overrides)
    return genetic_algorithm(inst, seed=seed, time_limit=time_limit, initial=clarke_wright(inst), **params)


def run_job(job):
    path, algo, seed, time_limit, overrides = job
    inst = load_instance(path)
    res = run_algorithm(inst, algo, seed, time_limit, **overrides)
    ok, cost, errors = check(inst, res["routes"], res["cost"]) if res["routes"] else (False, None, ["no feasible"])
    improvements = [t for t, c in res["history"] if c != float("inf")]
    return {
        "instance": inst.name, "n": inst.n, "K": inst.vehicles, "algorithm": algo, "seed": seed,
        "time_limit_s": time_limit, "cost": res["cost"], "routes": len(res["routes"] or []),
        "feasible": ok, "errors": "; ".join(errors), "time_s": res["time"],
        "time_to_best_s": res["history"][-2][0] if len(res["history"]) > 1 else 0.0,
        "iterations": res["iterations"], "diversity": res.get("diversity", ""),
        "history": res["history"], "solution": res["routes"], "first_feasible_s": improvements[0] if improvements else "",
        "overrides": overrides,
    }


def hardware():
    cpu = platform.processor()
    if sys.platform == "darwin":
        try:
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
        except OSError:
            pass
    return f"{cpu}, {os.cpu_count()} logical CPUs, {platform.system()} {platform.release()}, Python {platform.python_version()}"


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S")
