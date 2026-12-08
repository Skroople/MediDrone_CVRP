import unittest
from pathlib import Path

from cvrp.checker import check
from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.instance import Instance, read_medidrone, read_vrp

ROOT = Path(__file__).resolve().parents[1]


def line_instance(capacity):
    return Instance("line", [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)], [0, 1, 1, 1, 1],
                    capacity, vehicles=4, kind="cvrplib")


class ClarkeWrightTest(unittest.TestCase):
    def test_a_n32_k5(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        routes = clarke_wright(inst)
        ok, cost, errors = check(inst, routes, route_cost(inst, routes))
        self.assertEqual(errors, [])
        self.assertEqual(len(routes), 5)
        self.assertEqual(cost, 842)

    def test_team_instance_feasible(self):
        inst = read_medidrone(ROOT / "data/team/clinics_seed_18741.csv")
        ok, _, errors = check(inst, clarke_wright(inst))
        self.assertEqual(errors, [])

    def test_deterministic(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        self.assertEqual(clarke_wright(inst), clarke_wright(inst))

    def test_unlimited_capacity_gives_single_route(self):
        routes = clarke_wright(line_instance(capacity=10))
        self.assertEqual(len(routes), 1)
        self.assertEqual(route_cost(line_instance(10), routes), 8)

    def test_capacity_respected(self):
        inst = line_instance(capacity=2)
        routes = clarke_wright(inst)
        self.assertEqual(check(inst, routes)[2], [])
        self.assertTrue(all(len(r) <= 2 for r in routes))

    def test_not_worse_than_one_route_per_customer(self):
        inst = read_vrp(ROOT / "data/cvrplib/A-n32-k5.vrp")
        star = sum(2 * inst.dist[0][i] for i in range(1, inst.n + 1))
        self.assertLessEqual(route_cost(inst, clarke_wright(inst)), star)


if __name__ == "__main__":
    unittest.main()
