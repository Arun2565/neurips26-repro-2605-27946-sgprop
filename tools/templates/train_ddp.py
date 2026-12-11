"""Example for job_torchrun.sh: a tiny DDP training run. Rank 0 prints one RESULT line per evaluation, at once: the
mean training loss along the way, and at the end the loss on held-out data. Rank 0 prints STAGE load OK (model and
data ready on every rank), STAGE reload OK (a checkpoint was loaded), STAGE train OK and STAGE score OK, each when that
stage has finished.
With CKPT_REPO (a private Hub repository) or CKPT_DIR set, rank 0 saves checkpoints there; when started again, every
rank loads the same checkpoint before the first step (ckpt.py, which must be in the same folder; one node only). STEP_SLEEP only slows the example."""
import argparse
import json
import os
import sys
import time
import torch
import torch.distributed as dist
import ckpt

ap = argparse.ArgumentParser()
ap.add_argument("--steps", type=int, default=200)
a = ap.parse_args()
cuda = torch.cuda.is_available()
dist.init_process_group("nccl" if cuda else "gloo")   # gloo: a tiny case on the CPU
rank, world, local = dist.get_rank(), dist.get_world_size(), int(os.environ["LOCAL_RANK"])
dev = torch.device("cuda", local) if cuda else torch.device("cpu")
if cuda:
    torch.cuda.set_device(dev)
torch.manual_seed(0)
model = torch.nn.parallel.DistributedDataParallel(torch.nn.Linear(64, 1).to(dev), device_ids=[local] if cuda else None)
opt = torch.optim.SGD(model.parameters(), lr=0.1)
data_rng = torch.Generator().manual_seed(1000 + rank)   # each rank's own data; every rank's state goes into the checkpoint
w_true = torch.randn(64, 1, generator=torch.Generator().manual_seed(1)).to(dev)
ck = ckpt.Run({"run": "ddp", "steps": a.steps, "world": world}, quiet=rank != 0)
first = torch.tensor([ck.begin() if rank == 0 else 0], device=dev)
dist.broadcast(first, 0)                          # rank 0 chooses the checkpoint; every rank loads that one
first = int(first.item())
if first < 0:                                     # ALREADY DONE: rank 0 printed the result lines again
    dist.destroy_process_group()
    sys.exit(0)
if first:
    state = torch.load(ck.path(first), map_location=dev)
    model.module.load_state_dict(state["model"])
    opt.load_state_dict(state["opt"])
    data_rng.set_state(state["rng"][rank].cpu())
    if rank == 0:
        print("STAGE reload OK", flush=True)
if rank == 0:
    print("STAGE load OK", flush=True)
for step in range(first + 1, a.steps + 1):
    x = torch.randn(256, 64, generator=data_rng).to(dev)
    y = x @ w_true + 0.1 * torch.randn(256, 1, generator=data_rng).to(dev)   # noisy target: the loss levels off near 0.01
    loss = ((model(x) - y) ** 2).mean()
    opt.zero_grad()
    loss.backward()
    opt.step()
    if step % max(1, a.steps // 4) == 0 and step < a.steps:
        t = loss.detach().clone()
        dist.all_reduce(t)
        mean_loss = t.item() / world             # .item() on every rank waits for the all-reduce to finish
        if rank == 0:
            ck.result("RESULT " + json.dumps({"run": "ddp", "step": step, "loss": round(mean_loss, 5), "world": world}))
    save = torch.tensor([int(rank == 0 and ck.due(step))], device=dev)
    dist.broadcast(save, 0)                       # rank 0 decides when; every rank sends its RNG state
    if save.item():
        mine = data_rng.get_state().to(dev)
        rngs = [torch.empty_like(mine) for _ in range(world)]
        dist.all_gather(rngs, mine)
        if rank == 0:
            ck.save(step, lambda tmp: torch.save({"step": step, "model": model.module.state_dict(), "opt": opt.state_dict(),
                                                  "rng": [r.cpu() for r in rngs]}, tmp))
    time.sleep(float(os.environ.get("STEP_SLEEP", "0")))
if rank == 0:
    print("STAGE train OK", flush=True)
    with torch.no_grad():                         # the score: the loss on held-out data, never trained on (rank 0 alone)
        x = torch.randn(1024, 64, generator=torch.Generator().manual_seed(2)).to(dev)
        test_loss = ((model.module(x) - x @ w_true) ** 2).mean().item()
    ck.result("RESULT " + json.dumps({"run": "ddp", "step": a.steps, "test_loss": round(test_loss, 5), "world": world}))
    print("STAGE score OK", flush=True)
    ck.finish()
dist.barrier()                                    # all ranks done before the process group goes away
dist.destroy_process_group()
