"""Ganti et al. 2025 (Climate Policy): which years are in the "2020 to 2100" population?
Climate Errata, https://climateerrata.org/entries/ganti-et-al-2025-climate-policy.html

Downloads two files from the authors' public repository, shows that the 1990-2050 and 2020-2100
population sums are defined with the same years, and reports the stored sums that Figure 3 divides by.
The size of the effect uses our own 2020 to 2100 sums (last column), made with Our World in Data's
population history and the SSP2 projection. This script does not rebuild those.

Needs: Python 3, requests.
"""
import csv, io, re
import requests

BASE = "https://raw.githubusercontent.com/gaurav-ganti/cdr_climate_uncertainty/main/fairshares/"
code = requests.get(BASE + "code/01_remainingcarbonbudget.R", timeout=60).text
found = {}
for i, line in enumerate(code.splitlines(), 1):
    m = re.search(r"(pop_\d{8})\s*=\s*sum\(ifelse\(year >= (\d{4}) & year <= (\d{4})", line)
    if m:
        found[m[1]] = (m[2], m[3]); print(f"line {i}: {m[1]} sums the years {m[2]} to {m[3]}")
print("Same years in both:", found.get("pop_19902050") == found.get("pop_20202100"))

stored = {}
for row in csv.DictReader(io.StringIO(requests.get(BASE + "figure/figure3b.csv", timeout=60).text)):
    stored[row["Region"]] = float(row["pop_20202100"]) / 1e9
ours = {"R10NORTH_AM": 33.5, "R10INDIA+": 135.6, "R10AFRICA": 146, "R10MIDDLE_EAST": 56.1,
        "R10CHINA+": 92.9, "R10PAC_OECD": 8.2}
print("\nBillion person-years     stored as 2020-2100   our 2020-2100   per-person values too high by")
for k, v in sorted(stored.items()):
    print(f"{k:18s} {v:20.1f}" + (f" {ours[k]:15.1f} {100 * (ours[k] / v - 1):20.0f}%" if k in ours else ""))
print(f"World, stored: {sum(stored.values()):.0f}, or {sum(stored.values()) / 61:.1f} billion people a year over 61 years")
