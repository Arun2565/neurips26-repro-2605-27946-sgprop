"""Example for job_fanout.sh: one independent run on one GPU. Prints one RESULT line per evaluation, at once: the
training loss halfway, and at the end the loss on held-out data. It prints STAGE load OK (model and data ready),
STAGE reload OK (a checkpoint was loaded), STAGE train OK and STAGE score OK, each when that stage has finished.
With CKPT_REPO (a private Hub repository) or CKPT_DIR set it saves checkpoints there and, when started again,
continues from the newest one (ckpt.py, which must be in the same folder, and which lists the settings). STEP_SLEEP (seconds per step) only slows the example down."""
import argparse
import json
import os
import sys
import time
import torch
import ckpt

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--steps", type=int, default=200)
a = ap.parse_args()
dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
seed = int("".join(c for c in a.run if c.isdigit()) or 0)
torch.manual_seed(seed)
wide, batch = (1024, 512) if dev.type == "cuda" else (64, 256)
model = torch.nn.Sequential(torch.nn.Linear(wide, wide), torch.nn.Tanh(), torch.nn.Linear(wide, 1)).to(dev)
opt = torch.optim.SGD(model.parameters(), lr=0.02)
data_rng = torch.Generator().manual_seed(seed)    # the RNG of the data: its state goes into the checkpoint
w_true = torch.randn(wide, 1, generator=torch.Generator().manual_seed(1)).to(dev) / wide ** 0.5
ck = ckpt.Run({"run": a.run, "steps": a.steps})   # EDIT: every setting that differs between two runs; they name its folder
first = ck.begin()                                # STARTED from step 0, RESUMED from step <n>, or ALREADY DONE
if first < 0:
    sys.exit(0)
if first:
    state = torch.load(ck.path(first), map_location=dev)
    model.load_state_dict(state["model"])
    opt.load_state_dict(state["opt"])
    data_rng.set_state(state["rng"].cpu())       # map_location moved it to the GPU; an RNG state must be on the CPU
    print("STAGE reload OK", flush=True)
print("STAGE load OK", flush=True)
t0 = time.time()
for step in range(first + 1, a.steps + 1):
    x = torch.randn(batch, wide, generator=data_rng).to(dev)
    loss = ((model(x) - torch.tanh(x @ w_true)) ** 2).mean()   # stand-in for one training step
    opt.zero_grad()
    loss.backward()
    opt.step()
    if step % max(1, a.steps // 2) == 0 and step < a.steps:
        sec = (time.time() - t0) / (step - first)
        ck.result("RESULT " + json.dumps({"run": a.run, "seed": seed, "step": step, "loss": round(loss.item(), 5),
                                          "sec_per_step": round(sec, 6), "device": str(dev)}))
    if ck.due(step):                              # model, optimizer, step and RNG state, after the step's update
        ck.save(step, lambda tmp: torch.save({"step": step, "model": model.state_dict(), "opt": opt.state_dict(),
                                              "rng": data_rng.get_state()}, tmp))
    time.sleep(float(os.environ.get("STEP_SLEEP", "0")))
sec = (time.time() - t0) / max(1, a.steps - first)
print("STAGE train OK", flush=True)
with torch.no_grad():                             # the score: the loss on held-out data, never trained on
    x = torch.randn(1024, wide, generator=torch.Generator().manual_seed(2)).to(dev)
    test_loss = ((model(x) - torch.tanh(x @ w_true)) ** 2).mean().item()
ck.result("RESULT " + json.dumps({"run": a.run, "seed": seed, "step": a.steps, "test_loss": round(test_loss, 5),
                                  "sec_per_step": round(sec, 6), "device": str(dev)}))
print("STAGE score OK", flush=True)
ck.finish()
