"""Build the catalog of all public HiRISE DTMs (1 m/px) on the PDS server.
Output: data/hirise_dtm_catalog.csv  (product, url)"""
import csv
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://hirise-pds.lpl.arizona.edu/PDS/DTM/"


def ls(url):
    html = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "ignore")
    return [h for h in re.findall(r'href="([^"]+)"', html) if not h.startswith(("http", "/", "..", "#"))]


def products(phase_orb):
    phase, orb = phase_orb
    out = []
    for prod in ls(BASE + phase + "/" + orb):
        if not prod.endswith("/"):
            continue
        for f in ls(BASE + phase + "/" + orb + prod):
            if re.match(r"DTE[EC][CE]?.*\.IMG$", f) or (f.startswith("DTE") and f.endswith(".IMG")):
                out.append((prod.rstrip("/"), BASE + phase + "/" + orb + prod + f))
    return out


def main():
    jobs = [(ph, orb) for ph in ("ESP", "PSP") for orb in ls(BASE + ph + "/") if orb.startswith("ORB_")]
    rows = []
    with ThreadPoolExecutor(16) as ex:
        for r in ex.map(products, jobs):
            rows += r
    rows.sort()
    with open("data/hirise_dtm_catalog.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["product", "url"]); w.writerows(rows)
    print(len(jobs), "orbit folders,", len(rows), "DTM files")


if __name__ == "__main__":
    main()
