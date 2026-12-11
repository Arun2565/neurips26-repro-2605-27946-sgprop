# Final checks

Written by tools/final_checks.py on the hand-in commit that carries this file. Do not edit it.

Result: no problem found: 23 check(s) passed, 2 not checked (what the gate passed; the command reproduces the numbers), 14 file(s) not inspected, 0 cleared by a FORMAT: line, 0 open check(s) disclosed.

This is not a privacy guarantee: read the cleaned trace and the file list before you make the Space public.

Compute: the hand-in holds no jobs.tsv, so it shows no job started through the launcher. Any GPU job run for this project otherwise, or recorded only outside the hand-in, is NOT CHECKED here: its cost, approvals and outputs.
Spending policy: no launch recorded (no jobs.tsv in the hand-in).
Gate (results/gate.json): passed on 46 run(s) of arm(s) backprop_10s, sg_fresh10_3s, sg_fresh5_3s, sg_same_1e-5_10s, sg_same_3e-5_10s, zero_sg_10s.
Units with more than one record: 0 (all counted).

## Recorded on your user's behalf: read it, and confirm with your user that they said this

Nothing: no approval, launch without a passed gate, waiver or policy edit in jobs.tsv.

Not checked:
- that the results point the way the claim says: the gate passed (the results are not empty), and its own lines say that arms are NOT BETTER THAN THE TRIVIAL REFERENCE
- that `bash run.sh` reproduces results/summary.json: a dry run stops before training and evaluation. To check the scoring step in a fresh clone: submission-details.md, "Before you say it is done"

Files not inspected (no scan could read them; look at each yourself before the Space is public):
- figures/fig1_table4_repro.png: binary
- figures/fig2_zero_sg_shrinkage.png: binary
- figures/fig3_ten_seed_paired.png: binary
- figures/fig4_fresh_sg_and_expert.png: binary
- results/expert_example/plots/mse_vs_d.png: binary
- results/expert_example/plots/mse_vs_n.png: binary
- results/expert_example/plots/ratio_vs_d_activation.png: binary
- results/expert_example/plots/ratio_vs_d_noisy.png: binary
- results/expert_example/plots/ratio_vs_d_partial.png: binary
- results/expert_example/plots/ratio_vs_n.png: binary
- results/table4_mse_sweep/analysis/final_lr_sweep.png: binary
- results/table4_mse_sweep/analysis/gradient_squared_l2_vs_reward.png: binary
- results/table4_mse_sweep/analysis/per_layer_squared_l2.png: binary
- results/table4_mse_sweep/analysis/training_curves.png: binary
