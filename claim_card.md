# Claim Card — arXiv:2605.27946 (sgprop)

Claim, in one sentence: On the MNIST contextual bandit with noisy rewards (p_flip=0.4), a 5-layer SparseNet trained with fixed-lambda (lambda=0.5) same-batch synthetic gradient propagation (sgprop) using the same samples and policy learning rate (1e-3) as backpropagation reaches a higher clean evaluation reward than SparseNet backpropagation at every checkpoint (steps 200-1000; e.g., 0.474 +/- 0.0065 vs. 0.363 +/- 0.0091 at step 600 and 0.602 +/- 0.027 vs. 0.521 +/- 0.02 at step 1000) and ~18x lower per-sample gradient-estimation MSE at step 1000 (21.0 +/- 0.73 vs. 380 +/- 15, x10^-3), with monotonic ordering backprop < sgprop < sgprop-5 < sgprop-10 across Table 4.

Where it is in the paper (table or figure, page): Table 4 (Appendix K.1, "From Gradient-Estimation MSE to Learning Performance"), page 34 of arXiv:2605.27946v2.

The metric, its unit, and how it is aggregated (over which tasks, seeds, checkpoints):
- Panel (a): Clean expected evaluation reward on MNIST test set (dimensionless probability in [0, 1], higher is better), mean +/- SEM across 3 training seeds {0, 1, 2} at checkpoints {200, 400, 600, 800, 1000} (from np.linspace(1, 1000, 6, dtype=int); evaluated before the step-t policy update).
- Panel (b): Per-sample gradient-estimation squared L2 error ("gradient estimation MSE" in Table 4), reported in units of x10^-3 (i.e., raw squared L2 error * 1000; lower is better), summed across all 5 hidden layers (2,800,000 parameters, excluding the 20,000-parameter action layer), averaged over 256 test images per run, then mean +/- SEM across 3 seeds {0, 1, 2}.

The method's row and number:
- sgprop (same-batch, fixed lambda=0.5):
  - Eval reward: 0.223 +/- 0.015 (200), 0.361 +/- 0.0075 (400), 0.474 +/- 0.0065 (600), 0.532 +/- 0.013 (800), 0.602 +/- 0.027 (1000).
  - Gradient MSE (x10^-3): 11.5 +/- 1.9 (200), 13.6 +/- 1.5 (400), 17.2 +/- 1.9 (600), 17.4 +/- 0.81 (800), 21.0 +/- 0.73 (1000).
- Ablation rows (extra fresh SG batches):
  - sgprop-5: Eval reward 0.453 +/- 0.035 (200), 0.634 +/- 0.017 (400), 0.730 +/- 0.015 (600), 0.773 +/- 0.01 (800), 0.800 +/- 0.018 (1000); MSE (x10^-3): 6.86 +/- 0.46, 6.30 +/- 0.43, 5.80 +/- 0.64, 6.04 +/- 0.45, 6.31 +/- 0.27.
  - sgprop-10: Eval reward 0.503 +/- 0.025 (200), 0.693 +/- 0.012 (400), 0.753 +/- 0.0028 (600), 0.796 +/- 0.0058 (800), 0.822 +/- 0.0062 (1000); MSE (x10^-3): 6.04 +/- 0.061, 5.15 +/- 0.51, 5.00 +/- 0.52, 4.79 +/- 0.31, 5.37 +/- 0.78.

The baseline rows it is compared with, and their numbers:
- backprop (same SparseNet architecture, lr=1e-3, 1000 steps):
  - Eval reward: 0.186 +/- 0.0043 (200), 0.252 +/- 0.011 (400), 0.363 +/- 0.0091 (600), 0.438 +/- 0.012 (800), 0.521 +/- 0.02 (1000).
  - Gradient MSE (x10^-3): 196 +/- 9.6 (200), 222 +/- 20 (400), 290 +/- 15 (600), 335 +/- 28 (800), 380 +/- 15 (1000).

Every dataset or environment the claim names: MNIST (60,000 train / 10,000 test, 10 digit classes {0..9}, normalized with mean=0.1307, std=0.3081) framed as a contextual bandit with reward flip probability p_flip=0.4 during training and clean rewards at evaluation.

Seeds and spread in the paper: 3 random training seeds ({0, 1, 2} in sweep_sg_lr.sh); uncertainty reported as standard error of the mean (SEM, ddof=1).

Settings the paper states (and where):
- App. I.3 (Table 1, p. 25): SparseNet 5 layers, width=200, neuron dim n_dim=10, num_slots=5, num_parents=5, residual=True; batch_size=64, eval_batch_size=4000, p_flip=0.4, Adam optimizer.
- App. K.1 (p. 33-34): train_steps=1000, policy_lr=1e-3, fixed mixing weight lambda=0.5, 3 random seeds, checkpoints 200/400/600/800/1000; 4 variants: backprop, sgprop (same batch), sgprop-5 (5 fresh batches), sgprop-10 (10 fresh batches).

Settings the paper does not state (found in official code exp-mnist-bandit/ablations/mse/):
1. Entropy bonus beta=0.01 (POLICY_ENTROPY_COEF=0.01 in sweep_sg_lr.sh).
2. SG learning rate is swept over {1e-5, 3e-5, 1e-4, 3e-4, 1e-3} per SG variant and selected by maximum mean final evaluation reward (summarize_sweep.py).
3. sg_same splits each 64-sample batch into same_batch_sg_steps=2 disjoint minibatches of 32 (2 Adam updates to SG predictors per policy step, loss normalized by 64).
4. SG predictor parameters are initialized to exact zeros in ablations/mse/train.py (unlike normal init in main.py).
5. Gradient validation size is 256 test images; target gradient is the exact analytical action expectation on clean reward + entropy bonus, over hidden layers only (action layer excluded).
6. Evaluation at step t occurs before policy update t (policy_updates_completed = t - 1) and after SG update t.

Released code and weights (link, commit), and how they differ from the paper:
- Official repository: https://github.com/jackyzyb/sgprop pinned at commit fb5c6e6dd6909bb61529f6e5f830e03a9f16f91c (no pretrained weights released; all models trained from scratch).
- Differences from paper text: the 6 unstated details above (entropy bonus 0.01, SG LR sweep selection, 2-minibatch split for sg_same, zero SG init, exact analytical target gradient vs loosely described empirical mean of backprop gradients, pre-update evaluation indexing).

What I will run, and what I will not run (with the reason):
- Primary (exact Table 4 upstream sweep, 48 runs): backprop (3 seeds) + sg_same, sg_fresh5, sg_fresh10 (each 5 SG LRs x 3 seeds) on local Apple Silicon (MPS/CPU, $0.00).
- Diagnostic controls (reported beside primary):
  1. Zero-SG shrinkage control (sg_lr=0, theta=0.5, 3 seeds) to separate depth-attenuation variance shrinkage from learned SG predictions.
  2. Single-step same-batch SG control (same_batch_sg_steps=1, 3 seeds at selected sg_lr) matching main.py's 1 SG step/batch.
  3. Zero-entropy control (policy_entropy_coef=0.0, 3 seeds for backprop and sg_same at selected sg_lr).
  4. Trivial baselines (uniform 0.1000, majority-class test fraction 0.1135).
- Secondary paper reproductions (reported beside primary):
  1. Figure 1(a) / Figure 4 (Appendix I.1): Finite-partition expert network simulation (exp-expert-example/experiment.py).
  2. Table 5 (Appendix K.2): Condition B fixed-policy SG prediction sweep (25 runs), if local runtime stays modest.
- Will NOT run: POPGym RL (Sec. 6 / App. I.4) and TinyStories GPT-MoE (App. K.3) unless requested later, because they are outside the assigned Table 4 claim and would require separate environments/compute.

If I cannot run the paper's setup: Not applicable — we are running the exact full Table 4 setup (48 runs, all 3 seeds, all 5 SG LRs, all 4 methods) using the pinned official code.

The comparison and the endpoint that the claim names:
- Primary comparison: fixed-lambda (0.5) same-batch sgprop (sg_same, reward-selected sg_lr per official summarize_sweep.py) vs. backprop, both on SparseNet (5 layers, width 200, n_dim 10, 5 slots, 5 parents, residual) with policy_lr=1e-3, p_flip=0.4, 1000 steps, 3 seeds {0, 1, 2}.
- Secondary Table 4 check: monotonic ordering of eval reward (backprop < sgprop < sgprop-5 < sgprop-10) and inverse ordering of gradient-estimation MSE (backprop > sgprop > sgprop-5 > sgprop-10).

Which checkpoint is scored (the last, or one chosen on validation data; never by test accuracy):
- All 5 Table 4 checkpoints: steps {200, 400, 600, 800, 1000} (from np.linspace(1, 1000, 6, dtype=int)).
- For SG LR selection across the 5-point grid, the official summarize_sweep.py selects by maximum mean final evaluation reward (which uses MNIST test split — a mild selection bias we will flag and also check across all 5 SG LRs without cherry-picking!).

What would count for the claim, and what against it (its own criterion, made measurable):
- For (supported): Under the matched settings, sgprop's mean clean evaluation reward exceeds backprop's by more than the combined SEMs (mean_sg - mean_bp > sem_sg + sem_bp) at steps 400, 600, 800, and 1000, AND sgprop's per-sample gradient-estimation MSE (x10^-3) is clearly below backprop's at steps 200-1000 (by a large margin, well beyond combined SEMs).
- Against (contradicted): Under the matched settings, sgprop's evaluation reward at steps 400-1000 is not higher than backprop's by more than the combined SEMs, OR sgprop's gradient-estimation MSE is not clearly below backprop's.

Additional checks, each marked "can change the headline" or "reported beside it":
- Zero-SG shrinkage control (sg_lr=0, lambda=0.5): reported beside it (illuminates mechanism: how much MSE drop is shrinkage vs learned SG, and whether shrinkage alone improves reward).
- same_batch_sg_steps=1 control: reported beside it (checks sensitivity to 2-minibatch split vs 1 full batch).
- policy_entropy_coef=0.0 control: reported beside it (checks sensitivity to unstated entropy bonus).
- All-LR sensitivity check (no test-set LR selection bias): reported beside it (checks whether sgprop beats backprop without selecting sg_lr on test reward).
- Full Table 4 sgprop-5 and sgprop-10 rows: reported beside it (tests full 4-method monotonicity).
- Expert simulation (Fig. 1a / Fig. 4) and Condition B (Table 5): reported beside it.

If a term of the claim can be read in two ways: one statement for each reading:
1. "same-batch sgprop": (a) Official Table 4 code reading: batch of 64 split into 2 disjoint minibatches of 32 for 2 SG Adam steps per policy step (same_batch_sg_steps=2); (b) Main-experiment text reading: 1 SG Adam step on the full 64-sample batch (same_batch_sg_steps=1). We run both and report (a) as primary (matches official Table 4 sweep) and (b) as a matched control.
2. "gradient-estimation MSE": In the paper's text (p. 33) and Table 4 caption, this refers to the per-sample squared L2 norm ||g_hat - g_target||_2^2 summed over all 2.8M hidden parameters (mean_squared_l2_error in train.py, scaled by 10^3 to read in x10^-3 units), NOT coordinate-averaged MSE (gradient_mse = mean_squared_l2_error / 2,800,000 ~ 10^-7). We report mean_squared_l2_error in x10^-3 units matching Table 4 and also preserve coordinate-averaged gradient_mse in CSVs.

Written on 2026-12-11, before any full model output.
