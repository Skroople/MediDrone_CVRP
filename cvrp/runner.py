import time

from .clarke_wright import clarke_wright, route_cost
from .genetic import genetic_algorithm
from .tabu_search import tabu_search


def solve(inst, params, out, stop):
    try:
        t0 = time.perf_counter()
        cw = clarke_wright(inst)
        cw_time = time.perf_counter() - t0
        out.put(("result", "cw", {"routes": cw, "cost": route_cost(inst, cw), "time": cw_time,
                                  "iterations": None, "history": None}))
        for algo in params["algorithms"]:
            if stop.is_set():
                break
            out.put(("start", algo))
            report = lambda t, c, it, a=algo: out.put(("progress", a, t, c, it))
            if algo == "ts":
                res = tabu_search(inst, cw, seed=params["seed"], time_limit=params["time"],
                                  tenure=(params["tmin"], params["tmax"]), should_stop=stop.is_set,
                                  on_improve=report)
            else:
                res = genetic_algorithm(inst, seed=params["seed"], time_limit=params["time"], initial=cw,
                                        pop_size=params["pop"], mutation_rate=params["mutation"],
                                        ls_rate=params["ls"], should_stop=stop.is_set, on_improve=report)
            out.put(("result", algo, res))
    except Exception as e:
        out.put(("error", str(e)))
    finally:
        out.put(("done",))
