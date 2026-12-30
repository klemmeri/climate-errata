"""Cannon 2025 (Nature Climate Change): does "12 months at 1.5 C" depend on how warm the model already was?
Climate Errata, https://climateerrata.org/entries/cannon-2025-nat-clim-change.html

Uses the author's archived CESM2 large ensemble (Zenodo 14640213, file anom_cesm2le.csv, 5 MB) and his
definitions: first run of 12 months in a row above the threshold, and the 20-year centred mean crossing it.
For each member the model's own forced warming at the end of that run is the average of all members,
smoothed over 10 years. Thresholds from 1.0 to 2.0 C are pooled, as in our entry.

Needs: Python 3, numpy, pandas.
Usage: python cannon2025_forced_warming_test.py [path to anom_cesm2le.csv]  (downloads it if missing)
"""
import os, sys, urllib.request
import numpy as np, pandas as pd

path = sys.argv[1] if len(sys.argv) > 1 else "anom_cesm2le.csv"
if not os.path.exists(path):
    urllib.request.urlretrieve("https://zenodo.org/records/14640213/files/anom_cesm2le.csv?download=1", path)
a = pd.read_csv(path, index_col=0)
x = a.to_numpy(float); nt, nm = x.shape
print(f"{nm} members, {nt} months, {a.index[0]} to {a.index[-1]}")


def centred(v, months):
    """Centred running mean, placed as R's filter(sides=2) does; missing at the ends."""
    out = np.full_like(v, np.nan); c = np.cumsum(np.vstack([np.zeros(v.shape[1]), v]), 0)
    m = (c[months:] - c[:-months]) / months
    start = months - 1 - months // 2
    out[start:start + len(m)] = m
    return out


def first(cond):
    return np.where(cond.any(0), cond.argmax(0), 10 ** 9)


smooth20 = centred(x, 240)
forced = centred(x.mean(1, keepdims=True), 120)[:, 0]


def events(thr):
    above = np.cumsum(np.vstack([np.zeros(nm), x > thr]), 0)
    run = np.zeros((nt, nm), bool); run[11:] = (above[12:] - above[:-12]) == 12
    with np.errstate(invalid="ignore"):
        return first(run), first(smooth20 > thr)


t12, t20 = events(1.5); ok = t12 < 10 ** 9
print(f"At 1.5 C: long-term threshold already crossed in {np.mean(t20[ok] <= t12[ok]):.2f} of members (paper 0.88)")
print(f"Forced warming when the 12-month run is complete: median {np.nanmedian(forced[t12[ok]]):.2f} C")

gap, crossed = [], []
for thr in np.arange(1.0, 2.01, 0.1):
    a12, a20 = events(thr); k = a12 < 10 ** 9
    gap += list(forced[a12[k]] - thr); crossed += list(a20[k] <= a12[k])
gap, crossed = np.array(gap), np.array(crossed); k = ~np.isnan(gap); gap, crossed = gap[k], crossed[k]
print(f"\nThresholds 1.0 to 2.0 C pooled, {len(gap)} cases\nForced warming minus threshold      cases   already crossed")
edges = [-9, -0.20, -0.10, -0.05, 0, 0.05, 9]
for lo, hi in zip(edges[:-1], edges[1:]):
    s = (gap > lo) & (gap <= hi)
    print(f"{'below' if lo < -1 else f'{lo:+.2f} to':>9s} {'up' if hi > 1 else f'{hi:+.2f}':>6s} {s.sum():21d} {crossed[s].mean() if s.any() else float('nan'):12.2f}")
