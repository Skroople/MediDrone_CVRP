import unittest
from pathlib import Path

from cvrp.checker import check
import csv

from cvrp.clarke_wright import clarke_wright, route_cost
from cvrp.instance import generate_team_rows, nint, read_medidrone, read_sol, read_vrp, write_sol

ROOT = Path(__file__).resolve().parents[1]
VRP = ROOT / "data/cvrplib/A-n32-k5.vrp"
SOL = ROOT / "data/cvrplib/A-n32-k5.sol"
TEAM = ROOT / "data/team/clinics_seed_18741.csv"


class ParserTest(unittest.TestCase):
    def test_a_n32_k5(self):
        inst = read_vrp(VRP)
        self.assertEqual((inst.n, inst.capacity, inst.vehicles), (31, 100, 5))
        self.assertEqual(inst.coords[0], (82.0, 76.0))
        self.assertEqual(inst.demand[0], 0)

    def test_nint_rounds_half_up(self):
        self.assertEqual([nint(0.5), nint(1.5), nint(2.5), nint(2.49)], [1, 2, 3, 2])

    def test_team_instance_matches_handoff(self):
        inst = read_medidrone(TEAM)
        self.assertEqual((inst.n, sum(inst.demand), inst.vehicles), (100, 1504, 17))
        self.assertEqual(sum(x < 500 for x, _ in inst.coords[1:]), 59)
        eu = next(i for i in range(1, 101) if inst.coords[i][0] < 500)
        x, y = inst.coords[eu]
        self.assertAlmostEqual(inst.dist[0][eu], ((x - 500) ** 2 + (y - 500) ** 2) ** 0.5 + 150)

    def test_generator_reproduces_team_csv(self):
        with open(TEAM, newline="", encoding="utf-8") as f:
            saved = list(csv.reader(f))[1:]
        generated = generate_team_rows()
        self.assertEqual(len(generated), len(saved))
        for g, row in zip(generated, saved):
            self.assertEqual([g[0], g[3], g[4]], [int(row[0]), int(row[3]), int(row[4])])
            self.assertAlmostEqual(g[1], float(row[1]), places=9)
            self.assertAlmostEqual(g[2], float(row[2]), places=9)


class CheckerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst = read_vrp(VRP)
        cls.routes, cls.bks = read_sol(SOL)

    def test_bks_is_feasible_with_cost_784(self):
        ok, cost, errors = check(self.inst, self.routes, self.bks)
        self.assertEqual(errors, [])
        self.assertTrue(ok)
        self.assertEqual(cost, 784)

    def test_checker_agrees_with_instance_matrix(self):
        d = self.inst.dist
        total = sum(d[a][b] for r in self.routes for a, b in zip([0] + r, r + [0]))
        self.assertEqual(total, 784)

    def errors_for(self, routes, claimed=None):
        ok, _, errors = check(self.inst, routes, claimed)
        self.assertFalse(ok)
        return " | ".join(errors)

    def test_missing_customer(self):
        routes = [r[:] for r in self.routes]
        routes[0].remove(21)
        self.assertIn("not served: [21]", self.errors_for(routes))

    def test_duplicate_customer(self):
        routes = [r[:] for r in self.routes]
        routes[1].append(21)
        self.assertIn("customer 21 visited", self.errors_for(routes))

    def test_capacity(self):
        routes = [self.routes[0] + self.routes[1]] + self.routes[2:]
        self.assertIn("exceeds capacity", self.errors_for(routes))

    def test_fleet_limit(self):
        routes = [[c] for r in self.routes for c in r]
        self.assertIn("fleet limit K=5", self.errors_for(routes))

    def test_depot_inside_route(self):
        routes = [r[:] for r in self.routes]
        routes[0].insert(2, 0)
        self.assertIn("invalid customer id 0", self.errors_for(routes))

    def test_written_solution_round_trips_on_team_instance(self):
        import tempfile
        inst = read_medidrone(TEAM)
        routes = clarke_wright(inst)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "team.sol"
            write_sol(path, routes, route_cost(inst, routes))
            ok, _, errors = check(inst, *read_sol(path))
        self.assertEqual(errors, [])

    def test_wrong_claimed_cost(self):
        self.assertIn("claimed cost 783", self.errors_for(self.routes, 783))


if __name__ == "__main__":
    unittest.main()
