"""Koutsoyiannis et al. 2023 (Sci): can their test tell which way causation runs?
Climate Errata, https://climateerrata.org/entries/koutsoyiannis-et-al-2023-sci.html

Builds monthly records for 1958 to 2025 where the cause is known, then applies the paper's recipe:
12-month differences of temperature and ln(CO2), an impulse response with no negative terms and lags of
-20 to +20 months, and three summary lags (peak covariance h_c, mean mu_h, median h_1/2).
  World 1: CO2 causes all of the long-term warming. Temperature only nudges CO2 from year to year.
  World 2: the same, without that nudge.
  World 3: CO2 has no effect on temperature at all.
If the method reports "temperature leads" in both 1 and 3, it cannot settle the direction.

Needs: Python 3, numpy, scipy. No data. Under a minute.
"""
import numpy as np
from scipy.optimize import nnls

J = 20
LAGS = np.arange(-J, J + 1)


def impulse_response(x, y):
    x = x - x.mean(); y = y - y.mean(); n = len(x)
    X = np.array([x[t - LAGS] for t in range(J, n - J)]); Y = y[J:n - J]
    g, _ = nnls(X, Y)
    explained = 1 - np.var(Y - X @ g) / np.var(Y)
    if g.sum() == 0:
        return explained, np.nan, np.nan, np.nan
    mu = (LAGS * g).sum() / g.sum()
    median = LAGS[np.searchsorted(np.cumsum(g) / g.sum(), 0.5)]
    peak = LAGS[np.argmax(np.abs([np.mean(x[J - j:n - J - j] * Y) for j in LAGS]))]
    return explained, peak, mu, median


def world(rng, co2_warms, nudge, n=12 * 68):
    t = np.arange(n) / 12
    co2 = 315 + 0.8 * t + 0.0128 * t ** 2                         # emissions: about 315 to 428 ppm
    if co2_warms:                                                 # 0.5 K per W/m2, 4-year response time
        eq = 0.5 * 5.35 * np.log(co2 / 280); forced = np.zeros(n)
        for i in range(1, n):
            forced[i] = forced[i - 1] + (eq[i] - forced[i - 1]) / 48
    else:
        forced = 0.016 * t                                        # similar warming, unrelated to CO2
    enso = np.zeros(n)
    for i in range(1, n):
        enso[i] = 0.93 * enso[i - 1] + rng.normal(0, 0.12 * np.sqrt(1 - 0.93 ** 2))
    temp = forced + enso + rng.normal(0, 0.05, n)
    extra = np.zeros(n); extra[4:] = nudge / 12 * enso[:-4]       # ppm a year per K, 4 months later
    return temp, co2 + np.cumsum(extra) + rng.normal(0, 0.1, n), forced[-1] - forced[0]


rng = np.random.default_rng(7)
for name, warms, nudge in (("World 1: CO2 causes the warming, temperature nudges CO2", True, 2.0),
                           ("World 2: CO2 causes the warming, no nudge", True, 0.0),
                           ("World 3: CO2 has no effect on temperature", False, 2.0)):
    r = []
    for _ in range(40):
        T, C, w = world(rng, warms, nudge)
        dT = T[12:] - T[:-12]; dC = np.log(C[12:]) - np.log(C[:-12])
        r.append(impulse_response(dT, dC) + impulse_response(dC, dT))
    r = np.array(r); m = np.nanmedian(r, 0)
    print(f"\n{name} (warming built in: {w:.2f} K)")
    print("  T to CO2: explained %.2f, h_c %+.0f, mu_h %+.1f, h_1/2 %+.0f months" % tuple(m[:4]))
    print("  CO2 to T: explained %.2f, h_c %+.0f, mu_h %+.1f, h_1/2 %+.0f months" % tuple(m[4:]))
    print(f"  method says 'temperature leads' in {100 * np.mean((r[:, 2] > 0) & (r[:, 6] < 0)):.0f}% of 40 runs")
