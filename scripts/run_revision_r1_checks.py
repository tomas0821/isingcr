"""Physica A revision round 1 (PHYSA-264357): numbers asked for by Reviewer 3.

Reviewer 3 asked whether the sample is statistically valid and what other
elections say. This script computes, without changing any reported result:

1. Canton level, winner-vs-runner-up, all three elections: the geography-only
   arm (h = 0) next to the geography-plus-margin arm of Table 1, under Table 1's
   own protocol (24 temperatures on [0.05, 3.5], 500+500 sweeps, 8 seeds,
   seed 7), plus the paired spatial-block test between the arms at province
   blocks (7 blocks), as in Section 4.1.
2. Distrito level, 2022 runoff (N = 483): the paired spatial-block test at
   canton blocks between geography-only (T = 3.563) and own margin at unit
   weight (T = 3.084), the best-of-grid temperatures of the existing 3-D scan
   (data/processed/scan_3d_2022_pol{0,2}_soc0.npz), 16 independent seed pairs,
   20,000+20,000 sweeps.
3. Spatial dependence at distrito level: Moran's I of the binarized map (999
   permutations) for 2026 (coalition split) and 2022 (runoff), and the
   design effect of clustering distritos by canton, n_eff = N / deff,
   deff = 1 + (m0 - 1) * ICC, with the one-way ANOVA ICC and m0 the
   unequal-cluster-size mean.
4. Field magnitude: standard deviation of the own-margin field h at canton
   and distrito level, 2022 runoff against 2026 (both binarizations).
5. (--wvr2026-distrito) Distrito level, 2026, winner-vs-runner-up: the best-T
   chains of the original scan (distrito_ablation_wvru.npz; 32 temperatures on
   [0.05, 3.5], 20,000+20,000 sweeps, 16 seeds, seed 7) regenerated seed for
   seed, with McNemar against the majority baseline, the paired block test at
   canton blocks, Moran's I and the design effect of that map.
6. (--exact2022-distrito) Distrito level, 2022 runoff: the 3-D scan's own
   best-T chains regenerated seed for seed (seed 7 + 10,000 k + i_best), so
   the table row carries that scan's means, seed spread, McNemar count and
   paired block test on the same chains.

Usage: python scripts/run_revision_r1_checks.py                       (items 1-4)
       python scripts/run_revision_r1_checks.py --wvr2026-distrito   (item 5)
       python scripts/run_revision_r1_checks.py --exact2022-distrito (item 6)
ISINGCR_NJOBS sets the number of worker processes (default 12).
Output: data/processed/revision_r1_checks.npz (items 5-6 are added to it) and
a printed summary.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sp

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from isingcr.simulation.monte_carlo import pooled_temperature_scan  # noqa: E402
from isingcr.simulation.observables import (  # noqa: E402
    alignment_fraction,
    mcnemar_seed_summary,
    spatial_block_permutation_test_paired,
    symmetric_alignment_fraction,
)
from isingcr.utils.graph_arrays import graph_to_arrays  # noqa: E402
from isingcr.utils.spatial_stats import morans_i_test  # noqa: E402
from run_direct_paired_test import best_t_final_spins_aligned, canton_blocks  # noqa: E402

NET = ROOT / "processed_networks"
OUT = ROOT / "data" / "processed" / "revision_r1_checks.npz"

CANTON_T = np.linspace(0.05, 3.5, 24)
CANTON_EQ, CANTON_SW, CANTON_SEEDS, SEED = 500, 500, 8, 7
DISTRITO_EQ, DISTRITO_SW, DISTRITO_SEEDS = 20000, 20000, 16
T_2022_H0, T_2022_MARGIN = 3.5629032258064517, 3.0838709677419356
N_PERM, N_JOBS = 999, int(os.environ.get("ISINGCR_NJOBS", 12))


def load_net(path):
    d = np.load(path, allow_pickle=True)
    J = sp.csr_matrix((d["J_data"], (d["J_row"], d["J_col"])), shape=tuple(d["J_shape"]))
    return J, d["h"], d["spin_empirical"], list(d["nodes"])


def province_blocks(nodes):
    return np.array([n.split("|")[0] for n in nodes])


def aligned(spins, empirical):
    return [s if alignment_fraction(s, empirical) >= 0.5 else -s for s in spins]


def paired_block(spins_a, spins_b, empirical, blocks):
    ps = [spatial_block_permutation_test_paired(a, b, empirical, blocks, n_permutations=N_PERM,
                                                 rng=np.random.default_rng(i))["p_value"]
          for i, (a, b) in enumerate(zip(spins_a, spins_b))]
    return float(np.median(ps)), int(np.sum(np.array(ps) < 0.05)), np.array(ps)


def canton_arm(J, h, empirical):
    pooled = pooled_temperature_scan(J, h, CANTON_T, n_seeds=CANTON_SEEDS, n_equil=CANTON_EQ,
                                      n_sweeps=CANTON_SW, dynamics="glauber", seed=SEED,
                                      n_jobs=N_JOBS)
    per_seed = [[symmetric_alignment_fraction(s, empirical) for s in p["final_spins_per_seed"]]
                for p in pooled]
    mean = np.array([np.mean(a) for a in per_seed])
    i = int(np.argmax(mean))
    majority = 1 if np.mean(empirical == 1) >= 0.5 else -1
    mc = mcnemar_seed_summary(pooled[i]["final_spins_per_seed"], empirical, majority)
    return {"best_T": float(CANTON_T[i]), "best": float(mean[i]), "sd": float(np.std(per_seed[i])),
            "mcnemar_median_p": float(mc["median_exact_pvalue"]),
            "spins": aligned(pooled[i]["final_spins_per_seed"], empirical)}


def icc_design_effect(values, blocks):
    labels, idx = np.unique(blocks, return_inverse=True)
    k, n = len(labels), len(values)
    sizes = np.bincount(idx)
    grand = values.mean()
    means = np.bincount(idx, weights=values) / sizes
    ssb = np.sum(sizes * (means - grand) ** 2)
    ssw = np.sum((values - means[idx]) ** 2)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    m0 = (n - np.sum(sizes ** 2) / n) / (k - 1)
    icc = (msb - msw) / (msb + (m0 - 1) * msw)
    deff = 1 + (m0 - 1) * icc
    return {"icc": float(icc), "m0": float(m0), "deff": float(deff), "n_eff": float(n / deff),
            "n_blocks": int(k)}


def main():
    out = {}
    rng = np.random.default_rng(20261222)

    print("== 1. Canton level, winner-vs-runner-up, Table 1 protocol ==")
    for year in ("2018", "2022", "2026"):
        J, h, emp, nodes = load_net(NET / f"historical_{year}_canton.npz")
        base = max(np.mean(emp == 1), np.mean(emp == -1))
        a0 = canton_arm(J, np.zeros_like(h), emp)
        a1 = canton_arm(J, h, emp)
        med, nsig, _ = paired_block(a1["spins"], a0["spins"], emp, province_blocks(nodes))
        mor = morans_i_test(J, emp.astype(float), n_permutations=N_PERM, rng=rng)
        print(f"{year}: N={len(emp)} baseline={base:.3f}  h=0 {a0['best']:.3f}+-{a0['sd']:.3f} "
              f"(T={a0['best_T']:.2f}, McNemar p={a0['mcnemar_median_p']:.2f})  margin "
              f"{a1['best']:.3f}+-{a1['sd']:.3f} (T={a1['best_T']:.2f}, McNemar p="
              f"{a1['mcnemar_median_p']:.2f})  gain {100*(a1['best']-a0['best']):+.1f} pts  "
              f"paired block (7 provinces) median p={med:.3f} ({nsig}/{CANTON_SEEDS})  "
              f"sd(h)={np.std(h):.3f}  Moran I={mor['I']:.3f} (p={mor['p_value']:.3f})")
        for k, v in {"N": len(emp), "baseline": base, "h0_best": a0["best"], "h0_sd": a0["sd"],
                     "h0_T": a0["best_T"], "h0_mcnemar": a0["mcnemar_median_p"],
                     "margin_best": a1["best"], "margin_sd": a1["sd"], "margin_T": a1["best_T"],
                     "margin_mcnemar": a1["mcnemar_median_p"], "paired_median_p": med,
                     "paired_nsig": nsig, "sd_h": float(np.std(h)), "moran_I": mor["I"],
                     "moran_p": mor["p_value"]}.items():
            out[f"canton_{year}_{k}"] = v

    print("== 2. Distrito level, 2022 runoff, paired block test at canton blocks ==")
    from run_3d_scan_2022 import build_distrito_graph_and_fields
    J22, h22, _hsoc, nodes22, emp22 = build_distrito_graph_and_fields()
    J22 = sp.csr_matrix(J22)
    base22 = max(np.mean(emp22 == 1), np.mean(emp22 == -1))
    s0 = best_t_final_spins_aligned(J22, np.zeros_like(h22), T_2022_H0, emp22, DISTRITO_EQ,
                                    DISTRITO_SW, DISTRITO_SEEDS, N_JOBS, SEED)
    s1 = best_t_final_spins_aligned(J22, h22, T_2022_MARGIN, emp22, DISTRITO_EQ, DISTRITO_SW,
                                    DISTRITO_SEEDS, N_JOBS, SEED)
    acc0 = [alignment_fraction(s, emp22) for s in s0]
    acc1 = [alignment_fraction(s, emp22) for s in s1]
    med22, nsig22, ps22 = paired_block(s1, s0, emp22, canton_blocks(nodes22))
    print(f"2022 distrito: N={len(emp22)} baseline={base22:.4f} h=0 {np.mean(acc0):.4f}+-"
          f"{np.std(acc0):.4f}  margin {np.mean(acc1):.4f}+-{np.std(acc1):.4f}  paired block "
          f"(canton blocks, n={len(np.unique(canton_blocks(nodes22)))}) median p={med22:.3f} "
          f"({nsig22}/{DISTRITO_SEEDS})  sd(h)={np.std(h22):.3f}")
    out.update({"distrito_2022_N": len(emp22), "distrito_2022_baseline": base22,
                "distrito_2022_h0_rerun": float(np.mean(acc0)),
                "distrito_2022_margin_rerun": float(np.mean(acc1)),
                "distrito_2022_paired_median_p": med22, "distrito_2022_paired_nsig": nsig22,
                "distrito_2022_paired_ps": ps22, "distrito_2022_sd_h": float(np.std(h22))})

    print("== 3. Spatial dependence at distrito level ==")
    J26, h26, emp26, nodes26 = load_net(NET / "2026_coalition_distrito.npz")
    for label, J, emp, nodes, h in (("2026 coalition", J26, emp26, nodes26, h26),
                                     ("2022 runoff", J22, emp22, nodes22, h22)):
        mor = morans_i_test(J, emp.astype(float), n_permutations=N_PERM, rng=rng)
        de = icc_design_effect((emp == 1).astype(float), canton_blocks(nodes))
        print(f"{label}: N={len(emp)} Moran I={mor['I']:.3f} (p={mor['p_value']:.3f})  "
              f"canton ICC={de['icc']:.3f} m0={de['m0']:.2f} deff={de['deff']:.2f} "
              f"n_eff={de['n_eff']:.0f} over {de['n_blocks']} cantons  sd(h)={np.std(h):.3f}")
        key = "distrito_" + label.split()[0]
        out.update({f"{key}_moran_I": mor["I"], f"{key}_moran_p": mor["p_value"],
                    f"{key}_icc": de["icc"], f"{key}_deff": de["deff"],
                    f"{key}_n_eff": de["n_eff"], f"{key}_sd_h_coalition_or_runoff": float(np.std(h))})

    np.savez(OUT, **out)
    print(f"saved {OUT}")


def wvr_2026_distrito():
    """5. Distrito level, 2026 winner-vs-runner-up: the best-T chains of both
    arms of the SM's +11.6-point row, regenerated seed for seed from the
    original scan's protocol (32 temperatures on [0.05, 3.5], 20,000+20,000
    sweeps, 16 seeds, seed 7), for McNemar, the paired spatial-block test at
    canton blocks, and Moran's I / design effect of that map."""
    from isingcr.ingestion import build_electoral_graph
    from run_distrito_ablation_wvru import build_graph_and_votes
    adjacency, binarized, winner, runner_up = build_graph_and_votes()
    temps = np.linspace(0.05, 3.5, 32)
    # Best-T indices and means of the original scan (UCR cluster job 121820,
    # data/processed/distrito_ablation_wvru.npz): regenerate those chains seed
    # for seed (pooled_temperature_scan seeds replicate k at index i with
    # 7 + 10,000 k + i) instead of rerunning all 32 temperatures.
    scan = np.load(ROOT / "data" / "processed" / "distrito_ablation_wvru.npz")
    assert np.allclose(scan["temperatures"], temps)
    from concurrent.futures import ProcessPoolExecutor
    from isingcr.simulation.monte_carlo import _run_single_temperature
    res = {}
    for arm, h_col, key in (("h0", None, "accuracy_a"), ("margin", "margin", "accuracy_b")):
        arrays = graph_to_arrays(build_electoral_graph(adjacency, binarized, code_col="code",
                                                       h_col=h_col))
        J, h, emp, nodes = arrays["J"], arrays["h"], arrays["spin_empirical"], arrays["nodes"]
        J = sp.csr_matrix(J)
        h = np.asarray(h, dtype=np.float64)
        i = int(np.argmax(scan[key]))
        T = float(temps[i])
        with ProcessPoolExecutor(max_workers=N_JOBS) as pool:
            futs = [pool.submit(_run_single_temperature, J.data, J.indices, J.indptr, J.shape, h, T,
                                DISTRITO_EQ, DISTRITO_SW, "glauber", 1, SEED + 10_000 * k + i,
                                False, None) for k in range(DISTRITO_SEEDS)]
            spins = [f.result()["final_spins"] for f in futs]
        acc = [symmetric_alignment_fraction(s, emp) for s in spins]
        print(f"2026 distrito wvr {arm}: T={T:.4f} mean={np.mean(acc):.6f} "
              f"(scan {float(scan[key][i]):.6f}) sd={np.std(acc):.4f}", flush=True)
        majority = 1 if np.mean(emp == 1) >= 0.5 else -1
        mc = mcnemar_seed_summary(spins, emp, majority)
        res[arm] = {"best": float(np.mean(acc)), "sd": float(np.std(acc)), "T": T,
                    "scan_mean": float(scan[key][i]),
                    "mcnemar": float(mc["median_exact_pvalue"]),
                    "mcnemar_nsig": int(round(mc["fraction_significant_at_0.05"] * mc["n_seeds"])),
                    "spins": aligned(spins, emp)}
    base = max(np.mean(emp == 1), np.mean(emp == -1))
    med, nsig, ps = paired_block(res["margin"]["spins"], res["h0"]["spins"], emp, canton_blocks(nodes))
    mor = morans_i_test(J, emp.astype(float), n_permutations=N_PERM, rng=np.random.default_rng(5))
    de = icc_design_effect((emp == 1).astype(float), canton_blocks(nodes))
    print(f"2026 distrito wvr ({winner} vs {runner_up}): N={len(emp)} baseline={base:.4f} "
          f"h=0 {res['h0']['best']:.4f}+-{res['h0']['sd']:.4f} (T={res['h0']['T']:.3f}, McNemar "
          f"{res['h0']['mcnemar']:.3f})  margin {res['margin']['best']:.4f}+-{res['margin']['sd']:.4f}"
          f" (T={res['margin']['T']:.3f}, McNemar {res['margin']['mcnemar']:.3f})  paired block "
          f"median p={med:.3f} ({nsig}/{DISTRITO_SEEDS})  sd(h)={np.std(h):.3f}  Moran I="
          f"{mor['I']:.3f} (p={mor['p_value']:.3f})  deff={de['deff']:.2f} n_eff={de['n_eff']:.0f}")
    out = dict(np.load(OUT, allow_pickle=True)) if OUT.exists() else {}
    out.update({"distrito_2026wvr_baseline": base, "distrito_2026wvr_h0": res["h0"]["best"],
                "distrito_2026wvr_h0_sd": res["h0"]["sd"], "distrito_2026wvr_h0_T": res["h0"]["T"],
                "distrito_2026wvr_margin": res["margin"]["best"],
                "distrito_2026wvr_margin_sd": res["margin"]["sd"],
                "distrito_2026wvr_margin_T": res["margin"]["T"],
                "distrito_2026wvr_margin_mcnemar": res["margin"]["mcnemar"],
                "distrito_2026wvr_margin_mcnemar_nsig": res["margin"]["mcnemar_nsig"],
                "distrito_2026wvr_h0_mcnemar_nsig": res["h0"]["mcnemar_nsig"],
                "distrito_2026wvr_paired_median_p": med, "distrito_2026wvr_paired_nsig": nsig,
                "distrito_2026wvr_sd_h": float(np.std(h)), "distrito_2026wvr_moran_I": mor["I"],
                "distrito_2026wvr_deff": de["deff"], "distrito_2026wvr_n_eff": de["n_eff"]})
    np.savez(OUT, **out)
    print(f"saved {OUT}")


def exact_2022_distrito():
    """6. Distrito level, 2022 runoff: regenerate the exact best-T chains of the
    3-D scan (scan_3d_2022_pol{0,2}_soc0.npz; seed 7, stride 10,000, 32-point
    grid on [0.05, 5.0], best-T indices 22 and 19), so the table reports that
    scan's own seed spread and the paired block test on the same chains, as for
    every other row (pooled_temperature_scan seeds replicate k at temperature
    index i with 7 + 10,000 k + i)."""
    from concurrent.futures import ProcessPoolExecutor
    from isingcr.simulation.monte_carlo import _run_single_temperature
    from run_3d_scan_2022 import build_distrito_graph_and_fields
    J, h, _hsoc, nodes, emp = build_distrito_graph_and_fields()
    J = sp.csr_matrix(J)
    temps = np.linspace(0.05, 5.0, 32)
    arms = {}
    for arm, hh, i_best in (("h0", np.zeros_like(h), 22), ("margin", np.asarray(h, float), 19)):
        T = float(temps[i_best])
        with ProcessPoolExecutor(max_workers=N_JOBS) as pool:
            futs = [pool.submit(_run_single_temperature, J.data, J.indices, J.indptr, J.shape, hh, T,
                                DISTRITO_EQ, DISTRITO_SW, "glauber", 1, SEED + 10_000 * k + i_best,
                                False, None) for k in range(DISTRITO_SEEDS)]
            spins = [f.result()["final_spins"] for f in futs]
        acc = [symmetric_alignment_fraction(s, emp) for s in spins]
        majority = 1 if np.mean(emp == 1) >= 0.5 else -1
        mc = mcnemar_seed_summary(spins, emp, majority)
        arms[arm] = {"T": T, "mean": float(np.mean(acc)), "sd": float(np.std(acc)),
                     "spins": aligned(spins, emp), "mcnemar": float(mc["median_exact_pvalue"]),
                     "mcnemar_nsig": int(round(mc["fraction_significant_at_0.05"] * mc["n_seeds"]))}
        print(f"2022 distrito {arm}: T={T:.4f} mean={np.mean(acc):.6f} sd={np.std(acc):.4f} "
              f"McNemar median p={arms[arm]['mcnemar']:.3f} ({arms[arm]['mcnemar_nsig']}/{DISTRITO_SEEDS})")
    med, nsig, ps = paired_block(arms["margin"]["spins"], arms["h0"]["spins"], emp, canton_blocks(nodes))
    print(f"2022 distrito exact scan chains: paired block median p={med:.3f} ({nsig}/{DISTRITO_SEEDS})")
    out = dict(np.load(OUT, allow_pickle=True)) if OUT.exists() else {}
    out.update({"distrito_2022exact_h0": arms["h0"]["mean"], "distrito_2022exact_h0_sd": arms["h0"]["sd"],
                "distrito_2022exact_margin": arms["margin"]["mean"],
                "distrito_2022exact_margin_sd": arms["margin"]["sd"],
                "distrito_2022exact_paired_median_p": med, "distrito_2022exact_paired_nsig": nsig,
                "distrito_2022exact_margin_mcnemar": arms["margin"]["mcnemar"],
                "distrito_2022exact_margin_mcnemar_nsig": arms["margin"]["mcnemar_nsig"]})
    np.savez(OUT, **out)


if __name__ == "__main__":
    if "--exact2022-distrito" in sys.argv:
        exact_2022_distrito()
    elif "--wvr2026-distrito" in sys.argv:
        wvr_2026_distrito()
    else:
        main()
