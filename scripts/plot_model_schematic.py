#!/usr/bin/env python3
"""Figure 1(b): the model in four steps, drawn from the real 2026 distrito data
for the whole mainland (Physica A revision
1, Reviewer 3: "What are the authors using as parameters for their Ising
model? ... How does [geography] enter?").

  1  units and returns: each distrito's empirical spin sigma_i (side that won it)
  2  couplings: J_ij = shared border length / mean, drawn as edges between
     distrito centres (this is where geography enters, in every run)
  3  field: a per-unit bias h_i, here the GAM canton proxy (+1 inside, -1 outside)
  4  fit and score: the fitted equilibrium (seed-majority sign of the time-
     averaged spin, proxy field, unit weight, T = 1.008); hatched = s_i != sigma_i

Same data as Figure 5 (gam_diagnostics_timeavg_2026.npz) and the same network
as every distrito result. Output: manuscript/figures/model_schematic.png
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
from isingcr.ingestion import load_shapefile  # noqa: E402
from isingcr.ingestion.canton_names import normalize_canton_code, normalize_distrito_code  # noqa: E402
from run_gam_field import GAM_CANTONS, build_graph_and_gam_field  # noqa: E402

P = ROOT / "data" / "processed"
OUT = ROOT / "manuscript" / "figures" / "model_schematic.png"
LEAD, COAL = "#7a1f2b", "#2b5f8a"          # spins, as in Figure 5
GAM_C, PER_C = "#e6a23c", "#f3ead7"        # field, deliberately not the spin colours

J, h_gam, nodes, emp = build_graph_and_gam_field("2026")
nodes = list(nodes)
z = np.load(P / "gam_diagnostics_timeavg_2026.npz", allow_pickle=True)
assert list(z["nodes"]) == nodes, "node order differs between field and time-average files"
S = np.where(z["means_proxy"] >= 0, 1, -1)
fit = np.where(S.sum(0) >= 0, 1, -1)
# the fitted labels are compared with the returns under the global orientation used in the paper
if np.mean(fit == emp) < 0.5:
    fit = -fit

d = load_shapefile(ROOT / "data/raw/boundaries/extracted/cri_admin3.shp", id_col="adm3_name").to_crs(5367)
d["node"] = [normalize_distrito_code(p, c, x) for p, c, x in zip(d["adm1_name"], d["adm2_name"], d["adm3_name"])]
idx = {n: i for i, n in enumerate(nodes)}
d["i"] = d["node"].map(idx)
d["emp"] = d["i"].map(lambda i: emp[int(i)] if i == i else np.nan)
d["fit"] = d["i"].map(lambda i: fit[int(i)] if i == i else np.nan)
d["h"] = d["i"].map(lambda i: h_gam[int(i)] if i == i else np.nan)
c = load_shapefile(ROOT / "data/raw/boundaries/extracted/cri_admin2.shp", id_col="adm2_name").to_crs(5367)
c["code"] = [normalize_canton_code(p, x) for p, x in zip(c["adm1_name"], c["adm2_name"])]
# mainland frame, as in Figure 5 (Isla del Coco is outside it)
ex = d.explode(index_parts=False); ml = ex[ex.geometry.bounds["minx"] > 200000]
minx, miny, maxx, maxy = ml.total_bounds; px, py = (maxx - minx) * 0.01, (maxy - miny) * 0.01
win = (minx - px, miny - py, maxx + px, maxy + py)
gam_outline = c[c["code"].isin(GAM_CANTONS)].dissolve().boundary

pts = d.dropna(subset=["i"]).copy()
pts["xy"] = pts.geometry.representative_point()
xy = {int(r.i): (r.xy.x, r.xy.y) for r in pts.itertuples()}
Jc = J.tocoo()
jmax = Jc.data.max()

plt.rcParams.update({"font.size": 7})
fig, axes = plt.subplots(1, 4, figsize=(7.2, 2.25))
titles = ["1  units and returns: $\\sigma_i$",
          "2  geography: couplings $J_{ij}$",
          "3  field $h_i$ (here GAM, $\\pm1$)",
          "4  fit at $T$, scored on $s_i=\\sigma_i$"]
for k, ax in enumerate(axes):
    ax.set_xlim(win[0], win[2]); ax.set_ylim(win[1], win[3]); ax.set_aspect("equal"); ax.set_axis_off()
    ax.set_title(titles[k], fontsize=7, loc="left", pad=3)
    if k == 0:
        d.plot(ax=ax, color="lightgray", edgecolor="white", linewidth=0.15)
        d[d["emp"] == 1].plot(ax=ax, color=LEAD, edgecolor="white", linewidth=0.15)
        d[d["emp"] == -1].plot(ax=ax, color=COAL, edgecolor="white", linewidth=0.15)
    elif k == 1:
        d.plot(ax=ax, color="white", edgecolor="0.8", linewidth=0.15)
        for i, j, w in zip(Jc.row, Jc.col, Jc.data):
            if i < j and i in xy and j in xy:
                (x1, y1), (x2, y2) = xy[i], xy[j]
                ax.plot([x1, x2], [y1, y2], color="k", lw=0.15 + 1.4 * w / jmax, alpha=0.85,
                        solid_capstyle="round", zorder=2)
        ax.scatter([p[0] for p in xy.values()], [p[1] for p in xy.values()], s=0.6, color="k", zorder=3)
    elif k == 2:
        d.plot(ax=ax, color="lightgray", edgecolor="white", linewidth=0.15)
        d[d["h"] > 0].plot(ax=ax, color=GAM_C, edgecolor="white", linewidth=0.15)
        d[d["h"] < 0].plot(ax=ax, color=PER_C, edgecolor="0.8", linewidth=0.15)
    else:
        d.plot(ax=ax, color="lightgray", edgecolor="white", linewidth=0.15)
        d[d["fit"] == 1].plot(ax=ax, color=LEAD, edgecolor="white", linewidth=0.15)
        d[d["fit"] == -1].plot(ax=ax, color=COAL, edgecolor="white", linewidth=0.15)
        d[(d["fit"].notna()) & (d["fit"] != d["emp"])].plot(ax=ax, facecolor="none", edgecolor="black",
                                                            hatch="//////", linewidth=0.1)
    if k in (0, 2, 3):
        gam_outline.plot(ax=ax, edgecolor="black", linewidth=0.6)

fig.legend(handles=[Patch(facecolor=LEAD, label="spin $+1$ (Pueblo Soberano)"),
                    Patch(facecolor=COAL, label="spin $-1$ (coalition)"),
                    Patch(facecolor=GAM_C, label="$h_i=+1$ (GAM)"),
                    Patch(facecolor=PER_C, edgecolor="0.6", label="$h_i=-1$"),
                    Patch(facecolor="none", edgecolor="black", hatch="//////", label="$s_i\\neq\\sigma_i$")],
           loc="lower center", ncol=5, frameon=False, fontsize=6.5, bbox_to_anchor=(0.5, -0.01),
           handlelength=1.4, columnspacing=1.2)
fig.tight_layout(rect=[0, 0.07, 1, 1], w_pad=0.3)
fig.savefig(OUT, dpi=600)
print("window (EPSG:5367):", [round(v) for v in win])
inwin = d.dropna(subset=["i"]).cx[win[0]:win[2], win[1]:win[3]]
print(f"distritos in window: {len(inwin)}; disagreements shown: {int((inwin['fit'] != inwin['emp']).sum())}")
print("wrote", OUT)
