# MediDrone Istanbul: CVRP with Clarke–Wright, Genetic Algorithm and Tabu Search

CMP3005 Analysis of Algorithms, Fall 2026–27. Team 6, Section 1, seed 18741.

Team: Yiğit Erel, Ahmet Enes Dağ, Enes Kurt, Mirac Mert Güler.

## Requirements

Python 3.11 or newer with Tkinter (included in the python.org installer). The solvers use only the standard library. The app, the plots and the M1 report script also need `matplotlib` and `python-docx` (`requirements.txt`).

## Start the app

- macOS: double-click `run_mac.command`. If macOS blocks it, right-click it, choose Open, then Open again.
- Windows: double-click `run_windows.bat`.

The first start creates `.venv` and installs the requirements, which takes about a minute.

In the app, the **Instance seed** field (default 18741, our team seed) with **Generate** builds a MediDrone instance from any seed for demos. Seed 18741 loads the official team instance; other seeds are saved to `results/generated/`. Reported results use seed 18741 only.

**Check solution…** validates any `.sol` file against the selected instance with the independent checker. On the team instance, a line under the results table shows how many routes cross the Bosphorus and what the penalty costs.

Manual start:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

On Windows, use `.venv\Scripts\pip` and `.venv\Scripts\python`.

## Reproduce every table and figure

Run from this folder. On Windows, replace `.venv/bin/python` with `.venv\Scripts\python`.

| Output | Command | Time on an Apple M3 Pro |
|---|---|---|
| Tests (33) | `.venv/bin/python -m unittest -v` | 4 s |
| `data/tiny/*` (instances with 7, 8, 9 customers and their exact optimum) | `.venv/bin/python -m experiments.make_tiny` | 2 s |
| `results/raw_runs.csv`, `results/histories.json`, `results/solutions/` | `.venv/bin/python -m experiments.run_all --workers 4` | 31 min |
| `results/param_study.*`, `results/fig_param_study.png` | `.venv/bin/python -m experiments.param_study` | 5 min |
| `results/penalty_study.csv` | `.venv/bin/python -m experiments.penalty_study` | 5 min |
| `results/timing.*`, `results/fig_timing.png` | `.venv/bin/python -m experiments.timing` | 3 min |
| `results/summary.md`, `results/summary.csv`, `results/fig_gaps.png`, `results/fig_convergence_*.png`, `results/fig_team_routes.png` | `.venv/bin/python -m experiments.analyze` | 1 min |
| M2 demo (CW + TS on A-n32-k5) | `.venv/bin/python -m experiments.m2_demo --time 10` | 10 s |
| One algorithm on one file | `python3 -m cvrp.clarke_wright data/cvrplib/A-n32-k5.vrp > cw.sol` | < 1 s |
| Check any solution | `python3 -m cvrp.checker data/cvrplib/A-n32-k5.vrp cw.sol` | < 1 s |
| M1 report and plot | `.venv/bin/python m1/build_report.py` | 5 s |

`run_all` uses seeds 1–10 for every stochastic algorithm. The time budgets are equal for all algorithms: 2 s for the tiny instances, 30 s for n ≤ 50, and 60 s otherwise. `--scale 0.05` gives a two-minute smoke run.

## Code layout

| Part | Files |
|---|---|
| Instance parsing and generation | `cvrp/instance.py` |
| Solution representation and evaluation | lists of routes, `route_cost` in `cvrp/clarke_wright.py` |
| Independent feasibility checker | `cvrp/checker.py` |
| Clarke–Wright | `cvrp/clarke_wright.py` |
| Genetic Algorithm (giant tour, Split DP, OX, memetic option) | `cvrp/genetic.py` |
| Tabu Search | `cvrp/tabu_search.py` |
| Exact optimum for tiny instances | `cvrp/exact.py` |
| Experiment scripts | `experiments/` |
| Desktop app | `app.py`, `cvrp/runner.py`, `cvrp/plotting.py` |
| Tests | `tests/` |

Customers are numbered 1..n and the depot is 0, as in CVRPLIB `.sol` files.

## Results

See `results/summary.md` for all tables and the report for the interpretation.

## Own and adapted parts

All source code was written for this project. AI assistance is stated below and in Appendix B of the report. No code was copied from other repositories. These parts implement published methods:

| File | Adapted from |
|---|---|
| `cvrp/clarke_wright.py` | Savings method, Clarke & Wright (1964) |
| `cvrp/genetic.py` | Giant tour and Split, Prins (2004), with our fleet limit of K routes; standard Order Crossover |
| `cvrp/tabu_search.py` | Tabu Search, Glover & Laguna (1997); standard relocate, swap and 2-opt moves |
| `cvrp/exact.py` | Standard Held-Karp dynamic programming |
| `experiments/analyze.py` | Standard Wilcoxon signed-rank test |

The parser, checker, team instance generator, experiment scripts, tests and app are not based on a published implementation. The files in `data/cvrplib/` are external data from CVRPLIB.

## Sources and AI use

- Benchmarks A-n32-k5, A-n45-k6, A-n60-k9, A-n80-k10 and their best-known solutions: CVRPLIB, https://galgos.inf.puc-rio.br/cvrplib/ (Augerat et al., set A).
- Algorithms follow Clarke & Wright (1964), Prins (2004) for the giant tour and Split, and Glover & Laguna (1997) for Tabu Search, as listed in the course brief. No VRP or metaheuristic library is used.
- AI assistance: OpenAI Codex (M1 report and instance), Claude Code (solver code, experiments, app). Details are in Appendix B of the report.
