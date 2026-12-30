"""Han et al. 2024 (GRL): how often are lakes that never change called a loss or gain of resilience?
Climate Errata, https://climateerrata.org/entries/han-et-al-2024-geophysical-research.html

Makes lakes with a seasonal cycle and month-to-month memory whose behaviour never changes, then follows
the paper: remove the season as the posted code does (Zenodo 10730380), compute spread, lag-1
correlation, skewness and kurtosis in 60-month windows sliding one month at a time, run a plain
Mann-Kendall test on each, and call a loss (gain) when at least two rise (fall) significantly.
The trend test and the loss-or-gain rule are not in the posted code; they are our reading of the paper.

Needs: Python 3, numpy, scipy. No data. Takes a few minutes.
Usage: python han2024_lakes_no_change_test.py [lakes per case, default 1000]
"""
import sys
import numpy as np
from scipy.stats import norm

N = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
W = 60
rng = np.random.default_rng(20261230)


def lakes(phi, n):
    """N lakes, n months: seasonal cycle (amplitude 1) plus AR(1) noise with memory phi."""
    e = np.zeros((N, n)); e[:, 0] = rng.normal(size=N)
    for t in range(1, n):
        e[:, t] = phi * e[:, t - 1] + np.sqrt(1 - phi ** 2) * rng.normal(size=N)
    phase = rng.uniform(0, 2 * np.pi, (N, 1))
    return np.sin(2 * np.pi * np.arange(n) / 12 + phase) + e


def deseason_as_coded(v):
    """The posted code fits cos(2 pi x), sin(2 pi x)... at whole-number x, where they are always 1 and 0,
    so the step only removes the running mean of all months so far."""
    return v - np.cumsum(v, 1) / np.arange(1, v.shape[1] + 1)


def deseason_properly(v):
    out = v.copy()
    for k in range(12):
        out[:, k::12] -= v[:, k::12].mean(1, keepdims=True)
    return out


def indicators(z):
    a = np.lib.stride_tricks.sliding_window_view(z, W, axis=1)      # lakes x windows x months
    w, nxt = a[:, :-1], a[:, 1:]
    d = w - w.mean(-1, keepdims=True); m2 = (d ** 2).mean(-1)
    f = nxt - nxt.mean(-1, keepdims=True)
    return [np.sqrt(m2 * W / (W - 1)),
            (d * f).mean(-1) / np.sqrt(m2 * (f ** 2).mean(-1)),
            (d ** 3).mean(-1) / m2 ** 1.5,
            (d ** 4).mean(-1) / m2 ** 2]


def mann_kendall(x):
    n = x.shape[1]; s = np.zeros(len(x))
    for i in range(n - 1):
        s += np.sign(x[:, i + 1:] - x[:, [i]]).sum(1)
    z = (s - np.sign(s)) / np.sqrt(n * (n - 1) * (2 * n + 5) / 18)
    return s, 2 * norm.sf(np.abs(z))


def shares(z):
    up = np.zeros(N); down = np.zeros(N)
    for ind in indicators(z):
        s, p = mann_kendall(ind)
        up += (p < 0.05) & (s > 0); down += (p < 0.05) & (s < 0)
    return 100 * np.mean((up >= 2) & (down < 2)), 100 * np.mean((down >= 2) & (up < 2))


print(f"{N} unchanging lakes per case. Sampling error about {100 * np.sqrt(.24 / N):.1f} points.")
print("months  memory   as coded: loss  gain    season removed properly: loss  gain")
for n, label in ((223, "2000 to 2018"), (115, "2000 to 2009"), (108, "2010 to 2018")):
    for phi in (0.2, 0.5, 0.8):
        v = lakes(phi, n)
        a, b = shares(deseason_as_coded(v)); c, d = shares(deseason_properly(v))
        print(f"{n:5d}   {phi:.1f}            {a:5.0f}% {b:5.0f}%                          {c:5.0f}% {d:5.0f}%   ({label})")
print("Paper: 46.7% loss, 23.5% gain (2000 to 2018); 35.1%, 36.4% (2000 to 2009); 39.1%, 28.3% (2010 to 2018)")
