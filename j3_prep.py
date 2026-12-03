"""J3 data preparation (PROTOCOL v1.9): same CTX selection and co-registration as J1 (j1_prep.ctx_for), on crops
never used before (including every crop tried during J1 prep). Resumable via results/j3_prep_log.csv.
  python j3_prep.py [--per 20]"""
import argparse, csv, os, random

import numpy as np

from j1_prep import ctx_for, used_products as used_j1
from run_q1 import CELL, STRATA, pairs, ruggedness, sampling_order
from sim import Graph, Robot

LOG, OUT = "results/j3_prep_log.csv", "results/j3_crops.csv"
KEYS = ["product", "stratum", "status", "ctx_id", "offset_m", "resid_std_m", "r_nominal", "r_registered",
        "shift_south_m", "shift_east_m"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=20); a = ap.parse_args()
    os.makedirs("data/ctx", exist_ok=True)
    used = used_j1() | {r["product"] for r in csv.DictReader(open("results/j1_prep_log.csv"))}
    got = {s: 0 for s, _, _ in STRATA}; log = []
    prev = {r["product"]: r for r in csv.DictReader(open(LOG))} if os.path.exists(LOG) else {}
    for prod in sampling_order("data/crops"):
        if prod in used or not os.path.exists(f"data/crops/{prod}.npz"):
            continue
        if prod in prev:
            r = prev[prod]
            if r["status"] != "ok" or got[r["stratum"]] < a.per:
                log.append(r); got[r["stratum"]] += r["status"] == "ok"
            continue
        z = np.load(f"data/crops/{prod}.npz")["z"].astype(float)
        st = next(n for n, lo, hi in STRATA if lo <= ruggedness(z)[0] < hi)
        if got[st] >= a.per:
            continue
        try:
            res = ctx_for(prod); err = ""
        except Exception as e:
            res, err = None, type(e).__name__
        if res is None:
            log.append(dict(product=prod, stratum=st, status="no_full_ctx" + (f":{err}" if err else ""))); continue
        if "reject" in res:
            log.append(dict(product=prod, stratum=st, status="rejected_" + res["reject"], ctx_id=res["ctx_id"],
                            r_nominal=res["r_nominal"], r_registered=res["r_registered"])); continue
        np_ = len(pairs(z, Graph(z, CELL, Robot()), 5, random.Random(prod))[0])
        if np_ < 5:
            log.append(dict(product=prod, stratum=st, status=f"excluded_pairs_{np_}", ctx_id=res["ctx_id"])); continue
        np.savez_compressed(f"data/ctx/{prod}.npz", **res); got[st] += 1
        log.append({k: res.get(k, "") for k in KEYS} | dict(product=prod, stratum=st, status="ok"))
        print(prod, st, got, flush=True)
        with open(LOG, "w", newline="") as f:          # checkpoint
            w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore"); w.writeheader(); w.writerows(log)
        if all(v >= a.per for v in got.values()):
            break
    with open(LOG, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=KEYS, extrasaction="ignore"); w.writeheader(); w.writerows(log)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["product", "stratum", "ctx_id"], extrasaction="ignore"); w.writeheader()
        w.writerows([r for r in log if r["status"] == "ok"])
    print("done", got, flush=True)


if __name__ == "__main__":
    main()
