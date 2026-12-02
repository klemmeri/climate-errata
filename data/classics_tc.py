"""Emanuel (2005) and Webster et al. (2005) re-run on the homogeneous ADT-HURSAT satellite record,
for https://climateerrata.org/classics.html ("Does it still hold?").
Inputs (download first):
  ADT-HURSAT 2025 release, NOAA NCEI accession 0307249 (one netCDF file per storm) -> ./adt/*.nc
  IBTrACS v04r01 "since1980" CSV (NCEI) -> ./ibtracs.since1980.list.v04r01.csv
Three steps, run in order (originally three scripts): 1) ADT fixes to 00/06/12/18 UTC,
2) match to IBTrACS best track at the same times, 3) PDI trends and Cat 4-5 shares.
Paths are hard-coded to /home/claude/tc; edit them to your own folder. Requires numpy, pandas, scipy, netCDF4."""

# ---- step 1 ----
import netCDF4 as nc, numpy as np, pandas as pd, glob, os
rows=[]
for f in sorted(glob.glob('/home/claude/tc/adt/*.nc')):
    sid=os.path.basename(f)[:-3]
    d=nc.Dataset(f)
    try:
        t=pd.to_datetime([a+b for a,b in zip(d['Date'][:],d['Time'][:])],format='%Y%b%d%H%M%S')
    except Exception as e:
        continue
    w=np.ma.filled(d['WindSpeed'][:].astype(float),np.nan); land=np.ma.filled(d['Land'][:],0)
    ok=np.isfinite(w)
    t,w,land=t[ok],w[ok],land[ok]
    if len(t)<2: continue
    o=np.argsort(t.values); t,w,land=t[o],w[o],land[o]
    ts=t.values.astype('datetime64[s]').astype(np.int64)
    g0=pd.Timestamp(t[0]).ceil('6h'); g1=pd.Timestamp(t[-1]).floor('6h')
    if g1<g0: continue
    for g in pd.date_range(g0,g1,freq='6h'):
        s=g.value//10**9
        i=np.searchsorted(ts,s)
        if i<len(ts) and ts[i]==s:
            v=w[i]; L=land[i]
        else:
            if i==0 or i>=len(ts): continue
            a,b=ts[i-1],ts[i]
            if s-a>4.5*3600 or b-s>4.5*3600: continue
            v=w[i-1]+(w[i]-w[i-1])*(s-a)/(b-a); L=land[i-1] if s-a<b-s else land[i]
        rows.append((sid,g,v,L))
df=pd.DataFrame(rows,columns=['SID','time','adt','land'])
df.to_parquet('/home/claude/tc/adt6h.parquet') if False else df.to_csv('/home/claude/tc/adt6h.csv',index=False)
print(len(df), df.SID.nunique())

# ---- step 2 ----
import pandas as pd, numpy as np
ib=pd.read_csv('/home/claude/tc/ibtracs.since1980.list.v04r01.csv',skiprows=[1],usecols=['SID','SEASON','BASIN','ISO_TIME','NATURE','TRACK_TYPE','DIST2LAND','USA_WIND','WMO_WIND','WMO_AGENCY'],keep_default_na=False,na_values=[' ',''],low_memory=False)
ib['time']=pd.to_datetime(ib.ISO_TIME)
ib=ib[ib.time.dt.hour.isin([0,6,12,18])&(ib.time.dt.minute==0)&(ib.TRACK_TYPE=='main')]
for c in ['USA_WIND','WMO_WIND','DIST2LAND']: ib[c]=pd.to_numeric(ib[c],errors='coerce')
first=ib.groupby('SID').BASIN.first().rename('basin0')
ad=pd.read_csv('/home/claude/tc/adt6h.csv',parse_dates=['time'])
m=ad.merge(ib[['SID','time','BASIN','NATURE','DIST2LAND','USA_WIND','WMO_WIND','SEASON']],on=['SID','time'],how='left')
m=m.merge(first,left_on='SID',right_index=True,how='left')
print('ADT fixes',len(ad),'matched to IBTrACS',m.BASIN.notna().sum(),'storms with basin',m.dropna(subset=['basin0']).SID.nunique())
m.to_csv('/home/claude/tc/merged.csv',index=False)
ib.to_csv('/home/claude/tc/ib6h.csv',index=False)

# ---- step 3 ----
import pandas as pd, numpy as np
m=pd.read_csv('/home/claude/tc/merged.csv',parse_dates=['time'],keep_default_na=False,na_values=[''])
for c in ['adt','USA_WIND','WMO_WIND','SEASON','land']: m[c]=pd.to_numeric(m[c],errors='coerce')
m['basin0']=m['basin0'].replace('',np.nan)
m=m.dropna(subset=['basin0'])
m['SEASON']=m.groupby('SID').SEASON.transform(lambda s: s.ffill().bfill()); m=m.dropna(subset=['SEASON']); m['yr']=m.SEASON.astype(int)
m=m[(m.yr>=1982)&(m.yr<=2024)]
bmap={'NA':'NA','EP':'EP','WP':'WP','NI':'NI','SI':'SH','SP':'SH','SA':'SH'}
m['B']=m.basin0.map(bmap)
water=m.land==2
kt=0.514444
def pdi(v): v=np.where(v>=34,v,0.0); return (v*kt)**3*21600/1e11
m['pA']=np.where(water,pdi(m.adt.fillna(0)),0)
m['pB']=np.where(water&m.USA_WIND.notna()&m.adt.notna(),pdi(m.USA_WIND.fillna(0)),0)
Y=np.arange(1982,2025)
def series(col,b=None):
    s=m if b is None else m[m.B==b]
    return s.groupby('yr')[col].sum().reindex(Y,fill_value=0).values
def trend(y):
    x=Y; A=np.vstack([x,np.ones_like(x)]).T
    def tr(sel):
        c=np.polyfit(x[sel],y[sel],1); return 100*10*c[0]/y[sel].mean()
    s1=(Y<=2004); s2=np.ones_like(Y,bool)
    # lag1-adjusted t
    def pval(sel):
        xx,yy=x[sel],y[sel]; c=np.polyfit(xx,yy,1); r=yy-np.polyval(c,xx); n=len(xx)
        r1=np.corrcoef(r[:-1],r[1:])[0,1]; ne=n*(1-r1)/(1+r1) if r1>0 else n
        se=np.sqrt((r**2).sum()/(n-2)/((xx-xx.mean())**2).sum()); t=c[0]/se*np.sqrt(max(ne-2,1)/(n-2))
        from scipy import stats; return 2*stats.t.sf(abs(t),max(ne-2,1))
    return tr(s1),pval(s1),tr(s2),pval(s2), y[(Y>=1995)&(Y<=2004)].mean()/y[(Y>=1982)&(Y<=1994)].mean(), y[(Y>=2005)].mean()/y[(Y<=2004)].mean()
print('PDI trends, %/decade (p, lag-1 adjusted); ratios 1995-04/1982-94 and 2005-24/1982-04')
for b in ['NA','WP','EP','NI','SH',None]:
    for col,nm in [('pA','ADT'),('pB','BestTrk(same fixes)')]:
        a=trend(series(col,b))
        print(f"{(b or 'GLOBAL'):6s} {nm:20s} 82-04 {a[0]:+6.1f} (p={a[1]:.2f})  82-24 {a[2]:+6.1f} (p={a[3]:.2f})  95-04/82-94 {a[4]:.2f}  05-24/82-04 {a[5]:.2f}")
# Webster: storm LMI over water
st=m[water].groupby(['SID','B','yr']).agg(adt=('adt','max'),bt=('USA_WIND','max')).reset_index()
st['pent']=(st.yr-1980)//5*5+1980
print('\nCat4-5 (>=113 kt) number and share of hurricanes (>=64 kt), by pentad, global (ADT | best track, same storms, over water)')
for p,g in st.groupby('pent'):
    a4=(g.adt>=113).sum(); ah=(g.adt>=64).sum(); b4=(g.bt>=113).sum(); bh=(g.bt>=64).sum()
    print(f"{p}-{p+4}: ADT {a4:3d}/{ah:3d} = {a4/ah:.2f} | BT {b4:3d}/{bh:3d} = {b4/bh:.2f}  (years {g.yr.nunique()})")
print('\nBy basin, 1982-94 vs 1995-04 vs 2005-24 share of hurricanes reaching cat4-5')
for b,g in st.groupby('B'):
    out=[]
    for lo,hi in [(1982,1994),(1995,2004),(2005,2024)]:
        h=g[(g.yr>=lo)&(g.yr<=hi)]
        out.append(f"ADT {(h.adt>=113).sum()/(h.adt>=64).sum():.2f} BT {(h.bt>=113).sum()/(h.bt>=64).sum():.2f}")
    print(b,' | '.join(out))
np.save('/home/claude/tc/series.npy',{b:(series('pA',b),series('pB',b)) for b in ['NA','WP','EP','NI','SH',None]},allow_pickle=True)
