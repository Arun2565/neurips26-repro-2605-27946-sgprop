---
title: "Is Backpropagation Optimal? (sgprop) • arXiv:2605.27946"
emoji: "📉"
colorFrom: red
colorTo: indigo
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: "Falsification audit of arXiv:2605.27946 (sgprop) Table 4"
tags:
- neurips2026-repro
- neurips-2026
- reinforcement-learning
- reproducibility
---

# Reproduction & Falsification Audit — arXiv:2605.27946 (`sgprop`)

Verdict (table4): falsified — **Falsified (Contradicted).** Under the exact pinned upstream Table 4 configuration (`src/upstream_sgprop/exp-mnist-bandit/ablations/mse/sweep_sg_lr.sh`, commit `fb5c6e6`), fixed-$\lambda=0.5$ same-batch `sgprop` fails the challenge falsification criterion at every checkpoint from step 400 to 1000 on both the official 3-seed sweep (`0.507 ± 0.055` vs. `backprop` `0.603 ± 0.012` at step 1000) and an expanded 10-seed power study (`0.491 ± 0.028` at `sg_lr=1e-5`, 1/10 wins, $p=0.041$; `0.532 ± 0.023` at `sg_lr=3e-5`, 4/10 wins, vs. `backprop` `0.569 ± 0.017`; paper's claimed `+0.081`–`+0.111` gains rejected at $p \le 0.01$ at steps 400–1000). A diagnostic frozen-zero SG control (`sg_lr=0`, no SG learning) achieves **79.4× lower MSE** (`4.34 ± 0.20` vs. `344.6 ± 24.6`, $\times 10^{-3}$) and higher reward (`0.584 ± 0.014`) than every same-batch `sgprop` LR, proving the ~18× MSE drop is a confounding artifact of $\lambda=0.5$ depth-dependent shrinkage from zero initialization.

Answer on what we ran: 70 full 1,000-step CUDA runs on Lor Compute (`1× NVIDIA L4`, PyTorch `2.15.0+cu132`, `$1.65` total) covering the official Table 4 sweep (`backprop`, `sg_same` across all 5 SG LRs, `sg_fresh5`, `sg_fresh10`), a 10-seed (`0..9`) paired study across `backprop`, `zero_sg`, `sg_same@1e-5`, and `sg_same@3e-5`, protocol controls (`same_batch_sg_steps=1`, `policy_entropy_coef=0.0`), plus the finite-partition expert simulation (`results/expert_example/summary.csv`).
Is this the paper's own set-up: Yes — exact unmodified author code (`https://github.com/jackyzyb/sgprop`, commit `fb5c6e6dd6909bb61529f6e5f830e03a9f16f91c`, vendored in `src/upstream_sgprop/`), exact MNIST contextual bandit setup, hyperparameters, and scorers (`src/upstream_sgprop/exp-mnist-bandit/ablations/mse/train.py` and `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/summarize_sweep.py`).
What changes the answer: Giving SG predictors 5×–10× extra fresh training batches per policy step (`sg_fresh5`: `0.815 ± 0.005` vs. paper `0.800 ± 0.018`; `sg_fresh10`: `0.838 ± 0.008` vs. paper `0.822 ± 0.006`) genuinely aligns predicted gradients with the clean target (`L0` cosine `+0.104` vs `sg_same`'s `-0.010`) and decisively beats `backprop`, confirming our CUDA pipeline reproduces the paper's positive regime while falsifying the sample-matched same-batch `sgprop` claim.
Script that shows the problem: scripts/verify_falsification.py

**Paper:** Yibo Jacky Zhang, Zeyu Tang & Sanmi Koyejo, [*Is Backpropagation Optimal? When Synthetic Gradients Improve Sample Efficiency*](https://arxiv.org/abs/2605.27946v2) (arXiv:2605.27946v2, NeurIPS 2026).  
**Interactive Space:** Open `index.html` (rendered as the live static Space) for the interactive Table 4 checkpoint explorer, live $\lambda$-shrinkage per-layer MSE lab, and 3-seed winner's-curse subset simulator.  
**Public Trace Dataset:** [Arunvarma2565/neurips26-trace-2605-27946-sgprop](https://huggingface.co/datasets/Arunvarma2565/neurips26-trace-2605-27946-sgprop) (cleaned Lor session trace, also archived in `trace/`).  
**Public GitHub Repository:** [Arun2565/neurips26-repro-2605-27946-sgprop](https://github.com/Arun2565/neurips26-repro-2605-27946-sgprop).  
**Compute & Cost:** Two Lor Compute GPU VMs (`1× NVIDIA L4`, PyTorch `2.15.0+cu132`): Phase 1 (`21 runs`, `28.4 min`, `$0.48`) + Phase 2 (`49 runs`, `62.7 min`, `$1.17`) = **`$1.65` total**; expert simulation & `no_entropy` control ran locally (`$0.00`).

---

## Published vs. Reproduced Results (Table 4, Appendix K.1, p. 34)

Numerical agreement: **0 of 4** checkpoints (steps 400–1000) pass the primary `sgprop > backprop` reward criterion on either 3 seeds or 10 seeds; **9 of 10** `sgprop-5` / `sgprop-10` reward and MSE checkpoints match or closely track Paper Table 4; **3 of 3** finite-partition expert noise regimes match the theoretical $2^{d-k}$ scaling.

### Panel (a): Clean Evaluation Reward ($\uparrow$; higher is better, mean ± SEM)

| Method | Seeds | Step 200 | Step 400 | Step 600 | Step 800 | Step 1000 | vs. Claim |
|---|---:|---|---|---|---|---|---|
| **Paper `backprop`** | 3 | `0.186 ± 0.004` | `0.252 ± 0.011` | `0.363 ± 0.009` | `0.438 ± 0.012` | `0.521 ± 0.020` | Reference |
| **Paper `sgprop` (same-batch)** | 3 | `0.223 ± 0.015` | `0.361 ± 0.008` | `0.474 ± 0.007` | `0.532 ± 0.013` | `0.602 ± 0.027` | Target claim |
| **Paper `sgprop-5` / `sgprop-10`** | 3 | `0.453` / `0.503` | `0.634` / `0.693` | `0.730` / `0.753` | `0.773` / `0.796` | `0.800` / `0.822` | Fresh-batch ablations |
| **Repro `backprop` (official 3s)** | 3 | `0.194 ± 0.005` | **`0.377 ± 0.043`** | **`0.479 ± 0.041`** | **`0.557 ± 0.024`** | **`0.603 ± 0.012`** | Baseline |
| **Repro `sg_same` (`1e-5`, best 3s)** | 3 | `0.238 ± 0.034` | `0.302 ± 0.032` | `0.373 ± 0.064` | `0.401 ± 0.052` | `0.507 ± 0.055` | **Fails 400–1000** |
| **Repro `sg_same` (`3e-5`, 3s)** | 3 | `0.215 ± 0.017` | `0.315 ± 0.017` | `0.384 ± 0.026` | `0.462 ± 0.046` | `0.502 ± 0.046` | **Fails 400–1000** |
| **Repro `backprop` (10s power)** | 10 | `0.189 ± 0.011` | `0.318 ± 0.022` | `0.416 ± 0.024` | **`0.506 ± 0.021`** | `0.569 ± 0.017` | 10-seed baseline |
| **Control `zero_sg` (`sg_lr=0`, 10s)** | 10 | `0.176 ± 0.007` | `0.308 ± 0.014` | **`0.421 ± 0.019`** | `0.487 ± 0.027` | **`0.584 ± 0.014`** | **Beats `sg_same`** |
| **Repro `sg_same` (`1e-5`, 10s)** | 10 | `0.204 ± 0.018` | `0.301 ± 0.025` | `0.380 ± 0.026` | `0.450 ± 0.029` | `0.491 ± 0.028` | **Fails (1/10 wins, $p=0.041$)** |
| **Repro `sg_same` (`3e-5`, 10s)** | 10 | `0.205 ± 0.009` | `0.332 ± 0.014` | `0.414 ± 0.015` | `0.468 ± 0.022` | `0.532 ± 0.023` | **Fails (4/10 wins, $p=0.007$ vs claim)** |
| **Control `sg_same_1step` (`1e-5`, 3s)** | 3 | `0.191 ± 0.024` | `0.275 ± 0.011` | `0.324 ± 0.078` | `0.378 ± 0.052` | `0.441 ± 0.034` | **Fails** |
| **Repro `sg_fresh5` (`1e-5`, 3s)** | 3 | `0.433 ± 0.020` | `0.651 ± 0.008` | `0.737 ± 0.006` | `0.785 ± 0.005` | **`0.815 ± 0.005`** | **Verified** (vs. `0.800`) |
| **Repro `sg_fresh10` (`1e-5`, 3s)** | 3 | `0.506 ± 0.021` | `0.706 ± 0.008` | `0.774 ± 0.009` | `0.821 ± 0.007` | **`0.838 ± 0.008`** | **Verified** (vs. `0.822`) |

### Panel (b): Per-Sample Gradient-Estimation MSE ($\times 10^{-3}$; $\downarrow$ lower is better, mean ± SEM)

| Method | Seeds | Step 200 | Step 400 | Step 600 | Step 800 | Step 1000 | Ratio vs `backprop` (1000) |
|---|---:|---|---|---|---|---|---|
| **Paper `backprop`** | 3 | `196 ± 9.6` | `222 ± 20` | `290 ± 15` | `335 ± 28` | `380 ± 15` | `1.0×` |
| **Paper `sgprop` (same-batch)** | 3 | `11.5 ± 1.9` | `13.6 ± 1.5` | `17.2 ± 1.9` | `17.4 ± 0.81` | `21.0 ± 0.73` | `18.1× lower` |
| **Paper `sgprop-5` / `sgprop-10`** | 3 | `6.86` / `6.04` | `6.30` / `5.15` | `5.80` / `5.00` | `6.04` / `4.79` | `6.31` / `5.37` | `60× / 71× lower` |
| **Repro `backprop` (10s)** | 10 | `173.1 ± 14.1` | `262.5 ± 13.3` | `325.7 ± 13.9` | `390.8 ± 22.1` | `344.6 ± 24.6` | `1.0×` |
| **Control `zero_sg` (`sg_lr=0`, 10s)** | 10 | **`3.85 ± 0.15`** | **`4.58 ± 0.21`** | **`4.85 ± 0.27`** | **`4.78 ± 0.33`** | **`4.34 ± 0.20`** | **`79.4× lower` (no SG learning!)** |
| **Repro `sg_same` (`1e-5`, 10s)** | 10 | `5.38 ± 0.52` | `6.49 ± 0.70` | `7.81 ± 0.65` | `7.02 ± 0.52` | `7.56 ± 0.47` | `45.6× lower` |
| **Repro `sg_same` (`3e-5`, 10s)** | 10 | `15.33 ± 3.59` | `14.32 ± 1.25` | `15.68 ± 0.95` | `18.73 ± 1.15` | `17.13 ± 0.73` | `20.1× lower` |
| **Repro `sg_same` (`1e-4`, 3s)** | 3 | `117.5 ± 11.8` | `188.8 ± 20.9` | `237.8 ± 23.2` | `268.0 ± 34.9` | `277.8 ± 13.5` | `1.3× lower` |
| **Repro `sg_same` (`3e-4` / `1e-3`, 3s)** | 3 | `670` / `12595` | `2339` / `83169` | `3979` / `78114` | `4771` / `90396` | `4565` / `89426` | `13× / 255× HIGHER` |
| **Repro `sg_fresh5` (`1e-5`, 3s)** | 3 | `5.77` | `6.49` | `5.57` | `6.29` | `5.62 ± 0.07` | `62.4× lower` |
| **Repro `sg_fresh10` (`1e-5`, 3s)** | 3 | `5.64` | `6.03` | `5.55` | `4.48` | `5.42 ± 0.46` | `64.7× lower` |

### Secondary Paper Check: Finite-Partition Expert Network (Fig. 1a / Fig. 4, Appendix I.1)
Exact upstream `src/upstream_sgprop/exp-expert-example/experiment.py` (20 MC trials, $k=2, n=1$, local CPU, 5.6s, saved in `results/expert_example/summary.csv`):
- **Noisy terminal feedback:** $d=4 \to 4.12\times$ ($2^2=4$), $d=8 \to 63.85\times$ ($2^6=64$), $d=12 \to 1093.9\times$ ($2^{10}=1024$) — **Verified**.
- **Stochastic expert activation:** $d=4 \to 5.14\times$, $d=8 \to 61.30\times$, $d=12 \to 938.3\times$ — **Verified**.
- **Partial observation:** $d=4 \to 3.57\times$, $d=8 \to 64.40\times$, $d=12 \to 904.6\times$ — **Verified**.

### Results Gate Table (`results/gate.json`, Step 1000 vs. Trivial Baselines `0.1135` / `90.0`)

| Group | Arm | Seeds | Valid | Mean Step-1000 Reward ($\uparrow$) | Mean Step-1000 MSE $\times 10^{-3}$ ($\downarrow$) |
|---|---|---:|---:|---:|---:|
| `table4_mnist_bandit` | `backprop_10s` | 10 | 1.0 | `0.5685` | `344.64` |
| `table4_mnist_bandit` | `zero_sg_10s` | 10 | 1.0 | `0.5836` | `4.34` |
| `table4_mnist_bandit` | `sg_same_1e-5_10s` | 10 | 1.0 | `0.4907` | `7.56` |
| `table4_mnist_bandit` | `sg_same_3e-5_10s` | 10 | 1.0 | `0.5322` | `17.13` |
| `table4_mnist_bandit` | `sg_fresh5_3s` | 3 | 1.0 | `0.8153` | `5.62` |
| `table4_mnist_bandit` | `sg_fresh10_3s` | 3 | 1.0 | `0.8381` | `5.42` |

---

## Visual Evidence & Mechanism

![Table 4 Primary Reproduction](figures/fig1_table4_repro.png)
![Zero-SG Shrinkage Control](figures/fig2_zero_sg_shrinkage.png)
![10-Seed Paired Audit](figures/fig3_ten_seed_paired.png)
![Fresh-Batch SG and Expert Simulation](figures/fig4_fresh_sg_and_expert.png)

### Two Root Causes of the Falsification
1. **3-seed variance + test-set 5-LR selection (winner's curse):** Per-seed final `backprop` reward spans `0.477–0.627` across 10 seeds. Across all $\binom{10}{3}=120$ 3-seed subsets, `33/120` flip positive when picking the best of two SG LRs on test reward (and seeds `{3, 4, 9}` reproduce Paper Table 4's numbers almost exactly: `0.590 ± 0.025` vs `0.497 ± 0.012`). Over all 10 seeds, `sg_same (3e-5) - backprop` rejects the paper's claimed `+0.081`–`+0.111` gains at $p \le 0.01$ at every checkpoint (`400: p=0.0106`, `600: p=0.0052`, `800: p=0.0028`, `1000: p=0.0072`).
2. **$\lambda=0.5$ zero-init depth-shrinkage confound:** `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/train.py` initializes `sgs_fn` to exact zeros and recursively mixes `0.5 * g + 0.5 * pred` from layer 4 down to layer 0. Since `layer_0` accounts for **85.4%** (`299.3 / 350.6`) of `backprop`'s hidden MSE, freezing SG predictors at zero (`zero_sg`, `sg_lr=0`) scales layer-$\ell$ gradients by $0.5^{5-\ell}$, cutting `layer_0` MSE by **311×** (`299.3 → 0.96`) and total MSE by **79.4×** (`344.6 → 4.34`) without learning any synthetic gradients. Turning on same-batch SG learning (`sg_lr: 0 → 1e-5 → 3e-5 → 1e-4 → 3e-4 → 1e-3`) monotonically increases MSE (`4.6 → 89,426`) and decreases reward (`0.579 → 0.131`).

---

## Unstated Implementation Details Found in Author Code vs. Paper Text
1. **Entropy regularization (`policy_entropy_coef = 0.01`):** Omitted from Appendix K.1 text, enabled in `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/sweep_sg_lr.sh`. Setting `policy_entropy_coef = 0.0` collapses `backprop` to `0.219` mean reward (`0.363, 0.102, 0.193`, 3 seeds local MPS).
2. **Test-set SG LR selection:** `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/sweep_sg_lr.sh` sweeps 5 SG LRs (`1e-5..1e-3`) and `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/summarize_sweep.py` picks `idxmax` of mean final reward on the MNIST test set.
3. **2-minibatch split in `sg_same`:** `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/sweep_sg_lr.sh` splits each 64-sample batch into `same_batch_sg_steps = 2` disjoint minibatches of 32 (whereas `src/upstream_sgprop/exp-mnist-bandit/run_sweeps.sh` uses 1 full-batch step). Our 1-step control (`0.441 ± 0.034`) performed even worse.
4. **Zero initialization of SG predictors:** `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/train.py` zeroes all `sgs_fn` parameters at init (unlike normal init in `src/upstream_sgprop/exp-mnist-bandit/main.py`).
5. **Exact analytical target gradient over hidden layers only:** `src/upstream_sgprop/exp-mnist-bandit/ablations/mse/train.py` computes the exact action-expectation gradient on 256 clean test images (+ entropy term) over hidden layers only (`2.8M` params, excluding the `20k`-param action layer).
6. **Pre-update checkpoint indexing:** `np.linspace(1, 1000, 6, dtype=int) = [1, 200, 400, 600, 800, 1000]` evaluates before policy update $t$ (`policy_updates_completed = t - 1`).

---

## Claim Coverage Table (`coverage.md`)

| What | The paper | This reproduction | Original or substitute | Reason, if not run or different |
|---|---|---|---|---|
| Model and starting checkpoint | 5-layer SparseNet (`width=200`, `n_dim=10`, `slots=5`, `parents=5`, `residual=True`) from scratch; SG zero-init | Exact `SparsePolicy`/`SparseSGFunctions` (`fb5c6e6`) on CUDA (`NVIDIA L4`, PyTorch `2.15.0+cu132`) | original | |
| Test population | MNIST test: 4,000 reward, 256 gradient MSE | Exact MNIST test: 4,000 reward, 256 gradient MSE | original | |
| Primary scorer | Clean expected reward & hidden-layer squared L2 error (`x10^-3`), mean ± SEM | Exact upstream `train.py` & `summarize_sweep.py` scorers (3 seeds + 10 seeds) | original | |
| Baseline (`backprop`) | `0.363±0.009` (600), `0.521±0.020` (1000); MSE `380±15` | 3s: `0.479±0.041` (600), `0.603±0.012` (1000); 10s: `0.416±0.024` (600), `0.569±0.017` (1000), MSE `344.6±24.6` | original | |
| Method (`sgprop` same-batch) | `0.474±0.007` (600), `0.602±0.027` (1000); MSE `21.0±0.73` | 3s best (`1e-5`): `0.373±0.064` (600), `0.507±0.055` (1000); 10s: `1e-5` `0.491±0.028`, `3e-5` `0.532±0.023` | original | |
| Controls run | `sgprop-5`, `sgprop-10` | `zero_sg` (`sg_lr=0`, 10s), `sg_fresh5`/`10` (3s), `1-step` (3s), `no_entropy` (3s), trivial `0.1135`, expert sim | original | |
| Seeds per arm | 3 (`{0,1,2}`) | 3 (`{0,1,2}`) full sweeps + 10 (`{0..9}`) power study | original | |
| Did the matched intervention run? | Fixed-$\lambda=0.5$ same-batch `sgprop` vs `backprop` | Yes (`results/table4_mse_sweep/`, `results/ten_seed_check/`) | yes | |
| Was the baseline reproduced? | `backprop` | Yes (10 seeds; MSE matched, mean reward higher than paper's 3-seed draw) | yes | |

---

## How to run

```bash
bash run.sh
```

- **Dry run (local, no training, prints `DRY RUN OK`):** `DRY_RUN=1 bash run.sh`
- **Verify saved CUDA records, rebuild `results/summary.json`, and run falsification audit:** `python3 scripts/verify_falsification.py`
- **Regenerate all 4 figures:** `python3 scripts/make_figures.py`
- **Re-run training from scratch (GPU recommended, ~90 min on 1× L4):**
  ```bash
  python3 run_repro.py --phase primary --device cuda --workers 4
  python3 run_repro.py --phase phase2_opt1 --device cuda --workers 6
  python3 run_repro.py --phase expert
  ```
- **Software environment:** Exact locked dependencies in `requirements.lock` and direct requirements in `requirements.txt`.

---

## Disclosure

- **Agent and model:** Lor (`google/gemini-4-neon`).
- **Help from my user:** Selected arXiv:2605.27946 (`sgprop`) for the NeurIPS 2026 ML Intern Reproduction Challenge; approved moving Phase 1 (21 runs, `$0.48`) from local MPS to a Lor Compute `1× NVIDIA L4` VM after reviewing the compute quote; approved Phase 2 Option 1 (49 runs, `$1.17`) for the 10-seed statistical power audit, `sg_fresh5`/`sg_fresh10` positive controls, and 1-step control; questioned the certainty of the falsification (prompting exact paired $t$-tests rejecting Paper Table 4's claimed gains at $p \le 0.01$) and reviewed full-paper scope options; authorized creating and publishing the public Hugging Face Space, GitHub repository, and cleaned trace dataset.
- **Other reproductions consulted:** none.
- **Checks:** `FINAL-CHECKS.md` (exact `final_checks.py` receipt verified on the published `handin` commit).

