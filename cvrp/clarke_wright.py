import sys
import time

USAGE = "usage: python -m cvrp.clarke_wright <instance.vrp|team.csv> > solution.sol"


def clarke_wright(inst):
    d, q, Q, n = inst.dist, inst.demand, inst.capacity, inst.n

    routes = {i: [i] for i in range(1, n + 1)}
    route_of = list(range(n + 1))
    load = {i: q[i] for i in range(1, n + 1)}

    savings = sorted(
        ((d[0][i] + d[0][j] - d[i][j], i, j) for i in range(1, n + 1) for j in range(i + 1, n + 1)),
        key=lambda t: (-t[0], t[1], t[2]),
    )

    for _, i, j in savings:
        ri, rj = route_of[i], route_of[j]
        if ri == rj or load[ri] + load[rj] > Q:
            continue
        a, b = routes[ri], routes[rj]
        if i not in (a[0], a[-1]) or j not in (b[0], b[-1]):
            continue
        if a[-1] != i:
            a.reverse()
        if b[0] != j:
            b.reverse()
        a.extend(b)
        load[ri] += load.pop(rj)
        for c in routes.pop(rj):
            route_of[c] = ri

    return list(routes.values())


def route_cost(inst, routes):
    d = inst.dist
    return sum(d[a][b] for r in routes for a, b in zip([0] + r, r + [0]))


def main(argv):
    from .checker import check
    from .instance import bks_for, load_instance

    if len(argv) != 2:
        sys.exit(USAGE)
    inst = load_instance(argv[1])

    start = time.perf_counter()
    routes = clarke_wright(inst)
    elapsed = time.perf_counter() - start
    cost = route_cost(inst, routes)

    for k, r in enumerate(routes, 1):
        print(f"Route #{k}: {' '.join(map(str, r))}")
    print(f"Cost {cost:g}")

    ok, _, errors = check(inst, routes, cost)
    summary = (f"{inst.name}: {len(routes)} routes (K={inst.vehicles}), cost {cost:.2f}, "
               f"{elapsed * 1000:.1f} ms, checker {'OK' if ok else 'FAILED'}")
    bks = bks_for(argv[1])
    if bks:
        summary += f", BKS {bks:g}, gap {100 * (cost - bks) / bks:.2f}%"
    print(summary, file=sys.stderr)
    for e in errors:
        print("  -", e, file=sys.stderr)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv)
