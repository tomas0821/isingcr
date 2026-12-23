#!/usr/bin/env python3
"""Figure: best-fit alignment vs. field weight lambda for the GAM field
(run_gam_lambda_scan.py, 2026) and the circular own-margin field
(run_3d_scan.py --lambda_pol extension, scan_3d_polext_pol{0..8}_soc0.npz,
2026), on the same axes, with each field's structural ceiling as a dashed
line. This is the paper's "genuine field vs. label leak" argument in one
picture: GAM peaks at finite lambda* ~ 1.5 and sits on its 80.9% ceiling;
the own-margin field climbs monotonically toward its 99.8% ceiling.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from run_gam_field import build_graph_and_gam_field  # noqa: E402

P = ROOT / "data" / "processed"
OUT = ROOT / "manuscript" / "figures" / "gam_lambda_scan.png"

# GAM scan
gam = []
for i in range(9):
    r = np.load(P / f"gam_lambda_scan_2026_lam{i}.npz", allow_pickle=True)["results"][0]
    gam.append((r["lambda_soc"], r["best_accuracy"], r["best_accuracy_std"]))
gam.sort()
# lambda=0 point = geography-only baseline (same run family as the own-margin extension)
base = np.load(P / "scan_3d_polext_pol0_soc0.npz", allow_pickle=True)["results"][0]


# own-margin extension
own = []
for i in range(9):
    r = np.load(P / f"scan_3d_polext_pol{i}_soc0.npz", allow_pickle=True)["results"][0]
    own.append((r["lambda_pol"], r["best_accuracy"], 0.0))
own.sort()
own = [o for o in own if o[0] > 0]  # log axis: the lambda=0 point is the geography-only line

# IDS composite scan (run_3d_scan.py, lambda_pol=0), 2026
ids = []
for i in range(5):
    r = np.load(P / f"scan_3d_pol0_soc{i}.npz", allow_pickle=True)["results"][0]
    if r["lambda_soc"] > 0:
        ids.append((r["lambda_soc"], r["best_accuracy"]))
ids.sort()

# political-continuity (2022 runoff margin) field scan, if present
pol = []
for f in sorted(P.glob("prior_lambda_scan_2026_lam*.npz")):
    r = np.load(f, allow_pickle=True)["results"][0]
    pol.append((r["lambda_soc"], r["best_accuracy"], r["best_accuracy_std"]))
pol.sort()
if pol:
    pass

# ceilings
J, h_gam, nodes, emp = build_graph_and_gam_field("2026")
gam_ceiling = max(np.mean(np.sign(h_gam) == emp), np.mean(np.sign(h_gam) == -emp))
own_ceiling = 0.998  # sign(h_own) == label on 487/488 nodes by construction (main text)

gl, ga, gs = np.array(gam).T
ol, oa, _ = np.array(own).T
print("GAM ceiling:", gam_ceiling, "lambda*:", gl[np.argmax(ga)], "peak:", ga.max())

# Single-column size (Physica A revision 1, Reviewer 2: "slightly reducing the size of Fig. 6"):
# drawn at the printed width of one 5p column (252 pt = 3.5 in) so fonts print at their set size.
plt.rcParams.update({"font.size": 7, "axes.labelsize": 7.5, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 6.3})
fig, ax = plt.subplots(figsize=(3.5, 3.0))
ax.errorbar(gl, 100 * ga, yerr=100 * gs, fmt="o-", color="tab:red", capsize=2, ms=3.5, lw=1.1,
            elinewidth=0.8, label="GAM, capital region ($h_i=\\pm1$)")
ax.plot(ol, 100 * oa, "s--", color="tab:gray", ms=3.5, lw=1.1, label="own margin (circular)")
if ids:
    il, ia = np.array(ids).T
    ax.plot(il, 100 * ia, "D-", color="tab:green", ms=3, lw=1.1, label="development index (IDS)")
if pol:
    pl, pa, ps = np.array(pol).T
    ax.errorbar(pl, 100 * pa, yerr=100 * ps, fmt="^-", color="tab:blue", capsize=2, ms=3.5, lw=1.1,
                elinewidth=0.8, label="political continuity (2022 runoff)")
    print("political: lambda*:", pl[np.argmax(pa)], "peak:", pa.max())
xmax = (max(p[0] for p in pol) * 1.3) if pol else 9
ax.axhline(100 * gam_ceiling, color="tab:red", ls=":", lw=0.9)
ax.text(0.215, 100 * gam_ceiling + 0.5, "GAM ceiling", color="tab:red",
        fontsize=6.3, ha="left", va="bottom")
ax.axhline(100 * own_ceiling, color="tab:gray", ls=":", lw=0.9)
ax.text(0.215, 100 * own_ceiling - 0.6, "own-margin ceiling", color="tab:gray",
        fontsize=6.3, ha="left", va="top", zorder=5,
        bbox=dict(facecolor="white", edgecolor="none", pad=0.4))
ax.axhline(100 * base["best_accuracy"], color="k", ls="-.", lw=0.7)
ax.text(xmax / 1.08, 100 * base["best_accuracy"] - 0.6, "geography only ($\\lambda=0$)",
        fontsize=6.3, ha="right", va="top")
ax.axvline(gl[np.argmax(ga)], color="tab:red", lw=0.6, alpha=0.4)
ax.text(gl[np.argmax(ga)] * 1.06, 62.8, r"$\lambda^{*}$", color="tab:red", fontsize=7.5, va="bottom")
ax.set_xlabel(r"field weight $\lambda$ (units of mean $J_{ij}$, log scale)")
ax.set_ylabel("best-fit alignment with 2026 map (%)")
ax.set_xscale("log"); ax.set_xlim(0.2, xmax)
ax.set_ylim(62, 101)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False,
          handlelength=2.0, columnspacing=1.0, labelspacing=0.3, borderaxespad=0.2)
ax.grid(alpha=0.25, lw=0.5)
fig.tight_layout()
fig.savefig(OUT, dpi=600)
print("wrote", OUT)
