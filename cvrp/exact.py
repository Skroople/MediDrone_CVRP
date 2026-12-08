import math


def exact_cvrp(inst):
    n, d, q, Q, K = inst.n, inst.dist, inst.demand, inst.capacity, inst.vehicles
    if n > 12:
        raise ValueError("exact solver is meant for tiny instances (n <= 12)")
    full = 1 << n
    load = [0] * full
    for mask in range(1, full):
        low = (mask & -mask).bit_length() - 1
        load[mask] = load[mask ^ (1 << low)] + q[low + 1]

    path = [[math.inf] * n for _ in range(full)]
    parent = [[-1] * n for _ in range(full)]
    for i in range(n):
        path[1 << i][i] = d[0][i + 1]
    for mask in range(1, full):
        if load[mask] > Q:
            continue
        for last in range(n):
            cost = path[mask][last]
            if cost == math.inf:
                continue
            for nxt in range(n):
                bit = 1 << nxt
                if mask & bit or load[mask | bit] > Q:
                    continue
                new = cost + d[last + 1][nxt + 1]
                if new < path[mask | bit][nxt]:
                    path[mask | bit][nxt] = new
                    parent[mask | bit][nxt] = last

    route = [math.inf] * full
    route_end = [-1] * full
    for mask in range(1, full):
        if load[mask] > Q:
            continue
        for last in range(n):
            cost = path[mask][last] + d[last + 1][0]
            if cost < route[mask]:
                route[mask], route_end[mask] = cost, last

    cover = [[math.inf] * full for _ in range(K + 1)]
    choice = [[0] * full for _ in range(K + 1)]
    cover[0][0] = 0
    for k in range(1, K + 1):
        cover[k][0] = 0
        for mask in range(1, full):
            low = mask & -mask
            sub = mask
            while sub:
                if sub & low and route[sub] < math.inf:
                    cost = route[sub] + cover[k - 1][mask ^ sub]
                    if cost < cover[k][mask]:
                        cover[k][mask], choice[k][mask] = cost, sub
                sub = (sub - 1) & mask

    best = cover[K][full - 1]
    if best == math.inf:
        return math.inf, None
    routes, mask, k = [], full - 1, K
    while mask:
        sub = choice[k][mask]
        routes.append(_order(sub, route_end[sub], parent))
        mask ^= sub
        k -= 1
    return best, routes


def _order(mask, last, parent):
    order = []
    while last != -1:
        order.append(last + 1)
        prev = parent[mask][last]
        mask ^= 1 << last
        last = prev
    return order[::-1]
