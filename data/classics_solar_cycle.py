"""Friis-Christensen & Lassen (1991) re-run with data to 2025, for
https://climateerrata.org/classics.html ("Does it still hold?").
Solar cycle minima/maxima: SILSO, Royal Observatory of Belgium (13-month smoothed
sunspot number; https://www.sidc.be/SILSO/cyclesminmax, read 1 Dec 2026), typed in below.
Temperature: CRUTEM5.0.2.0 Northern Hemisphere land (Met Office/UEA), 11-year centred mean.
Cycle lengths: minimum-to-minimum and maximum-to-maximum intervals placed at their
mid-points, interleaved in time and smoothed with a 1-2-2-2-1 filter.
Requires numpy and pandas."""
import io, urllib.request
import numpy as np, pandas as pd
mins=[(1755,2),(1766,6),(1775,6),(1784,9),(1798,4),(1810,7),(1823,5),(1833,11),(1843,7),(1855,12),(1867,3),(1878,12),(1890,3),(1902,1),(1913,7),(1923,8),(1933,9),(1944,2),(1954,4),(1964,10),(1976,3),(1986,9),(1996,8),(2008,12),(2019,12)]
maxs=[(1761,6),(1769,9),(1778,5),(1788,2),(1805,2),(1816,5),(1829,11),(1837,3),(1848,2),(1860,2),(1870,8),(1883,12),(1894,1),(1906,2),(1917,8),(1928,4),(1937,4),(1947,5),(1958,3),(1968,11),(1979,12),(1989,11),(2001,11),(2014,4),(2024,10)]
fy=lambda t: t[0]+(t[1]-0.5)/12
m=[fy(t) for t in mins]; M=[fy(t) for t in maxs]
pts=sorted([((a+b)/2,b-a) for a,b in zip(m[:-1],m[1:])]+[((a+b)/2,b-a) for a,b in zip(M[:-1],M[1:])])
t=np.array([p[0] for p in pts]); L=np.array([p[1] for p in pts])
tf=t[2:-2]; Lf=np.convolve(L,np.array([1,2,2,2,1])/8,'valid')
URL="https://www.metoffice.gov.uk/hadobs/crutem5/data/CRUTEM.5.0.2.0/diagnostics/CRUTEM.5.0.2.0.summary_series.northern_hemisphere.annual.csv"
d=pd.read_csv(io.StringIO(urllib.request.urlopen(URL).read().decode()))
s=pd.Series(d.iloc[:,1].values,index=d.iloc[:,0].astype(int)).rolling(11,center=True).mean().dropna()
T=np.interp(tf,s.index,s.values,left=np.nan,right=np.nan)
df=pd.DataFrame({"epoch":tf.round(1),"cycle_length_filtered_yr":Lf.round(2),"NH_land_11yr_degC":T.round(2)}).dropna()
print(df[df.epoch>1855].to_string(index=False))
for a,b in [(1860,1985),(1860,2025)]:
    x=df[(df.epoch>=a)&(df.epoch<=b)]
    print(f"correlation {a}-{b}: r = {np.corrcoef(x.cycle_length_filtered_yr,x.NH_land_11yr_degC)[0,1]:+.2f} (n = {len(x)})")
x=df[(df.epoch>=1860)&(df.epoch<=1985)]; c=np.polyfit(x.cycle_length_filtered_yr,x.NH_land_11yr_degC,1)
for _,r in df[df.epoch>1985].iterrows():
    print(f"{r.epoch}: cycle length {r.cycle_length_filtered_yr:.2f} yr -> 1860-1985 fit gives {np.polyval(c,r.cycle_length_filtered_yr):+.2f} C; observed {r.NH_land_11yr_degC:+.2f} C")
