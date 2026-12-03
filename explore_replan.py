"""EXPLORATORY (not pre-registered): does periodic replanning change H3?
Robot replans every 5 steps (20 m) using everything sensed so far, in addition to the steepness trigger.
Moderate + rugged crops from the main run, first 5 pairs each, priors {8, 20, none}, R {20, 60}."""
import csv, random, time
from multiprocessing import Pool
import numpy as np
import pandas as pd
from sim import Graph, Robot, prior_dem, run
from run_q1 import CELL, pairs

def job(prod):
    z = np.load(f"data/crops/{prod}.npz")["z"].astype(float); r = Robot()
    gt = Graph(z, CELL, r)
    P, _ = pairs(z, gt, 10, random.Random(prod)); P = P[:5]     # identical pairs to the main run
    rows = []
    for pc in (8, 20, None):
        gp = Graph(prior_dem(z, CELL, pc), CELL, r)
        for R in (20, 60):
            for pi, (s, g) in enumerate(P):
                o = run(gt, gt, s, g, CELL, None)
                for mode, k in (("steep_only", None), ("every5", 5)):
                    x = run(gt, gp, s, g, CELL, R, replan_every=k)
                    rows.append(dict(product=prod, pair=pi, prior="none" if pc is None else pc, R=R, mode=mode,
                                     success=x["success"], energy_kJ=x["energy_kJ"], oracle_energy_kJ=o["energy_kJ"],
                                     replans=x["replans"]))
    return rows

if __name__ == "__main__":
    c = pd.read_csv("results/crops.csv"); c = c[c.selected & c.stratum.isin(["moderate", "rugged"])]
    t0 = time.time(); out = []
    with Pool(2) as pool:
        for i, rows in enumerate(pool.imap_unordered(job, list(c["product"]))):
            out += rows; print(i + 1, f"{time.time()-t0:.0f}s", flush=True)
    pd.DataFrame(out).to_csv("results/explore_replan_runs.csv", index=False)
