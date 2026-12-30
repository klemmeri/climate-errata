"""Wagner et al. 2026 (Earth's Future): how much do restored wetlands save compared with protection alone?
Climate Errata, https://climateerrata.org/entries/wagner-et-al-2026-earth-s.html

Downloads the authors' scripts (Zenodo 10.5281/zenodo.19332269, 7 MB), reads the results they saved in the
notebook for Figures 6 and 7, and subtracts protection from restoration. Nothing is recomputed from the
wetland model. Each saved value is the change from the 2010s to the 2090s, in billion tonnes of
CO2-equivalent a year.

Needs: Python 3, requests.
"""
import io, json, re, sys, zipfile
import requests

r = requests.get("https://zenodo.org/records/19332269/files/scripts.zip?download=1", timeout=300)
if r.status_code != 200:
    sys.exit(f"Zenodo answered {r.status_code}. If it is 429, wait a minute and try again.")
with zipfile.ZipFile(io.BytesIO(r.content)) as z:
    nb = json.loads(z.read("scripts/figure_6_7_table_s5_s6_s7_necb_ghg.ipynb"))
for cell in nb["cells"]:
    if "print(co2_diff_protect_2c_2100.sum()" in "".join(cell["source"]):
        text = "".join("".join(o.get("text", [])) for o in cell["outputs"])
v = {name: float(x) for x, name in re.findall(r"(-?[\d.]+) (\w+-\w+) diff", text)}
print("Billion tonnes CO2-equivalent a year        2 C scenario   4 C scenario")
for label, a, b in (("Protection, change from the 2010s", v["2C-Protect"], v["4C-Protect"]),
                    ("Restoration, change from the 2010s", v["2C-Restore"], v["4C-Restore"]),
                    ("Restoration compared with protection", v["2C-Restore"] - v["2C-Protect"],
                     v["4C-Restore"] - v["4C-Protect"])):
    print(f"{label:40s} {a:+13.2f} {b:+14.2f}")
print('Abstract, "relative to protection alone":   up to -0.5')
