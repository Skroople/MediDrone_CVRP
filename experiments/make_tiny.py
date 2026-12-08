import math
import random
from pathlib import Path

from cvrp.checker import check
from cvrp.exact import exact_cvrp
from cvrp.instance import TEAM_SEED, read_vrp, write_sol

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "tiny"
CAPACITY = 50


def make(n):
    rng = random.Random(TEAM_SEED + n)
    coords = [(50, 50)] + [(rng.randint(0, 100), rng.randint(0, 100)) for _ in range(n)]
    demand = [0] + [rng.randint(1, 30) for _ in range(n)]
    k = math.ceil(sum(demand) / CAPACITY) + 1
    name = f"tiny-c{n}-k{k}"
    lines = [f"NAME : {name}", f"COMMENT : (MediDrone tiny instance, seed {TEAM_SEED + n})", "TYPE : CVRP",
             f"DIMENSION : {n + 1}", "EDGE_WEIGHT_TYPE : EUC_2D", f"CAPACITY : {CAPACITY}", "NODE_COORD_SECTION"]
    lines += [f"{i + 1} {x} {y}" for i, (x, y) in enumerate(coords)]
    lines += ["DEMAND_SECTION"] + [f"{i + 1} {v}" for i, v in enumerate(demand)]
    lines += ["DEPOT_SECTION", "1", "-1", "EOF"]
    path = OUT / f"{name}.vrp"
    path.write_text("\n".join(lines) + "\n")
    return path


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for n in (7, 8, 9):
        path = make(n)
        inst = read_vrp(path)
        cost, routes = exact_cvrp(inst)
        ok, checked, errors = check(inst, routes, cost)
        assert ok, errors
        write_sol(path.with_suffix(".sol"), routes, cost)
        print(f"{inst.name}: n={inst.n}, Q={inst.capacity}, K={inst.vehicles}, optimum {cost:g} with {len(routes)} routes")


if __name__ == "__main__":
    main()
