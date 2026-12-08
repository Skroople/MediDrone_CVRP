import math
import random
import time

from .clarke_wright import route_cost

EPS = 1e-9


def tabu_search(inst, start, seed=0, time_limit=10.0, max_iters=None,
                tenure=(5, 15), lam=10.0, lam_step=1.2, should_stop=None, on_improve=None):
    d, q, Q, K = inst.dist, inst.demand, inst.capacity, inst.vehicles
    rng = random.Random(seed)

    routes = sorted((list(r) for r in start if r), key=lambda r: sum(q[c] for c in r))
    while len(routes) > K:
        smallest = routes.pop(0)
        routes[0].extend(smallest)
        routes.sort(key=lambda r: sum(q[c] for c in r))
    routes += [[] for _ in range(K - len(routes))]
    load = [sum(q[c] for c in r) for r in routes]

    def over(l):
        return l - Q if l > Q else 0

    cost = route_cost(inst, routes)
    overload = sum(over(l) for l in load)
    best_cost = cost if overload == 0 else math.inf
    best_routes = [list(r) for r in routes if r] if overload == 0 else None

    tabu_cust = {}
    tabu_arc = {}
    t0 = time.perf_counter()
    history = [(0.0, best_cost)]
    it = 0

    while time.perf_counter() - t0 < time_limit and (max_iters is None or it < max_iters):
        if should_stop and should_stop():
            break
        it += 1
        best_score, move = math.inf, None

        def consider(dc, dover, is_tabu, m):
            nonlocal best_score, move
            score = dc + lam * dover
            if score >= best_score - EPS:
                return
            if is_tabu and not (overload + dover == 0 and cost + dc < best_cost - EPS):
                return
            best_score, move = score, (dc, dover, m)

        for r1, a in enumerate(routes):
            for p, u in enumerate(a):
                pu = a[p - 1] if p else 0
                nu = a[p + 1] if p + 1 < len(a) else 0
                remove = d[pu][nu] - d[pu][u] - d[u][nu]
                dover1 = over(load[r1] - q[u]) - over(load[r1])

                tried_empty = False
                for r2, b in enumerate(routes):
                    if r2 == r1:
                        continue
                    if not b:
                        if tried_empty or len(a) == 1:
                            continue
                        tried_empty = True
                    dover = dover1 + over(load[r2] + q[u]) - over(load[r2])
                    is_tabu = tabu_cust.get((u, r2), 0) >= it
                    for s in range(len(b) + 1):
                        x = b[s - 1] if s else 0
                        y = b[s] if s < len(b) else 0
                        consider(remove + d[x][u] + d[u][y] - d[x][y], dover, is_tabu,
                                 ("relocate", r1, p, r2, s))

                for r2 in range(r1 + 1, K):
                    b = routes[r2]
                    for s, v in enumerate(b):
                        pv = b[s - 1] if s else 0
                        nv = b[s + 1] if s + 1 < len(b) else 0
                        dc = (d[pu][v] + d[v][nu] - d[pu][u] - d[u][nu]
                              + d[pv][u] + d[u][nv] - d[pv][v] - d[v][nv])
                        dover = (over(load[r1] - q[u] + q[v]) - over(load[r1])
                                 + over(load[r2] - q[v] + q[u]) - over(load[r2]))
                        is_tabu = tabu_cust.get((u, r2), 0) >= it or tabu_cust.get((v, r1), 0) >= it
                        consider(dc, dover, is_tabu, ("swap", r1, p, r2, s))

            for i in range(len(a) - 1):
                pi = a[i - 1] if i else 0
                for j in range(i + 1, len(a)):
                    nj = a[j + 1] if j + 1 < len(a) else 0
                    dc = d[pi][a[j]] + d[a[i]][nj] - d[pi][a[i]] - d[a[j]][nj]
                    is_tabu = (tabu_arc.get(_arc(pi, a[j]), 0) >= it
                               or tabu_arc.get(_arc(a[i], nj), 0) >= it)
                    consider(dc, 0, is_tabu, ("2opt", r1, i, j))

        if move is None:
            continue

        dc, dover, m = move
        until = it + rng.randint(*tenure)
        if m[0] == "relocate":
            _, r1, p, r2, s = m
            u = routes[r1].pop(p)
            routes[r2].insert(s, u)
            load[r1] -= q[u]
            load[r2] += q[u]
            tabu_cust[(u, r1)] = until
        elif m[0] == "swap":
            _, r1, p, r2, s = m
            u, v = routes[r1][p], routes[r2][s]
            routes[r1][p], routes[r2][s] = v, u
            load[r1] += q[v] - q[u]
            load[r2] += q[u] - q[v]
            tabu_cust[(u, r1)] = until
            tabu_cust[(v, r2)] = until
        else:
            _, r, i, j = m
            a = routes[r]
            pi = a[i - 1] if i else 0
            nj = a[j + 1] if j + 1 < len(a) else 0
            tabu_arc[_arc(pi, a[i])] = until
            tabu_arc[_arc(a[j], nj)] = until
            a[i:j + 1] = a[i:j + 1][::-1]

        cost += dc
        overload += dover
        lam = lam * lam_step if overload > 0 else max(lam / lam_step, 1e-3)

        if overload == 0 and cost < best_cost - EPS:
            best_cost = cost
            best_routes = [list(r) for r in routes if r]
            elapsed = time.perf_counter() - t0
            history.append((elapsed, best_cost))
            if on_improve:
                on_improve(elapsed, best_cost, it)

    elapsed = time.perf_counter() - t0
    history.append((elapsed, best_cost))
    return {
        "routes": best_routes,
        "cost": route_cost(inst, best_routes) if best_routes else math.inf,
        "tracked_cost": best_cost,
        "iterations": it,
        "time": elapsed,
        "history": history,
    }


def _arc(a, b):
    return (a, b) if a < b else (b, a)
