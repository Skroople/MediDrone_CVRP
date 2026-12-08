import math
import random
import time

from .clarke_wright import route_cost

EPS = 1e-9


def split(inst, tour, max_routes=None):
    d, q, Q = inst.dist, inst.demand, inst.capacity
    n = len(tour)
    layers = 1 if max_routes is None else max_routes
    prev = [0.0] + [math.inf] * n
    best_cost, best_k = (0.0, 0) if n == 0 else (math.inf, None)
    preds = []
    unlimited = max_routes is None
    for k in range(layers):
        cur = list(prev) if unlimited else [math.inf] * (n + 1)
        pred = [-1] * (n + 1)
        for i in range(n):
            base = cur[i] if unlimited else prev[i]
            if base == math.inf:
                continue
            load = 0
            cost = 0.0
            for j in range(i, n):
                c = tour[j]
                load += q[c]
                if load > Q:
                    break
                if j == i:
                    cost = d[0][c] + d[c][0]
                else:
                    b = tour[j - 1]
                    cost += d[b][c] + d[c][0] - d[b][0]
                if base + cost < cur[j + 1] - EPS:
                    cur[j + 1] = base + cost
                    pred[j + 1] = i
        preds.append(pred)
        if unlimited:
            return cur[n], _routes_from(tour, [pred], n, unlimited=True)
        if cur[n] < best_cost - EPS:
            best_cost, best_k = cur[n], k
        prev = cur
    if best_k is None:
        return math.inf, None
    return best_cost, _routes_from(tour, preds[:best_k + 1], n, unlimited=False)


def _routes_from(tour, preds, n, unlimited):
    routes = []
    j = n
    k = len(preds) - 1
    while j > 0:
        i = preds[0 if unlimited else k][j]
        if i < 0:
            return None
        routes.append(tour[i:j])
        j = i
        k -= 1
    return routes[::-1]


def order_crossover(p1, p2, rng):
    n = len(p1)
    a, b = sorted(rng.sample(range(n), 2))
    child = [None] * n
    child[a:b + 1] = p1[a:b + 1]
    taken = set(p1[a:b + 1])
    pos = (b + 1) % n
    for k in range(n):
        g = p2[(b + 1 + k) % n]
        if g not in taken:
            child[pos] = g
            pos = (pos + 1) % n
    return child


def mutate(tour, rng):
    i, j = sorted(rng.sample(range(len(tour)), 2))
    if rng.random() < 0.5:
        tour[i], tour[j] = tour[j], tour[i]
    else:
        tour[i:j + 1] = tour[i:j + 1][::-1]


def local_search(inst, routes):
    d, q, Q = inst.dist, inst.demand, inst.capacity
    routes = [list(r) for r in routes]
    load = [sum(q[c] for c in r) for r in routes]
    improved = True
    while improved:
        improved = False
        for a in routes:
            changed = True
            while changed:
                changed = False
                for i in range(len(a) - 1):
                    pi = a[i - 1] if i else 0
                    for j in range(i + 1, len(a)):
                        nj = a[j + 1] if j + 1 < len(a) else 0
                        if d[pi][a[j]] + d[a[i]][nj] - d[pi][a[i]] - d[a[j]][nj] < -EPS:
                            a[i:j + 1] = a[i:j + 1][::-1]
                            changed = improved = True
        for r1, a in enumerate(routes):
            p = 0
            while p < len(a):
                u = a[p]
                pu = a[p - 1] if p else 0
                nu = a[p + 1] if p + 1 < len(a) else 0
                remove = d[pu][nu] - d[pu][u] - d[u][nu]
                best, where = -EPS, None
                for r2, b in enumerate(routes):
                    if r2 == r1 or load[r2] + q[u] > Q:
                        continue
                    for s in range(len(b) + 1):
                        x = b[s - 1] if s else 0
                        y = b[s] if s < len(b) else 0
                        delta = remove + d[x][u] + d[u][y] - d[x][y]
                        if delta < best:
                            best, where = delta, (r2, s)
                if where:
                    r2, s = where
                    a.pop(p)
                    routes[r2].insert(s, u)
                    load[r1] -= q[u]
                    load[r2] += q[u]
                    improved = True
                else:
                    p += 1
    return [r for r in routes if r]


class _Individual:
    __slots__ = ("tour", "fitness", "cost", "routes", "feasible")


def _evaluate(inst, tour, penalty):
    ind = _Individual()
    ind.tour = tour
    cost, routes = split(inst, tour, inst.vehicles)
    if routes is not None:
        ind.cost, ind.routes, ind.feasible, ind.fitness = cost, routes, True, cost
    else:
        cost, routes = split(inst, tour)
        ind.cost, ind.routes, ind.feasible = cost, routes, False
        ind.fitness = cost + penalty * (len(routes) - inst.vehicles)
    return ind


def genetic_algorithm(inst, seed=0, time_limit=10.0, max_iters=None, pop_size=30,
                      crossover_rate=0.9, mutation_rate=0.2, ls_rate=0.0, initial=None,
                      should_stop=None, on_improve=None):
    rng = random.Random(seed)
    customers = list(range(1, inst.n + 1))
    penalty = 2 * max(inst.dist[0])
    t0 = time.perf_counter()

    pop, keys = [], set()

    def key(ind):
        return round(ind.fitness, 6)

    def add(ind):
        if key(ind) in keys:
            return False
        pop.append(ind)
        keys.add(key(ind))
        return True

    def improve(ind):
        if ind.feasible and rng.random() < ls_rate:
            routes = local_search(inst, ind.routes)
            return _evaluate(inst, [c for r in routes for c in r], penalty)
        return ind

    if initial:
        add(_evaluate(inst, [c for r in initial for c in r], penalty))
    attempts = 0
    while len(pop) < pop_size and attempts < 50 * pop_size:
        attempts += 1
        tour = customers[:]
        rng.shuffle(tour)
        add(improve(_evaluate(inst, tour, penalty)))
    pop.sort(key=lambda x: x.fitness)

    best = None
    history = []

    def record(ind, it):
        nonlocal best
        if ind.feasible and (best is None or ind.cost < best.cost - EPS):
            best = ind
            elapsed = time.perf_counter() - t0
            history.append((elapsed, ind.cost))
            if on_improve:
                on_improve(elapsed, ind.cost, it)

    for ind in pop:
        record(ind, 0)

    def tournament():
        a, b = rng.sample(pop, 2)
        return a if a.fitness <= b.fitness else b

    it = 0
    while time.perf_counter() - t0 < time_limit and (max_iters is None or it < max_iters):
        if should_stop and should_stop():
            break
        it += 1
        p1, p2 = tournament(), tournament()
        child = order_crossover(p1.tour, p2.tour, rng) if rng.random() < crossover_rate else p1.tour[:]
        if rng.random() < mutation_rate:
            mutate(child, rng)
        ind = improve(_evaluate(inst, child, penalty))
        if key(ind) in keys:
            continue
        victim = rng.randrange(len(pop) // 2, len(pop))
        keys.discard(key(pop[victim]))
        pop[victim] = ind
        keys.add(key(ind))
        pop.sort(key=lambda x: x.fitness)
        record(ind, it)

    elapsed = time.perf_counter() - t0
    history.append((elapsed, best.cost if best else math.inf))
    return {
        "routes": best.routes if best else None,
        "cost": route_cost(inst, best.routes) if best else math.inf,
        "iterations": it,
        "time": elapsed,
        "history": history,
        "diversity": diversity(pop),
    }


def diversity(pop):
    ref = pop[0].tour
    ref_pairs = {frozenset(p) for p in zip(ref, ref[1:])}
    total = 0.0
    for ind in pop[1:]:
        pairs = {frozenset(p) for p in zip(ind.tour, ind.tour[1:])}
        total += 1 - len(pairs & ref_pairs) / len(ref_pairs)
    return total / max(1, len(pop) - 1)
