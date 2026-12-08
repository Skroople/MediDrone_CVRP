import itertools
import random
import unittest
from pathlib import Path

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.exact import exact_cvrp
from cvrp.genetic import genetic_algorithm, local_search, order_crossover, split
from cvrp.instance import read_medidrone, read_sol, read_vrp

ROOT = Path(__file__).resolve().parents[1]


def best_cut(inst, tour, max_routes=None):
    n = len(tour)
    best = float("inf")
    for k in range(n):
        for cuts in itertools.combinations(range(1, n), k):
            bounds = [0, *cuts, n]
            routes = [tour[a:b] for a, b in zip(bounds, bounds[1:])]
            if max_routes and len(routes) > max_routes:
                continue
            if any(sum(inst.demand[c] for c in r) > inst.capacity for r in routes):
                continue
            best = min(best, route_cost(inst, routes))
    return best


class SplitTest(unittest.TestCase):
    def test_split_is_optimal_over_all_cuts(self):
        inst = read_vrp(ROOT / "data/tiny/tiny-c9-k5.vrp")
        rng = random.Random(0)
        for _ in range(20):
            tour = list(range(1, inst.n + 1))
            rng.shuffle(tour)
            for limit in (None, 3, inst.vehicles):
                cost, routes = split(inst, tour, limit)
                expected = best_cut(inst, tour, limit)
                self.assertAlmostEqual(cost, expected)
                if routes:
                    self.assertEqual([c for r in routes for c in r], tour)
                    self.assertAlmostEqual(route_cost(inst, routes), cost)

    def test_split_of_bks_order_gives_bks(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        routes, bks = read_sol(ROOT / "data/cvrplib/A-n32-k5.sol")
        cost, _ = split(inst, [c for r in routes for c in r], inst.vehicles)
        self.assertEqual(cost, bks)


class OperatorTest(unittest.TestCase):
    def test_order_crossover_gives_permutation(self):
        rng = random.Random(1)
        p1 = list(range(1, 21))
        p2 = p1[:]
        rng.shuffle(p2)
        for _ in range(50):
            child = order_crossover(p1, p2, rng)
            self.assertEqual(sorted(child), p1)

    def test_local_search_keeps_feasibility_and_never_worsens(self):
        inst = read_medidrone(ROOT / "data/team/clinics_seed_18741.csv")
        start = clarke_wright(inst)
        improved = local_search(inst, start)
        self.assertEqual(check(inst, improved)[2], [])
        self.assertLessEqual(route_cost(inst, improved), route_cost(inst, start) + 1e-9)


class GeneticAlgorithmTest(unittest.TestCase):
    def test_feasible_on_tight_instance(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n45-k6.vrp")
        res = genetic_algorithm(inst, seed=1, time_limit=60, max_iters=300, initial=clarke_wright(inst))
        self.assertEqual(check(inst, res["routes"], res["cost"])[2], [])

    def test_same_seed_same_result(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        a = genetic_algorithm(inst, seed=4, time_limit=60, max_iters=200)
        b = genetic_algorithm(inst, seed=4, time_limit=60, max_iters=200)
        self.assertEqual(a["routes"], b["routes"])

    def test_reaches_optimum_on_tiny(self):
        inst = read_vrp(ROOT / "data/tiny/tiny-c8-k3.vrp")
        res = genetic_algorithm(inst, seed=1, time_limit=60, max_iters=2000)
        self.assertEqual(res["cost"], exact_cvrp(inst)[0])


class ExactTest(unittest.TestCase):
    def test_matches_brute_force(self):
        inst = read_vrp(ROOT / "data/tiny/tiny-c7-k4.vrp")
        customers = list(range(1, inst.n + 1))
        best = float("inf")
        for perm in itertools.permutations(customers):
            best = min(best, best_cut(inst, list(perm), inst.vehicles))
        cost, routes = exact_cvrp(inst)
        self.assertAlmostEqual(cost, best)
        self.assertEqual(check(inst, routes, cost)[2], [])

    def test_saved_optima_are_feasible(self):
        for path in sorted((ROOT / "data/tiny").glob("*.vrp")):
            inst = read_vrp(path)
            routes, cost = read_sol(path.with_suffix(".sol"))
            self.assertEqual(check(inst, routes, cost)[2], [])
            self.assertAlmostEqual(cost, exact_cvrp(inst)[0])


if __name__ == "__main__":
    unittest.main()
