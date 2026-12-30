"""NOAA nClimDiv regional degree days: which regions are codes 101 to 109 really?
Climate Errata, https://climateerrata.org/entries/noaa-nclimdiv-regional-heating-and-cooling.html

NOAA's state-readme.txt says code 104 is the Southeast climate region. An average over a region
must lie between the lowest and highest values of the states in it. This counts the months when
code 104 falls outside that range, first for the Southeast states and then for the seven states of
the Census Bureau's West North Central division.

Needs: Python 3, requests. Downloads one file (about 6 MB) from NOAA.
Usage: python nclimdiv_degree_day_regions.py [file date, default: 20261207]
NOAA replaces these files every month. If the old one is gone, give the date in the current file name
from https://www.ncei.noaa.gov/pub/data/cirs/climdiv/ . Once NOAA has corrected the files the result
should change.
"""
import re, sys
import requests

BASE = "https://www.ncei.noaa.gov/pub/data/cirs/climdiv/"
date = sys.argv[1] if len(sys.argv) > 1 else "20261207"


def load(name):
    r = requests.get(f"{BASE}climdiv-{name}-v1.0.0-{date}", timeout=300)
    if r.status_code != 200:
        have = sorted(set(re.findall(rf"climdiv-{name}-v1\.0\.0-(\d+)", requests.get(BASE, timeout=60).text)))
        sys.exit(f"No file for {date}. Available now: {have}")
    d = {}
    for line in r.text.splitlines():
        p = line.split()
        if p:
            d[p[0][:-6], int(p[0][-4:])] = [float(x) for x in p[1:13]]   # (region code, year) -> 12 months
    return d


SOUTHEAST = {"0010": "AL", "0080": "FL", "0090": "GA", "0310": "NC", "0380": "SC", "0440": "VA"}
CENSUS_WNC = {"0130": "IA", "0140": "KS", "0210": "MN", "0230": "MO", "0250": "NE", "0320": "ND", "0390": "SD"}

for name, label in (("hddcst", "Heating degree days"), ("cddcst", "Cooling degree days")):
    d = load(name)
    print(label, "for code 104, 1895 to 2025")
    for group, states in (("Southeast climate region (as documented)", SOUTHEAST),
                          ("Census West North Central division", CENSUS_WNC)):
        out = sum(not (min(d[s, y][m] for s in states) <= d["1040", y][m] <= max(d[s, y][m] for s in states))
                  for y in range(1895, 2026) for m in range(12))
        print(f"  outside the range of the states in the {group}: {out} of {131 * 12} months")
