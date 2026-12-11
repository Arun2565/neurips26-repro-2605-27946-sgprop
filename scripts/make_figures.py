#!/usr/bin/env python3
"""Generate publication-quality figures and summary JSON for arXiv:2605.27946 (sgprop)."""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SWEEP = ROOT / "results" / "table4_mse_sweep"
TEN = ROOT / "results" / "ten_seed_check"
CTRL = ROOT / "results" / "controls"
EXPERT = ROOT / "results" / "expert_example"
FIGS = ROOT / "figures"
FIGS.mkdir(parents=True, exist_ok=True)

PAPER_TABLE4 = {
    "backprop": {
        "reward": {200: (0.186, 0.0043), 400: (0.252, 0.011), 600: (0.363, 0.0091), 800: (0.438, 0.012), 1000: (0.521, 0.020)},
        "mse":    {200: (196.0, 9.6),    400: (222.0, 20.0),  600: (290.0, 15.0),   800: (335.0, 28.0),  1000: (380.0, 15.0)},
    },
    "sgprop": {
        "reward": {200: (0.223, 0.015),  400: (0.361, 0.0075), 600: (0.474, 0.0065), 800: (0.532, 0.013), 1000: (0.602, 0.027)},
        "mse":    {200: (11.5, 1.9),     400: (13.6, 1.5),     600: (17.2, 1.9),     800: (17.4, 0.81),   1000: (21.0, 0.73)},
    },
    "sgprop-5": {
        "reward": {200: (0.453, 0.035),  400: (0.634, 0.017),  600: (0.730, 0.015),  800: (0.773, 0.010), 1000: (0.800, 0.018)},
        "mse":    {200: (6.86, 0.46),    400: (6.30, 0.43),    600: (5.80, 0.64),    800: (6.04, 0.45),   1000: (6.31, 0.27)},
    },
    "sgprop-10": {
        "reward": {200: (0.503, 0.025),  400: (0.693, 0.012),  600: (0.753, 0.0028), 800: (0.796, 0.0058), 1000: (0.822, 0.0062)},
        "mse":    {200: (6.04, 0.061),   400: (5.15, 0.51),    600: (5.00, 0.52),    800: (4.79, 0.31),    1000: (5.37, 0.78)},
    },
}

STEPS = [200, 400, 600, 800, 1000]


def load_runs(paths: list[tuple[int, Path]], est: str) -> pd.DataFrame:
    frames = []
    for seed, path in paths:
        df = pd.read_csv(path)
        sub = df[df["estimator"] == est].copy()
        sub["seed"] = seed
        frames.append(sub)
    return pd.concat(frames, ignore_index=True)


def summarize_overall(df: pd.DataFrame) -> dict[int, dict[str, float]]:
    ov = df[df["scope"] == "overall"]
    out: dict[int, dict[str, float]] = {}
    for st in STEPS:
        sub = ov[ov["step"] == st]
        out[st] = {
            "reward_mean": float(sub["eval_reward"].mean()),
            "reward_sem": float(sub["eval_reward"].sem(ddof=1)),
            "mse_mean": float((sub["mean_squared_l2_error"] * 1e3).mean()),
            "mse_sem": float((sub["mean_squared_l2_error"] * 1e3).sem(ddof=1)),
            "cos_mean": float(sub["mean_cosine_similarity"].mean()),
            "cos_sem": float(sub["mean_cosine_similarity"].sem(ddof=1)),
            "est_norm": float(sub["mean_estimator_gradient_norm"].mean()),
            "tgt_norm": float(sub["target_gradient_norm"].mean()),
        }
    return out


def main() -> None:
    plt.rcParams.update({
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "legend.fontsize": 8.5,
        "figure.dpi": 200,
    })

    # Load all arms
    bp_3 = load_runs([(s, SWEEP / f"backprop/seed_{s}/sg_lr_none/evaluations.csv") for s in range(3)], "backprop")
    bp_10 = load_runs(
        [(s, SWEEP / f"backprop/seed_{s}/sg_lr_none/evaluations.csv") for s in range(3)]
        + [(s, TEN / f"backprop/seed_{s}/evaluations.csv") for s in range(3, 10)],
        "backprop",
    )
    z_3 = load_runs([(s, CTRL / f"zero_sg/seed_{s}/evaluations.csv") for s in range(3)], "sgprop")
    z_10 = load_runs(
        [(s, CTRL / f"zero_sg/seed_{s}/evaluations.csv") for s in range(3)]
        + [(s, TEN / f"zero_sg/seed_{s}/evaluations.csv") for s in range(3, 10)],
        "sgprop",
    )
    sg_3_by_lr = {
        lr: load_runs([(s, SWEEP / f"sg_same/seed_{s}/sg_lr_{lr}/evaluations.csv") for s in range(3)], "sgprop")
        for lr in ["1e-5", "3e-5", "1e-4", "3e-4", "1e-3"]
    }
    sg1e5_10 = load_runs(
        [(s, SWEEP / f"sg_same/seed_{s}/sg_lr_1e-5/evaluations.csv") for s in range(3)]
        + [(s, TEN / f"sg_same_1e-5/seed_{s}/evaluations.csv") for s in range(3, 10)],
        "sgprop",
    )
    sg3e5_10 = load_runs(
        [(s, SWEEP / f"sg_same/seed_{s}/sg_lr_3e-5/evaluations.csv") for s in range(3)]
        + [(s, TEN / f"sg_same_3e-5/seed_{s}/evaluations.csv") for s in range(3, 10)],
        "sgprop",
    )
    f5_3 = load_runs([(s, SWEEP / f"sg_fresh5/seed_{s}/sg_lr_1e-5/evaluations.csv") for s in range(3)], "sgprop")
    f10_3 = load_runs([(s, SWEEP / f"sg_fresh10/seed_{s}/sg_lr_1e-5/evaluations.csv") for s in range(3)], "sgprop")
    sg1step_3 = load_runs([(s, CTRL / f"sg_same_1step/seed_{s}/evaluations.csv") for s in range(3)], "sgprop")

    # ------------------------------------------------------------------
    # Figure 1: Paper Table 4 vs Our Reproduction (Reward & MSE)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), constrained_layout=True)

    # Panel A: Eval reward
    ax = axes[0]
    curves = [
        ("backprop (10 seeds)", summarize_overall(bp_10), "#1f77b4", "-", "o"),
        ("zero_sg lr=0 (10 seeds, control)", summarize_overall(z_10), "#2ca02c", "--", "s"),
        ("sg_same lr=3e-5 (10 seeds)", summarize_overall(sg3e5_10), "#d62728", "-", "^"),
        ("sg_same lr=1e-5 (10 seeds)", summarize_overall(sg1e5_10), "#ff7f0e", "-", "v"),
        ("sg_fresh5 lr=1e-5 (3 seeds)", summarize_overall(f5_3), "#9467bd", "-", "D"),
        ("sg_fresh10 lr=1e-5 (3 seeds)", summarize_overall(f10_3), "#17becf", "-", "P"),
    ]
    for label, stats, color, ls, marker in curves:
        y = [stats[s]["reward_mean"] for s in STEPS]
        e = [stats[s]["reward_sem"] for s in STEPS]
        ax.errorbar(STEPS, y, yerr=e, label=label, color=color, linestyle=ls, marker=marker, capsize=3, lw=1.8)
    # Paper dashed reference for backprop and sgprop
    ax.plot(STEPS, [PAPER_TABLE4["backprop"]["reward"][s][0] for s in STEPS], color="#1f77b4", ls=":", lw=1.4, alpha=0.8, label="Paper backprop (3s)")
    ax.plot(STEPS, [PAPER_TABLE4["sgprop"]["reward"][s][0] for s in STEPS], color="#d62728", ls=":", lw=1.4, alpha=0.8, label="Paper sgprop (3s)")
    ax.set_title("(a) Clean Evaluation Reward (↑ higher is better)")
    ax.set_xlabel("Training Step")
    ax.set_ylabel("Expected Clean Reward")
    ax.set_ylim(0.10, 0.90)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper left", ncol=1, frameon=True)

    # Panel B: Gradient MSE x1e-3 (log scale)
    ax = axes[1]
    for label, stats, color, ls, marker in curves:
        y = [stats[s]["mse_mean"] for s in STEPS]
        e = [stats[s]["mse_sem"] for s in STEPS]
        ax.errorbar(STEPS, y, yerr=e, label=label, color=color, linestyle=ls, marker=marker, capsize=3, lw=1.8)
    ax.plot(STEPS, [PAPER_TABLE4["backprop"]["mse"][s][0] for s in STEPS], color="#1f77b4", ls=":", lw=1.4, alpha=0.8, label="Paper backprop (3s)")
    ax.plot(STEPS, [PAPER_TABLE4["sgprop"]["mse"][s][0] for s in STEPS], color="#d62728", ls=":", lw=1.4, alpha=0.8, label="Paper sgprop (3s)")
    ax.set_yscale("log")
    ax.set_title("(b) Per-Sample Gradient MSE (×10⁻³, ↓ lower is better)")
    ax.set_xlabel("Training Step")
    ax.set_ylabel("Hidden-Layer Squared L2 Error (×10⁻³)")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="center right", frameon=True)

    fig.suptitle("Table 4 Reproduction: Same-Batch sgprop Trails Backprop & Zero-SG, While Fresh-Batch SG Matches Paper", fontweight="bold")
    fig.savefig(FIGS / "fig1_table4_repro.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 2: The Zero-SG Depth-Shrinkage Smoking Gun
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), constrained_layout=True)

    # Panel A: Step-1000 reward and MSE vs sg_lr (including lr=0)
    ax = axes[0]
    lr_labels = ["0\n(zero_sg)", "1e-5", "3e-5", "1e-4", "3e-4", "1e-3"]
    dfs_lr = [z_3, sg_3_by_lr["1e-5"], sg_3_by_lr["3e-5"], sg_3_by_lr["1e-4"], sg_3_by_lr["3e-4"], sg_3_by_lr["1e-3"]]
    rew_means = [d[(d["scope"] == "overall") & (d["step"] == 1000)]["eval_reward"].mean() for d in dfs_lr]
    rew_sems = [d[(d["scope"] == "overall") & (d["step"] == 1000)]["eval_reward"].sem(ddof=1) for d in dfs_lr]
    mse_means = [(d[(d["scope"] == "overall") & (d["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean() for d in dfs_lr]
    x = np.arange(len(lr_labels))

    bp_r = bp_3[(bp_3["scope"] == "overall") & (bp_3["step"] == 1000)]["eval_reward"].mean()
    bp_m = (bp_3[(bp_3["scope"] == "overall") & (bp_3["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean()

    ax2 = ax.twinx()
    l1 = ax.errorbar(x, rew_means, yerr=rew_sems, color="#1f77b4", marker="o", lw=2.0, capsize=3, label="Step-1000 Eval Reward (left)")
    l2 = ax.axhline(bp_r, color="#1f77b4", ls="--", lw=1.3, alpha=0.8, label=f"Backprop Reward ({bp_r:.3f})")
    l3 = ax2.plot(x, mse_means, color="#d62728", marker="s", lw=2.0, label="Step-1000 MSE ×10⁻³ (right, log)")
    l4 = ax2.axhline(bp_m, color="#d62728", ls=":", lw=1.3, alpha=0.8, label=f"Backprop MSE ({bp_m:.0f})")
    ax2.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(lr_labels)
    ax.set_xlabel("Same-Batch SG Learning Rate (sg_lr)")
    ax.set_ylabel("Step-1000 Clean Eval Reward", color="#1f77b4")
    ax2.set_ylabel("Step-1000 Gradient MSE (×10⁻³)", color="#d62728")
    ax.set_ylim(0.05, 0.72)
    ax.set_title("(a) Turning On Same-Batch SG Monotonically Hurts Reward & MSE")
    ax.grid(True, alpha=0.25)
    lines = [l1, l2, l3[0], l4]
    ax.legend(lines, [l.get_label() for l in lines], loc="center left", fontsize=8)

    # Panel B: Per-layer MSE at Step 1000 showing 0.5^(2*(5-l)) shrinkage
    ax = axes[1]
    layers = [f"layer_{i}" for i in range(5)]
    lx = np.arange(5)
    bp_l = [(bp_3[(bp_3["scope"] == l) & (bp_3["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean() for l in layers]
    z_l = [(z_3[(z_3["scope"] == l) & (z_3["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean() for l in layers]
    sg1_l = [(sg_3_by_lr["1e-5"][(sg_3_by_lr["1e-5"]["scope"] == l) & (sg_3_by_lr["1e-5"]["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean() for l in layers]
    sg3_l = [(sg_3_by_lr["3e-5"][(sg_3_by_lr["3e-5"]["scope"] == l) & (sg_3_by_lr["3e-5"]["step"] == 1000)]["mean_squared_l2_error"] * 1e3).mean() for l in layers]
    theory_shrink = [bp_l[i] * (0.5 ** (2 * (5 - i))) for i in range(5)]

    ax.plot(lx, bp_l, marker="o", lw=2.0, color="#1f77b4", label="backprop (layer_0 = 85% of total MSE)")
    ax.plot(lx, theory_shrink, ls="--", lw=1.6, color="black", label="Pure 0.5^(2(5−ℓ)) shrinkage prediction")
    ax.plot(lx, z_l, marker="s", lw=2.0, color="#2ca02c", label="zero_sg (sg_lr=0, frozen-zero SG)")
    ax.plot(lx, sg1_l, marker="v", lw=1.8, color="#ff7f0e", label="sg_same (lr=1e-5)")
    ax.plot(lx, sg3_l, marker="^", lw=1.8, color="#d62728", label="sg_same (lr=3e-5)")
    ax.set_yscale("log")
    ax.set_xticks(lx)
    ax.set_xticklabels([f"Layer {i}" for i in range(5)])
    ax.set_xlabel("SparseNet Hidden Layer ℓ")
    ax.set_ylabel("Per-Layer Squared L2 Error (×10⁻³)")
    ax.set_title("(b) Per-Layer MSE Follows Pure λ=0.5 Depth Attenuation")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="lower right", fontsize=8)

    fig.suptitle("Diagnostic Control: 79× Gradient-MSE Drop Comes From λ=0.5 Zero-Init Depth Shrinkage, Not Learned SG", fontweight="bold")
    fig.savefig(FIGS / "fig2_zero_sg_shrinkage.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 3: 10-Seed Paired Analysis & 3-Seed Subset Instability
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), constrained_layout=True)

    bp_s = bp_10[(bp_10["scope"] == "overall") & (bp_10["step"] == 1000)].set_index("seed")["eval_reward"]
    z_s = z_10[(z_10["scope"] == "overall") & (z_10["step"] == 1000)].set_index("seed")["eval_reward"]
    sg1_s = sg1e5_10[(sg1e5_10["scope"] == "overall") & (sg1e5_10["step"] == 1000)].set_index("seed")["eval_reward"]
    sg3_s = sg3e5_10[(sg3e5_10["scope"] == "overall") & (sg3e5_10["step"] == 1000)].set_index("seed")["eval_reward"]

    ax = axes[0]
    seeds = np.arange(10)
    w = 0.26
    ax.bar(seeds - w, (z_s - bp_s).values, width=w, color="#2ca02c", alpha=0.85, label=f"zero_sg − bp (mean {(z_s-bp_s).mean():+.3f}, 6/10 wins)")
    ax.bar(seeds, (sg3_s - bp_s).values, width=w, color="#d62728", alpha=0.85, label=f"sg_3e-5 − bp (mean {(sg3_s-bp_s).mean():+.3f}, 4/10 wins)")
    ax.bar(seeds + w, (sg1_s - bp_s).values, width=w, color="#ff7f0e", alpha=0.85, label=f"sg_1e-5 − bp (mean {(sg1_s-bp_s).mean():+.3f}, 1/10 wins)")
    ax.axhline(0, color="black", lw=1.0)
    ax.set_xticks(seeds)
    ax.set_xlabel("Random Seed (0–9)")
    ax.set_ylabel("Step-1000 Reward Difference vs. Backprop")
    ax.set_title("(a) Seed-by-Seed Paired Differences at Step 1000")
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(loc="lower left", fontsize=8)

    # Panel B: Distribution of all C(10,3)=120 possible 3-seed subsets
    ax = axes[1]
    diffs_3_sg3 = [float((sg3_s.loc[list(c)] - bp_s.loc[list(c)]).mean()) for c in combinations(range(10), 3)]
    diffs_3_sg1 = [float((sg1_s.loc[list(c)] - bp_s.loc[list(c)]).mean()) for c in combinations(range(10), 3)]
    # Best-of-2 LR selection per 3-seed subset (winner's curse analog)
    diffs_3_best2 = [
        float(max(sg1_s.loc[list(c)].mean(), sg3_s.loc[list(c)].mean()) - bp_s.loc[list(c)].mean())
        for c in combinations(range(10), 3)
    ]
    ax.hist(diffs_3_sg1, bins=16, alpha=0.45, color="#ff7f0e", label=f"sg_1e-5 − bp (pos: {sum(d>0 for d in diffs_3_sg1)}/120)")
    ax.hist(diffs_3_sg3, bins=16, alpha=0.45, color="#d62728", label=f"sg_3e-5 − bp (pos: {sum(d>0 for d in diffs_3_sg3)}/120)")
    ax.hist(diffs_3_best2, bins=16, alpha=0.40, color="#9467bd", label=f"max(1e-5,3e-5) − bp (pos: {sum(d>0 for d in diffs_3_best2)}/120)")
    ax.axvline(0, color="black", lw=1.2)
    ax.axvline(0.602 - 0.521, color="#d62728", ls="--", lw=1.6, label="Paper Table 4 gap (+0.081)")
    ax.set_xlabel("3-Seed Mean Reward Difference (sg_same − backprop)")
    ax.set_ylabel("Count out of C(10,3) = 120 Subsets")
    ax.set_title("(b) Why 3 Seeds + Test-Reward LR Selection Is Unstable")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper left", fontsize=7.8)

    fig.suptitle("10-Seed Statistical Audit: Same-Batch sgprop Fails Across Seeds (3-Seed Subsets Can Flip Sign)", fontweight="bold")
    fig.savefig(FIGS / "fig3_ten_seed_paired.png")
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 4: What DOES Reproduce (Fresh-Batch SG Cosine + Expert Sim)
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.6), constrained_layout=True)

    # Panel A: Per-layer cosine similarity at step 1000
    ax = axes[0]
    lx = np.arange(5)
    for label, df, color, marker in [
        ("backprop (3s, rew 0.603)", bp_3, "#1f77b4", "o"),
        ("zero_sg (3s, rew 0.579)", z_3, "#2ca02c", "s"),
        ("sg_same 1e-5 (3s, rew 0.507)", sg_3_by_lr["1e-5"], "#ff7f0e", "v"),
        ("sg_fresh5 1e-5 (3s, rew 0.815)", f5_3, "#9467bd", "D"),
        ("sg_fresh10 1e-5 (3s, rew 0.838)", f10_3, "#17becf", "P"),
    ]:
        ys = [df[(df["scope"] == f"layer_{i}") & (df["step"] == 1000)]["mean_cosine_similarity"].mean() for i in range(5)]
        ax.plot(lx, ys, marker=marker, lw=2.0, color=color, label=label)
    ax.axhline(0, color="black", lw=0.8, ls="--")
    ax.set_xticks(lx)
    ax.set_xticklabels([f"Layer {i}" for i in range(5)])
    ax.set_xlabel("SparseNet Hidden Layer ℓ")
    ax.set_ylabel("Cosine Similarity with Exact Clean Gradient")
    ax.set_title("(a) Fresh-Batch SG Learns True Gradient Direction; Same-Batch Does Not")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="upper right", fontsize=8)

    # Panel B: Expert simulation (Fig. 1a / Fig. 4)
    ax = axes[1]
    exp_df = pd.read_csv(EXPERT / "summary.csv")
    n1 = exp_df[(exp_df["n"] == 1) & (exp_df["k"] == 2)]
    ds = sorted(n1["d"].unique())
    ax.plot(ds, [2 ** (d - 2) for d in ds], color="black", ls="--", lw=1.8, label="Theory 2^(d−k) (k=2)")
    for case, color, marker in [("noisy", "#1f77b4", "o"), ("activation", "#ff7f0e", "s"), ("partial", "#2ca02c", "^")]:
        sub = n1[n1["case"] == case].sort_values("d")
        ax.plot(sub["d"], sub["ratio_bp_over_sg"], marker=marker, lw=1.8, color=color, label=f"Case: {case}")
    ax.set_yscale("log", base=2)
    ax.set_xlabel("Ambient Dimension d (k=2, n=1, 20 trials)")
    ax.set_ylabel("MSE Ratio (Backprop / SG)")
    ax.set_title("(b) Finite-Partition Expert Simulation Matches 2^(d−k) Theory")
    ax.grid(True, which="both", alpha=0.25)
    ax.legend(loc="upper left", fontsize=8.5)

    fig.suptitle("What DOES Reproduce: Fresh-Batch SG (sgprop-5/10) & Theoretical Expert Simulation", fontweight="bold")
    fig.savefig(FIGS / "fig4_fresh_sg_and_expert.png")
    plt.close(fig)

    # Write machine-readable summary JSON
    summary = {
        "official_3seed": {
            "backprop": summarize_overall(bp_3),
            "zero_sg": summarize_overall(z_3),
            "sg_same_1e-5": summarize_overall(sg_3_by_lr["1e-5"]),
            "sg_same_3e-5": summarize_overall(sg_3_by_lr["3e-5"]),
            "sg_same_1e-4": summarize_overall(sg_3_by_lr["1e-4"]),
            "sg_same_3e-4": summarize_overall(sg_3_by_lr["3e-4"]),
            "sg_same_1e-3": summarize_overall(sg_3_by_lr["1e-3"]),
            "sg_fresh5_1e-5": summarize_overall(f5_3),
            "sg_fresh10_1e-5": summarize_overall(f10_3),
            "sg_same_1step_1e-5": summarize_overall(sg1step_3),
        },
        "ten_seed": {
            "backprop": summarize_overall(bp_10),
            "zero_sg": summarize_overall(z_10),
            "sg_same_1e-5": summarize_overall(sg1e5_10),
            "sg_same_3e-5": summarize_overall(sg3e5_10),
        },
        "subset_analysis_120_3seed_draws": {
            "sg_1e-5_positive_draws": int(sum(d > 0 for d in diffs_3_sg1)),
            "sg_3e-5_positive_draws": int(sum(d > 0 for d in diffs_3_sg3)),
            "best_of_2_lr_positive_draws": int(sum(d > 0 for d in diffs_3_best2)),
            "max_3seed_gap_sg3": float(max(diffs_3_sg3)),
            "min_3seed_gap_sg3": float(min(diffs_3_sg3)),
        },
    }
    (ROOT / "results" / "summary_metrics.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("Saved 4 figures to figures/ and results/summary_metrics.json")


if __name__ == "__main__":
    main()
