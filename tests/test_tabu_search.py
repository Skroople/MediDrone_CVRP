import unittest
from pathlib import Path

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.instance import read_medidrone, read_vrp
from cvrp.tabu_search import tabu_search

ROOT = Path(__file__).resolve().parents[1]


class TabuSearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        cls.cw = clarke_wright(cls.inst)

    def test_feasible_and_not_worse_than_start(self):
        res = tabu_search(self.inst, self.cw, seed=0, time_limit=60, max_iters=300)
        ok, cost, errors = check(self.inst, res["routes"], res["cost"])
        self.assertEqual(errors, [])
        self.assertLessEqual(cost, route_cost(self.inst, self.cw))

    def test_delta_tracking_matches_full_recompute(self):
        for inst in (self.inst, read_medidrone(ROOT / "data/team/clinics_seed_18741.csv")):
            res = tabu_search(inst, clarke_wright(inst), seed=3, time_limit=60, max_iters=200)
            self.assertAlmostEqual(res["tracked_cost"], res["cost"], places=6)

    def test_same_seed_same_result(self):
        a = tabu_search(self.inst, self.cw, seed=7, time_limit=60, max_iters=200)
        b = tabu_search(self.inst, self.cw, seed=7, time_limit=60, max_iters=200)
        self.assertEqual(a["routes"], b["routes"])

    def test_reaches_bks_on_a_n32_k5(self):
        res = tabu_search(self.inst, self.cw, seed=0, time_limit=60, max_iters=3000)
        self.assertEqual(res["cost"], 784)

    def test_start_with_too_many_routes_is_repaired(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n45-k6.vrp")
        start = clarke_wright(inst)
        self.assertGreater(len(start), inst.vehicles)
        res = tabu_search(inst, start, seed=0, time_limit=60, max_iters=500)
        self.assertEqual(check(inst, res["routes"], res["cost"])[2], [])

if __name__ == "__main__":
    unittest.main()
