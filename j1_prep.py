"""J1 data preparation (PROTOCOL v1.7), run where the USGS S3 bucket is reachable.
For unused crops in seeded order: find a CTX DTM covering the full window, reproject it to the crop's 4 m grid,
save data/ctx/<product>.npz, check pair validity, stop at 20 usable crops per stratum.
  python j1_prep.py [--per 20]"""
import argparse, csv, json, os, random, urllib.request

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window

from run_q1 import CELL, STRATA, pairs, ruggedness, sampling_order
from sim import Graph, Robot

STAC = "https://stac.astrogeology.usgs.gov/api/search"
MARS_LL = {"proj": "longlat", "a": 3396190, "b": 3396190, "no_defs": True}


def used_products():
    used = set()
    for f in ("results/main_pairs_meta.csv", "results/h4_crops.csv", "results/crops_pilot.csv",
              "results/h5_pairs_meta.csv", "results/h6_pairs_meta.csv", "results/h7_pairs_meta.csv"):
        used |= {r["product"] for r in csv.DictReader(open(f))}
    return used


def ctx_for(prod):
    d = np.load(f"data/crops/{prod}.npz"); url = str(d["url"]); c0, r0, n = int(d["col"]), int(d["row"]), int(d["n_src"])
    z = d["z"].astype(float); H, W = z.shape
    with rasterio.open("/vsicurl/" + url) as s:
        b = rasterio.windows.bounds(Window(c0, r0, n, n), s.transform); hcrs = s.crs
    ll = transform_bounds(hcrs, MARS_LL, *b, densify_pts=21)
    lo = lambda x: ((x + 180) % 360) - 180
    poly = {"type": "Polygon", "coordinates": [[[lo(ll[0]), ll[1]], [lo(ll[2]), ll[1]], [lo(ll[2]), ll[3]],
                                                [lo(ll[0]), ll[3]], [lo(ll[0]), ll[1]]]]}
    body = json.dumps({"collections": ["mro_ctx_controlled_usgs_dtms"], "intersects": poly, "limit": 50}).encode()
    req = urllib.request.Request(STAC, data=body, headers={"Content-Type": "application/json"})
    items = sorted(json.load(urllib.request.urlopen(req, timeout=90))["features"], key=lambda it: it["id"])
    for it in items:
        if "dtm" not in it.get("assets", {}):
            continue
        href = it["assets"]["dtm"]["href"]
        with rasterio.open("/vsicurl/" + href) as c:
            cb = transform_bounds(hcrs, c.crs, *b, densify_pts=21); pad = 100
            cw = rasterio.windows.from_bounds(cb[0] - pad, cb[1] - pad, cb[2] + pad, cb[3] + pad,
                                              transform=c.transform).round_offsets().round_lengths()
            try:
                cw = cw.intersection(Window(0, 0, c.width, c.height))
            except Exception:
                continue
            arr = c.read(1, window=cw).astype("float32"); arr[arr <= -1e4] = np.nan
            zc = np.full((H, W), np.nan, "float32")
            reproject(arr, zc, src_transform=c.window_transform(cw), src_crs=c.crs, src_nodata=np.nan,
                      dst_transform=from_origin(b[0], b[3], CELL, CELL), dst_crs=hcrs, dst_nodata=np.nan,
                      resampling=Resampling.bilinear)
        if np.isfinite(zc).all():
            return register(it, hcrs, b, z, zc)
    return None


REG_EXT_M, REG_STEP_M, REG_MIN_R = 1000.0, 20.0, 0.9


def _ctx_on(href, hcrs, bounds, res, shape):
    with rasterio.open("/vsicurl/" + href) as c:
        cb = transform_bounds(hcrs, c.crs, *bounds, densify_pts=21); pad = 100
        cw = rasterio.windows.from_bounds(cb[0] - pad, cb[1] - pad, cb[2] + pad, cb[3] + pad,
                                          transform=c.transform).round_offsets().round_lengths()
        cw = cw.intersection(Window(0, 0, c.width, c.height))
        arr = c.read(1, window=cw).astype("float32"); arr[arr <= -1e4] = np.nan
        out = np.full(shape, np.nan, "float32")
        reproject(arr, out, src_transform=c.window_transform(cw), src_crs=c.crs, src_nodata=np.nan,
                  dst_transform=from_origin(bounds[0], bounds[3], res, res), dst_crs=hcrs, dst_nodata=np.nan,
                  resampling=Resampling.bilinear)
    return out.astype(float)


def register(it, hcrs, b, z, zc_raw):
    """Horizontal co-registration: integer shift (20 m steps, within +-1 km) maximizing the correlation between
    the HiRISE crop (block-averaged to 20 m) and CTX; vertical offset is left to the planner (invariant)."""
    href = it["assets"]["dtm"]["href"]; E = REG_EXT_M
    big_b = (b[0] - E, b[1] - E, b[2] + E, b[3] + E); G = int(round((big_b[2] - big_b[0]) / REG_STEP_M))
    big = _ctx_on(href, hcrs, big_b, REG_STEP_M, (G, G))
    k = int(REG_STEP_M / CELL); m = z.shape[0] // k
    t = z[:m * k, :m * k].reshape(m, k, m, k).mean(axis=(1, 3)); t = t - t.mean()
    best = (-2.0, 0, 0)
    for dy in range(G - m + 1):
        for dx in range(G - m + 1):
            w = big[dy:dy + m, dx:dx + m]
            if not np.isfinite(w).all():
                continue
            w = w - w.mean(); r = float((w * t).sum() / np.sqrt((w * w).sum() * (t * t).sum() + 1e-12))
            if r > best[0]:
                best = (r, dy, dx)
    c0 = int(round(E / REG_STEP_M))
    sy, sx = (best[1] - c0) * REG_STEP_M, (best[2] - c0) * REG_STEP_M       # +sy = CTX match lies further south
    reg_b = (b[0] + sx, b[1] - sy, b[2] + sx, b[3] - sy)
    zc_reg = _ctx_on(href, hcrs, reg_b, CELL, z.shape)
    r_nom = float(np.corrcoef(zc_raw.ravel(), z.ravel())[0, 1])
    out = dict(ctx_id=it["id"], r_nominal=r_nom, r_registered=best[0], shift_south_m=sy, shift_east_m=sx,
               z_ctx_raw=zc_raw.astype(np.float32), z_ctx=zc_reg.astype(np.float32))
    if not np.isfinite(zc_reg).all() or best[0] < REG_MIN_R:
        out["reject"] = "registration" if np.isfinite(zc_reg).all() else "coverage_after_shift"
        return out
    dd = zc_reg - z
    out.update(offset_m=float(np.median(dd)), resid_std_m=float((dd - np.median(dd)).std()))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--per", type=int, default=20); a = ap.parse_args()
    os.makedirs("data/ctx", exist_ok=True)
    used = used_products(); got = {s: 0 for s, _, _ in STRATA}; log = []
    prev = {r["product"]: r for r in csv.DictReader(open("results/j1_prep_log.csv"))} if os.path.exists("results/j1_prep_log.csv") else {}
    for prod in sampling_order("data/crops"):
        if prod in prev:                      # resume: keep earlier decisions in sampling order
            r = prev[prod]
            if r["status"] == "ok" and got[r["stratum"]] < a.per:
                got[r["stratum"]] += 1; log.append(r)
            elif r["status"] != "ok":
                log.append(r)
            continue
        if prod in used or not os.path.exists(f"data/crops/{prod}.npz"):
            continue
        z = np.load(f"data/crops/{prod}.npz")["z"].astype(float)
        st = next(n for n, lo, hi in STRATA if lo <= ruggedness(z)[0] < hi)
        if got[st] >= a.per:
            continue
        try:
            res = ctx_for(prod)
        except Exception as e:
            res = None; err = type(e).__name__
        else:
            err = ""
        if res is None:
            log.append(dict(product=prod, stratum=st, status="no_full_ctx" + (f":{err}" if err else ""))); continue
        if "reject" in res:
            log.append(dict(product=prod, stratum=st, status="rejected_" + res["reject"], ctx_id=res["ctx_id"],
                            r_nominal=res["r_nominal"], r_registered=res["r_registered"])); continue
        np_ = len(pairs(z, Graph(z, CELL, Robot()), 5, random.Random(prod))[0])
        if np_ < 5:
            log.append(dict(product=prod, stratum=st, status=f"excluded_pairs_{np_}", ctx_id=res["ctx_id"])); continue
        np.savez_compressed(f"data/ctx/{prod}.npz", **res)
        got[st] += 1
        log.append(dict(product=prod, stratum=st, status="ok", ctx_id=res["ctx_id"], offset_m=res["offset_m"],
                        resid_std_m=res["resid_std_m"], r_nominal=res["r_nominal"], r_registered=res["r_registered"],
                        shift_south_m=res["shift_south_m"], shift_east_m=res["shift_east_m"]))
        print(prod, st, got, flush=True)
        if all(v >= a.per for v in got.values()):
            break
    keys = ["product", "stratum", "status", "ctx_id", "offset_m", "resid_std_m", "r_nominal", "r_registered", "shift_south_m", "shift_east_m"]
    with open("results/j1_prep_log.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(log)
    sel = [r for r in log if r["status"] == "ok"]
    with open("results/j1_crops.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["product", "stratum", "ctx_id"]); w.writeheader()
        w.writerows([{k: r[k] for k in ("product", "stratum", "ctx_id")} for r in sel])
    print("done", got, flush=True)


if __name__ == "__main__":
    main()
