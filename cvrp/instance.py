import csv
import math
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

BOSPHORUS_X = 500
CROSSING_PENALTY = 150
TEAM_SEED = 18741
TEAM_CENTERS = [(180, 220), (210, 740), (400, 470), (710, 240), (790, 740)]


@dataclass
class Instance:
    name: str
    coords: list
    demand: list
    capacity: int
    vehicles: int
    kind: str
    dist: list = field(default=None, repr=False)

    @property
    def n(self):
        return len(self.coords) - 1

    def __post_init__(self):
        if self.dist is None:
            self.dist = [[distance(self.kind, a, b) for b in self.coords] for a in self.coords]


def nint(x):
    return int(math.floor(x + 0.5))


def side(point):
    return "EU" if point[0] < BOSPHORUS_X else "AS"


def crossings(inst, routes):
    result = []
    for r in routes:
        path = [0] + r + [0]
        result.append(sum(side(inst.coords[a]) != side(inst.coords[b]) for a, b in zip(path, path[1:])))
    return result


def distance(kind, a, b):
    d = math.hypot(a[0] - b[0], a[1] - b[1])
    if kind == "cvrplib":
        return nint(d)
    if kind == "medidrone":
        return d + (CROSSING_PENALTY if side(a) != side(b) else 0)
    if kind == "euclidean":
        return d
    raise ValueError(f"unknown instance kind {kind!r}")


def read_vrp(path):
    path = Path(path)
    header, coords, demand, depots = {}, {}, {}, []
    section = None
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line == "EOF":
            continue
        if line.endswith("_SECTION"):
            section = line
            continue
        if section is None:
            key, _, value = line.partition(":")
            header[key.strip()] = value.strip()
            continue
        parts = line.split()
        if section == "NODE_COORD_SECTION":
            coords[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif section == "DEMAND_SECTION":
            demand[int(parts[0])] = int(parts[1])
        elif section == "DEPOT_SECTION":
            if int(parts[0]) != -1:
                depots.append(int(parts[0]))
        else:
            raise ValueError(f"{path}: unsupported section {section}")

    if header.get("EDGE_WEIGHT_TYPE") != "EUC_2D":
        raise ValueError(f"{path}: only EUC_2D is supported, got {header.get('EDGE_WEIGHT_TYPE')}")
    dim = int(header["DIMENSION"])
    if len(depots) != 1:
        raise ValueError(f"{path}: expected exactly one depot, got {depots}")
    if sorted(coords) != list(range(1, dim + 1)) or sorted(demand) != sorted(coords):
        raise ValueError(f"{path}: node ids must be 1..{dim} in both coord and demand sections")
    if demand[depots[0]] != 0:
        raise ValueError(f"{path}: depot demand must be 0")

    order = depots + [i for i in range(1, dim + 1) if i != depots[0]]
    name = header.get("NAME", path.stem)
    k = re.search(r"-k(\d+)", name)
    if not k:
        raise ValueError(f"{path}: cannot read vehicle count K from name {name!r}")
    return Instance(
        name=name,
        coords=[coords[i] for i in order],
        demand=[demand[i] for i in order],
        capacity=int(header["CAPACITY"]),
        vehicles=int(k.group(1)),
        kind="cvrplib",
    )


def read_sol(path):
    routes, cost = [], None
    for line in Path(path).read_text().splitlines():
        if line.startswith("Route"):
            routes.append([int(c) for c in line.split(":", 1)[1].split()])
        elif line.startswith("Cost"):
            cost = float(line.split()[1])
    return routes, cost


def write_sol(path, routes, cost):
    lines = [f"Route #{k}: {' '.join(map(str, r))}" for k, r in enumerate(routes, 1)]
    Path(path).write_text("\n".join(lines + [f"Cost {cost:.12g}"]) + "\n")


def generate_team_rows(seed=TEAM_SEED):
    rng = random.Random(seed)
    rows = []
    for group, (cx, cy) in enumerate(TEAM_CENTERS, 1):
        for _ in range(16):
            while True:
                x, y = rng.gauss(cx, 60), rng.gauss(cy, 60)
                if 0 <= x <= 1000 and 0 <= y <= 1000:
                    break
            rows.append([len(rows) + 1, x, y, group])
    for _ in range(20):
        rows.append([len(rows) + 1, rng.uniform(0, 1000), rng.uniform(0, 1000), 0])
    for row in rows:
        row.append(rng.randint(1, 30))
    return rows


def write_team_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["clinic", "x", "y", "cluster_0_uniform", "demand"])
        w.writerows(rows)


def read_medidrone(path, capacity=100):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    coords = [(500.0, 500.0)] + [(float(r["x"]), float(r["y"])) for r in rows]
    demand = [0] + [int(r["demand"]) for r in rows]
    return Instance(
        name=Path(path).stem,
        coords=coords,
        demand=demand,
        capacity=capacity,
        vehicles=math.ceil(sum(demand) / capacity) + 1,
        kind="medidrone",
    )


def load_instance(path):
    path = Path(path)
    return read_medidrone(path) if path.suffix.lower() == ".csv" else read_vrp(path)


def bks_for(path):
    sol = Path(path).with_suffix(".sol")
    return read_sol(sol)[1] if sol.exists() else None
