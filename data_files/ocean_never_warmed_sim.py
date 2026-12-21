"""An ocean that never warmed: false trends in pure noise.

Makes ocean_never_warmed.png and prints the numbers quoted on the page
https://climateerrata.org/ocean-never-warmed.html

Needs numpy, scipy and matplotlib. Run time is about two minutes.

Each "ocean" is 40 years of random numbers on a 100 x 100 grid. No ocean has a
trend. At every grid point we fit a straight line and test its slope at the 5%
level, which is what many maps in the literature do.

Usage:  python3 ocean_never_warmed_sim.py [output_folder]
"""
import sys
import numpy as np
from scipy import ndimage, stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

N, T = 100, 40          # grid is N x N, T years
SIGMA = 3               # smoothing length of the spatially smooth noise, in grid points
R = 1000                # random oceans in each comparison
ALPHA = 0.05            # level of the test at each point
Q_FDR = 0.10            # false-discovery rate (twice ALPHA, following Wilks 2016)
SEED_SMOOTH = 5000      # smooth oceans use seeds 5000 to 5999
SEED_WHITE = 9000       # uncorrelated oceans use seeds 9000 to 9999

x = np.arange(T) - (T - 1) / 2
Sxx = (x ** 2).sum()


def field(seed, sigma):
    """40 years of random numbers with mean 0 and standard deviation 1, no trend.

    sigma = 0 gives independent noise at every point. sigma > 0 smooths each year
    in space with a Gaussian filter (wrapping at the edges), then rescales to a
    standard deviation of 1, so nearby points move together.
    """
    rng = np.random.default_rng(seed)
    y = rng.standard_normal((T, N, N))
    if sigma > 0:
        y = ndimage.gaussian_filter(y, sigma=(0, sigma, sigma), mode="wrap")
        y = y / y.std()
    return y


def analyse(y):
    """Least-squares trend and its p-value at every point; counts of dotted points."""
    slope = np.tensordot(x, y, axes=(0, 0)) / Sxx
    resid = y - y.mean(axis=0) - slope * x[:, None, None]
    se = np.sqrt((resid ** 2).sum(axis=0) / (T - 2) / Sxx)
    p = 2 * stats.t.sf(np.abs(slope / se), T - 2)
    sig = p < ALPHA
    # largest connected patch of dotted points with the same sign of trend
    big = 0
    for s in (sig & (slope > 0), sig & (slope < 0)):
        lab, n = ndimage.label(s)
        if n:
            big = max(big, int(np.bincount(lab.ravel())[1:].max()))
    # Benjamini-Hochberg false-discovery control on all N*N p-values
    ps = np.sort(p.ravel())
    ok = np.nonzero(ps <= Q_FDR * np.arange(1, ps.size + 1) / ps.size)[0]
    fdr = p <= ps[ok[-1]] if ok.size else np.zeros_like(sig)
    return slope, p, sig, big, fdr


def many(sigma, seed0):
    nsig, big, nfdr = [], [], []
    for i in range(R):
        _, _, s, b, f = analyse(field(seed0 + i, sigma))
        nsig.append(int(s.sum())); big.append(b); nfdr.append(int(f.sum()))
    return np.array(nsig), np.array(big), np.array(nfdr)


def describe(name, nsig, big, nfdr):
    print(f"{name} ({R} oceans)")
    print(f"  dotted points: mean {nsig.mean():.0f}, median {np.median(nsig):.0f}, "
          f"5th-95th percentile {np.percentile(nsig, 5):.0f}-{np.percentile(nsig, 95):.0f}, max {nsig.max()}")
    print(f"  largest same-sign patch: median {np.median(big):.0f}, 95th percentile "
          f"{np.percentile(big, 95):.0f}, max {big.max()}; oceans with a patch of 20 or more: "
          f"{(big >= 20).sum()} of {R}")
    print(f"  false-discovery control kept any point in {(nfdr > 0).sum()} of {R} oceans "
          f"({100 * (nfdr > 0).mean():.1f}%)")


def main(outdir=".", close=True):
    w_nsig, w_big, w_fdr = many(0, SEED_WHITE)
    s_nsig, s_big, s_fdr = many(SIGMA, SEED_SMOOTH)
    describe("Uncorrelated noise", w_nsig, w_big, w_fdr)
    describe(f"Spatially smooth noise, sigma = {SIGMA} grid points", s_nsig, s_big, s_fdr)

    # The ocean drawn on the page: the first smooth ocean whose largest patch is
    # within 10 points of the median over all 1000, so it is typical, not a worst case.
    med = np.median(s_big)
    pick = int(np.nonzero(np.abs(s_big - med) <= 10)[0][0])
    seed = SEED_SMOOTH + pick
    y1 = field(seed, SIGMA)
    slope, p, sig, big, fdr = analyse(y1)
    trend = slope * 10                                    # per decade
    white1 = field(SEED_WHITE, 0)[0]                      # first year of an uncorrelated ocean
    rank = 100 * (s_nsig < sig.sum()).mean()
    p95 = float(np.percentile(s_nsig, 95))
    print(f"Ocean drawn: seed {seed}; {int(sig.sum())} dotted points, largest same-sign patch {big}, "
          f"{int(fdr.sum())} kept by false-discovery control; largest trend {np.abs(trend).max():.3f} "
          f"standard deviations per decade; its count is at the {rank:.1f}th percentile of the "
          f"{R} smooth oceans (95th percentile = {p95:.0f})")
    print(f"Uncorrelated ocean shown in panel a: seed {SEED_WHITE}; "
          f"{int(w_nsig[0])} dotted points, largest same-sign patch {int(w_big[0])}")

    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 9,
                         "xtick.labelsize": 7, "ytick.labelsize": 7, "savefig.dpi": 300,
                         "axes.spines.top": True, "axes.spines.right": True})
    FW, FH = 6.9, 6.6
    fig = plt.figure(figsize=(FW, FH))
    box = lambda a, b, c, d: fig.add_axes([a / FW, b / FH, c / FW, d / FH])
    S = 1.7
    cols = [0.5, 2.75, 5.0]
    r1, r2 = 4.5, 1.5
    axs = [box(cols[0], r1, S, S), box(cols[1], r1, S, S), box(cols[2], r1, S, S),
           box(cols[0], r2, S, S), box(cols[1], r2, S, S), box(cols[2], r2, S, S)]
    vf, vt = 3.0, 0.45
    ext = dict(origin="lower", interpolation="nearest")
    imf = axs[0].imshow(white1, cmap="RdBu_r", vmin=-vf, vmax=vf, **ext)
    axs[1].imshow(y1[0], cmap="RdBu_r", vmin=-vf, vmax=vf, **ext)
    imt = axs[2].imshow(trend, cmap="RdBu_r", vmin=-vt, vmax=vt, **ext)
    axs[3].imshow(trend, cmap="RdBu_r", vmin=-vt, vmax=vt, **ext)
    yy, xx = np.nonzero(sig)
    axs[3].scatter(xx, yy, s=3.5, c="k", marker=".", linewidths=0)
    axs[4].imshow(trend, cmap="RdBu_r", vmin=-vt, vmax=vt, **ext)
    yy, xx = np.nonzero(fdr)
    axs[4].scatter(xx, yy, s=6, c="k", marker=".", linewidths=0)
    for a in axs[:5]:
        a.set_xticks([]); a.set_yticks([])
    titles = ["Uncorrelated noise", "Spatially smooth noise", "Fitted 40-year trend",
              "Dots: p < 0.05", "False-discovery control", "Dotted points, 1000 oceans"]
    for a, t, l in zip(axs, titles, "abcdef"):
        a.set_title(t, loc="left")
        a.text(-0.18, 1.02, l, transform=a.transAxes, fontsize=10, fontweight="bold",
               va="bottom", ha="right")
    box_kw = dict(fc="white", ec="none", alpha=0.85, pad=1.5)
    axs[3].text(0.04, 0.04, f"{int(sig.sum())} dotted points\nlargest region {big}",
                transform=axs[3].transAxes, va="bottom", ha="left", bbox=box_kw)
    axs[4].text(0.04, 0.04, f"{int(fdr.sum())} points kept", transform=axs[4].transAxes,
                va="bottom", ha="left", bbox=box_kw)
    ax = axs[5]
    ax.hist(s_nsig, bins=30, color="#9a9a9a", edgecolor="white")
    ax.set_xlim(150, 1150)
    ax.set_ylim(0, ax.get_ylim()[1] * 1.45)
    ymax = ax.get_ylim()[1]
    ax.axvline(p95, color="k", ls="--", lw=1)
    ax.axvline(int(sig.sum()), color="#c4301f", lw=1.8)
    ax.text(p95 + 15, ymax * 0.97, "95th pct.\nof random\noceans", va="top", ha="left")
    ax.text(int(sig.sum()) - 15, ymax * 0.97, "this\nocean", va="top", ha="right", color="#9c2416")
    ax.set_xlabel("Points with p < 0.05")
    ax.set_ylabel("Random oceans")
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    cb1 = fig.colorbar(imf, cax=box(0.9, 3.85, 3.1, 0.14), orientation="horizontal")
    cb1.set_label("Anomaly (standard deviations), panels a and b")
    cb2 = fig.colorbar(imt, cax=box(0.9, 0.8, 3.1, 0.14), orientation="horizontal")
    cb2.set_label("Trend (standard deviations per decade), panels c to e")
    out = f"{outdir}/ocean_never_warmed.png"
    fig.savefig(out, bbox_inches="tight")
    print("saved", out)
    if close:
        plt.close(fig)
        return None
    return fig


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
