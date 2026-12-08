import math
import sys

COST_TOL = 1e-6
USAGE = "usage: python -m cvrp.checker <instance.vrp|team.csv> <solution.sol>"


def _arc(inst, a, b):
    (xa, ya), (xb, yb) = inst.coords[a], inst.coords[b]
    d = math.sqrt((xa - xb) ** 2 + (ya - yb) ** 2)
    if inst.kind == "cvrplib":
        return math.floor(d + 0.5)
    if inst.kind == "medidrone":
        return d + (150 if (xa < 500) != (xb < 500) else 0)
    if inst.kind == "euclidean":
        return d
    raise ValueError(inst.kind)


def check(inst, routes, claimed_cost=None):
    errors = []
    routes = [list(r) for r in routes]
    seen = {}

    if len(routes) > inst.vehicles:
        errors.append(f"{len(routes)} routes used, fleet limit K={inst.vehicles}")

    cost = 0
    for r, route in enumerate(routes, 1):
        if not route:
            errors.append(f"route {r} is empty")
            continue
        load = 0
        for c in route:
            if not (isinstance(c, int) and 1 <= c <= inst.n):
                errors.append(f"route {r}: invalid customer id {c!r} (depot or out of range)")
                continue
            if c in seen:
                errors.append(f"customer {c} visited by route {seen[c]} and again by route {r}")
            seen.setdefault(c, r)
            load += inst.demand[c]
        if load > inst.capacity:
            errors.append(f"route {r}: load {load} exceeds capacity Q={inst.capacity}")
        path = [0] + [c for c in route if isinstance(c, int) and 0 <= c <= inst.n] + [0]
        cost += sum(_arc(inst, a, b) for a, b in zip(path, path[1:]))

    missing = sorted(set(range(1, inst.n + 1)) - seen.keys())
    if missing:
        errors.append(f"{len(missing)} customers not served: {missing[:10]}{' ...' if len(missing) > 10 else ''}")

    if claimed_cost is not None and abs(claimed_cost - cost) > COST_TOL * max(1, abs(cost)):
        errors.append(f"claimed cost {claimed_cost} != recomputed cost {cost}")

    return not errors, cost, errors


def main(argv):
    from .instance import load_instance, read_sol

    if len(argv) != 3:
        sys.exit(USAGE)
    inst = load_instance(argv[1])
    routes, claimed = read_sol(argv[2])
    ok, cost, errors = check(inst, routes, claimed)
    print(f"{inst.name}: {'FEASIBLE' if ok else 'INFEASIBLE'}, {len(routes)} routes, cost {cost}")
    for e in errors:
        print("  -", e)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv)
