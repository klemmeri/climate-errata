"""Reproduces every temperature number on https://climateerrata.org/predictions.html
("Did it come true?"). Data: Met Office Hadley Centre / UEA annual global means,
downloaded directly from the Met Office. Run: python3 predictions_check.py   (add --noaa to repeat the HadCRUT5 lines with NOAA data)
Requires numpy and pandas. Data last downloaded 1 Dec 2026."""
import io, urllib.request
import numpy as np, pandas as pd

URL = {
 "HadCRUT5": "https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.0.2.0/analysis/diagnostics/HadCRUT.5.0.2.0.analysis.summary_series.global.annual.csv",
 "HadCRUT4.6": "https://www.metoffice.gov.uk/hadobs/hadcrut4/data/current/time_series/HadCRUT.4.6.0.0.annual_ns_avg.txt",
 "HadCRUT3": "https://www.metoffice.gov.uk/hadobs/hadcrut3/diagnostics/global/nh+sh/annual",
}
def get(name):
    txt = urllib.request.urlopen(URL[name]).read().decode()
    if name == "HadCRUT5":
        d = pd.read_csv(io.StringIO(txt)); return pd.Series(d.iloc[:, 1].values, index=d.iloc[:, 0].astype(int))
    d = pd.read_csv(io.StringIO(txt), sep=r"\s+", header=None); return pd.Series(d[1].values, index=d[0].astype(int))
S = {k: get(k) for k in URL}
NOAA = "https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/tavg/land_ocean/12/12/1850-2025/data.csv"
import sys
if "--noaa" in sys.argv:  # cross-check: rerun the HadCRUT5 lines on NOAAGlobalTemp
    d = pd.read_csv(io.StringIO(urllib.request.urlopen(NOAA).read().decode()), comment="#")
    S["HadCRUT5"] = pd.Series(d.iloc[:, 1].values, index=d.iloc[:, 0].astype(int))
    print("NOTE: lines labelled HadCRUT5 below use NOAAGlobalTemp (anomalies from 1901-2000)")
h5 = S["HadCRUT5"]
def mean(s, a, b): return s.loc[a:b].mean()
def trend(s, a, b):  # ordinary least squares on annual means, degC per decade
    y = s.loc[a:b]; return 10 * np.polyfit(y.index.values, y.values, 1)[0]
f = lambda x: f"{x:+.2f}"

print("Smith et al. 2007 (each record)")
for k, s in S.items():
    last = int(s.index.max()); y98 = s[1998]
    print(f"  {k}: years 2010-14 above 1998: {(s.loc[2010:2014] > y98).sum()} of 5; "
          f"2010-{last} above 1998: {(s.loc[2010:last] > y98).sum()} of {last-2009}; 2014 minus 2004: {f(s[2014]-s[2004])}")
print("Keenlyside et al. 2008: 10-yr means minus 1994-2004 mean")
for k, s in S.items():
    base = mean(s, 1994, 2004)
    out = [f"2001-10 {f(mean(s,2001,2010)-base)}"]
    if s.index.max() >= 2015: out.append(f"2006-15 {f(mean(s,2006,2015)-base)}")
    print(f"  {k}: " + "; ".join(out))
print("Abdussamatov 2012: HadCRUT5 2014-16 =", [float(round(h5[y], 2)) for y in (2014, 2015, 2016)],
      "; 2016-25 minus 2001-10:", f(mean(h5,2016,2025)-mean(h5,2001,2010)))
print("Easterbrook & Kovanen 2001: trend 2001-25", f(trend(h5,2001,2025)), "/decade; means 2016-25",
      round(mean(h5,2016,2025),2), "2001-10", round(mean(h5,2001,2010),2))
print("Scafetta 2012: 2021-25 minus 2007-11", f(mean(h5,2021,2025)-mean(h5,2007,2011)), "; trend 2011-25", f(trend(h5,2011,2025)))
print("Archibald 2006: 2020 minus 2005", f(h5[2020]-h5[2005]), "; 2020 minus 2001-05 mean", f(h5[2020]-mean(h5,2001,2005)))
print("Akasofu 2010: trend 2011-25", f(trend(h5,2011,2025)), "; 2021-25 minus 2006-10", f(mean(h5,2021,2025)-mean(h5,2006,2010)))
print("Klyashtorin & Lyubushin: trend 2003-12", f(trend(h5,2003,2012)), "; trend 2000-25", f(trend(h5,2000,2025)),
      "; 2021-25 minus 1998-2002", f(mean(h5,2021,2025)-mean(h5,1998,2002)), "; 2025 minus 2008", f(h5[2025]-h5[2008]))

m, sd = h5.loc[1950:1959].mean(), h5.loc[1950:1959].std(ddof=1); thr = m + 3 * sd
stay = next(y for y in range(1988, int(h5.index.max()) + 1) if (h5.loc[y:] > thr).all())
print(f"Hansen et al. 1988: 1950s mean + 3 sd = {thr:.2f}; years 1988-1999 above: {[y for y in range(1988, 2000) if h5[y] > thr]}; above every year from {stay}")
