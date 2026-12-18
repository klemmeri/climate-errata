"""
Climate Errata check of Chen et al. 2024, J. Climate 37:5483 (doi 10.1175/JCLI-D-23-0733.1),
"Interdecadal Variation in the Impact of Arctic Sea Ice on ENSO".

What it does
1. Builds the winter sea-ice index (D(-1)JF(0) mean sea-ice concentration, 70-80N, 10W-60E,
   cos-latitude weighted) from HadISST1 and the following-winter Nino-3.4 index (D(0)JF(1),
   5S-5N, 170W-120W) from ERSSTv5, for 1958-2022 (65 winters).
2. Applies a 2-9-year Lanczos high-pass filter (cutoff 9 yr, 9 weights each side, reflect padding).
3. Computes the full-period correlation, 15-, 17- and 19-year running correlations, the
   correlations in the paper's high (1958-88 + 2009-22) and low (1989-2008) periods, and a
   Fisher z test of their difference.
4. Runs a null with a CONSTANT true correlation (white noise through the same filter) and asks
   how often (a) the range of the 17-year running correlation and (b) the best contrast between a
   contiguous 20-year inner segment and the rest are at least as large as observed.

Data (public): HadISST1 sea ice, Met Office Hadley Centre
  https://www.metoffice.gov.uk/hadobs/hadisst/data/HadISST_ice.nc.gz
ERSSTv5, NOAA PSL THREDDS (OPeNDAP)
  https://psl.noaa.gov/thredds/dodsC/Datasets/noaa.ersst.v5/sst.mnmean.nc

Needs numpy, xarray, netCDF4. Rebuilt 17 Dec 2026 from the 11 Dec 2026 working notes; the
original scratch scripts were not kept. Our index is not an exact match to the paper's
(our full-period r is lower than their 0.52), so the null is run both at our r and at 0.52.
"""
import gzip, os, shutil, urllib.request
import numpy as np
import xarray as xr

YEARS = np.arange(1958, 2023)          # winter labelled by its January (year 0)
HCP = (YEARS <= 1988) | (YEARS >= 2009)
LCP = ~HCP
NRUN = 4000
SEED = 20261211


def get_hadisst_ice(path="HadISST_ice.nc"):
    if not os.path.exists(path):
        gz = path + ".gz"
        urllib.request.urlretrieve(
            "https://www.metoffice.gov.uk/hadobs/hadisst/data/HadISST_ice.nc.gz", gz)
        with gzip.open(gz, "rb") as f, open(path, "wb") as g:
            shutil.copyfileobj(f, g)
        os.remove(gz)
    return xr.open_dataset(path)["sic"]


def djf(da, first_dec_year, last_dec_year):
    """Mean of Dec(y), Jan(y+1), Feb(y+1) for y in first..last; returns array indexed by y+1."""
    out = []
    for y in range(first_dec_year, last_dec_year + 1):
        sel = da.sel(time=slice(f"{y}-12-01", f"{y + 1}-02-28T23:59"))
        assert sel.sizes["time"] == 3, (y, sel.sizes["time"])
        out.append(float(sel.mean("time")))
    return np.array(out)


def box_mean(da, lat0, lat1, lon0, lon1):
    lat = da["latitude"] if "latitude" in da.coords else da["lat"]
    lon = da["longitude"] if "longitude" in da.coords else da["lon"]
    m = (lat >= lat0) & (lat <= lat1) & (lon >= lon0) & (lon <= lon1)
    w = np.cos(np.deg2rad(lat)) * xr.ones_like(lon)
    sub = da.where(m)
    return (sub * w).sum(sub.dims[1:]) / (w.where(m & sub.notnull())).sum(sub.dims[1:])


def lanczos_highpass(x, cutoff=9.0, n=9):
    fc = 1.0 / cutoff
    k = np.arange(-n, n + 1)
    w = np.where(k == 0, 2 * fc, np.sin(2 * np.pi * fc * k) / (np.pi * np.where(k == 0, 1, k)))
    w = w * np.sinc(k / n)
    w = w / w.sum()
    xp = np.pad(x, n, mode="reflect")
    low = np.convolve(xp, w, mode="valid")
    return x - low


def lanczos_highpass_rows(X, cutoff=9.0, n=9):
    fc = 1.0 / cutoff
    k = np.arange(-n, n + 1)
    w = np.where(k == 0, 2 * fc, np.sin(2 * np.pi * fc * k) / (np.pi * np.where(k == 0, 1, k)))
    w = w * np.sinc(k / n)
    w = w / w.sum()
    Xp = np.pad(X, ((0, 0), (n, n)), mode="reflect")
    low = np.stack([Xp[:, i:i + X.shape[1]] for i in range(2 * n + 1)], 0)
    low = np.tensordot(w, low, axes=(0, 0))
    return X - low


def corr(a, b):
    return float(np.corrcoef(a, b)[0, 1])


def running_corr(a, b, win):
    return np.array([corr(a[i:i + win], b[i:i + win]) for i in range(len(a) - win + 1)])


def rows_corr(A, B):
    A = A - A.mean(1, keepdims=True); B = B - B.mean(1, keepdims=True)
    return (A * B).sum(1) / np.sqrt((A * A).sum(1) * (B * B).sum(1))


def running_range_rows(A, B, win):
    rs = np.stack([rows_corr(A[:, i:i + win], B[:, i:i + win]) for i in range(A.shape[1] - win + 1)], 1)
    return rs.max(1) - rs.min(1)


def best_contrast_rows(A, B, seg=20, margin=5):
    n = A.shape[1]
    best = np.full(A.shape[0], -np.inf)
    for s in range(margin, n - seg - margin + 1):
        inside = np.zeros(n, bool); inside[s:s + seg] = True
        d = rows_corr(A[:, ~inside], B[:, ~inside]) - rows_corr(A[:, inside], B[:, inside])
        best = np.maximum(best, d)
    return best


def null(rho, n=65, pad=10, nrun=NRUN, seed=SEED):
    rng = np.random.default_rng(seed)
    a = rng.standard_normal((nrun, n + 2 * pad))
    b = rho * a + np.sqrt(1 - rho ** 2) * rng.standard_normal((nrun, n + 2 * pad))
    a = lanczos_highpass_rows(a)[:, pad:-pad]
    b = lanczos_highpass_rows(b)[:, pad:-pad]
    return a, b


def main():
    sic = get_hadisst_ice()
    sic = sic.where(sic >= 0)                      # drop land/missing codes if any
    sic_box = box_mean(sic, 70, 80, -10, 60)
    ice = djf(sic_box, YEARS[0] - 1, YEARS[-1] - 1)          # D(-1)JF(0)

    sst = xr.open_dataset("https://psl.noaa.gov/thredds/dodsC/Datasets/noaa.ersst.v5/sst.mnmean.nc")["sst"]
    sst = sst.sel(lat=slice(5, -5) if sst.lat[0] > sst.lat[-1] else slice(-5, 5),
                  lon=slice(190, 240), time=slice("1958-12-01", "2023-03-01")).load()
    nino = djf(box_mean(sst, -5, 5, 190, 240), YEARS[0], YEARS[-1])   # D(0)JF(1)

    fi, fn = lanczos_highpass(ice), lanczos_highpass(nino)
    r_full = corr(fi, fn)
    print(f"Full-period r (2-9 yr filtered, 1958-2022): {r_full:.3f}   [paper 0.52]")
    print(f"Unfiltered r: {corr(ice, nino):.3f}")
    for win in (15, 17, 19):
        rc = running_corr(fi, fn, win)
        c = YEARS[win // 2: len(YEARS) - win // 2]
        print(f"{win}-yr running r: max {rc.max():.2f} (centred {c[rc.argmax()]}), "
              f"min {rc.min():.2f} (centred {c[rc.argmin()]}), range {rc.max() - rc.min():.3f}")
    r_h, r_l = corr(fi[HCP], fn[HCP]), corr(fi[LCP], fn[LCP])
    nh, nl = HCP.sum(), LCP.sum()
    z = (np.arctanh(r_h) - np.arctanh(r_l)) / np.sqrt(1 / (nh - 3) + 1 / (nl - 3))
    from math import erfc, sqrt
    print(f"HCP r = {r_h:.2f} (n={nh}) [paper 0.67]; LCP r = {r_l:.2f} (n={nl}) [paper 0.23]")
    print(f"Fisher z, periods taken as fixed: z = {z:.2f}, two-sided p = {erfc(abs(z) / sqrt(2)):.3f}")
    zp = (np.arctanh(0.67) - np.arctanh(0.23)) / np.sqrt(1 / 42 + 1 / 17)
    print(f"  same test with the paper's own r values: z = {zp:.2f}, p = {erfc(abs(zp) / sqrt(2)):.3f}")

    obs_range = running_range_rows(fi[None], fn[None], 17)[0]
    obs_contrast = best_contrast_rows(fi[None], fn[None])[0]
    print(f"Observed: 17-yr running-r range {obs_range:.3f}; best 20-yr segment contrast {obs_contrast:.3f}")
    for rho in (round(r_full, 3), 0.52):
        a, b = null(rho)
        p_range = np.mean(running_range_rows(a, b, 17) >= obs_range)
        p_con = np.mean(best_contrast_rows(a, b) >= obs_contrast)
        print(f"Null with constant rho = {rho}: P(range >= observed) = {p_range:.2f}; "
              f"P(contrast >= observed) = {p_con:.2f}   ({NRUN} runs)")


if __name__ == "__main__":
    main()
