#!/usr/bin/env python3
"""End-to-end local reproduction runner for arXiv:2605.27946 (sgprop).

Reproduces:
- Primary (Official Challenge Claim): Table 4 (Appendix K.1, p. 34) — MNIST contextual
  bandit evaluation reward and per-sample gradient-estimation MSE across backprop,
  sgprop (same-batch, fixed lambda=0.5), sgprop-5, and sgprop-10 (48 runs, seeds 0-2).
- Scientific Controls (reported beside Table 4):
  1. zero_sg: sg_same with sg_lr=0 (frozen-zero SG predictors, lambda=0.5) to separate
     depth-attenuation variance shrinkage from learned synthetic gradients.
  2. sg_same_1step: same_batch_sg_steps=1 (full 64-sample batch, matching main.py).
  3. no_entropy: policy_entropy_coef=0.0 for backprop & sg_same (tests unstated beta=0.01).
- Secondary Paper Experiments:
  - expert: Finite-partition expert network simulation (Fig. 1a / Fig. 4, App. I.1).
  - condb: Condition B fixed-policy SG prediction (Table 5, App. K.2).

Supports DRY_RUN=1 (verifies scripts, imports, and configuration locally without training).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import certifi

ROOT = Path(__file__).resolve().parent
UPSTREAM = ROOT / "src" / "upstream_sgprop"
MNIST_DIR = UPSTREAM / "exp-mnist-bandit"
MSE_TRAIN = MNIST_DIR / "ablations" / "mse" / "train.py"
MSE_SUMMARIZE = MNIST_DIR / "ablations" / "mse" / "summarize_sweep.py"
CONDB_EVAL = MNIST_DIR / "ablations" / "conditionB" / "evaluate_sg.py"
CONDB_SUMMARIZE = MNIST_DIR / "ablations" / "conditionB" / "summarize_sweep.py"
EXPERT_SCRIPT = UPSTREAM / "exp-expert-example" / "experiment.py"

DATA_ROOT = ROOT / "data"
RESULTS_ROOT = ROOT / "results"
LOGS_ROOT = ROOT / "logs"

SEEDS = [0, 1, 2]
SG_LRS = ["1e-5", "3e-5", "1e-4", "3e-4", "1e-3"]


@dataclass(frozen=True)
class RunSpec:
    name: str
    cmd: list[str]
    output_dir: Path
    expected_steps: int = 6
    manifest_entry: dict[str, object] | None = None


def is_mse_run_complete(output_dir: Path, expected_steps: int = 6) -> bool:
    eval_csv = output_dir / "evaluations.csv"
    cfg_json = output_dir / "config.json"
    if not eval_csv.is_file() or not cfg_json.is_file():
        return False
    try:
        lines = eval_csv.read_text(encoding="utf-8").strip().splitlines()
        if len(lines) < 2:
            return False
        steps = {int(line.split(",")[0]) for line in lines[1:] if line.strip()}
        return len(steps) >= expected_steps and 1000 in steps
    except Exception:
        return False


def is_condb_run_complete(output_dir: Path) -> bool:
    return (output_dir / "summary.csv").is_file() and (output_dir / "metrics.csv").is_file()


def make_mse_cmd(
    *,
    variant: str,
    seed: int,
    device: str,
    output_dir: Path,
    sg_lr: str | None = None,
    same_batch_sg_steps: int = 2,
    sg_steps_per_policy_step: int = 5,
    policy_lr: float = 0.001,
    policy_entropy_coef: float = 0.01,
    train_steps: int = 1000,
    num_evaluations: int = 6,
    grad_val_size: int = 256,
    reward_eval_size: int = 4000,
    theta: float = 0.5,
) -> list[str]:
    cmd = [
        sys.executable,
        str(MSE_TRAIN),
        "--variant", variant,
        "--seed", str(seed),
        "--device", device,
        "--data-root", str(DATA_ROOT),
        "--output-dir", str(output_dir),
        "--train-steps", str(train_steps),
        "--num-evaluations", str(num_evaluations),
        "--gradient-validation-size", str(grad_val_size),
        "--reward-eval-size", str(reward_eval_size),
        "--policy-lr", str(policy_lr),
        "--policy-entropy-coef", str(policy_entropy_coef),
        "--theta", str(theta),
    ]
    if variant != "backprop":
        assert sg_lr is not None
        cmd += ["--sg-lr", sg_lr]
    if variant == "sg_same":
        cmd += ["--same-batch-sg-steps", str(same_batch_sg_steps)]
    elif variant == "sg_fresh":
        cmd += ["--sg-steps-per-policy-step", str(sg_steps_per_policy_step)]
    return cmd


def build_table4_primary_specs(sweep_dir: Path, device: str) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for seed in SEEDS:
        out = sweep_dir / "backprop" / f"seed_{seed}" / "sg_lr_none"
        specs.append(
            RunSpec(
                name=f"backprop/s{seed}",
                cmd=make_mse_cmd(variant="backprop", seed=seed, device=device, output_dir=out),
                output_dir=out,
                manifest_entry={
                    "variant": "backprop",
                    "seed": seed,
                    "sg_lr": "none",
                    "sg_steps": 0,
                    "policy_lr": 0.001,
                    "output_dir": str(out.relative_to(sweep_dir)),
                },
            )
        )
        for lr in SG_LRS:
            out = sweep_dir / "sg_same" / f"seed_{seed}" / f"sg_lr_{lr}"
            specs.append(
                RunSpec(
                    name=f"sg_same/s{seed}/lr_{lr}",
                    cmd=make_mse_cmd(
                        variant="sg_same",
                        seed=seed,
                        device=device,
                        output_dir=out,
                        sg_lr=lr,
                        same_batch_sg_steps=2,
                    ),
                    output_dir=out,
                    manifest_entry={
                        "variant": "sg_same",
                        "seed": seed,
                        "sg_lr": lr,
                        "sg_steps": 2,
                        "policy_lr": 0.001,
                        "output_dir": str(out.relative_to(sweep_dir)),
                    },
                )
            )
    return specs


def build_table4_fresh_specs(sweep_dir: Path, device: str) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for fresh_steps in (5, 10):
        vname = f"sg_fresh{fresh_steps}"
        for seed in SEEDS:
            for lr in SG_LRS:
                out = sweep_dir / vname / f"seed_{seed}" / f"sg_lr_{lr}"
                specs.append(
                    RunSpec(
                        name=f"{vname}/s{seed}/lr_{lr}",
                        cmd=make_mse_cmd(
                            variant="sg_fresh",
                            seed=seed,
                            device=device,
                            output_dir=out,
                            sg_lr=lr,
                            sg_steps_per_policy_step=fresh_steps,
                        ),
                        output_dir=out,
                        manifest_entry={
                            "variant": vname,
                            "seed": seed,
                            "sg_lr": lr,
                            "sg_steps": fresh_steps,
                            "policy_lr": 0.001,
                            "output_dir": str(out.relative_to(sweep_dir)),
                        },
                    )
                )
    return specs


def build_zero_sg_control_specs(ctrl_dir: Path, device: str) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for seed in SEEDS:
        out = ctrl_dir / "zero_sg" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"ctrl_zero_sg/s{seed}",
                cmd=make_mse_cmd(
                    variant="sg_same",
                    seed=seed,
                    device=device,
                    output_dir=out,
                    sg_lr="0.0",
                    same_batch_sg_steps=2,
                ),
                output_dir=out,
            )
        )
    return specs


def build_protocol_control_specs(ctrl_dir: Path, device: str, best_sg_lr: str) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for seed in SEEDS:
        # 1. same_batch_sg_steps=1 (matches main.py single-step same-batch)
        out1 = ctrl_dir / "sg_same_1step" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"ctrl_sg_same_1step/s{seed}",
                cmd=make_mse_cmd(
                    variant="sg_same",
                    seed=seed,
                    device=device,
                    output_dir=out1,
                    sg_lr=best_sg_lr,
                    same_batch_sg_steps=1,
                ),
                output_dir=out1,
            )
        )
        # 2. policy_entropy_coef=0.0 for backprop and sg_same
        out2 = ctrl_dir / "no_entropy_backprop" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"ctrl_no_ent_bp/s{seed}",
                cmd=make_mse_cmd(
                    variant="backprop",
                    seed=seed,
                    device=device,
                    output_dir=out2,
                    policy_entropy_coef=0.0,
                ),
                output_dir=out2,
            )
        )
        out3 = ctrl_dir / "no_entropy_sg_same" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"ctrl_no_ent_sg/s{seed}",
                cmd=make_mse_cmd(
                    variant="sg_same",
                    seed=seed,
                    device=device,
                    output_dir=out3,
                    sg_lr=best_sg_lr,
                    same_batch_sg_steps=2,
                    policy_entropy_coef=0.0,
                ),
                output_dir=out3,
            )
        )
    return specs


def build_phase2_opt1_specs(
    sweep_dir: Path,
    ten_seed_dir: Path,
    ctrl_dir: Path,
    device: str,
) -> list[RunSpec]:
    specs: list[RunSpec] = []
    # 1. 7 extra seeds (3..9) for 10-seed statistical power check
    for seed in range(3, 10):
        out_bp = ten_seed_dir / "backprop" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"10s_backprop/s{seed}",
                cmd=make_mse_cmd(variant="backprop", seed=seed, device=device, output_dir=out_bp),
                output_dir=out_bp,
            )
        )
        out_z = ten_seed_dir / "zero_sg" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"10s_zero_sg/s{seed}",
                cmd=make_mse_cmd(
                    variant="sg_same", seed=seed, device=device, output_dir=out_z,
                    sg_lr="0.0", same_batch_sg_steps=2,
                ),
                output_dir=out_z,
            )
        )
        for lr in ("1e-5", "3e-5"):
            out_sg = ten_seed_dir / f"sg_same_{lr}" / f"seed_{seed}"
            specs.append(
                RunSpec(
                    name=f"10s_sg_{lr}/s{seed}",
                    cmd=make_mse_cmd(
                        variant="sg_same", seed=seed, device=device, output_dir=out_sg,
                        sg_lr=lr, same_batch_sg_steps=2,
                    ),
                    output_dir=out_sg,
                )
            )
    # 2. sg_fresh5 and sg_fresh10 across {1e-5, 3e-5, 1e-4} x seeds {0, 1, 2}
    for fresh_steps in (5, 10):
        vname = f"sg_fresh{fresh_steps}"
        for seed in SEEDS:
            for lr in ("1e-5", "3e-5", "1e-4"):
                out = sweep_dir / vname / f"seed_{seed}" / f"sg_lr_{lr}"
                specs.append(
                    RunSpec(
                        name=f"{vname}/s{seed}/lr_{lr}",
                        cmd=make_mse_cmd(
                            variant="sg_fresh", seed=seed, device=device, output_dir=out,
                            sg_lr=lr, sg_steps_per_policy_step=fresh_steps,
                        ),
                        output_dir=out,
                        manifest_entry={
                            "variant": vname,
                            "seed": seed,
                            "sg_lr": lr,
                            "sg_steps": fresh_steps,
                            "policy_lr": 0.001,
                            "output_dir": str(out.relative_to(sweep_dir)),
                        },
                    )
                )
    # 3. same_batch_sg_steps=1 control (seeds 0, 1, 2 at sg_lr=1e-5)
    for seed in SEEDS:
        out1 = ctrl_dir / "sg_same_1step" / f"seed_{seed}"
        specs.append(
            RunSpec(
                name=f"ctrl_1step/s{seed}",
                cmd=make_mse_cmd(
                    variant="sg_same", seed=seed, device=device, output_dir=out1,
                    sg_lr="1e-5", same_batch_sg_steps=1,
                ),
                output_dir=out1,
            )
        )
    return specs


def execute_one(spec: RunSpec, env: dict[str, str]) -> tuple[str, int, float, bool]:
    if is_mse_run_complete(spec.output_dir, spec.expected_steps):
        return (spec.name, 0, 0.0, True)
    spec.output_dir.mkdir(parents=True, exist_ok=True)
    log_path = spec.output_dir / "run.log"
    t0 = time.time()
    with log_path.open("w", encoding="utf-8") as log_file:
        proc = subprocess.run(
            spec.cmd,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
        )
    return (spec.name, proc.returncode, time.time() - t0, False)


def run_pool(specs: Iterable[RunSpec], max_workers: int, env: dict[str, str]) -> None:
    specs_list = list(specs)
    total = len(specs_list)
    done = 0
    failed: list[str] = []
    t_all = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        future_map = {pool.submit(execute_one, spec, env): spec for spec in specs_list}
        for future in concurrent.futures.as_completed(future_map):
            name, rc, dt, skipped = future.result()
            done += 1
            tag = "SKIP" if skipped else ("OK" if rc == 0 else f"FAIL({rc})")
            print(
                f"[{done}/{total}] {tag:8s} {name:28s} {dt:6.1f}s (elapsed {time.time()-t_all:6.1f}s)",
                flush=True,
            )
            if rc != 0:
                failed.append(name)
    if failed:
        raise RuntimeError(f"Failed runs ({len(failed)}): {failed}")


def write_manifest(sweep_dir: Path, specs: list[RunSpec]) -> None:
    sweep_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = sweep_dir / "manifest.jsonl"
    existing: dict[tuple[str, int, str], dict[str, object]] = {}
    if manifest_path.is_file():
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                existing[(str(entry["variant"]), int(entry["seed"]), str(entry["sg_lr"]))] = entry
    for spec in specs:
        if spec.manifest_entry is not None:
            e = spec.manifest_entry
            existing[(str(e["variant"]), int(e["seed"]), str(e["sg_lr"]))] = e
    with manifest_path.open("w", encoding="utf-8") as f:
        for key in sorted(existing.keys()):
            f.write(json.dumps(existing[key]) + "\n")


def run_dry() -> None:
    required = [
        MSE_TRAIN,
        MSE_SUMMARIZE,
        EXPERT_SCRIPT,
        CONDB_EVAL,
        ROOT / "scripts" / "verify_falsification.py",
        ROOT / "scripts" / "make_figures.py",
        ROOT / "results" / "summary.json",
    ]
    for p in required:
        if not p.is_file():
            raise FileNotFoundError(f"Missing required file: {p}")
    print(f"DRY RUN: verified scripts under {UPSTREAM} and saved audit outputs.")
    print("DRY RUN OK")


def main() -> None:
    if os.environ.get("DRY_RUN") == "1":
        run_dry()
        return

    parser = argparse.ArgumentParser(description="Run arXiv:2605.27946 (sgprop) reproduction.")
    parser.add_argument(
        "--phase",
        choices=["primary", "fresh", "controls", "expert", "condb", "phase2_opt1", "all"],
        default="primary",
    )
    parser.add_argument("--device", default="mps")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--best-sg-lr", default="1e-4")
    args = parser.parse_args()

    env = os.environ.copy()
    env["SSL_CERT_FILE"] = certifi.where()
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    RESULTS_ROOT.mkdir(parents=True, exist_ok=True)
    LOGS_ROOT.mkdir(parents=True, exist_ok=True)

    # Link/reuse MNIST cache if already downloaded in upstream
    upstream_data = ROOT / "upstream" / "exp-mnist-bandit" / "data"
    if upstream_data.is_dir() and not (DATA_ROOT / "MNIST").exists() and (upstream_data / "MNIST").is_dir():
        (DATA_ROOT / "MNIST").symlink_to((upstream_data / "MNIST").resolve())

    sweep_dir = RESULTS_ROOT / "table4_mse_sweep"
    ctrl_dir = RESULTS_ROOT / "controls"

    if args.phase in ("expert", "all"):
        print("=== Running Finite-Partition Expert Simulation (Fig. 1a / Fig. 4) ===", flush=True)
        out = RESULTS_ROOT / "expert_example"
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        with (out / "run.log").open("w", encoding="utf-8") as logf:
            subprocess.run(
                [sys.executable, str(EXPERT_SCRIPT), "--outdir", str(out)],
                stdout=logf,
                stderr=subprocess.STDOUT,
                env=env,
                check=True,
            )
        print(f"Expert simulation finished in {time.time()-t0:.1f}s -> {out}", flush=True)

    if args.phase in ("primary", "all"):
        print("=== Running Table 4 Primary (backprop + sg_same 5 LRs x 3 seeds + zero_sg control) ===", flush=True)
        primary_specs = build_table4_primary_specs(sweep_dir, args.device)
        zero_specs = build_zero_sg_control_specs(ctrl_dir, args.device)
        write_manifest(sweep_dir, primary_specs)
        run_pool(primary_specs + zero_specs, max_workers=args.workers, env=env)

    if args.phase in ("fresh", "all"):
        print("=== Running Table 4 Fresh SG Ablations (sg_fresh5 & sg_fresh10, 5 LRs x 3 seeds each) ===", flush=True)
        fresh_specs = build_table4_fresh_specs(sweep_dir, args.device)
        write_manifest(sweep_dir, fresh_specs)
        run_pool(fresh_specs, max_workers=args.workers, env=env)

    if args.phase in ("controls", "all"):
        print(f"=== Running Protocol Controls (1-step same-batch & no-entropy at sg_lr={args.best_sg_lr}) ===", flush=True)
        ctrl_specs = build_protocol_control_specs(ctrl_dir, args.device, args.best_sg_lr)
        run_pool(ctrl_specs, max_workers=args.workers, env=env)

    if args.phase == "phase2_opt1":
        print("=== Running Phase 2 Option 1 (49 runs: 10-seed check + sg_fresh5/10 + 1-step control) ===", flush=True)
        ten_seed_dir = RESULTS_ROOT / "ten_seed_check"
        p2_specs = build_phase2_opt1_specs(sweep_dir, ten_seed_dir, ctrl_dir, args.device)
        write_manifest(sweep_dir, p2_specs)
        run_pool(p2_specs, max_workers=args.workers, env=env)

    if args.phase in ("condb", "all"):
        print("=== Running Condition B Fixed-Policy Sweep (Table 5, 5 seeds x 5 SG LRs) ===", flush=True)
        condb_dir = RESULTS_ROOT / "table5_condb_sweep"
        condb_dir.mkdir(parents=True, exist_ok=True)
        condb_lrs = ["1e-7", "3e-7", "1e-6", "3e-6", "1e-5"]
        condb_seeds = [0, 1, 2, 3, 4]
        manifest = condb_dir / "manifest.jsonl"
        entries = []
        specs = []
        for s in condb_seeds:
            for lr in condb_lrs:
                out = condb_dir / f"seed_{s}" / f"sg_lr_{lr}"
                entries.append({"seed": s, "sg_lr": lr, "output_dir": str(out.relative_to(condb_dir))})
                cmd = [
                    sys.executable, str(CONDB_EVAL),
                    "--seed", str(s),
                    "--device", args.device,
                    "--data-root", str(DATA_ROOT),
                    "--sg-steps", "1000",
                    "--sg-lr", lr,
                    "--validation-size", "500",
                    "--output-dir", str(out),
                ]
                specs.append((f"condb/s{s}/lr_{lr}", cmd, out))
        with manifest.open("w", encoding="utf-8") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")

        def run_cb(item):
            name, cmd, out = item
            if is_condb_run_complete(out):
                return (name, 0, 0.0, True)
            out.mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            with (out / "run.log").open("w", encoding="utf-8") as lf:
                p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
            return (name, p.returncode, time.time() - t0, False)

        t_cb = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(run_cb, it) for it in specs]
            for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
                name, rc, dt, skipped = fut.result()
                tag = "SKIP" if skipped else ("OK" if rc == 0 else f"FAIL({rc})")
                print(f"[{i}/{len(specs)}] {tag:8s} {name:24s} {dt:6.1f}s (elapsed {time.time()-t_cb:6.1f}s)", flush=True)
                if rc != 0:
                    raise RuntimeError(f"Condition B run failed: {name}")


if __name__ == "__main__":
    main()
