"""Reproduces the numbers on https://climateerrata.org/records.html ("How the record changed").
Downloads (about 600 MB in total) are made on first run into the current folder.
  1. HadCRUT3, HadCRUT4.6, HadCRUT5.0.2.0 annual global means (Met Office Hadley Centre / UEA).
  2. NOAA ERSST v3b, v4, v5 and v6 monthly SST grids (as distributed by NOAA PSL),
     area-weighted mean over 60S-60N, anomalies from 1971-2000, annual means of complete years.
  3. GHCN-Monthly v4 mean temperature, unadjusted (qcu) and adjusted (qcf) files from NOAA NCEI:
     station anomalies from 1961-1990 (at least 15 years per calendar month), QC-flagged values removed,
     averaged in 5-degree cells, cells area-weighted; land only, no infilling. US = stations whose
     ID starts with "US". This is our simple average, not NOAA's official land series.
Trends are least-squares fits to annual means. Requires numpy, pandas, xarray, netCDF4."""
import io, os, glob, tarfile, urllib.request
import numpy as np, pandas as pd, xarray as xr

def fetch(url, name):
    if not os.path.exists(name): urllib.request.urlretrieve(url, name)
    return name
def tr(s, a, b, per=10):
    x = s.loc[a:b].dropna(); return per * np.polyfit(x.index.values, x.values, 1)[0]

# 1. HadCRUT versions
H = "https://www.metoffice.gov.uk/hadobs/"
def ws(name):
    d = pd.read_csv(name, sep=r"\s+", header=None); return pd.Series(d[1].values, index=d[0].astype(int))
h3 = ws(fetch(H + "hadcrut3/diagnostics/global/nh+sh/annual", "hadcrut3.txt"))
h4 = ws(fetch(H + "hadcrut4/data/current/time_series/HadCRUT.4.6.0.0.annual_ns_avg.txt", "hadcrut4.txt"))
d5 = pd.read_csv(fetch(H + "hadcrut5/data/HadCRUT.5.0.2.0/analysis/diagnostics/HadCRUT.5.0.2.0.analysis.summary_series.global.annual.csv", "hadcrut5.csv"))
h5 = pd.Series(d5.iloc[:, 1].values, index=d5.iloc[:, 0].astype(int))
HC = {"HadCRUT3": h3, "HadCRUT4.6": h4, "HadCRUT5": h5}
print("1. HadCRUT, trend in degC per decade")
for a, b in [(1850, 2013), (1901, 2013), (1979, 2013), (1998, 2012)]:
    print(f"   {a}-{b}: " + ", ".join(f"{k} {tr(s, a, b):+.3f}" for k, s in HC.items()))
print("   years 1999-2013 warmer than 1998: " + ", ".join(f"{k} {int((s.loc[1999:2013] > s[1998]).sum())}" for k, s in HC.items()))

# 2. ERSST versions
E = {}
for v in ["v3", "v4", "v5", "v6"]:
    d = xr.open_dataset(fetch(f"https://psl.noaa.gov/thredds/fileServer/Datasets/noaa.ersst.{v}/sst.mnmean.nc", f"ersst_{v}.nc"), decode_times=False)
    t = pd.Timestamp("1800-01-01") + pd.to_timedelta(d.time.values, "D")
    s = d.sst.where((d.lat >= -60) & (d.lat <= 60))
    m = pd.Series(s.weighted(np.cos(np.deg2rad(d.lat))).mean(("lat", "lon")).values, index=t)
    c = m["1971":"2000"].groupby(m["1971":"2000"].index.month).mean()
    a = m - c.reindex(m.index.month).values
    y = a.groupby(a.index.year).agg(["mean", "count"]); E[v] = y[y["count"] == 12]["mean"]
print("2. ERSST (60S-60N), trend in degC per decade")
for a, b in [(1880, 2019), (1900, 1940), (1951, 2012), (1998, 2012), (2000, 2014), (1979, 2019)]:
    print(f"   {a}-{b}: " + ", ".join(f"{k} {tr(s, a, b):+.3f}" for k, s in E.items()))

# 3. GHCN-M v4 unadjusted vs adjusted
G = "https://www.ncei.noaa.gov/pub/data/ghcn/v4/"
out = {}
for kind in ["qcu", "qcf"]:
    tf = fetch(G + f"ghcnm.tavg.latest.{kind}.tar.gz", f"ghcnm_{kind}.tar.gz")
    with tarfile.open(tf) as z: z.extractall("ghcnm")
    dat = glob.glob(f"ghcnm/*/*.{kind}.dat")[0]; inv = glob.glob(f"ghcnm/*/*.{kind}.inv")[0]
    cs = [(0, 11), (11, 15)] + [(19 + 8 * i, 24 + 8 * i) for i in range(12)] + [(25 + 8 * i, 26 + 8 * i) for i in range(12)]
    df = pd.read_fwf(dat, colspecs=cs, header=None, dtype=str)
    v = df.iloc[:, 2:14].astype(float).values; q = df.iloc[:, 14:26].fillna(" ").values
    v[v == -9999] = np.nan; v[(q != " ") & (q != "nan")] = np.nan; v = v / 100.0
    d = pd.DataFrame(v, columns=range(1, 13)); d["id"] = df[0].values; d["yr"] = df[1].astype(int).values
    L = d.melt(id_vars=["id", "yr"], var_name="m", value_name="t").dropna()
    B = L[(L.yr >= 1961) & (L.yr <= 1990)]
    clim = B.groupby(["id", "m"]).t.mean()[B.groupby(["id", "m"]).t.count() >= 15]
    L = L.join(clim.rename("c"), on=["id", "m"]).dropna(); L["a"] = L.t - L.c
    st = pd.read_fwf(inv, colspecs=[(0, 11), (12, 20), (21, 30)], header=None, names=["id", "lat", "lon"]).set_index("id")
    L = L.join(st, on="id")
    L["gi"] = ((L.lat + 90) // 5).clip(0, 35).astype(int); L["gj"] = ((L.lon + 180) // 5).clip(0, 71).astype(int)
    for name, sub in [("global land", L), ("US", L[L.id.str.startswith("US")])]:
        cell = sub.groupby(["yr", "m", "gi", "gj"]).a.mean().reset_index(); cell["w"] = np.cos(np.deg2rad(-87.5 + 5 * cell.gi))
        g = cell.groupby(["yr", "m"]).apply(lambda x: np.average(x.a, weights=x.w))
        ann = g.groupby(level=0).agg(["mean", "count"]); out[f"{kind} {name}"] = ann[ann["count"] == 12]["mean"]
O = pd.DataFrame(out)
print("3. GHCN-M v4 (qcu = unadjusted, qcf = adjusted), trend in degC per century")
for a, b in [(1880, 2025), (1950, 2025), (1979, 2025)]:
    print(f"   {a}-{b}: " + ", ".join(f"{k} {tr(O[k], a, b, 100):+.2f}" for k in O))
print("   1998-2012 (degC per decade): " + ", ".join(f"{k} {tr(O[k], 1998, 2012):+.3f}" for k in O))
