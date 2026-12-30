"""Young & Hsiang 2024 (Nature): how certain is the hurricane death estimate?
Climate Errata, https://climateerrata.org/entries/young-hsiang-2024-nature.html

Rebuilds the paper's main regression from the authors' posted data (state-by-month deaths, 1930 to 2015)
and compares the published standard error with ones that allow for links within states and over time.
With a number of shuffles, it also deals each month's wind speeds out to states at random (one of the
four shuffles in the authors' code) and counts how often chance beats the estimate.

Data: DATA_hurricane_mortality_temp_month_state_19302015.dta (15 MB), Zenodo 10.5281/zenodo.10459719,
downloaded if missing. Needs: Python 3, numpy, pandas. About 8 GB of memory.
Usage: python young_hsiang2024_standard_errors.py [leads: 72 or 0] [shuffles, default 0] [data file] [same]
72 leads is the headline model. 0 is the model without leads.
Adding the word same uses only the headline model's years (1950 to 2009) for the model without leads.
"""
import os, sys, urllib.request
import numpy as np, pandas as pd

SAME_YEARS = "same" in sys.argv
if SAME_YEARS:
    sys.argv.remove("same")

F = int(sys.argv[1]) if len(sys.argv) > 1 else 72
SHUFFLES = int(sys.argv[2]) if len(sys.argv) > 2 else 0
NAME = "DATA_hurricane_mortality_temp_month_state_19302015.dta"
path = sys.argv[3] if len(sys.argv) > 3 else NAME
if not os.path.exists(path):
    urllib.request.urlretrieve(f"https://zenodo.org/records/10459719/files/{NAME}?download=1", path)
L, SUM_TO = 240, 172                          # lags in the model; months added up for the headline

d0 = pd.read_stata(path).sort_values(["stfips", "modate"]).reset_index(drop=True)
state_all = pd.factorize(d0.stfips)[0]


def lags_and_leads(wind):
    g = pd.Series(wind).groupby(state_all)
    return np.column_stack([g.shift(k) for k in range(L + 1)] + [g.shift(-k) for k in range(1, F + 1)])


wind = d0.maxs.to_numpy(float); W = lags_and_leads(wind)
ok = ~np.isnan(W).any(1) & d0.tdths_ttpop.notna().to_numpy() & d0.tavg.notna().to_numpy()
if SAME_YEARS:
    ok &= pd.Series(wind).groupby(state_all).shift(-72).notna().to_numpy()
d = d0[ok].reset_index(drop=True); n = len(d); row = np.arange(n)
st = pd.factorize(d.stfips)[0]; S = st.max() + 1
month = pd.factorize(d.modate, sort=True)[0]; M = month.max() + 1
sm = st * 12 + d.month.to_numpy(int) - 1
t = d.modate.to_numpy(float) - round(d0.loc[d0.year > 1949, "modate"].mean()); t /= np.abs(t).max()


def block(col, width, val):
    B = np.zeros((n, width)); B[row, col] = val; return B


temp = d.tavg.to_numpy(float)
controls = np.hstack([block(sm, S * 12, 1), block(sm, S * 12, t)]                 # season and its trend, by state
                     + [block(st, S, t ** k) for k in range(1, 9)]                # 8th-order trend, by state
                     + [block(st, S, temp), block(st, S, temp ** 2)])             # temperature, by state


def within_month(A):
    A = A.reshape(n, -1); s = np.zeros((M, A.shape[1])); np.add.at(s, month, A)
    return A - (s / np.bincount(month)[:, None])[month]


C = within_month(controls); C /= np.maximum(np.linalg.norm(C, axis=0), 1e-300)
Q, sv, _ = np.linalg.svd(C, full_matrices=False); Q = Q[:, sv > 1e-9 * sv[0]]
# Many control columns are exact copies of combinations of others. A plain QR step that drops them
# afterwards leaves rounding noise behind and changes the answer. The first version of our own check
# did that (5.35 and 3.59 instead of 5.37 and 3.74). The SVD does not depend on the column order.
clean = lambda A: (lambda B: B - Q @ (Q.T @ B))(within_month(A))
y = clean(d.tdths_ttpop.to_numpy(float)).ravel()
c = np.zeros(L + 1 + F); c[:SUM_TO + 1] = 1
dof = n - len(c) - Q.shape[1] - M
METHODS = ["all state-months independent (as published)", "grouped by month", "Driscoll-Kraay, 12 months",
           "Driscoll-Kraay, 60 months", "Driscoll-Kraay, 172 months", "grouped by state"]


def fit(wind_columns):
    """Estimate after SUM_TO months, and its standard error by each method."""
    X = clean(wind_columns); a = np.linalg.solve(X.T @ X, np.column_stack([X.T @ y, c]))
    e = y - X @ a[:, 0]; score = (X @ a[:, 1]) * e; se = [np.sqrt(e @ e / dof * (c @ a[:, 1]))]

    def grouped(g):
        s = np.bincount(g, score); G = len(s); return np.sqrt(G / (G - 1) * (n - 1) / dof * (s @ s))

    def driscoll_kraay(bw):
        s = np.bincount(month, score)
        return np.sqrt(s @ s + sum(2 * (1 - j / (bw + 1)) * (s[j:] @ s[:-j]) for j in range(1, bw + 1)))

    return c @ a[:, 0], np.array(se + [grouped(month), driscoll_kraay(12), driscoll_kraay(60),
                                       driscoll_kraay(172), grouped(st)])


est, se = fit(W[ok])
print(f"{F} leads, {S} states, {n} state-months, {dof} degrees of freedom")
print(f"Deaths per 100,000 per m/s after {SUM_TO} months: {est:.2f}")
for name, v in zip(METHODS, se):
    print(f"  standard error, {name:45s} {v:5.2f}   estimate / error {est / v:5.2f}")

if SHUFFLES:
    rng = np.random.default_rng(2026)
    members = [np.flatnonzero(d0.modate.to_numpy() == m) for m in np.unique(d0.modate)]
    out, alarms = [], []
    for i in range(SHUFFLES):
        fake = wind.copy()
        for idx in members:
            fake[idx] = wind[rng.choice(idx, len(idx))]
        v, v_se = fit(lags_and_leads(fake)[ok]); out.append(v); alarms.append(np.abs(v / v_se) > 1.96)
    out = np.array(out)
    print(f"{SHUFFLES} shuffles: spread {out.std(ddof=1):.2f}; as large as the estimate in {100 * np.mean(np.abs(out) >= est):.0f}%")
    print("In shuffled data the true effect is zero, so a sound 5% test should raise a false alarm 5% of the time:")
    for name, v in zip(METHODS, np.mean(alarms, 0)):
        print(f"  {name:45s} {100 * v:3.0f}%")
