#!/usr/bin/env python3
"""launch_job.py: a script of the experiment-jobs skill. It runs on this machine; it starts your own job through the lor command.
It launches one Lor compute job safely: no duplicates, one request key per launch, a receipt.

Usage (any working directory; receipts go to ./jobs.tsv, state to ./.jobs/):
  python3 launch_job.py --name myexp-smoke-1 --description "smoke test" \\
      --resources '{"workers":1,"accelerator":{"kind":"COMPUTE_ACCELERATOR_KIND_GPU","model":"H100","countPerWorker":1}}' \\
      --spec @spec.bundled.json --cluster <cluster from my_jobs.py --clusters> \\
      --max-runtime-seconds 900 --estimated-runtime-seconds 600

The prices first, before anything is submitted:
  python3 launch_job.py --quote <the same arguments as the launch>
prints the node line, the cost scenarios and the two tiers side by side for this plan, whatever the amount, then
"QUOTE ONLY: nothing was submitted." (exit 0). It makes no create call, writes no request key and no receipt, and
does not ask whether the name is free; it reads the prices from `lor compute clusters` and prints nothing else of
that listing. With a spending policy (.jobs/policy.json) it also says whether the launch would be held, and by
what. The tier is your user's choice, unless they have already chosen or delegated it: quote, ask once,
then launch.

What it does:
  1. Refuses if a job of yours with this --name is not finished, and prints that job's ID. Only your own jobs are
     looked at (the creator filter of my_jobs.py; without it, the launches this launcher recorded for this folder,
     outside the project): never anyone else's, and never a job known only from a copied ./jobs.tsv.
  2. Makes a request key and saves it in .jobs/<name>.key before calling create.
  3. If create is slow or fails, or no job ID or receipt was saved, the launch is UNCONFIRMED, not absent: Lor can
     make the job before this machine saves its ID. Run the SAME command again: it reuses the saved key, so Lor
     returns the job it already made instead of making (and billing) a second one. Use --new-key only when you know
     that no job of that name exists (ask your user to look at the Task's Compute section, or lor compute get on a job ID): an empty local record is no proof.
  4. While create waits, it checks whether an approval request for this name is waiting: the account owner
     must then approve it. That is not a failure. Tell your user and keep the command running while the card is
     open. Automatic approval still asks when Lor cannot read the balance, or when the balance does not cover the
     cost of the whole nodes. If the card lapses
     unanswered, the same command asks again (same key: no second job). If your user denied it, do not run it
     again without their word.
  5. Reads the job ID from create's {job, operation, estimate}, checks it with lor compute get,
     appends a receipt to jobs.tsv, and prints the two commands to run next, each as its own shell call, with notify_on_exit left on:
       python3 wait_job.py <job-id> --stop-after-end 5 [--stop-at-usd X]   the waiter: it runs until the job ends
       python3 wait_job.py <job-id> --alarm    exits 7 when the waiter has a warning that needs your decision
     For a job with more than one worker the waiter is printed without --stop-after-end: one worker's JOB END
     is not the end of the job, and the waiter does not yet tell the workers apart.
Name every job of one project with one prefix (myexp-smoke-1, myexp-pilot-1, myexp-main-1; put your own word
for myexp): then  python3 my_jobs.py myexp-  shows them all.

The receipt (printed, and in the note column of jobs.tsv) says what was launched and what it bills:
  digest   the first 12 characters of BUNDLE_SHA256 from the spec's env (the code bundle), or, without a bundle,
           of the SHA-256 of the spec text; "request" is a short checksum of the rest of the request (spec without
           the bundle, resources, time limit, tier).
  node     from `lor compute clusters`: GPUs per node and the price per GPU-hour of your tier. Billing is per
           node, e.g. "asked 1 GPU; a node has 8; alone on a node it bills 8 x $2.00 = $16.00/h". If the price or
           the cluster cannot be read it says "rate unknown".
  cost     two scenarios for the estimated runtime, not guarantees: at the requested shape (GPUs asked x price x
           hours, which is what the create estimate quotes), and alone on its node (all the node's GPUs x price x
           hours, which is what is billed when no other job of your organisation shares the node). A node-hour costs
           the same whether one of its GPUs works or all of them: for a job that asks for part of a node it also
           prints what several such runs cost as parallel lanes of one job, and one after another.
  --budget-usd X   a trigger for this job, not a cap. It is recorded, and the wait command is printed with
           --stop-at-usd X: the waiter reads this job's spend at each poll (every 2 minutes or less) and stops the job
           when it reads X or more. The final spend can pass X by one polling interval of the whole node's cost plus
           the shutdown: the receipt prints that margin in dollars. To stay under a limit, pass the limit minus the
           margin. It counts one job: the total over your jobs is yours to add up (my_jobs.py <prefix> --spend).
           A restarted job gets a new full time limit, so the time limit bounds one attempt only.
           WARNING if the estimate alone on its node is above X: the waiter would stop the job before it finishes.
Before it submits, it checks jobs.tsv and warns or refuses at the moment of a known mistake:
  - REFUSED (exit 2) if the last finished job FAILED and this launch is unchanged (same digest and request; the
    request covers the resources, the tier, the time limit and what the job can reach: hosts, full internet, bucket
    mounts, pod config, network, GPU type and cluster; the image and secrets are in the spec).
    Read the failed log, run the job's command here on a tiny case (a few steps) and fix it, then launch. --retry-unchanged overrides, for
    failures that were not in the code (time limit, preemption, network).
  - If the last two failed jobs have the same failure signature (wait_job.py writes it), it prints the three
    steps for that signature (stuck-jobs.md, J3), then continues.
  - REFUSED (exit 2) if the spec's command or the bundled .sh and .py files stop Ray or every Python process
    (`ray stop`, `pkill`/`killall` on ray or python) on a line that is not a comment: on clusters that run on
    Ray the job itself runs on Ray, and Lor then runs the whole job again from the start. One PROBLEM line per hit. --allow-kill overrides.
  - If a waiter of an unfinished job has died, it says so and prints the command that starts it again.
  - Many jobs smaller than their node (each is billed its whole node): WARNING at the 5th such launch here within
    30 minutes, or with 4 such jobs not yet ended; REFUSED (exit 2) with 8 such jobs not yet ended, unless
    --many '<reason>' (your user wants separate jobs). Jobs of whole nodes are not counted. The cheaper way is one
    job with the units side by side (templates/job_fanout.sh). The worked example (a smoke job, a pilot, a main
    job) launches three.
  - A spending policy, only when the project has one (.jobs/policy.json; another skill's installer may write it):
      {"pilot_allowance_usd": <dollars>, "gate_record": "<path, e.g. results/gate.json>"}
    The project's committed cost is the reported spend of its ended jobs in jobs.tsv (the estimate alone on its node
    where none is reported), the estimates alone on their nodes of jobs not ended, and this job's. Within the
    pilot allowance (what may be committed before the check of the pilot's records has been run; an approval does not
    raise it; your user can set another with --pilot-allowance-usd <dollars> '<their words>', recorded) nothing
    changes. Past it the create is REFUSED (exit 2; nothing
    submitted; the first line, "ERROR: REFUSED, no job and no RECEIPT: ... NEXT: <one action>", is kept by a filter on
    ERROR or RECEIPT) until the gate record says "passed" and --approved '<their answer>' --plan-usd <total> covers the
    total; later launches within an approved total pass. --no-gate '<reason>' sets a missing or failed gate aside;
    --waive-policy '<their words>' turns the policy off for the project. Each is kept in the receipt.
    A job whose cost cannot be read is held, short or long, also under an approved plan: the ways on are to read the
    price again (in a minute, or name a cluster with --cluster) or the user's recorded go-ahead, --unpriced-ok
    '<their words>'. An unreadable policy file is refused with how to fix it.
  - MAIN RUN? (advice, nothing refused) only when the project also has tools/results_gate.py and no policy: a job above 20 minutes,
    larger in GPUs x estimated seconds than every earlier launch here, after a job here SUCCEEDED, while
    results/gate.json holds no passing gate written after the last job ended. It prints the two commands that
    check the records and says to send your user the plan card first.
  Each such block is named in the receipt's note ("advice ..."), with "gpusec" and "limit" (the time limit).
  - WARNING if the job asks for fewer GPUs than a node has and is estimated above 20 minutes (you pay the node).
  - --unit-seconds S --units N: seconds per unit of work (step, item, run) measured in the pilot, and how many
    units this job does. WARNING if --max-runtime-seconds is below 1.3 x S x N. Without them, a job estimated
    above 20 minutes gets a WARNING that its time limit is a guess.

Network: by default the job reaches Lor's package hosts and the Hugging Face hosts, and nothing else: the launcher
passes one --egress-allow per host of DEFAULT_HOSTS below (Hugging Face, with its CDN and xet hosts); every node
reaches Lor's package hosts already. Add a host your job needs with --egress-allow <host> (repeatable), for example
codeload.github.com (GitHub archives) or raw.githubusercontent.com (raw files).
On a cluster that cannot enforce a host list, the create is accepted and the job fails when it is dispatched, with the
reason "cannot enforce egress_allow": the waiter says so, with the two ways on.
--full-internet gives the job the full public internet instead (--pod-config templates/internet.yaml, the label
lor.compute/internet: "true"); use it only when your user has said so. It is refused together with --egress-allow.
A job estimated at more than 20 minutes gets a WARNING unless the spec's env names a place for checkpoints that
outlives the job's machine (CKPT_REPO with the HF_TOKEN secret, a private Hub repository; CKPT_DIR on a bucket mounted
with a secret; or RESUME_FROM): a job that is preempted, or whose machine is lost, starts again from the beginning, on
an empty disk (either tier). A job with more than 30 minutes of estimated runtime exposed to preemption (preemptible
tier, or nonpreemptible past --protect SECONDS or the 24-hour default limit) without a writable off-node checkpoint
destination (CKPT_REPO with the HF_TOKEN secret, or CKPT_DIR on a bucket mounted with a secret) is REFUSED (exit 2;
nothing submitted) unless --protect SECONDS leaves at most 30 minutes unprotected or --no-checkpoint '<reason>'
(recorded in the receipt) is given.
--protect SECONDS (1 to 604800) launches a job that is not stopped for other work: it passes --tier nonpreemptible
and --nonpreemptible-time-limit-seconds SECONDS. Lor's help says that from when the job first runs it bills at the
nonpreemptible price for SECONDS, then at the preemptible price, and keeps running; on a node it shares with another
nonpreemptible run of your organisation the nonpreemptible price stays. A job smaller than its node may share it with
such a run, so the drop is not certain for it. So the plan it prints before it
submits is: for a job of whole nodes, min(T, SECONDS) at the nonpreemptible price (T: the estimated runtime); for a
job smaller than its node, the whole of T, with the possible saving apart, as not in the plan. The extra cost against
the preemptible tier is those hours x (nonpreemptible price - preemptible price) x GPUs, at the requested shape and
alone on its nodes (the same count of billed GPUs as the node line: whole nodes per worker); "extra cost unknown", and
no number, when a price, the node size or the GPU count cannot be read. After the limit, check price_per_gpu_hour in
the job's record (it prints the command). A lost machine can still restart it, so the job still needs a place to
resume from.
A launch that names no tier (neither --tier nor --protect) and whose estimated runtime costs $3 or more alone on its
nodes prints the two totals again (TIER of this launch), as a record: it is on the preemptible tier, the place to
choose is the quote, and the user's choice goes into your project's notes (for example decisions.md). With --tier
preemptible or --protect SECONDS the choice is stated and the block is not printed. It refuses nothing.
What the spec says about checkpoints is reported as what it names, never as "it resumes": CKPT_REPO with the HF_TOKEN
secret names a private Hub repository; CKPT_DIR under a path that --bucket-mounts mounts names a mounted bucket path;
CKPT_DIR anywhere else is on the job's own disk, which is lost at a restart, so the job will not resume. Whether a
job really continues is shown only by testing one resume on a tiny case, on an empty disk (running-jobs.md, "Restarts").
It is refused together with --tier preemptible. The request checksum and the receipt carry it.
Also passed to lor compute create: --tier (default preemptible), --max-restarts (default 0), --gpu,
--bucket-mounts, --network, --pod-config (your own file. With the label lor.compute/internet in it, pass
--full-internet as well; with --full-internet, your file must carry the label: the launcher adds nothing to it).
Run from the skill's own folder (scripts/ beside its SKILL.md) instead of your project's tools/, it refuses before
anything is submitted and prints the installers to run and the same command through tools/ (--quote and --help still
answer there).
Exit codes: 0 launched, 1 create failed or not verified, 2 refused (in place, duplicate name, bad input, an unchanged
relaunch of a failed job, many jobs, no off-node checkpoints on a preemptible job over 30 minutes, or the spending policy),
3 create still waiting when --create-timeout ran out (rerun the same command).
(The waiter it prints, wait_job.py, has its own: 0 to 6, and 7 for --alarm; see its --help.)
"""
import argparse
import atexit
import base64
import datetime
import glob
import hashlib
import io
import json
import math
import os
import re
import shutil
import string
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import my_jobs  # noqa: E402  (beside this file: who the user is, and the listing of their own jobs only)

ACTIVE = ["accepted", "pending", "provisioning", "running", "recovering", "cancelling"]
# The hosts a job reaches by default, besides Lor's own package hosts. A wildcard matches one subdomain level only
# (Lor's help), so the CDN and xet hosts that Hugging Face redirects to are named. The Hub chooses its CDN host by
# where the job runs: us.gcp.cdn.hf.co from a GCP cluster, us.aws.cdn.hf.co from another provider's. Lor's package hosts are reached by
# every node and are not passed. GitHub archives (codeload.github.com) and raw files (raw.githubusercontent.com) are
# not among them: add them with --egress-allow when a job needs them.
DEFAULT_HOSTS = [
    "huggingface.co", "hf.co", "*.hf.co", "*.huggingface.co", "*.xethub.hf.co", "*.gcp.cdn.hf.co", "*.aws.cdn.hf.co"]
INTERNET_LABEL = "lor.compute/internet"
SCALE = float(os.environ.get("WAIT_JOB_TIME_SCALE", "1"))  # for the skill's test suite only: makes the waits short
TOOLS = os.path.dirname(os.path.abspath(__file__))
SHOWN = os.path.relpath(TOOLS) if not os.path.relpath(TOOLS).startswith("..") else TOOLS  # tools/ when run from the project


def lor(args, timeout=120):
    """Run a lor command; return (exit code, stdout, stderr). A timeout counts as a failure."""
    try:
        p = subprocess.run(["lor"] + args, capture_output=True, text=True, errors="replace", timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after %ss" % timeout


def active_jobs_named(name):
    """Your own unfinished jobs with this name: [{job_id, state}]. Who you are is read from a job that this launcher
    itself created (my_jobs.who: its record outside the project, never ./jobs.tsv, which a copied or shared project
    carries from someone else), and only that creator's jobs are listed. If it cannot be read, only this folder's
    recorded launches are looked at, one by one: a job of anyone else never reaches the output, whatever its name."""
    creator, read, here = my_jobs.who()
    if creator:
        pages, more = my_jobs.own_pages(creator, active=True)
        if pages is None or more:
            sys.exit("Could not check for an unfinished job named %s (the job listing could not be read). Try again; not submitting." % name)
        return [j for j in my_jobs.matching(pages, name, creator) if j["name"] == name]
    found = []
    for job_id, job_name in here:
        if job_name == name:
            job = read.get(job_id)
            if not (isinstance(job, dict) and job.get("state")):
                code, out, err = lor(["compute", "get", "--job-id", job_id], timeout=60)
                try:
                    job = json.loads(out) if code == 0 else None
                except ValueError:
                    job = None
                if not (isinstance(job, dict) and job.get("state")) and "not_found" not in err:   # unreadable or empty is unknown, not ended
                    sys.exit("REFUSED: your earlier job %s named %s (in jobs.tsv) cannot be read now, so whether it still runs is unknown;\n"
                             "  a second launch could bill twice. NEXT: run this command again in a minute (or check it: lor compute get\n"
                             "  --job-id %s). Not submitting." % (job_id, name, job_id))
            if isinstance(job, dict) and my_jobs.shown(job)["state"].lower() in ACTIVE:
                found.append(my_jobs.shown(dict(job, name=name, job_id=job_id)))
    return found


def waiting_approvals(name):
    code, out, _ = lor(["compute", "approval", "list"], timeout=60)
    whole = re.compile(r"(?<![A-Za-z0-9_.-])%s(?![A-Za-z0-9_.-])" % re.escape(name))   # the whole name: pilot-1 is not pilot-10
    return [line for line in out.splitlines() if line.strip() and whole.search(line)] if code == 0 else []


def without_identities(obj):
    """The create response without the fields that name accounts, tasks or sessions: .jobs/ may be shared."""
    private = re.compile(r"owner|creator|created_by|user|email|org_id|organization|task_id|session|sandbox")
    if isinstance(obj, dict):
        return {k: without_identities(v) for k, v in obj.items() if not private.search(k)}
    if isinstance(obj, list):
        return [without_identities(v) for v in obj]
    return obj


CREATE_FIELDS = ("job_id", "name", "state", "cluster_id", "tier", "max_runtime_seconds", "estimated_runtime_seconds", "created_at")


def plain_fields(resp):
    """The create response as kept in .jobs/: the job's plain fields named in CREATE_FIELDS and the estimate's plain
    values, nothing else (no env, no description, no account fields): .jobs/ may be shared."""
    job = resp.get("job", resp) if isinstance(resp, dict) else {}
    out = {"job": {k: job[k] for k in CREATE_FIELDS if isinstance(job.get(k), (str, int, float)) and not isinstance(job.get(k), bool)}}
    est = resp.get("estimate") if isinstance(resp, dict) else None
    if isinstance(est, dict):
        out["estimate"] = {k: v for k, v in est.items() if k in ("cost", "currency", "gpu_hours", "price_per_gpu_hour")
                           and isinstance(v, (str, int, float)) and not isinstance(v, bool)}
    return out


def recent_failures():
    """How many of the last finished jobs in jobs.tsv FAILED in a row (the waiter writes those lines)."""
    if not os.path.exists("jobs.tsv"):
        return 0
    states = [c[4] for c in (line.rstrip("\n").split("\t") for line in open("jobs.tsv", errors="replace"))
              if len(c) > 4 and c[4] in ("SUCCEEDED", "FAILED", "CANCELLED")]
    n = 0
    for st in reversed(states):
        if st != "FAILED":
            break
        n += 1
    return n


def history():
    """The lines of jobs.tsv as lists of columns (time, name, job_id, request_key, state, cost, note)."""
    if not os.path.exists("jobs.tsv"):
        return []
    rows = [line.rstrip("\n").split("\t") for line in open("jobs.tsv", errors="replace")]
    return [c + [""] * (7 - len(c)) for c in rows if len(c) > 4]


def receipt_budget(job_id):
    """' --stop-at-usd X' when the launch receipt of this job in jobs.tsv records a budget ("budget $X"), else ''."""
    try:
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            m = re.search(r"(?:^|; )budget \$([0-9.]+)", c[6]) if len(c) > 6 and c[2] == job_id else None
            if m:
                return " --stop-at-usd %g" % float(m.group(1))
    except OSError:
        pass
    return ""


def receipt_workers(rows, job_id):
    """The worker count that the launch receipt of this job records ("workers N" in its note); 1 if none."""
    for c in rows:
        if c[2] == job_id and note_field(c[6], "workers").isdigit():
            return int(note_field(c[6], "workers"))
    return 1


def finished(rows):
    """The lines that wait_job.py wrote: jobs that ended, oldest first."""
    return [c for c in rows if c[4] in ("SUCCEEDED", "FAILED", "CANCELLED")]


LINE_BREAKS = r"[;\t\r\n\x0b\x0c\x1c-\x1e\x85\u2028\u2029]+"   # the item separator and every line break
NOTE_SEP = "; "   # between the items of a ledger note; free text in an item never holds ";" (clean() removes it)


def note_items(note):
    """The items of a ledger note, as the launcher and the waiter write them: "<field> <value> ..." joined by "; "."""
    return (note or "").split(NOTE_SEP)


def note_field(note, word):
    """The value of a field of a ledger note, read ONLY in the form it is written: at the start of an item
    ("<word> <value>"), never inside free text (a check's reason, the user's words), which may hold any word.
    "request" is written inside the digest item: "digest <d> request <r>"."""
    for item in note_items(note):
        m = re.match(r"digest \S+ request (\S+?)(?:;|$|\s)", item) if word == "request" else \
            re.match(r"%s (\S+?)(?:;|$|\s)" % re.escape(word), item)
        if m:
            return m.group(1)
    return ""


def has_item(note, word):
    """True if an item of the note is this field: the word alone, or the word and its value or its words."""
    return any(item == word or item.startswith(word + " ") for item in note_items(note))


def launch_digest(spec_text, rest):
    """(digest, request): what was launched. digest is the code bundle's checksum (BUNDLE_SHA256 in the spec's env),
    or the checksum of the spec text; request is a checksum of everything else that this launch asks for."""
    try:
        spec = json.loads(spec_text)
        env = {e.get("name"): e.get("value") for e in spec.get("env", [])}
    except (ValueError, AttributeError, TypeError):
        spec, env = None, {}
    if "JOB_NAME" in env:   # the job's name in its env (the end marker) is not part of what was launched
        spec["env"] = [e for e in spec["env"] if e.get("name") != "JOB_NAME"]
        spec_text = json.dumps(spec, sort_keys=True)
    if env.get("BUNDLE_SHA256"):
        digest = str(env["BUNDLE_SHA256"])[:12]
        spec["env"] = [e for e in spec["env"] if not re.fullmatch(r"BUNDLE_\d+|JOB_NAME", str(e.get("name")))]
        spec_text = json.dumps(spec, sort_keys=True)
    else:
        digest = hashlib.sha256(spec_text.encode()).hexdigest()[:12]
    return digest, hashlib.sha256(json.dumps([spec_text] + rest).encode()).hexdigest()[:8]


SIGNATURE_STEPS = {
    "oom": ["Make it smaller: a smaller batch or shorter sequences, and one process per GPU.",
            "Measure the memory in a one-GPU smoke job (print torch.cuda.max_memory_allocated()) before you take a full node.",
            "Only then launch the full job, with that measured size."],
    "killed": ["Exit 137 or 'Killed' is usually the machine's memory, not the GPU's: load less data at once, use fewer data workers.",
               "Run the job's command here on a tiny case (a few steps) and watch its memory; then one smoke job that prints `free -g`.",
               "Only then launch the full job."],
    "import": ["Run the job's own command here on a tiny case (a few steps) until it gets past its imports.",
               "Add the missing package to the requirements that the job installs; then run one smoke job.",
               "Only then launch the full job."],
    "path": ["Run the job's own command here on a tiny case (a few steps) until it finds its files.",
             "Use paths under $WORK and files that are in the code bundle; then run one smoke job.",
             "Only then launch the full job."],
    "timeout": ["Measure the seconds per unit of work (step, item, run) in the pilot's log.",
                "Set --max-runtime-seconds to at least 1.3 x seconds x units, and pass --unit-seconds and --units so this is checked.",
                "Save a checkpoint every few minutes and load it at start (CKPT_REPO, as the templates do), so a second attempt continues."],
    "manifest": ["Read the MISSING lines at the end of the failed log: they name the results or stages that were not printed.",
                 "Run the job's command here on a tiny case until every stage and result of manifest.json is printed.",
                 "Only then launch again; rerun only what is missing."],
    "": ["Read the last 50 lines of the failed log: the first error, not the last line.",
         "Reproduce it here: run the job's command on this machine on a tiny case (a few steps), and fix it there.",
         "Run one smoke job; only then launch the full job."],
}
NOT_IN_THE_CODE = ("timeout", "interrupted")


def same_failure_twice(rows):
    """If the last two finished jobs FAILED with the same signature, that signature; else None."""
    done = finished(rows)
    if len(done) < 2 or any(c[4] != "FAILED" for c in done[-2:]):
        return None
    a, b = (note_field(c[6], "sig") for c in done[-2:])
    return a if a and a == b else None


def signature_text(sig):
    steps = SIGNATURE_STEPS.get(sig, SIGNATURE_STEPS[""])
    return ("SAME FAILURE TWICE: the last two jobs FAILED with the signature %s. Another launch will not fix it. Do these\n"
            "three steps first (stuck-jobs.md, J3):\n" % sig
            + "\n".join("  %d. %s" % (i + 1, t % {"tools": SHOWN}) for i, t in enumerate(steps)))


def unchanged_failure(rows, digest, request):
    """The last finished job, if it FAILED and was launched with this digest and request; else None."""
    done = finished(rows)
    if not done or done[-1][4] != "FAILED":
        return None
    last = done[-1]
    if note_field(last[6], "digest") == digest and note_field(last[6], "request") == request:
        return last
    return None


def refusal_text(last, digest):
    sig, log = note_field(last[6], "sig"), note_field(last[6], "log")
    return ("REFUSED: the last job (%s) FAILED%s, and this launch is the same code and request (digest %s). The same job\n"
            "will fail the same way and be paid for again. Do these three steps:\n"
            "  1. Read the end of the failed log:  tail -n 50 %s\n"
            "  2. Reproduce it here: run the job's command on this machine on a tiny case (a few steps), and fix it.\n"
            "  3. Bundle the fixed code again (the digest changes), then run this launch command again.\n"
            "If the failure was not in the code (%s), run this same command with --retry-unchanged.\n"
            "REFUSED: the same code and request as the last job, which FAILED. NEXT: tail -n 50 %s, fix it on the tiny case and"
            " bundle again; or, if it was not the code, this same command with --retry-unchanged."
            % (last[1], " with the signature %s" % sig if sig else "", digest, log or "logs/%s.log" % last[1],
               "this one looks like it: " + sig if sig in NOT_IN_THE_CODE else "a time limit, a preemption, the network",
               log or "logs/%s.log" % last[1]))


def pid_alive(pid):
    """True if a process with this PID exists (portable: no /proc, so it works on macOS too)."""
    if not pid or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True   # it exists, under another user
    except OSError:
        return False
    return True


def stale_waiters(rows):
    """Text for each waiter lock in .jobs/ whose process is gone while its job has no end line in jobs.tsv."""
    ended = {c[2] for c in finished(rows)}
    out = []
    for name in sorted(os.listdir(".jobs")) if os.path.isdir(".jobs") else []:
        if name.startswith("wait-") and name.endswith(".lock") and name[5:-5] not in ended:
            try:
                pid = int(open(os.path.join(".jobs", name)).read().strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if not pid_alive(pid):
                out.append("WAITER DIED: nothing is watching job %s (its waiter, PID %d, is gone). The job may still run and\n"
                           "cost money. Start the waiter again, as its own command:\n  python3 %s/wait_job.py %s%s"
                           % (name[5:-5], pid, SHOWN, name[5:-5], ("" if receipt_workers(rows, name[5:-5]) > 1 else " --stop-after-end 5")
                              + receipt_budget(name[5:-5])))
    return out


def billed_gpus(gpus, per_node, workers=1):
    """The GPUs billed when the job is alone on its nodes: whole nodes per worker (each worker is its own machine).
    The same count for the receipt's node line, the cost scenarios and the --protect lines."""
    workers = max(1, workers)
    per_worker = -(-gpus // workers)
    return workers * per_node * -(-per_worker // per_node)


def number_or(v, default):
    try:
        x = float(v)
        return x if math.isfinite(x) else default
    except (TypeError, ValueError):
        return default


def node_shape(clusters_json, cluster, model, tier, gpus, workers=1):
    """(text, GPUs per node or None, dollars per hour or None) for the receipt, from `lor compute clusters`.
    Never 0 for an unknown price: it says "rate unknown"."""
    asked = "asked %d GPU%s" % (gpus, "" if gpus == 1 else "s")
    try:
        found = [(c, g) for c in json.loads(clusters_json).get("clusters", []) for g in c.get("gpu_types", [])
                 if g.get("model") == model and (not cluster or c.get("cluster_id") == cluster) and my_jobs.is_gpu(g)]
    except (ValueError, AttributeError, TypeError):
        found = []
    if not found:
        return "%s; node size and rate unknown (%s not read from lor compute clusters)" % (asked, cluster or "the cluster"), None, None
    key = "preemptible_price_per_gpu_hour" if tier == "preemptible" else "price_per_gpu_hour"

    def bill(cg):   # this job's bill per hour on that cluster: the GPUs it bills (whole nodes) x the price; -1 if unknown
        n, p = int(number_or(cg[1].get("gpus_per_node"), 0)), number_or(cg[1].get(key), -1.0)
        return billed_gpus(gpus, n, workers) * p if n > 0 and p >= 0 else -1.0
    if not cluster and len(found) > 1:   # Lor may place the job on any of them: price it at the dearest bill, never the first listed
        unpriced = [cg[0].get("cluster_id") for cg in found if bill(cg) < 0]
        if unpriced:
            return ("%s; rate unknown: %s, one of the %d clusters that offer it, has no price here; name one with --cluster"
                    % (asked, unpriced[0], len(found))), None, None
        found.sort(key=lambda cg: -bill(cg))
    c, g = found[0]
    where = "" if cluster else (" (on %s; you named no --cluster)" % c.get("cluster_id") if len(found) == 1 else
                                " (priced at the dearest of %d clusters that offer it, %s; you named no --cluster)" % (len(found), c.get("cluster_id")))
    per_node = int(g.get("gpus_per_node") or 0)
    try:
        price = float(g.get("preemptible_price_per_gpu_hour" if tier == "preemptible" else "price_per_gpu_hour"))
    except (TypeError, ValueError):
        price = None   # not given: unknown (a price given as 0 is a known zero)
    if not per_node:
        return "%s; node size unknown; rate unknown%s" % (asked, where), None, None
    billed = billed_gpus(gpus, per_node, workers)
    nodes = billed // per_node
    if price is None or price < 0:
        return "%s; a node has %d; rate unknown%s" % (asked, per_node, where), per_node, None
    if billed > gpus:
        text = "%s; a node has %d; alone on %s it bills %d x $%.2f = $%.2f/h%s" % (
            asked, per_node, "a node" if nodes == 1 else "%d nodes" % nodes, billed, price, billed * price, where)
    else:
        text = "%s; a node has %d; it bills %d x $%.2f = $%.2f/h%s" % (asked, per_node, billed, price, billed * price, where)
    return text, per_node, billed * price


POLL_SECONDS = 120  # the longest time between two reads of the spend by wait_job.py --stop-at-usd


def tier_prices(clusters_json, cluster, model):
    """(nonpreemptible, preemptible) dollars per GPU-hour from `lor compute clusters`; None for one that cannot be read."""
    try:
        found = [g for c in json.loads(clusters_json).get("clusters", []) for g in c.get("gpu_types", [])
                 if g.get("model") == model and (not cluster or c.get("cluster_id") == cluster) and my_jobs.is_gpu(g)]
    except (ValueError, AttributeError, TypeError):
        found = []
    if not cluster:   # the dearest placement, as node_shape prices it
        found.sort(key=lambda g: -number_or(g.get("price_per_gpu_hour"), -1.0))

    def price(key):
        try:
            v = float(found[0].get(key))
            return v if math.isfinite(v) and v >= 0 else None   # a known 0 is a price; only missing or unreadable is None
        except (IndexError, TypeError, ValueError):
            return None
    return price("price_per_gpu_hour"), price("preemptible_price_per_gpu_hour")


def whole_nodes(gpus, per_node, workers=1):
    """True if the job asks for every GPU of the nodes it is billed for."""
    return bool(per_node) and billed_gpus(gpus, per_node, workers) == gpus


def protect_extra(gpus, per_node, prices, estimated_seconds, protect, workers=1):
    """(dollars at the requested shape, dollars alone on its nodes) that --protect adds against the preemptible tier
    for the estimated runtime T: hours x (nonpreemptible - preemptible price) x GPUs, where the second number counts
    the GPUs of billed_gpus (whole nodes per worker). The hours at the nonpreemptible price are min(T, SECONDS) for a
    job of whole nodes (the price drops after SECONDS: Lor's help), and T for a job smaller than its node (the plan
    is the full price: the drop does not apply on a node shared with another nonpreemptible run of the
    organisation, which a job smaller than its node may do). None if a price or the node size
    is not known."""
    high, low = prices
    if not per_node or high is None or low is None:
        return None
    hours = (min(estimated_seconds, protect) if whole_nodes(gpus, per_node, workers) else estimated_seconds) / 3600.0
    return hours * (high - low) * gpus, hours * (high - low) * billed_gpus(gpus, per_node, workers)


def protect_saving(gpus, per_node, prices, estimated_seconds, protect, workers=1):
    """For a job smaller than its node: (dollars at the requested shape, dollars alone on its nodes) saved IF the
    price drops after SECONDS all the same: (T - SECONDS) x the price difference x GPUs. Not in the plan. None if
    unknown, if the job asks for whole nodes (the drop is in its plan), or if T ends before SECONDS."""
    high, low = prices
    if not per_node or high is None or low is None or estimated_seconds <= protect or whole_nodes(gpus, per_node, workers):
        return None
    hours = (estimated_seconds - protect) / 3600.0
    return hours * (high - low) * gpus, hours * (high - low) * billed_gpus(gpus, per_node, workers)


def extra_words(extra):
    return "extra cost unknown" if extra is None else "extra cost $%.2f at the requested shape, $%.2f alone on its node" % extra


BOUGHT = ("the job is not stopped for other work; a lost machine can still restart it; on a node shared with another\n"
          "  nonpreemptible run of your organisation the nonpreemptible price stays")
CHECK_PRICE = ("  After the limit, check the price in the job's record (it prints one number):\n"
               "    lor compute get --job-id <job-id> | python3 -c \"import json,sys; print(json.load(sys.stdin)['spend']['price_per_gpu_hour'])\"")


def protect_text(gpus, per_node, prices, estimated_seconds, protect, workers=1):
    """What --protect buys and what it adds to the cost of the estimated runtime, in both scenarios."""
    high, low = prices
    whole = whole_nodes(gpus, per_node, workers)
    text = "PROTECTED (--protect %d): %s.\n" % (protect, BOUGHT)
    extra = protect_extra(gpus, per_node, prices, estimated_seconds, protect, workers)
    if extra is None:
        return text + ("  Lor's help says that the price drops to the preemptible one after the first %d s of running.\n%s\n"
                       "  extra cost unknown (a price or the node size could not be read from lor compute clusters)" % (protect, CHECK_PRICE))
    billed = billed_gpus(gpus, per_node, workers)
    alone = "alone on its node: " if billed == per_node else "alone on its %d nodes:" % (billed // per_node)
    if whole:
        at_high = min(estimated_seconds, protect)
        hours = at_high / 3600.0
        text += ("  The job asks for whole nodes: it bills at the nonpreemptible price for its first %d s of running and at the\n"
                 "  preemptible price after (Lor's help).\n%s\n"
                 "  Extra cost against the preemptible tier for the estimated %d minutes (%d s of them at the nonpreemptible price):\n"
                 % (protect, CHECK_PRICE, estimated_seconds // 60, at_high))
    else:
        hours = estimated_seconds / 3600.0
        text += ("  The job asks for less than its node%s: plan at the nonpreemptible price for the whole job. Lor's help says that\n"
                 "  the price drops to the preemptible one after the first %d s of running, except on a node shared with another\n"
                 "  nonpreemptible run of your organisation, which a job smaller than its node may share it with.\n%s\n"
                 "  Extra cost against the preemptible tier for the estimated %d minutes, at the nonpreemptible price throughout:\n"
                 % ("" if billed == per_node else "s", protect, CHECK_PRICE, estimated_seconds // 60))
    text += ("    at the requested shape:  %d GPU%s x ($%.2f - $%.2f) x %.2f h = $%.2f\n"
             "    %s      %d GPUs x ($%.2f - $%.2f) x %.2f h = $%.2f" % (
                 gpus, "" if gpus == 1 else "s", high, low, hours, extra[0], alone, billed, high, low, hours, extra[1]))
    if not whole:
        saving = protect_saving(gpus, per_node, prices, estimated_seconds, protect, workers)
        text += "\n  Possible saving if the price drops after %d s all the same (not in the plan): %s" % (
            protect, "none within the estimated runtime." if saving is None
            else "$%.2f at the requested shape, $%.2f alone on its node%s." % (saving[0], saving[1], "" if billed == per_node else "s"))
    return text


RESUME_TEST = ("Whether the job really continues is shown only by testing one resume on a tiny case: stop it after a checkpoint and"
             " start it again on an empty disk (running-jobs.md, \"Restarts\", the checklist).")


def clean_mount_path(raw):
    """Canonical absolute path ignoring '.' and repeated '/', preserving spaces; '' if relative, root, or containing '..'."""
    if not isinstance(raw, str) or not raw.startswith("/"):
        return ""
    parts = [p for p in raw.split("/") if p and p != "."]
    if not parts or ".." in parts:
        return ""
    return "/" + "/".join(parts)


def resume_place(spec_text, bucket_mounts=()):
    """(kind, words): what the spec says about where checkpoints go. Only what the spec shows: nothing here says that
    the job resumes. kind: 'hub', 'bucket', 'other' (RESUME_FROM), 'no-token', 'no-bucket-secret', 'own-disk' or
    'none'; the last four cannot outlive a restart."""
    try:
        spec = json.loads(spec_text)
        env = {e.get("name"): e.get("value") for e in spec.get("env", []) if isinstance(e, dict)}
        raw_refs = [r for k in ("secretRefs", "secret_refs") if isinstance(spec.get(k), list) for r in spec[k]]
        secrets = {r.get("name") for r in raw_refs if isinstance(r, dict) and str(r.get("secret") or "").strip()}
    except (ValueError, AttributeError, TypeError):
        env, secrets = {}, set()
    mounted, anon_mounted = [], []
    for m in bucket_mounts:
        try:
            entry = json.loads(m)
            path = clean_mount_path(entry.get("path")) if isinstance(entry, dict) else ""
            if path:
                (mounted if str(entry.get("secret") or "").strip() else anon_mounted).append(path)
        except (ValueError, KeyError, TypeError):
            pass
    has_repo = bool(str(env.get("CKPT_REPO") or "").strip())
    if has_repo and "HF_TOKEN" in secrets:
        return "hub", "names a private Hub repository for checkpoints"
    raw_ckpt_dir = str(env.get("CKPT_DIR") or "")
    ckpt_dir = clean_mount_path(raw_ckpt_dir) if raw_ckpt_dir.strip() else ""
    in_bucket = bool(ckpt_dir and any(ckpt_dir == p or ckpt_dir.startswith(p + "/") for p in mounted))
    if in_bucket and not (has_repo and str(env.get("CKPT_REQUIRED") or "") == "1"):
        note = " (CKPT_REPO lacks the HF_TOKEN secret, so Hub uploads will not run)" if has_repo else ""
        return "bucket", "names a mounted bucket path" + note
    if has_repo:
        return "no-token", "names CKPT_REPO without the HF_TOKEN secret, so the job cannot reach it: it will not resume"
    if raw_ckpt_dir.strip():
        if ckpt_dir and any(ckpt_dir == p or ckpt_dir.startswith(p + "/") for p in anon_mounted):
            return ("no-bucket-secret",
                    "names CKPT_DIR on a bucket mounted without a secret (read-only), so checkpoints cannot be written: it will not resume")
        return "own-disk", "names CKPT_DIR on the job's own disk, which is lost at a restart: it will not resume"
    if str(env.get("RESUME_FROM") or "").strip():
        return "other", "names RESUME_FROM; what it points at is not checked here"
    return "none", "names no place for checkpoints: after a restart the job begins again from the start"


TIER_ASK_USD = 3.0  # below this cost of the estimated runtime (alone on its nodes, preemptible) the tier is not worth a question


def tier_lines(protect, gpus, per_node, prices, estimated_seconds, workers, spec_text, bucket_mounts):
    """The lines of the two tiers side by side for this plan, alone on its nodes; None when the node size or both
    prices are unknown. Only the tiers whose price the cluster's entry gives are quoted. The protected total is, for a
    job smaller than its node, the whole estimated runtime at the nonpreemptible price; for whole nodes, what
    --protect SECONDS costs as the launcher plans it (SECONDS: --protect if given, else the estimated runtime)."""
    high, low = prices
    if not per_node or (high is None and low is None):
        return None
    billed, hours = billed_gpus(gpus, per_node, workers), estimated_seconds / 3600.0
    seconds = protect if protect is not None else estimated_seconds
    out = []
    cheap = hours * low * billed if low is not None else None
    if cheap is not None:
        out.append("  preemptible:                $%.2f   it can be stopped for other work, and is then run again from the start" % cheap)
    else:
        out.append("  preemptible:                no price for this tier in the cluster's entry: not quoted")
    if high is None:
        out.append("  protected (--protect):      no nonpreemptible price in the cluster's entry: this cluster offers the preemptible tier only")
    else:
        if whole_nodes(gpus, per_node, workers) and low is not None:
            at_high = min(estimated_seconds, seconds) / 3600.0
            full = billed * (at_high * high + (hours - at_high) * low)
            how = "whole nodes: the nonpreemptible price for the first %d s of running, the preemptible price after" % seconds
        else:
            full = hours * high * billed
            how = "the nonpreemptible price for the whole estimated runtime"
        out.append("  protected (--protect %d):%s$%.2f   %s%s; not stopped for other work (a lost machine can still restart it)" % (
            seconds, " " * max(1, 5 - len(str(seconds))), full, "$%.2f more; " % (full - cheap) if cheap is not None else "", how))
    out.append("  Checkpoints: the spec %s.\n  %s" % (resume_place(spec_text, bucket_mounts)[1], RESUME_TEST))
    return out


def tier_quote(protect, gpus, per_node, prices, estimated_seconds, workers, spec_text, bucket_mounts=()):
    """For --quote: the two tiers side by side, always, before anything is submitted."""
    lines = tier_lines(protect, gpus, per_node, prices, estimated_seconds, workers, spec_text, bucket_mounts)
    if lines is None:
        return ("TIERS: no quote: the node size or the prices could not be read from lor compute clusters. See them with\n"
                "  python3 %s/my_jobs.py --clusters   and name the cluster with --cluster." % SHOWN)
    billed = billed_gpus(gpus, per_node, workers)
    return ("TIERS, side by side (alone on its node%s, for the estimated %d minutes):\n%s\n"
            "  The tier is your user's choice. If they have already chosen or delegated it, follow that; otherwise ask once,\n"
            "  and write their answer in your project's notes (for example decisions.md). Then launch: without --protect for preemptible, with it for protected." % (
                "" if billed == per_node else "s", estimated_seconds // 60, "\n".join(lines)))


def tier_choice(tier, protect, gpus, per_node, prices, estimated_seconds, workers, spec_text, bucket_mounts=()):
    """For a preemptible launch above a few dollars: the two totals again, as a record of the tier this launch is on.
    '' when the launch is protected, when it is cheap, or when a price or the node size is not known (no number then).
    The place to choose is the quote (--quote), before the launch."""
    high, low = prices
    if tier != "preemptible" or protect is not None or not per_node or high is None or low is None:
        return ""
    billed = billed_gpus(gpus, per_node, workers)
    if estimated_seconds / 3600.0 * low * billed < TIER_ASK_USD:
        return ""
    return ("TIER of this launch: preemptible (alone on its node%s, for the estimated %d minutes). It is being submitted now;\n"
            "the place to choose a tier is the quote, before launching (--quote).\n%s\n"
            "  No tier was named on the command line. Write your user's choice in your project's notes (for example\n"
            "  decisions.md); to say it here, and not see this block again, pass --tier preemptible or --protect <seconds>." % (
                "" if billed == per_node else "s", estimated_seconds // 60,
                "\n".join(tier_lines(protect, gpus, per_node, prices, estimated_seconds, workers, spec_text, bucket_mounts))))


def cost_scenarios(gpus, per_node, per_hour, estimated_seconds, workers=1):
    """(text to print, text for the receipt note): two scenarios for the cost of the estimated runtime, not guarantees.
    per_hour is the bill of the whole nodes the job touches; '' and 'cost unknown' when the rate is not known.
    For a job that asks for part of a node: what `fit` such runs cost as parallel lanes of one job (they fill the
    node for the same time: one node bill for all of them) and one after another (one node bill each)."""
    if not per_node or per_hour is None:
        return "", "cost unknown (rate unknown)"
    hours = estimated_seconds / 3600.0
    billed = billed_gpus(gpus, per_node, workers)
    price = per_hour / billed
    asked, alone = gpus * price * hours, per_hour * hours
    note = "cost for the estimated %d min: $%.2f at the requested shape, $%.2f alone on its node" % (estimated_seconds // 60, asked, alone)
    text = ("COST SCENARIOS (scenarios, not guarantees) for the estimated %d minutes:\n"
            "  at the requested shape:  %d GPU%s x $%.2f x %.2f h = $%.2f   (the GPUs asked; the bill is per node, below)\n"
            "  alone on its node:       %d GPUs x $%.2f x %.2f h = $%.2f   (a node's cost is split among your organisation's jobs\n"
            "                           on it by the GPUs each holds: alone, this job pays for the whole node)\n"
            % (estimated_seconds // 60, gpus, "" if gpus == 1 else "s", price, hours, asked, billed, price, hours, alone))
    fit = billed // gpus
    if fit >= 2:
        text += ("  The node costs $%.2f an hour whether %d of its GPUs work%s or all %d. If this job is one of several such runs:\n"
                 "    %d runs as parallel lanes of ONE job (templates/job_fanout.sh): %.2f h x $%.2f = $%.2f for all %d, $%.2f per run\n"
                 "    %d runs one after another, each alone on the node:            %d x %.2f h x $%.2f = $%.2f, $%.2f per run\n"
                 % (per_hour, gpus, "s" if gpus == 1 else "", billed, fit, hours, per_hour, alone, fit, alone / fit,
                    fit, fit, hours, per_hour, fit * alone, alone))
    else:
        text += "  The job asks for whole nodes: the two scenarios are the same.\n"
    text += "  A restart adds to every number here. lor compute get shows the spend so far, not the current rate."
    return text, note


def planned_rate(protect, estimated_seconds, gpus, per_node, per_hour, prices, workers=1):
    """The nodes' bill per hour averaged over the estimated runtime: the tier's rate, or with --protect on whole nodes
    the nonpreemptible price for the first SECONDS and the preemptible price after. One function for the launch and
    for --quote, so that both plan the same amount."""
    if protect is None or per_hour is None or not whole_nodes(gpus, per_node, workers) or prices[0] is None or prices[1] is None \
            or estimated_seconds <= protect:
        return per_hour
    share = protect / float(estimated_seconds)
    return billed_gpus(gpus, per_node, workers) * (share * prices[0] + (1 - share) * prices[1])   # a price of 0 is a price


def budget_text(budget, per_hour, alone):
    """(the receipt's words about --budget-usd, a WARNING or ''). The stop is a trigger that wait_job.py polls, for
    this job only: the final spend can pass it by one polling interval of the whole node's cost plus the shutdown.
    The margin printed is two polling intervals of the node's rate: one for the poll, and as much again as an
    allowance for the shutdown, which this tool cannot measure."""
    if budget is None:
        return "no --budget-usd: nothing stops this job at a spend, and a restart gets a new full time limit", ""
    words = ("budget $%.2f: a trigger for this job, not a cap. The waiter reads the spend every %d minutes or less and stops "
             "the job when it reads $%.2f or more; the final spend can pass it" % (budget, POLL_SECONDS // 60, budget))
    if per_hour is None:   # only a missing or unreadable price is unknown: a known 0 is a price
        return words + (". Margin unknown (rate unknown): keep at least %d minutes of the node's cost below your limit"
                        % (2 * POLL_SECONDS // 60)), ""
    margin = 2 * per_hour * POLL_SECONDS / 3600.0
    words += (". MARGIN to keep: about $%.2f (%d minutes of the node's $%.2f/h: one polling interval, and as much again "
              "allowed for the shutdown; an allowance, not a measurement). To stay under a limit L, pass --budget-usd L - %.2f. "
              "It counts this job only: add up your jobs yourself (my_jobs.py <prefix> --spend)"
              % (margin, 2 * POLL_SECONDS // 60, per_hour, margin))
    warning = ""
    if alone is not None and alone > budget:
        warning = ("WARNING: alone on its node this job is estimated at $%.2f, above --budget-usd $%.2f: the waiter would stop\n"
                   "it before it finishes, and what it did is paid for. Make the job smaller or fill the node; or, if your user\n"
                   "accepts the cost, raise --budget-usd." % (alone, budget))
    return words, warning


BLACKWELL = re.compile(r"^G?B[123]\d\d\b")   # B100, B200, B300, GB200, GB300: Blackwell GPUs (sm_100)


def image_warning(spec_text, model):
    """A WARNING when the spec runs the worked example's image (PyTorch 2.5.1, CUDA 12.4) on a Blackwell GPU, which it
    has no kernels for; '' otherwise. The example's image is the imageDigest of templates/spec.json."""
    try:
        example = json.load(open(os.path.join(TOOLS, "templates", "spec.json"))).get("imageDigest")
        image = json.loads(spec_text).get("imageDigest")
    except (OSError, ValueError, AttributeError):
        return ""
    if not example or image != example or not model or not BLACKWELL.match(str(model).upper()):
        return ""
    return ("WARNING: the spec runs the worked example's image (PyTorch 2.5.1, CUDA 12.4) on %s GPUs. It has no kernels for\n"
            "  them: the job fails with 'no kernel image is available'. Use an image whose PyTorch is a CUDA 12.8 or later\n"
            "  build with sm_100 kernels, or a cluster of A100 or H100 GPUs (python3 %s/my_jobs.py --clusters)." % (model, SHOWN))


def runtime_warnings(estimated, limit, unit_seconds, units, gpus, per_node, tier, workers=1):
    """Warnings about the time limit and the node shape, before submitting."""
    out = []
    if per_node and billed_gpus(gpus, per_node, workers) > gpus and estimated > 1200:
        out.append("WARNING: the job asks for %d GPU%s, a node has %d, and it is estimated at %d minutes. Billing is by node: if\n"
                   "no other job of yours shares the node, you pay for all %d GPUs. Fill the node (more runs in this job, one per\n"
                   "GPU: templates/job_fanout.sh), or accept the cost and tell your user."
                   % (gpus, "" if gpus == 1 else "s", per_node, estimated // 60, billed_gpus(gpus, per_node, workers)))
    if unit_seconds and units:
        need = 1.3 * unit_seconds * units
        if limit < need:
            out.append("WARNING: --max-runtime-seconds %d is below 1.3 x %g s x %d units = %d s. The job will be killed at its time\n"
                       "limit before it finishes, and what it did is paid for. Raise the limit, or do fewer units per job."
                       % (limit, unit_seconds, units, need))
    elif estimated > 1200:
        out.append("WARNING: the time limit (%d s) is a guess: no measured unit time was given. A job that reaches its time\n"
                   "limit is killed, and what it did is paid for. Measure the seconds per unit of work (step, item, run) in the\n"
                   "pilot, then pass --unit-seconds S --units N: the limit should be at least 1.3 x S x N." % limit)
    return out


def approval_reminder(name, gpus, est_seconds, est_cost):
    return ("APPROVAL WAIT, 10 minutes: only your user can approve %s; you cannot. Tell them now, in your reply: a card is\n"
            "waiting for the job %s, %d GPU%s, about %d minutes%s. Until it is approved, nothing runs and nothing is\n"
            "billed. Keep this command running while the card is open: the card closes when the command ends. If the card\n"
            "lapses unanswered, this same command asks again (it reuses the key: no second job); tell your user.\n"
            "If your user denied it, do not run it again without their word. Do not change cluster or tier on your own." % (
                name, name, gpus, "" if gpus == 1 else "s", max(1, est_seconds // 60), ", %s" % est_cost if est_cost else ""))


def preemptible_warning(tier, estimated_seconds, spec_text, extra="extra cost unknown", bucket_mounts=()):
    """A warning for a long job whose spec names no place for checkpoints that outlives the job's machine; '' otherwise.
    Both tiers: Lor runs a job again from the start after a preemption, a lost machine or a restart of its runner.
    extra: the words for what --protect <the estimated runtime> would add (extra_words). It never says that a job
    resumes: the spec shows where checkpoints are meant to go, not that they are written or loaded."""
    kind, words = resume_place(spec_text, bucket_mounts)
    if kind == "no-token":
        return ("WARNING: the spec's env has CKPT_REPO, but no secret is passed as HF_TOKEN: without the token the job\n"
                "cannot reach the repository and will not resume. Add to the spec, with the name of the secret your user\n"
                "gives you (secret names are unique per organisation: a common name can pick up someone else's secret):\n"
                "  \"secretRefs\": [{\"secret\": \"<your-secret-name>\", \"name\": \"HF_TOKEN\"}]   (running-jobs.md, \"Restarts\")")
    if estimated_seconds <= 1200 or kind in ("hub", "bucket", "other"):
        return ""
    protect = ("\nOr add  --protect %d : the job is then not stopped for other work (a lost machine can still restart it); %s."
               % (estimated_seconds, extra) if tier == "preemptible" else "")
    restart = ("When a job is preempted, or its machine is lost, Lor runs its command again from the beginning, on an\n"
               "empty disk, with a new full time limit%s." % ("" if tier == "preemptible" else " (a nonpreemptible job is not preempted, but its machine can still be lost)"))
    if kind in ("own-disk", "no-bucket-secret"):
        return ("WARNING: a %s job of about %d minutes, and the spec %s.\n%s\nPut the checkpoints where a restart finds them:\n"
                "CKPT_REPO=<user or organisation>/<name> (a private Hub repository; the token as the secret HF_TOKEN), or CKPT_DIR\n"
                "under a path that --bucket-mounts mounts with a secret.\n%s%s" % (tier, estimated_seconds // 60, words, restart, RESUME_TEST, protect))
    return ("WARNING: a %s job of about %d minutes, and the spec's env has no CKPT_REPO (or CKPT_DIR).\n%s\n"
            "Without a checkpoint that it loads at start, the work so far is lost and paid for again.\n"
            "Set CKPT_REPO=<user or organisation>/<name> in the spec's env (a private Hub repository; the token as the\n"
            "secret HF_TOKEN); the job templates and templates/ckpt.py save there. A mounted bucket path in CKPT_DIR\n"
            "works too.\n%s%s" % (tier, estimated_seconds // 60, restart, RESUME_TEST, protect))


PREEMPTIBLE_CKPT_REFUSE_SECONDS = 1800   # >30 min exposed to preemption is refused without writable off-node checkpoints
DEFAULT_PROTECT_SECONDS = 86400          # server default nonpreemptible time limit for jobs (24 h)
_CKPT_FIX = "set CKPT_REPO (with the HF_TOKEN secret) or CKPT_DIR under --bucket-mounts (with a secret)"
_CKPT_ISSUES = {
    "no-token": ("sets CKPT_REPO without the HF_TOKEN secret", 'add {"secret": "<your-secret-name>", "name": "HF_TOKEN"} to secretRefs'),
    "no-bucket-secret": ("puts CKPT_DIR on a bucket mounted without a secret", 'add "secret" to the --bucket-mounts entry (or set CKPT_REPO with the HF_TOKEN secret)'),
    "own-disk": ("puts CKPT_DIR on the job's own disk", _CKPT_FIX),
    "other": ("sets RESUME_FROM without a writable off-node checkpoint destination", _CKPT_FIX),
    "none": ("has no off-node checkpoints (CKPT_REPO or mounted CKPT_DIR)", _CKPT_FIX),
}


def preemptible_checkpoint_issue(tier, estimated_seconds, spec_text, bucket_mounts=(), protect=None):
    """(words, what, action) when >30 min of estimated runtime is exposed to preemption without writable off-node checkpoints."""
    limit = protect if protect is not None else DEFAULT_PROTECT_SECONDS
    exposed = estimated_seconds if tier == "preemptible" else max(0, estimated_seconds - limit)
    if exposed <= PREEMPTIBLE_CKPT_REFUSE_SECONDS:
        return None
    kind, words = resume_place(spec_text, bucket_mounts)
    if kind in ("hub", "bucket"):
        return None
    problem, fix = _CKPT_ISSUES[kind]
    if tier == "preemptible":
        scope = "preemptible job of about %d minutes (>30 min)" % (estimated_seconds // 60)
    elif protect is not None:
        scope = "job with about %d minutes exposed after --protect %d (>30 min)" % (exposed // 60, protect)
    else:
        scope = "nonpreemptible job with about %d minutes exposed past the 24h default limit (>30 min)" % (exposed // 60)
    return words, "%s %s" % (scope, problem), "%s, use --protect %d, or pass --no-checkpoint '<reason>'" % (fix, estimated_seconds)


def preemptible_checkpoint_refusal(tier, estimated_seconds, spec_text, extra="extra cost unknown", bucket_mounts=(), protect=None):
    """A refusal message when >30 min of estimated runtime is exposed to preemption without writable off-node checkpoints."""
    issue = preemptible_checkpoint_issue(tier, estimated_seconds, spec_text, bucket_mounts, protect)
    if issue is None:
        return ""
    words, what, action = issue
    return (refused(what, action)
            + "\n  The spec %s." % words
            + "\n  When a job is preempted or its machine is lost, Lor runs its command again from the beginning on an empty disk."
            + "\n  Ways on: %s (protected: --protect %d, %s)." % (action, estimated_seconds, extra)
            + "\n  %s" % RESUME_TEST)


KILLS = (
    (re.compile(r"\bray\s+stop\b"), "ray stop"),
    (re.compile(r"\b(?:pkill|killall)\b[^\n]*\b(?:ray|raylet|python3?)\b"), "pkill/killall on ray or python"),
)


RUNS_A_COMMAND = re.compile(r"\b(?:os\.system|os\.popen|os\.exec\w*|subprocess|Popen|check_call|check_output|getoutput)\b")


def without_comment(line):
    """The line up to a comment: a '#' at its start or after a space, outside quotes ("a#b" and '#' are not comments)."""
    quote = None
    for i, ch in enumerate(line):
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1] in " \t;"):
            return line[:i]
    return line


def kill_lint_text(name, text):
    """PROBLEM lines for commands that stop Ray or every Python process, on lines that are not comments. In a Python
    file only lines that run a command (os.system, subprocess, ...) count: a sentence about ray stop in a string is
    not a command."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        code = without_comment(line)
        if name.endswith(".py") and not RUNS_A_COMMAND.search(code):
            continue
        for pattern, what in KILLS:
            if pattern.search(code):
                out.append("PROBLEM %s:%d: %s (%s). On clusters that run on Ray the job itself runs on Ray: stopping Ray, or\n"
                           "  every Python process, makes Lor run the whole job again from the start, and you pay twice. Stop only the processes you started, by\n"
                           "  their PIDs (kill \"$PID\")." % (name, n, code.strip()[:80], what))
    return out


def kill_lint(spec_text):
    """Scan the spec's command and the bundled code (.sh and .py files of the BUNDLE_<n> tar.gz) for such commands."""
    try:
        spec = json.loads(spec_text)
    except ValueError:
        return []
    out = kill_lint_text("spec command", " ".join(str(c) for c in spec.get("command", [])))
    env = {e.get("name"): str(e.get("value", "")) for e in spec.get("env", []) if isinstance(e, dict)}
    parts, i = [], 0
    while "BUNDLE_%d" % i in env:
        parts.append(env["BUNDLE_%d" % i])
        i += 1
    if parts:
        try:
            with tarfile.open(fileobj=io.BytesIO(base64.b64decode("".join(parts)))) as t:
                for m in t.getmembers():
                    if m.isfile() and m.name.endswith((".sh", ".py")):
                        out += kill_lint_text(m.name[2:] if m.name.startswith("./") else m.name, t.extractfile(m).read().decode(errors="replace"))
        except (tarfile.TarError, ValueError, OSError) as e:
            out.append("PROBLEM the code bundle in the spec cannot be read (%s): bundle it again with bundle_code.py" % e)
    return out


def bundled_manifest(spec_text):
    """The text of manifest.json in the spec's code bundle (the outputs the job must produce), or None."""
    try:
        spec = json.loads(spec_text)
        env = {e.get("name"): str(e.get("value", "")) for e in spec.get("env", []) if isinstance(e, dict)}
        parts, i = [], 0
        while "BUNDLE_%d" % i in env:
            parts.append(env["BUNDLE_%d" % i])
            i += 1
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode("".join(parts)))) as t:
            for m in t.getmembers():
                if m.isfile() and m.name.lstrip("./") == "manifest.json":
                    return t.extractfile(m).read().decode(errors="replace")
    except (tarfile.TarError, ValueError, OSError, AttributeError):
        pass
    return None


def unconfirmed_text(what, name, key):
    """What to say when a launch may or may not have made a job: never "no job was created" from a missing ID."""
    return ("UNCONFIRMED: %s. A job named %s may exist all the same, and may be running unwatched: Lor can make it before\n"
            "this machine saves its ID. Run this same command again now: that is how to find out. It reuses the request key\n"
            "%s, so Lor returns that job if there is one (it is then recorded and handed over) and cannot make a second. Or ask your user to look at the Task's Compute section (or lor compute get a job ID you have). Do not add --new-key\n"
            "unless that shows no job named %s: a new key can make a second, billed job." % (what, name, key, name))


GATE_RECORD = os.path.join("results", "gate.json")   # where results_gate.py --out writes, as its --help shows
LONG_SECONDS = 1200   # the launcher's "long job" everywhere: above 20 minutes


def gate_tool():
    """The results gate's path as the user should type it, if the project has it (a tool of another skill,
    installed beside this one in tools/); None otherwise: then nothing about a gate is ever printed."""
    for folder in (TOOLS, "tools"):
        if os.path.isfile(os.path.join(folder, "results_gate.py")):
            return os.path.join(SHOWN if folder == TOOLS else "tools", "results_gate.py")
    return None


def row_time(c):
    """The time of a jobs.tsv line, in seconds since the epoch; None if it cannot be read."""
    try:
        return datetime.datetime.fromisoformat(c[0]).timestamp()
    except (ValueError, TypeError, IndexError):
        return None


def launches(rows):
    """The launch lines of jobs.tsv (launch_job.py writes them; the waiter's end lines are not among them)."""
    return [c for c in rows if c[6].startswith("launched")]


def gpu_seconds(c):
    """GPUs asked x estimated seconds of a launch line ('gpusec N' in its note; older lines: from the node and cost
    words); None if the line does not say."""
    if note_field(c[6], "gpusec").isdigit():
        return int(note_field(c[6], "gpusec"))
    g, m = re.search(r"asked (\d+) GPU", c[6]), re.search(r"estimated (\d+) min", c[6])
    return int(g.group(1)) * int(m.group(1)) * 60 if g and m else None


def gate_status(rec):
    """The status a gate record proves: 'passed' only when the gate of this release wrote it ("gate_version" 2 or more)
    and it checked at least one record ("checked_rows" 1 or more): a pass that checked nothing (a replay, a try-out,
    a hand-written file) does not let a larger run through."""
    if not isinstance(rec, dict):
        return "unreadable"
    if rec.get("try_out"):
        return "try-out only"
    status = str(rec.get("status", "unreadable"))
    version, checked = rec.get("gate_version"), rec.get("checked_rows")
    if status == "passed" and not (isinstance(version, int) and not isinstance(version, bool) and version >= 2):
        return "passed by an older gate (no gate_version 2): run the check again"
    if status == "passed" and not (isinstance(checked, int) and not isinstance(checked, bool) and checked >= 1):
        return "passed with no checked record"
    rows = rec.get("rows")
    if status == "passed" and not (isinstance(rows, list) and rows and all(isinstance(r, dict) for r in rows) and len(rows) >= checked):
        return "passed without its checked rows"
    return status


PLAN_LINE = "Results check on the small test: "


def check_run(rec):
    """('passed'|'failed'|'incomplete', the plan card's line) for a gate record that a real run on records wrote, or
    (None, the NOT RUN line): no record, a try-out's, a replay or a run that checked no record. A failed or incomplete
    check no longer holds a launch: it goes on the plan the user approves. A record of an unexpected shape (valid JSON,
    wrong types) is unreadable: the check counts as not run, which holds a launch past the allowance; it never raises."""
    try:
        return read_check(rec)
    except Exception:   # any shape this reader did not foresee: not run
        return None, PLAN_LINE + "NOT RUN"


def read_check(rec):
    st = gate_status(rec) if isinstance(rec, dict) else "missing"
    checked = rec.get("checked_rows") if isinstance(rec, dict) else None
    rows = rec.get("rows") if isinstance(rec, dict) else None
    ran = (isinstance(checked, int) and not isinstance(checked, bool) and checked >= 1) or (
        checked is None and isinstance(rows, list) and len(rows) > 0)
    if st not in ("passed", "failed", "incomplete") or not ran:
        return None, PLAN_LINE + "NOT RUN"
    listed = rec.get("problems" if st == "failed" else "missing")
    if st != "passed" and listed is not None and not isinstance(listed, list):   # e.g. "problems": 3
        return None, PLAN_LINE + "NOT RUN"
    given = rec.get("plan_line")
    if isinstance(given, str) and given.startswith(PLAN_LINE) and not re.search(LINE_BREAKS.replace(";", ""), given):
        return st, given
    if st == "passed":
        return st, PLAN_LINE + "PASSED on %d run(s)" % (checked if isinstance(checked, int) else len(rows))
    items = [str(x) for x in listed or [] if str(x).strip()]
    reason = ("%d problem(s); first: %s" % (len(items), re.sub(r"^PROBLEM\s*", "", items[0])) if st == "failed" and items
              else "; ".join(items) if items else str(rec.get("gate") or st))
    return st, PLAN_LINE + "%s: %s" % (st.upper(), " ".join(reason.split())[:200])


GATE_RUNS = os.path.join(".jobs", "gate-runs.jsonl")   # results_gate.py appends one line per run inside a project


def gate_runs():
    """The latest REAL run of each record set in .jobs/gate-runs.jsonl (results_gate.py appends one line per run), as
    [{"file", "time", "when", "status", "reason", "rows"}], newest first; None when there is no log (an older project:
    the policy's file alone counts, as before). A malformed line is skipped; nothing here raises."""
    try:
        with open(GATE_RUNS, errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    latest = {}
    for n, line in enumerate(lines):
        try:
            r = json.loads(line)
            if not isinstance(r, dict) or r.get("try_out") is not False or r.get("checked_nothing") is not False:
                continue   # a try-out, a run that checked nothing, or a line of another shape: never a real run
            # S2h-1: a row counts only when every field read here has its type and range; otherwise the WHOLE row is
            # ignored, as if it were not there. Nothing unknown is turned into 0 or into a status.
            st, out, recs, rows, why = r.get("status"), r.get("out"), r.get("records", []), r.get("checked_rows"), r.get("reason", "")
            if st not in ("passed", "failed", "incomplete") or not isinstance(r.get("time"), str):
                continue
            if not (isinstance(rows, int) and not isinstance(rows, bool) and rows >= 0):
                continue
            if not (out is None or (isinstance(out, str) and out)) or not isinstance(recs, list) \
                    or not all(isinstance(x, str) and x for x in recs) or not (why is None or isinstance(why, str)):
                continue
            if not out and not recs:
                continue
            key = tuple(sorted(recs)) if recs else ("out", out)
            when = datetime.datetime.strptime(r["time"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
            latest[key] = {"file": out if isinstance(out, str) and out else recs[0], "time": when, "n": n, "status": st,
                           "reason": " ".join((why or "").split())[:200], "rows": rows,
                           "when": when.strftime("%H:%M UTC")}   # S2j-2: a printed time carries its zone
        except Exception:   # a malformed line (hand-edited, cut short): ignored
            continue
    return sorted(latest.values(), key=lambda x: (x["time"], x["n"]), reverse=True)


def results_check(gate_path, rec):
    """(status, the plan card's line, the file named first) of the results check as the launcher sees it: the latest
    real run of each record set in .jobs/gate-runs.jsonl, with the policy's file as before. Without a log, exactly the
    policy's file (check_run). A failed or incomplete latest run is named first, with its file and time, and a pass is
    said after it, each with its own logged time and no ordering word:
    'FAILED (results/gate-pilot3.json, 19:16): <reason>; PASSED on 18 run(s) (results/gate.json, 19:02)'."""
    st, line = check_run(rec)
    try:
        runs = gate_runs()
    except Exception:
        runs = None
    if not runs:
        return st, line, gate_path
    logged = {r["file"] for r in runs}
    bad = [r for r in runs if r["status"] in ("failed", "incomplete")]
    good = [r for r in runs if r["status"] == "passed"]
    policy_bad = st in ("failed", "incomplete") and gate_path not in logged
    if not bad and not policy_bad:
        if st == "passed" or not good:
            return st, line, gate_path
        return "passed", PLAN_LINE + "PASSED on %d run(s) (%s)" % (good[0]["rows"], good[0]["file"]), good[0]["file"]
    if not bad:   # only the policy's file (not in the log) failed: as before
        return st, line, gate_path
    status = "failed" if any(r["status"] == "failed" for r in bad) else "incomplete"
    first = next(r for r in bad if r["status"] == status)
    # S2h-1: no ordering word between runs: each run named with its own logged time, the reader compares them.
    passed = good[0] if good else (None if st != "passed" else {"rows": None, "file": gate_path, "when": None})
    tail = ""
    if passed:
        n = passed["rows"] if passed["rows"] is not None else (line[len(PLAN_LINE):].split("PASSED on ")[-1].split(" run")[0])
        tail = "; PASSED on %s run(s) (%s%s)" % (n, passed["file"], ", %s" % passed["when"] if passed.get("when") else "")
    return status, PLAN_LINE + "%s (%s, %s): %s%s" % (status.upper(), first["file"], first["when"], first["reason"] or status, tail), first["file"]


def check_block(st, line, gate_path):
    """(the RESULTS CHECK block printed before the create, the ledger note) for a failed or incomplete check."""
    rest = line[len(PLAN_LINE):] if line.startswith(PLAN_LINE) else line
    m = re.match(r"(?:FAILED|INCOMPLETE) \((.*?), (\d\d:\d\d(?: UTC)?)\): (.*)$", rest)
    if m:   # the latest run from the log: '<file>, <HH:MM>: <reason>[, PASSED on N run(s) (<file>[, <HH:MM>])]'
        reason = "%s, %s: %s" % (m.group(1), m.group(2), m.group(3).replace(";", ","))   # ';' would end the item
    else:
        reason = line.split(": ", 2)[-1] if line.count(": ") >= 2 else line
    note = "results-check %s at launch (%s)" % (st, re.sub(LINE_BREAKS, " ", reason)[:200])
    text = ("RESULTS CHECK: %s (%s): %s\n"
            "  It does not lock this launch: it goes on the plan your user approves. The plan's line:\n  %s"
            % (st.upper(), gate_path, reason, line))
    return text, note


def gate_record():
    """(status, time written) of results/gate.json, or (None, None) when there is none, it cannot be read, or the
    try-out wrote it ("try_out": true: a toy job's gate, not yours)."""
    try:
        rec = json.load(open(GATE_RECORD))
        if rec.get("try_out"):
            return None, None
        return str(rec.get("status")), os.path.getmtime(GATE_RECORD)
    except (OSError, ValueError, AttributeError):
        return None, None


def main_run_block(rows, gpus, estimated):
    """(the MAIN RUN? block, its tag for the receipt) or ('', ''). Only when the project has the results gate, a job
    of this folder has SUCCEEDED (records to check), this job is long (above 20 minutes) and larger in GPU-seconds than
    every earlier launch here, and results/gate.json holds no passing gate written after the last job ended. Advice:
    the launch goes on."""
    tool = gate_tool()
    done = finished(rows)
    good = [c for c in done if c[4] == "SUCCEEDED"]
    size = gpus * estimated
    if not tool or not good or estimated <= LONG_SECONDS or any((gpu_seconds(c) or 0) >= size for c in launches(rows)):
        return "", ""
    status, written = gate_record()
    last = row_time(done[-1])
    if status == "passed" and (last is None or written >= last):
        return "", ""
    why, tag = {
        None: ("no gate record yet (%s)" % GATE_RECORD, "none"),
        "passed": ("the gate in %s passed before %s ended: check the newer records too" % (GATE_RECORD, done[-1][1]), "stale"),
        "failed": ("%s says FAILED: fix its PROBLEM lines first" % GATE_RECORD, "failed"),
    }.get(status, ("%s says %s: add what its last line asks for" % (GATE_RECORD, (status or "").upper()), "incomplete"))
    name, log = good[-1][1], note_field(good[-1][6], "log") or "logs/%s.log" % good[-1][1]
    return ("MAIN RUN? This job is larger than any before it, and %s. Before a larger run:\n"
            "  1. mkdir -p results && python3 %s/collect_results.py %s > results/%s.jsonl\n"
            "     python3 %s results/%s.jsonl --by <arm field> --metric <your score> --trivial <MEASURED: the score of one fixed answer> --out %s\n"
            "  2. Send your user the plan card (reproducing.md) and wait for their answer.\n"
            "If your user has already agreed to this run, go on: this is advice, nothing was refused."
            % (why, SHOWN, log, name, tool, name, GATE_RECORD)), "main-run-" + tag


MANY_WINDOW = 1800   # seconds: "in a short time" for the count of launches
MANY_WARN = 5        # the 5th part-node launch in the window, or a 5th part-node job at once: WARNING
MANY_REFUSE = 9      # a 9th at once (8 not ended: a whole 8-GPU node's lanes as separate jobs): REFUSED


def part_node(c):
    """True unless a launch line says its job asks for whole nodes (an unknown node size counts as a part). The node
    words are "a node has M; alone on ... it bills" for a part of a node and "a node has M; it bills" for whole nodes;
    the cost words ("... alone on its node") say nothing of the shape and are not read."""
    if note_field(c[6], "part-node") in ("yes", "no"):
        return note_field(c[6], "part-node") == "yes"
    if "a node has" not in c[6]:
        return True
    return bool(re.search(r"a node has \d+; alone on (?:a node|\d+ nodes) it bills", c[6]))


def many_counts(rows, now):
    """(part-node launches here in the last MANY_WINDOW seconds, part-node jobs launched here and not yet ended).
    A job counts as unfinished until the waiter writes its end line, or for its time limit plus an hour after launch
    (a day when the line does not record the limit), so that a job whose waiter never ran does not count for ever."""
    ended = {c[2] for c in finished(rows)}
    recent = unfinished = 0
    for c in launches(rows):
        t = row_time(c)
        if not part_node(c) or t is None:
            continue
        if now - t <= MANY_WINDOW:
            recent += 1
        limit = int(note_field(c[6], "limit")) if note_field(c[6], "limit").isdigit() else 86400
        if c[2] not in ended and now - t <= limit + 3600:
            unfinished += 1
    return recent, unfinished


def many_text(recent, unfinished, refuse):
    """The WARNING or REFUSED text about many jobs smaller than their node."""
    head = ("MANY JOBS. This is launch %d in %d minutes of a job smaller than its node; %d such job%s not ended.\n"
            "  Each is billed its whole node." % (recent + 1, MANY_WINDOW // 60, unfinished, " has" if unfinished == 1 else "s have"))
    cheaper = ("The cheaper way: one job that runs the units side by side, one per GPU (templates/job_fanout.sh;\n"
               "  job-example.md, section 6).")
    if refuse:
        return (refused("many jobs smaller than their node", "run the units side by side in one job, or add --many '<their reason>'")
                + "\n  %s\n  %s\n  If your user wants separate jobs, run this command again with --many '<their reason>'." % (head, cheaper))
    return "WARNING: %s\n  %s" % (head, cheaper)


POLICY_FILE = os.path.join(".jobs", "policy.json")


def ends_with_next(text):
    """A refusal's text whose last line again carries its reason and its next step, so that the tail of the output
    (| tail -3) is enough. The first line stays the one a filter on ERROR keeps; the last one does not repeat it."""
    lines = text.rstrip("\n").split("\n")
    m = re.match(r"ERROR: REFUSED, no job and no RECEIPT: (.*?)\. NEXT: (.*)$", lines[0])
    if not m or len(lines) == 1:
        return text
    return "\n".join(lines + ["REFUSED: %s. NEXT: %s" % (m.group(1), m.group(2))])


def refused(what, action):
    """The first line of every refusal of these checks: it carries ERROR and RECEIPT, the words that a filter of the
    launcher's output may keep (grep 'JOB_ID|ERROR', grep 'JOB_ID|RECEIPT'), no job ID, and one next action."""
    return "ERROR: REFUSED, no job and no RECEIPT: %s. NEXT: %s" % (what, action)


def cents(dollars):
    """Money in whole cents, for comparisons: 8.46 + 7.60 + 5.44 + 1.00 is 22.50, not 22.500000000000004."""
    return int(round(dollars * 100))


def read_policy():
    """The project's spending policy: None when there is none (the launcher then behaves without one); a dict with
    pilot_allowance_usd (a number, 0 or more) and optionally gate_record; or a string that says what is wrong with it."""
    removed = None
    if not os.path.exists(POLICY_FILE):
        if not os.path.isfile(os.path.join("tools", ".installed-paper-reproduction")):
            return None   # no skill here installs a hold: no policy, as for a project that reproduces no paper
        try:   # the file is gone since install: the hold stays, by what the installer wrote, else by its default
            pol, removed = json.load(open(POLICY_RECORD)), POLICY_RECORD
        except (OSError, ValueError):
            pol, removed = {"pilot_allowance_usd": 6, "gate_record": "results/gate.json"}, "the installer's default"
        if not isinstance(pol, dict):
            pol, removed = {"pilot_allowance_usd": 6, "gate_record": "results/gate.json"}, "the installer's default"
        try:
            allowance = float(pol.get("pilot_allowance_usd", 6))
            if not (math.isfinite(allowance) and allowance >= 0):
                raise ValueError
        except (ValueError, TypeError):
            allowance, removed = 6.0, removed + " (its allowance unreadable: the default $6)"
        return dict(pol, pilot_allowance_usd=allowance, _removed=removed)
    try:
        pol = json.load(open(POLICY_FILE))
        allowance = float(pol["pilot_allowance_usd"])
        if not (math.isfinite(allowance) and allowance >= 0) or not isinstance(pol.get("gate_record", ""), str):
            raise ValueError
        return dict(pol, pilot_allowance_usd=allowance)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "%s cannot be read: it needs {\"pilot_allowance_usd\": <dollars, 0 or more>, \"gate_record\": \"<path>\"}" % POLICY_FILE


POLICY_RECORD = os.path.join("tools", ".policy-installed.json")   # what the installer wrote (paper-reproduction's installer)


def policy_edits():
    """'' or the changes made to .jobs/policy.json since the installer wrote it (its copy in POLICY_RECORD), as
    'pilot_allowance_usd 10 -> 22.5, budget_usd None -> 150'. Nothing when there is no copy to compare with."""
    try:
        now, then = json.load(open(POLICY_FILE)), json.load(open(POLICY_RECORD))
    except (OSError, ValueError):
        return ""
    if not isinstance(now, dict) or not isinstance(then, dict) or now == then:
        return ""
    keys = [k for k in list(then) + [k for k in now if k not in then] if now.get(k) != then.get(k)]
    return ", ".join("%s %s -> %s" % (k, then.get(k), now.get(k)) for k in keys if k not in ("why", "written_by")) or "its notes"


def committed_usd(rows):
    """What the project has committed, from jobs.tsv: the spend of ended jobs (where Lor reported none: the node rate
    times the seconds the waiter saw it running; if it never saw it running, the time from its last sighting of the job
    queued to its end, or else from its launch line to its end line; at most its
    estimate; nothing for a job that never ran; the estimate alone on its node when the lines say none of these) plus the estimate alone on its node of every job not ended. Jobs whose line has no estimate
    count 0, and how many they are is returned too: (dollars, jobs without a number)."""
    ends = {c[2]: c for c in finished(rows)}
    total, unknown = 0.0, 0
    for c in launches(rows):
        alone = note_field(c[6], "alone-usd")
        end = ends.get(c[2])
        m = re.match(r"spend \$?([0-9.]+)$", end[5]) if end else None
        ran = note_field(end[6], "ran-s") if end else ""
        rate = note_field(c[6], "rate-usd-h")
        if m:
            total += float(m.group(1))
        elif end and "log none: the job never ran" in note_items(end[6]):
            pass   # ended without running (the waiter found no log): nothing billed
        elif end and ran.isdigit() and ran != "0" and re.fullmatch(r"[0-9.]+", rate):   # ran-s 0 with a log: it ran, unseen   # spend never reported: the rate x the time it ran
            total += min(float(rate) * int(ran) / 3600.0, float(alone)) if re.fullmatch(r"[0-9.]+", alone) else float(rate) * int(ran) / 3600.0
        elif end and note_field(end[6], "ran-max-s").isdigit() and re.fullmatch(r"[0-9.]+", rate) and re.fullmatch(r"[0-9.]+", alone):
            # the waiter never saw it running, but saw it queued: it ran at most from that sighting to its end
            total += min(float(rate) * int(note_field(end[6], "ran-max-s")) / 3600.0, float(alone))
        elif end and re.fullmatch(r"[0-9.]+", rate) and re.fullmatch(r"[0-9.]+", alone) and row_time(c) is not None \
                and row_time(end) is not None:   # the waiter never saw it running: the time from launch to end, at most the estimate
            total += min(float(rate) * max(0.0, row_time(end) - row_time(c)) / 3600.0, float(alone))
        elif re.fullmatch(r"[0-9.]+", alone):
            total += float(alone)
        else:
            unknown += 1
    return total, unknown


def spent_on_failed(rows, before_check):
    """One line on how the pilot allowance was spent when jobs of the project ended FAILED, counted from jobs.tsv: the
    same amounts as committed_usd, job by job. '' after the check, or when no job ended FAILED."""
    if not before_check:
        return ""
    ends = {c[2]: c[4] for c in finished(rows)}
    jobs = list(dict.fromkeys(c[2] for c in launches(rows)))
    failed = sum(1 for j in jobs if ends.get(j) == "FAILED")
    if not failed:
        return ""
    total = sum(committed_usd([c for c in rows if c[2] == j])[0] for j in jobs)
    return ("  Spent so far: $%.2f on %d job(s), %d of which ended FAILED (jobs.tsv; a failed job is paid for too). If too\n"
            "  little of the pilot allowance is left, the way on is to ask your user to raise it: --pilot-allowance-usd <N> '<their words>'.\n"
            % (total, len(jobs), failed))


def ledger_has(rows, word):
    """The launch lines that carry this field (policy-waived, approved-usd) as an item of their note, in the form the
    launcher writes it; the word inside free text (a check's reason, the user's words) is not the field."""
    return [c for c in launches(rows) if has_item(c[6], word)]


def note_safe(value):
    """An option's value (a host, a cluster, a GPU model) as it may appear inside a ledger note: no item separator and
    no line break, so that it can never begin an item; a value without them is unchanged."""
    return re.sub(LINE_BREAKS, ",", value) if isinstance(value, str) else value


def clean(text):
    """Free text for the receipt's note: no item separator and no line break of any kind (a "\\r" starts a new line for
    Python's readers too), so that it can never begin an item or a line of jobs.tsv."""
    return re.sub(LINE_BREAKS, ",", text).strip()[:160]


def complete_line(c):
    """True for a launch line that a full disk did not cut short (K2d): all seven columns, its cost field, and, when it
    carries the job's price (alone-usd), the rate that the launcher writes right after it."""
    if len(c) <= 6 or not c[5].strip():
        return False
    if "alone-usd" not in c[6] or re.search(r"(?:^|; )alone-usd [0-9.]+; rate-usd-h (?:[0-9.]+|unknown)(?:;|$)", c[6]):
        return True
    # K2d-1: a line of an earlier version (no ledger-format mark, which this version writes right after "launched")
    # never had a rate field after the price: all its columns there, it is complete, as in 0.7.16
    return not has_item(c[6], "ledger-format")


def pending_launches(rows, this_name):
    """(dollars, how many of unknown price, names, keys, names of older keys of unknown price): the launches of other
    names here that passed the spending check (their request key holds the pass record, or the notes an earlier
    version wrote at that point) and have no complete jobs.tsv line yet: Lor may have made them. Each counts at the
    estimate saved with it until its line is written or its key is dropped; an older key with no estimate is named."""
    # K2c/K2d: only a COMPLETE line releases a key with an estimate: newline-terminated, and carrying the rate after the
    # price; a line that a full disk cut short (even inside the price figure) does not. A record without an estimate
    # is released by any line with its key.
    cut_last = bool(rows) and unterminated() == "\n"   # the file's last line has no newline: cut short, or still being written
    lined = {c[3] for i, c in enumerate(rows) if complete_line(c) and "alone-usd" in c[6] and not (cut_last and i == len(rows) - 1)}
    cut = {c[3] for c in rows if len(c) > 3}
    dollars, unknown, names, keys, older = 0.0, 0, [], set(), []
    for path in sorted(glob.glob(os.path.join(".jobs", "*.key"))):
        name = os.path.basename(path)[:-len(".key")]
        try:
            saved = json.load(open(path))
            if not isinstance(saved, dict) or name == this_name or saved.get("key") in lined:
                continue
            passed = saved.get("passed")
            if isinstance(passed, dict):
                usd = (passed.get("state") or {}).get("usd") if isinstance(passed.get("state"), dict) else None
            elif isinstance(saved.get("notes"), list):   # K2e: a key of 0.7.15 or 0.7.16 (notes, no pass record)
                found = [m.group(1) for n in saved["notes"] if isinstance(n, str) for m in [re.match(r"alone-usd ([0-9.]+)$", n)] if m]
                usd = float(found[0]) if found else (saved.get("usd") if isinstance(saved.get("usd"), (int, float)) else None)
                if usd is None and saved.get("key") not in cut:
                    older.append(name)
            else:
                continue
            if saved.get("key") in cut and not (isinstance(usd, (int, float)) and not isinstance(usd, bool)):
                continue   # a line with its key, and no estimate in the record to keep counting
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        names.append(name)
        keys.add(saved.get("key"))
        if isinstance(usd, (int, float)) and not isinstance(usd, bool) and math.isfinite(usd) and usd >= 0:
            dollars += usd
        else:
            unknown += 1
    return dollars, unknown, names, keys, older


HOLDS = os.path.join(".jobs", "holds.jsonl")   # S2j: one line per refusal at the spending policy, append only
HOLD = {}   # what the latest policy_check would record if it refused: set there, written by main after the cleanup


def read_holds():
    """The lines of .jobs/holds.jsonl as [{"t": epoch, ...}], oldest first. A line with any field of the wrong type or
    range is ignored whole (as in S2h-1); a missing file is no holds; nothing here raises."""
    out = []
    try:
        with open(HOLDS, errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            h = json.loads(line)
            num = (int, float)
            if not (isinstance(h, dict) and isinstance(h.get("time"), str) and h.get("kind") in ("s2j", "policy")
                    and (h.get("plan_line") is None or isinstance(h.get("plan_line"), str))
                    and isinstance(h.get("total_usd"), num) and not isinstance(h.get("total_usd"), bool)
                    and isinstance(h.get("allowance_usd"), num) and not isinstance(h.get("allowance_usd"), bool)
                    and (h.get("approved_usd") is None or (isinstance(h.get("approved_usd"), num) and not isinstance(h.get("approved_usd"), bool)))
                    and (h.get("approved_words") is None or isinstance(h.get("approved_words"), str))
                    and (h.get("id") is None or (isinstance(h.get("id"), str) and re.fullmatch(r"[0-9a-f]{12}", h["id"])))
                    and (h.get("asks_answer") is None or isinstance(h.get("asks_answer"), bool))
                    and (h.get("shown") is None or (isinstance(h["shown"], list) and all(
                        isinstance(x, list) and len(x) == 4 and all(isinstance(v, str) for v in x[:3])
                        and isinstance(x[3], int) and not isinstance(x[3], bool) and x[3] >= 0 for x in h["shown"])))
                    and all(math.isfinite(h[k]) and h[k] >= 0 for k in ("total_usd", "allowance_usd"))
                    and (h.get("approved_usd") is None or (math.isfinite(h["approved_usd"]) and h["approved_usd"] >= 0))):
                continue
            fmt = "%Y-%m-%dT%H:%M:%S.%fZ" if "." in h["time"] else "%Y-%m-%dT%H:%M:%SZ"   # S2j-1: sub-seconds; older lines to the second
            h["t"] = datetime.datetime.strptime(h["time"], fmt).replace(tzinfo=datetime.timezone.utc).timestamp()
            out.append(h)
        except Exception:
            continue
    return sorted(out, key=lambda h: h["t"])


def same_words(text):
    """S2j-1 (J1): the form in which two approvals' words are compared: cleaned as recorded, case folded, all white space
    collapsed, leading and trailing punctuation dropped."""
    return " ".join(clean(text or "").casefold().split()).strip(" " + string.punctuation + "\u2018\u2019\u201c\u201d")


def record_hold(refusal=""):
    """Append the hold that policy_check described (HOLD) to .jobs/holds.jsonl: one write of one line, newline-guarded
    (K2c), under the launch lock. Each line has a unique id and a sub-second time (H1), and says whether it asked for
    the user's answer (J3: it printed the plan line and named --approved; an unknown price, an unconfirmed launch and
    the like do not). A failure to write is said, never raised."""
    if not HOLD:
        return
    try:
        first = next((x for x in refusal.split("\n") if x.startswith("ERROR: REFUSED")), "")
        asks = HOLD.get("kind") == "s2j" or (bool(HOLD.get("plan_line")) and "--approved" in first
                                             and not HOLD.get("_unpriced") and not HOLD.get("_older"))
        rec = {k: v for k, v in HOLD.items() if not k.startswith("_")}
        rec.update(id=HOLD.get("id") or uuid.uuid4().hex[:12], asks_answer=asks,
                   time=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))
        line = json.dumps(rec)
        os.makedirs(".jobs", exist_ok=True)
        lead = unterminated(HOLDS) if os.path.exists(HOLDS) else ""
        fd = os.open(HOLDS, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, (lead + line + "\n").encode())
        finally:
            os.close(fd)
    except Exception as e:
        say("  (the hold could not be recorded in %s: %s)" % (HOLDS, e))


def check_times(gate_path, rec):
    """[(status, file, epoch, 'HH:MM UTC', reason, rows)] of the latest real runs that are failed or incomplete: from the
    runs' log, and the policy's file (its time on disk) when the log does not name it or there is no log."""
    out = []
    runs = None
    try:
        runs = gate_runs()
    except Exception:
        runs = None
    logged = {r["file"] for r in runs or []}
    for r in runs or []:
        if r["status"] in ("failed", "incomplete"):
            out.append((r["status"], r["file"], r["time"].timestamp(), r["when"], r["reason"], r["rows"]))
    try:
        st, line = check_run(rec) if gate_path else (None, "")
        if st in ("failed", "incomplete") and gate_path not in logged:
            t = os.path.getmtime(gate_path)
            rows = rec.get("checked_rows") if isinstance(rec, dict) and isinstance(rec.get("checked_rows"), int) else 0
            out.append((st, gate_path, t, datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%H:%M UTC"),
                        line.split(": ", 2)[-1] if line.count(": ") >= 2 else "", rows))
    except Exception:
        pass
    return sorted(out, key=lambda x: x[2], reverse=True)


def policy_check(a, rows, this_usd):
    """(refusal text or '', note words for the receipt). The project's spending policy (.jobs/policy.json), checked
    before the create: within the pilot allowance nothing changes; past it the create is refused unless an approval
    in jobs.tsv (or --approved with --plan-usd on this command) covers the new total, and the check has been run (its outcome goes on the plan)
    (or --no-gate says why not). A launch whose price cannot be read is held, also within an approval, unless
    --unpriced-ok records the user's go-ahead. --waive-policy, once recorded, turns it off for the project."""
    HOLD.clear()
    pol = read_policy()
    if pol is None:
        return "", []
    if isinstance(pol, str):
        lift = ("delete %s and launch with --waive-policy '<their words>' (recorded in jobs.tsv): with the file gone the\n"
                "  launcher holds by the policy the installer wrote, and the waiver lifts that" % POLICY_FILE
                if os.path.isfile(os.path.join("tools", ".installed-paper-reproduction")) else
                "delete %s (no skill here installs a hold, so none remains)" % POLICY_FILE)
        return (refused("the spending policy file cannot be read", "fix %s, or ask your user" % POLICY_FILE)
                + "\n  %s.\n  To lift the hold, only if your user wants none: %s." % (pol, lift)), []
    if (a.approved is None) != (a.plan_usd is None):
        return refused("--approved and --plan-usd go together", "give both: --approved '<their words>' --plan-usd <the plan's total>"), []
    if a.waive_policy or ledger_has(rows, "policy-waived"):
        gate_path = pol.get("gate_record") or ""
        try:
            rec = json.load(open(gate_path)) if gate_path else {}
        except (OSError, ValueError, AttributeError):
            rec = None
        gst, gline, gfile = results_check(gate_path, rec)
        failed_note = []
        if gst in ("failed", "incomplete"):   # printed and recorded, also with --no-gate; under a waiver it never held
            block, n = check_block(gst, gline, gfile)
            print(block, flush=True)
            failed_note = [n]
        # Everything said on the user's behalf is recorded, also under a waiver: nothing vanishes.
        notes = (["approved-usd %g (approved: %s)" % (a.plan_usd, clean(a.approved))] if a.approved and a.plan_usd is not None else []) \
            + (["no-gate (%s)" % clean(a.no_gate)] if a.no_gate else []) \
            + (["pilot-allowance-usd %g (words: %s)" % (float(a.pilot_allowance[0]), clean(a.pilot_allowance[1]))] if a.pilot_allowance else [])
        if a.waive_policy:
            print("POLICY WAIVED for this project, with these words: '%s'. It lifts the hold for EVERY later launch of this\n"
                  "  project. They must be your user's own words about this hold (the check before a larger run), not a\n"
                  "  pre-approval of spending. Words that cover one launch or one wave belong with --approved '<their words>'\n"
                  "  --plan-usd <total> (or --no-gate '<reason>' for the check). If your user has not said so, ask them now."
                  % clean(a.waive_policy), flush=True)
            notes = ["policy-waived (%s)" % clean(a.waive_policy)] + notes
        elif notes:
            print("POLICY WAIVED earlier for this project (jobs.tsv): the hold is lifted, and what this launch gives is recorded\n"
                  "  all the same: %s." % "; ".join(notes), flush=True)
        return "", notes + failed_note
    allowance, allowance_from = pol["pilot_allowance_usd"], "the policy file"
    for c in launches(rows):   # the user's own words set another pilot allowance: the latest one is in force
        m = re.search(r"(?:^|; )pilot-allowance-usd ([0-9.]+) \(words: ", c[6])
        if m:
            allowance, allowance_from = float(m.group(1)), "your user's words in jobs.tsv"
    if a.pilot_allowance:
        allowance, allowance_from = float(a.pilot_allowance[0]), "your user's words on this command"
    pend, pend_unknown, pend_names, pend_keys, older_keys = pending_launches(rows, a.name)   # launches that passed and have no line yet
    # K2d: a cut line of a kept key is no row: the job counts once, at the estimate saved with its key
    done, unknown = committed_usd([c for c in rows if not (c[3] in pend_keys and c[6].startswith("launched"))])
    done, unknown = done + pend, unknown + pend_unknown
    if pend_names:
        print("UNCONFIRMED LAUNCHES counted: %s (%s): each passed this check, and its job may exist, so its estimate\n"
              "  counts until its jobs.tsv line is written. Run each one's own command again to find out." % (
                  ", ".join(pend_names), "$%.2f" % pend + (" and %d of unknown price" % pend_unknown if pend_unknown else "")), flush=True)
    total = done + (this_usd or 0)
    words = "$%.2f committed so far, $%s for this job alone on its node" % (done, "%.2f" % this_usd if this_usd is not None else "unknown")
    given = (["approved-usd %g (approved: %s)" % (a.plan_usd, clean(a.approved))] if a.approved and a.plan_usd is not None else []) \
        + (["no-gate (%s)" % clean(a.no_gate)] if a.no_gate else []) \
        + (["pilot-allowance-usd %g (words: %s)" % (float(a.pilot_allowance[0]), clean(a.pilot_allowance[1]))] if a.pilot_allowance else [])
    approved = [float(note_field(c[6], "approved-usd")) for c in ledger_has(rows, "approved-usd")
                if re.fullmatch(r"[0-9.]+", note_field(c[6], "approved-usd"))]
    if a.plan_usd is not None and a.approved:
        approved.append(a.plan_usd)
    top = approved[-1] if approved else None   # the user's latest recorded word governs, also when it lowers the total
    # Checked first: the user's latest ceiling binds below the pilot allowance too. At the ceiling, a job whose price
    # cannot be read is no way on.
    over_ceiling = top is not None and (cents(total) > cents(top) if this_usd is not None else cents(done) >= cents(top))
    before_gate = allowance   # what may go to smoke jobs and pilots before the check has been run: an approval does not raise it
    unpriced = this_usd is None   # a job whose price cannot be read, short or long: held; only --unpriced-ok passes it
    if cents(total) <= cents(before_gate) and not unpriced and not over_ceiling:
        return "", given
    HOLD.update(kind="policy", plan_line=None, total_usd=round(total, 2), allowance_usd=round(float(allowance), 2),
                approved_usd=top, approved_words=clean(a.approved) if a.approved else None, _unpriced=unpriced, _older=bool(older_keys))
    if older_keys:   # K2e: an older version's unconfirmed launch whose amount cannot be known holds past the allowance
        print("UNCONFIRMED LAUNCH, amount unknown: %s (a request key from an earlier version, kept after a create whose reply was"
              " lost)." % ", ".join(older_keys), flush=True)
        return refused("an earlier unconfirmed launch (%s) may have made a job whose cost is unknown" % ", ".join(older_keys),
                       "run that launch's own command again (Lor returns the job if it exists, and it is recorded), or, if you know"
                       " no such job exists, drop its key with --new-key on that command; then run this one again"), []
    gate_path = pol.get("gate_record") or ""
    status, rec = None, None
    if gate_path:
        try:
            rec = json.load(open(gate_path))
            status = gate_status(rec)
        except (OSError, ValueError, AttributeError):
            status = "missing" if not os.path.exists(gate_path) else "unreadable"
    ran, plan_line, gate_file = results_check(gate_path, rec) if gate_path else ("passed", PLAN_LINE + "NOT RUN (no check in this project's policy)", "")
    ran_failed = ran in ("failed", "incomplete")   # the check was RUN: its outcome goes on the plan (also with --no-gate), it does not hold
    gate_ok = not gate_path or status == "passed" or a.no_gate or ran_failed or ran == "passed"   # a pass in the runs' log counts too
    covered = top is not None and cents(total) <= cents(top)
    HOLD["plan_line"] = plan_line
    try:   # S2j-4: what the plan showed, run by run, so that a later run that only repeats it is not new information
        HOLD["shown"] = [[b[1], b[0], b[4], b[5]] for b in check_times(gate_path, rec)] if gate_path else []
    except Exception:
        HOLD["shown"] = []

    def s2j_hold():
        """S2j: the refusal text when a results check FAILED or is INCOMPLETE after the plan the covering approval answered
        (T_plan: the latest hold recorded before that approval, else the approval's own time), or when this command
        repeats the words the user gave before the latest S2j hold; else ''. Not with --no-gate (or a waiver: not here)."""
        if top is None:   # J2: --no-gate lifts only the need for a run check, never this
            return ""
        holds = read_holds()
        now = time.time()
        if a.approved and a.plan_usd is not None:
            appr = now
        else:
            appr = next((row_time(c) for c in reversed(ledger_has(rows, "approved-usd")) if row_time(c) is not None), None)
        if appr is None:
            return ""
        before = [h for h in holds if h["t"] < appr and h.get("asks_answer", True)]   # J3: only holds that asked for an answer
        t_plan = max(h["t"] for h in before) if before else appr
        plan_hold = max(before, key=lambda h: h["t"]) if before else None
        bad = check_times(gate_path, rec)

        def repeats(b):   # S2j-4: a later run whose file, status, reason and rows the plan already showed is no news
            if plan_hold is None:
                return False
            if isinstance(plan_hold.get("shown"), list):
                return [b[1], b[0], b[4], b[5]] in plan_hold["shown"]
            pl = plan_hold.get("plan_line") or ""   # an older hold line: the plan line it printed
            return b[0].upper() in pl and bool(b[4]) and b[4][:60] in pl and (b[1] in pl or b[1] == gate_path)
        late = [b for b in bad if int(b[2]) > int(t_plan) and not repeats(b)]   # whole seconds: holds are logged to the second
        again = ""
        s2j = [h for h in holds if h["kind"] == "s2j"]
        # S2j-3: a trailing "(answer to hold X)" is taken off before the words are compared; X must be the S2j hold now showing
        m = re.search(r"\s*\(answer to hold ([^()]*)\)\s*$", a.approved or "")
        said = a.approved[:m.start()] if m else a.approved
        cites = bool(m) and bool(s2j) and bool(s2j[-1].get("id")) and m.group(1).strip() == s2j[-1]["id"]
        if not late and m and not cites and s2j and bad:   # another hold's id, a made-up one, another project's: not an answer
            late, again = bad[:1], " ('%s' is not the hold now showing)" % clean(m.group(1).strip())[:40]
        elif not late and a.approved and s2j and bad and not cites:   # rule 4: the same words again are not a new answer
            last = s2j[-1]
            earlier = [last.get("approved_words")] + [(re.sub(r"^approved-usd \S+ \(approved: (.*)\)$", r"\1", i))
                                                      for c in ledger_has(rows, "approved-usd") if (row_time(c) or 0) < last["t"]
                                                      for i in note_items(c[6]) if i.startswith("approved-usd ")]
            if same_words(said) in [same_words(re.sub(r"\s*\(answer to hold [^()]*\)\s*$", "", w)) for w in earlier if w]:   # J1
                late, again = bad[:1], " (these are your user's earlier words)"
        if not late:
            return ""
        st, f, _t, hm = late[0][:4]
        HOLD["kind"] = "s2j"
        HOLD["id"] = uuid.uuid4().hex[:12]   # Y1: named in the last line; the answer that cites it is a new answer
        block = check_block(st, plan_line, f)[0] if plan_line.startswith(PLAN_LINE) else plan_line
        return (block + "\nERROR: REFUSED, no job and no RECEIPT: a results check ran after the plan your user approved, and it %s"
                " (%s, %s). NEXT: show your user the 'Results check on the small test' line above and ask again; then run this"
                " command with --approved '<their new answer, verbatim> (answer to hold %s)' --plan-usd <N>.%s"
                % ("FAILED" if st == "failed" else "is INCOMPLETE", f, hm, HOLD["id"], again))

    def launched(notes):
        if not ran_failed:
            return "", notes
        block, note = check_block(ran, plan_line, gate_file)
        print(block, flush=True)
        approval_at = None if (a.approved and a.plan_usd is not None) else next(
            (row_time(c) for c in reversed(ledger_has(rows, "approved-usd"))), None)
        try:
            if approval_at is not None and approval_at < os.path.getmtime(gate_path):
                print("  The approval that covers this launch was given before this check %s: tell your user now." % ran, flush=True)
        except OSError:
            pass
        return "", notes + [note]
    if covered and gate_ok and not over_ceiling and (not unpriced or a.unpriced_ok):
        held = s2j_hold()
        if held:
            return held, []
        if a.approved and a.plan_usd is not None:
            s2j_last = [h for h in read_holds() if h["kind"] == "s2j"]
            if s2j_last:   # an approval given after an S2j hold: recorded, with the hold it cites if any (Y1), else the latest
                # S2j-2: only the launch whose approval answered the hold: the hold its words cite, else the latest S2j hold
                # when it is the last hold that asked for an answer and no launch has answered it yet
                cited = next((h for h in reversed(s2j_last) if h.get("id") and "answer to hold %s" % h["id"] in a.approved), None)
                asking = [h for h in read_holds() if h.get("asks_answer", True)]
                answered = any(i.startswith("approved-after-hold ") and (s2j_last[-1].get("id") and i.endswith(" id " + s2j_last[-1]["id"])
                                                                        or i == "approved-after-hold " + s2j_last[-1]["time"])
                               for c in launches(rows) for i in note_items(c[6]))
                if cited is None and asking and asking[-1] is not None and asking[-1].get("id") == s2j_last[-1].get("id") \
                        and asking[-1]["time"] == s2j_last[-1]["time"] and not answered:
                    cited = s2j_last[-1]
                if cited is not None:
                    given = given + ["approved-after-hold %s%s" % (cited["time"], " id %s" % cited["id"] if cited.get("id") else "")]
    if covered and gate_ok and not over_ceiling and not unpriced:   # the check run (or --no-gate): the approved total governs
        return launched(given)
    if unpriced and a.unpriced_ok:   # the user's go-ahead lifts the price hold and nothing else: the gate and the approval still hold
        if covered and gate_ok and not over_ceiling:
            return launched(given + ["unpriced-ok (%s)" % clean(a.unpriced_ok)])
        unpriced = False   # what holds it now is the gate or the approval: their own ways on below
    shown = status.upper() if status in ("passed", "failed", "incomplete") else status
    if over_ceiling and unpriced:
        why = ("the price of this job could not be read, and $%.2f of the $%.2f your user approved (their latest recorded word)"
               " is committed: an unknown price is no way past it" % (done, top))
    elif over_ceiling:
        why = "this brings the project to $%.2f, past the $%.2f your user approved (their latest recorded word)" % (total, top)
    elif unpriced:
        why = ("the price of this job could not be read (lor compute clusters), and under a spending policy each launch is"
               " counted before it is created: an unknown price is held ($%.2f of the $%.2f pilot allowance used)" % (done, allowance))
    elif covered:   # approved, but the gate has not passed
        why = ("the gate record %s is %s, and this brings the project to $%.2f, past the $%.2f pilot allowance before the"
               " check of the pilot's records has been run (%s)" % (gate_path, shown, total, before_gate, allowance_from))
    elif approved:
        why = "this brings the project to $%.2f, past the $%.2f your user approved" % (total, top)
    else:
        why = "this brings the project to $%.2f, past its pilot allowance of $%.2f (%s)" % (total, allowance, allowance_from)
    steps = []
    room = max(0.0, before_gate - done)
    if gate_path and not gate_ok and status == "missing" and cents(room) <= 0:
        steps.append("The pilot allowance before the check of the pilot's records has been run is used up ($%.2f of $%.2f). Ways on:\n"
                     "     check the records of a job that has run (the next step); or launch this one openly with --no-gate\n"
                     "     'this is the pilot: <why>'%s;\n"
                     "     or, if your user wants a larger pilot allowance, --pilot-allowance-usd <N> '<their words>' (ask them now\n"
                     "     if they have not said it)."
                     % (done, before_gate, "" if covered else " and your user's approval (below)"))
    elif gate_path and not gate_ok and status == "missing":
        steps.append("If this job is the pilot: a pilot only has to time one unit and print a few records, so make it\n"
                     "     smaller (fewer steps or units): at most $%.2f alone on its node fits. If it cannot be smaller, add\n"
                     "     --no-gate 'this is the pilot: <why it cannot be smaller>' (kept in jobs.tsv)%s. If your user wants a\n"
                     "     larger pilot allowance: --pilot-allowance-usd <N> '<their words>' (ask them now if they have not said it)."
                     % (room, "" if covered else ", with the approval below"))
        steps.append("Once a pilot has run, check its records:\n"
                     "       python3 %s results/<name>.jsonl --by <arm field> --metric <your score> --trivial <MEASURED: the score of one fixed answer> --out %s" % (gate_gate_tool(), gate_path))
    elif gate_path and not gate_ok:
        steps.append("Check the pilot's records; the gate record %s is now %s:\n"
                     "       python3 %s results/<name>.jsonl --by <arm field> --metric <your score> --trivial <MEASURED: the score of one fixed answer> --out %s"
                     % (gate_path, shown, gate_gate_tool(), gate_path))
        if status in ("failed", "incomplete") and (this_usd is None or cents(this_usd) > cents(room)):
            steps.append("If the pilot must be fixed and run again, that run needs room too: $%.2f of the $%.2f pilot allowance is\n"
                         "     left, and this launch (%s) costs more. A pilot above what is left needs your user's words:\n"
                         "     --pilot-allowance-usd <N> '<their words>', or --no-gate '<reason>' with their approval."
                         % (room, before_gate, "$%.2f" % this_usd if this_usd is not None else "price unknown"))
    if covered:
        steps.append("Then run this command again (the approval covers $%.2f)%s." % (
            top, "; if the check cannot be run, add --no-gate '<reason>', said openly" if gate_path and status != "missing" else ""))
        pre = ""
    else:
        if approved and not unpriced:   # past an approved total: raising it is the user's call
            steps.append("Raising the plan total is your user's decision, unless their recorded words cover it: do not raise\n"
                         "     it yourself. The launcher counts $%.2f in all, past the $%.2f approved." % (total, top))
        steps.append("Send your user the plan: the cost (%s; the total to ask for is what this command prints with\n"
                     "     --quote), the time, and what each side of the comparison is measured on. Wait for their answer.\n"
                     "     %s\n       %s"
                     % ("about $%.2f in all" % total if not unpriced else "$%.2f so far, this job's price unknown" % total,
                        "The check failed: copy this exact line into your message to your user:" if ran_failed else "The plan's line on the check:",
                        plan_line))
        steps.append("Run this command again with  --approved '<their answer, quoted>' --plan-usd <the plan's total>%s"
                     % ("  (plus --no-gate '<reason>' if the check cannot be run, said openly)" if gate_path and not gate_ok and status != "missing" else ""))
        gate_passed = not gate_path or status == "passed" or ran_failed   # the check has been run
        smallest = "" if unpriced else ("\n  The smallest approval that lets this launch through%s: $%.2f; a larger plan total may be recorded."
                                        % ("" if gate_passed else " once the check has been run", total))
        pre = ("\n  If your user has already approved spending up to an amount, record their words once, in single quotes\n"
               "  (in double quotes the shell turns $150 into 50):  --approved '<their words>' --plan-usd <that amount>\n"
               "  %s" % ("Then nothing more is needed up to that amount." if gate_passed else
                         "It covers the plan once the check of the pilot's records has been run, not spending before it.")
               + smallest)
    if unpriced:
        steps = [s for s in steps if "--approved" not in s and "--plan-usd" not in s]
        steps.insert(0, "Run this command again on a cluster whose price can be read (python3 %s/my_jobs.py --clusters; name it\n"
                        "     with --cluster), or in a minute. An approved plan does not cover a launch whose cost cannot be read:\n"
                        "     only your user's own go-ahead for it does, recorded:  --unpriced-ok '<their words>'" % SHOWN)
        pre = ""
    if unpriced:
        action = ("run this command again in a minute or with --cluster <one whose price can be read>, or, on your user's"
                  " word, add --unpriced-ok '<their words>'")
    elif gate_path and not gate_ok and status == "missing" and cents(room) <= 0:
        action = ("the allowance before the gate is used up: check the records of a job that has run (python3 %s ... --out %s),"
                  " or add --no-gate 'this is the pilot: <why>' with your user's approval" % (gate_gate_tool(), gate_path))
    elif gate_path and not gate_ok and status == "missing":
        action = ("if this is the pilot, make it cost at most $%.2f; else check the pilot's records first: python3 %s <records>"
                  " ... --out %s" % (room, gate_gate_tool(), gate_path))
    elif gate_path and not gate_ok and status.startswith("passed "):   # an older gate's pass, or one that checked nothing
        action = ("run the check again with this release's gate (%s): python3 %s <records> ... --out %s"
                  % (status, gate_gate_tool(), gate_path))
    elif gate_path and not gate_ok and covered:
        action = "check the pilot's records: python3 %s <records> ... --out %s" % (gate_gate_tool(), gate_path)
    else:
        action = "send your user the plan ($%.2f in all), then add --approved '<their words>' --plan-usd <total>" % total
    if over_ceiling:   # only what remains under the user's latest word, or a new word from them, gets past it
        left = max(0.0, top - done)
        under = "what remains under the $%.2f your user last approved" % top
        if not gate_ok and cents(max(0.0, before_gate - done)) < cents(left):   # before the check, the pilot allowance binds too
            left = max(0.0, before_gate - done)
            under = "what remains under the $%.2f pilot allowance until the check of the pilot's records has been run" % before_gate
        steps = (["Make this launch cost at most $%.2f (%s), and run this\n"
                  "     command again." % (left, under)] if cents(left) > 0 and not unpriced else []) + [
            "Raising the plan total is your user's decision, unless their recorded words cover it: do not raise\n"
            "     it yourself. The launcher counts $%.2f in all, past the $%.2f approved." % (total, top),
            "Send your user the plan: the cost (%s; the total to ask for is what this command prints with\n"
            "     --quote), the time, and what each side of the comparison is measured on. Wait for their answer.\n"
            "     %s\n       %s"
            % ("about $%.2f in all" % total if not unpriced else "$%.2f so far, this job's price unknown" % total,
               "The check failed: copy this exact line into your message to your user:" if ran_failed else "The plan's line on the check:",
               plan_line),
            "Run this command again with  --approved '<their answer, quoted>' --plan-usd <the plan's total>"]
        pre = ""
        action = ("%sask your user and add --approved '<their words>' --plan-usd <total>"
                  % ("make it cost at most $%.2f, or " % left if cents(left) > 0 and not unpriced else ""))
        status, gate_ok, gate_path = None, True, ""   # the gate's ways on (--no-gate) do not get past the ceiling
    # the first and the last line carry the check's status in a few words (a | tail -1 shows it)
    if "--approved" in action:   # a hold for approval: the plan goes to the user with the check's line
        action += " (the plan's line: %s%s)" % (PLAN_LINE, plan_line[len(PLAN_LINE):].split(": ")[0])
    return (refused("the spending policy holds this launch", action) + "\n"
            "  This hold is a checkpoint that records what was decided, not proof that your user agreed.\n"
            + ("  The check that lets a larger run through must be on the claim's own metric; these tools cannot verify that.\n"
               if gate_path and not gate_ok else "") +
            "  Why (%s): %s.\n"
            "  %s%s.\n" % (POLICY_FILE, why, words, "; %d earlier job(s) without an estimate not counted" % unknown if unknown else "")
            + spent_on_failed(rows, gate_path and not gate_ok)
            + "\n".join("  %d. %s" % (i + 1, t) for i, t in enumerate(steps)) + pre
            + ("" if over_ceiling else ("\n  Permission to spend is not permission to skip the check of the pilot's records: --approved does not\n"
                "  run it. Its outcome, pass or fail, goes on the plan your user approves."
               if gate_path and not gate_ok else
               "\n  If your user wants no such hold for this project: their own words about this hold, not a pre-approval of\n"
               "  spending:  --waive-policy '<their words>'  (recorded in jobs.tsv). It lifts the hold for EVERY later launch of\n"
               "  the project; words for one launch or one wave belong with --approved '<their words>' --plan-usd <total>\n"
               "  (or --no-gate '<reason>' for the check). If they have not said so, ask them now."))
            ), []


LOCK_SECONDS = 120   # how long a launch waits for another launch in the same folder before it is refused
_LOCK = []           # the open lock file, held until this process ends (the system releases it if the process dies)


def launch_lock():
    """One launch at a time per project folder: the checks against jobs.tsv (many jobs, the spending policy), the
    create and the receipt happen under .jobs/launch.lock, so two launches at once cannot both pass a count. Waits up
    to LOCK_SECONDS for another launch, then refuses. Where the system has no file locks (fcntl), it does nothing."""
    try:
        import fcntl
    except ImportError:
        return
    os.makedirs(".jobs", exist_ok=True)
    f = open(os.path.join(".jobs", "launch.lock"), "w")
    start, told = time.time(), False
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _LOCK.append(f)
            return
        except OSError:
            if (time.time() - start) / max(SCALE, 1e-9) >= LOCK_SECONDS:
                print(ends_with_next(refused("another launch is running in this folder", "wait for it to end, then run this command again")
                      + "\n  It has held .jobs/launch.lock for %d seconds (an approval wait can take minutes)." % LOCK_SECONDS), flush=True)
                sys.exit(2)
            if not told:
                print("WAITING: another launch_job.py is running in this folder; this one starts when it ends.", flush=True)
                told = True
            time.sleep(1 * SCALE if SCALE < 1 else 1)


def skill_folder():
    """This tool's skill folder when it runs in place (scripts/ beside a SKILL.md), not from a project's tools/; else None."""
    up = os.path.dirname(TOOLS)
    if os.path.basename(TOOLS) == "scripts" and os.path.isfile(os.path.join(up, "SKILL.md")):
        return up
    return None


DEPENDS_ON = ["paper-reproduction"]   # skills whose installer this one names when they sit beside it: intended dependencies only


def in_place_text(skill, argv):
    """The refusal of a launch from the skill's own folder. First: a skill of the task with its own Start here block
    (wherever it is installed) sets up the project in full; else this skill's installer, those of its intended
    dependencies found beside it, then the same command through the project's tools/."""
    import shlex
    try:   # a skill that builds on this one (its BUILDS-ON file): its Start here block, and no "else"
        import install_check
        nxt = install_check.start_next(skill, "experiment-jobs")
        general = install_check.START
    except (ImportError, AttributeError):
        nxt = general = None
    if nxt and nxt != general:
        again = "python3 tools/launch_job.py %s" % " ".join(shlex.quote(x) for x in argv)
        return "\n".join([refused("run from your project's tools/, not the skill folder", nxt),
                          "  Then the same command through tools/:", "    " + again,
                          "NEXT (again): %s, then the same command through tools/: %s" % (nxt, again.rstrip())])
    parent = os.path.dirname(skill)
    deps = [d for d in DEPENDS_ON if os.path.isfile(os.path.join(parent, d, "SKILL.md"))
            and os.path.isfile(os.path.join(parent, d, "scripts", "install_tools.sh"))]
    lines = [refused("run from your project's tools/, not the skill folder",
                     "if a skill of your task has a Start here block, run that block now; else the lines below"),
             "  A Start here block (in that skill's SKILL.md, wherever it is installed) sets up everything the project needs.",
             "  Without one, from the root of your project:",
             "    bash %s" % shlex.quote(os.path.join(skill, "scripts", "install_tools.sh"))]
    lines += ["    bash %s" % shlex.quote(os.path.join(parent, d, "scripts", "install_tools.sh")) for d in deps]
    again = "python3 tools/launch_job.py %s" % " ".join(shlex.quote(x) for x in argv)
    lines += ["  Then the same command through tools/:", "    " + again]
    installers = " && ".join(["bash %s" % shlex.quote(os.path.join(skill, "scripts", "install_tools.sh"))]
                             + ["bash %s" % shlex.quote(os.path.join(parent, d, "scripts", "install_tools.sh")) for d in deps])
    lines.append(last_line(installers, again))
    return "\n".join(lines)


def shlex_quote(text):
    import shlex
    return shlex.quote(text)


def last_line(installers, again):
    """The last line of a refusal: the next step again, whole, for output cut by tail as well as head or grep."""
    return ("NEXT (again): if a skill of your task has a Start here block, run that block now; else, from your project's"
            " root: %s, then the same command through tools/: %s" % (installers, again.rstrip()))


def installed():
    """True if this tools/ folder was written by the installer: its record (.installed-experiment-jobs) lists this file."""
    try:
        return any(line.split()[-1:] == ["launch_job.py"] for line in open(os.path.join(TOOLS, ".installed-experiment-jobs")))
    except OSError:
        return False


def hand_copy_text(argv):
    """The refusal of a launch from a tools/ folder that the installer did not write (copied by hand)."""
    import shlex
    return "\n".join([
        refused("these tools were copied by hand, not installed (no %s/.installed-experiment-jobs)" % SHOWN,
                "if a skill of your task has a Start here block, run that block now; else the lines below"),
        "  The installer writes the record that the project's checks rely on. From the root of your project:",
        "    bash <the experiment-jobs skill's folder>/scripts/install_tools.sh   (it replaces identical copies; edited ones: --overwrite)",
        "  and the installer of each other skill your task uses. Then the same command:",
        "    python3 tools/launch_job.py %s" % " ".join(shlex.quote(x) for x in argv),
        last_line("bash <the experiment-jobs skill's folder>/scripts/install_tools.sh",
                  "python3 tools/launch_job.py %s" % " ".join(shlex.quote(x) for x in argv))])


def gate_gate_tool():
    return gate_tool() or "tools/results_gate.py"


def dropped_hosts(rows, a):
    """The hosts that an earlier launch of this project was given (--egress-allow beyond the default, recorded as
    'egress-added h1,h2') and this one is not: [(host, the earlier job's name)]. None with --full-internet."""
    if a.full_internet:
        return []
    now, out = set(a.egress_allow), {}
    for c in launches(rows):
        for h in note_field(c[6], "egress-added").split(","):
            if h and h not in now and h not in DEFAULT_HOSTS:
                out.setdefault(h, c[1])
    return sorted(out.items())


WAKE = "each as its own shell call, with notify_on_exit left on: the command's exit is what wakes you"


def unterminated(path="jobs.tsv"):
    """'\n' when the file is not empty and does not end with a newline (a line added by hand, or one a full disk cut
    short), else '': written before an append, so that the new line is never glued to the last one (K2c)."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            if f.tell() == 0:
                return ""
            f.seek(-1, 2)
            return "" if f.read(1) == b"\n" else "\n"
    except OSError:
        return ""


def receipt(row):
    new = not os.path.exists("jobs.tsv")
    lead = "" if new else unterminated()
    with open("jobs.tsv", "a") as f:
        if new:
            f.write("time\tname\tjob_id\trequest_key\tstate\tcost_usd\tnote\n")
        f.write(lead + "\t".join(str(x) for x in row) + "\n")


def backstop_text(a, mean_hour):
    """The bound Lor itself enforces: the time limit, per try. What it allows at this price, and whether only the waiter
    enforces --budget-usd (Lor has no spend limit on a job)."""
    try:
        tries = 1 + max(0, int(a.max_restarts or 0))
    except ValueError:
        tries = 1
    head = ("BACKSTOP: Lor itself stops this job after %d min of running (--max-runtime-seconds%s)"
            % (a.max_runtime_seconds // 60, ", each of up to %d tries" % tries if tries > 1 else ""))
    if mean_hour is None:
        return head + "; its price is unknown, so the most that allows is unknown."
    worst = mean_hour * a.max_runtime_seconds / 3600.0 * tries
    text = head + ": at most $%.2f at $%.2f/h." % (worst, mean_hour)
    if a.budget_usd is not None:   # a stop takes a minute or two: the bound is passed by about that much of the node's cost
        text += ("\n  --budget-usd $%.2f is a trigger, not a ceiling: the stop takes a minute or two, so the job ends at about"
                 " $%.2f more\n  (two minutes at $%.2f/h) after the spend reaches it." % (a.budget_usd, mean_hour * 2 / 60.0, mean_hour))
    if a.budget_usd is not None and cents(worst) > cents(a.budget_usd) and mean_hour > 0:
        text += ("\n  Only the waiter enforces --budget-usd $%.2f, while it runs; --max-runtime-seconds %d or less would make Lor\n"
                 "  enforce it too." % (a.budget_usd, int(a.budget_usd / (mean_hour * tries) * 3600)))
    return text


def quote(a, expand):
    """--quote: the node line, the cost scenarios and both tiers for this plan. Reads the prices; submits nothing,
    writes nothing, and does not look at any job."""
    try:
        res = json.loads(expand(a.resources))
        acc = res.get("accelerator", {})
        workers, model = int(res.get("workers", 1)), acc.get("model")
        gpus = workers * int(acc.get("countPerWorker", acc.get("count_per_worker", 1)))
    except (ValueError, AttributeError, TypeError):
        workers, model, gpus = 1, None, 1
    code, clusters_out, _ = lor(["compute", "clusters", "--json"], timeout=60)  # read, never printed: it lists other people's jobs
    clusters_out = clusters_out if code == 0 else ""
    shape, per_node, per_hour = node_shape(clusters_out, a.cluster, model, a.tier, gpus, workers)
    prices = tier_prices(clusters_out, a.cluster, model)
    print("QUOTE for %s, on the %s tier%s: %s" % (
        a.name, a.tier, " (--protect %d)" % a.protect if a.protect is not None else "", shape))
    scenarios, _note = cost_scenarios(gpus, per_node, per_hour, a.estimated_runtime_seconds, workers)
    if scenarios:
        print(scenarios + ("\n  These use the %s price for the whole estimated runtime; the tiers follow." % a.tier))
    mount_texts = getattr(a, "mount_texts", a.bucket_mounts)
    print(tier_quote(a.protect, gpus, per_node, prices, a.estimated_runtime_seconds, workers, expand(a.spec), mount_texts))
    print(a.network_line)
    print(backstop_text(a, per_hour))   # the tier's own rate over the whole time limit (with --protect: nonpreemptible)
    gpu_model = model
    if not gpu_model and a.cluster:   # as the launch does: the cluster's GPU model when it has one GPU type
        try:
            kinds = [g.get("model") for c in json.loads(clusters_out).get("clusters", []) if c.get("cluster_id") == a.cluster
                     for g in c.get("gpu_types", []) if my_jobs.is_gpu(g)]
            gpu_model = kinds[0] if len(set(kinds)) == 1 else None
        except (ValueError, AttributeError, TypeError):
            gpu_model = None
    spec_text = expand(a.spec)
    warning = image_warning(spec_text, gpu_model)
    if warning:
        print(warning)
    ckpt_issue = None if a.no_checkpoint else preemptible_checkpoint_issue(a.tier, a.estimated_runtime_seconds, spec_text, mount_texts, a.protect)
    if ckpt_issue is not None:
        print("CHECKPOINTS: this launch would be held now (%s). NEXT: %s" % (ckpt_issue[1], ckpt_issue[2]))
    if read_policy() is not None:   # what the launch itself would meet: the project's spending policy
        rate = planned_rate(a.protect, a.estimated_runtime_seconds, gpus, per_node, per_hour, prices, workers)
        this_usd = rate * a.estimated_runtime_seconds / 3600.0 if rate is not None else None   # the same amount the launch plans
        refusal, _note = policy_check(a, history(), this_usd)
        if refusal:
            head, _, rest = refusal.partition("\n")
            print("POLICY: this launch would be held now. NEXT: %s\n%s" % (head.split(" NEXT: ", 1)[-1], rest))
        else:
            done, _unknown = committed_usd(history())
            print("POLICY: within the project's spending policy, this launch would go through ($%.2f committed so far, %s for this job)."
                  % (done, "$%.2f" % this_usd if this_usd is not None else "price unknown"))
        pol = read_policy()
        if isinstance(pol, dict) and pol.get("gate_record"):   # the plan card's line on the check, for the message to the user
            try:
                rec = json.load(open(pol["gate_record"]))
            except (OSError, ValueError):
                rec = None
            print("PLAN CARD: " + results_check(pol["gate_record"], rec)[1])
    print("QUOTE ONLY: nothing was submitted. No request key and no receipt were written. To launch, run the same command without --quote.")
    sys.exit(0)


def internet_label(path):
    """'true' when the pod config sets metadata.labels."lor.compute/internet" to true, 'absent' when it does not, and
    'unknown' when the file names the label but its labels cannot be read here. JSON is parsed; YAML with PyYAML when
    it is importable, else by a strict reading of block form (metadata: / labels: / key: value), comments removed."""
    text = open(path, errors="replace").read()
    if INTERNET_LABEL not in text:
        return "absent"

    def verdict(doc):
        labels = (doc.get("metadata") or {}).get("labels") if isinstance(doc, dict) and isinstance(doc.get("metadata") or {}, dict) else None
        if labels is None:
            return "absent"
        if not isinstance(labels, dict):
            return "unknown"
        v = labels.get(INTERNET_LABEL)
        return "true" if v is True or (isinstance(v, str) and v.strip().lower() == "true") else "absent"
    try:
        return verdict(json.loads(text))
    except ValueError:
        pass
    try:
        import yaml
        return verdict(yaml.safe_load(text))
    except ImportError:
        pass
    except Exception:   # a YAML error: the label cannot be verified
        return "unknown"

    def uncomment(line):
        quote = None
        for i, ch in enumerate(line):
            if quote:
                quote = None if ch == quote else quote
            elif ch in "'\"":
                quote = ch
            elif ch == "#" and (i == 0 or line[i - 1] in " \t"):
                return line[:i].rstrip()
        return line.rstrip()

    def unquote(word):
        word = word.strip()
        return word[1:-1] if len(word) >= 2 and word[0] == word[-1] and word[0] in "'\"" else word
    lines = [(len(x) - len(x.lstrip(" ")), x.strip()) for x in map(uncomment, text.splitlines())
             if x.strip() and x.strip() != "---"]
    if any("\t" in x or x.startswith(("---", "...", "&", "*", "!", "{", "[", "|", ">")) for _, x in lines):
        return "unknown"
    meta = [i for i, (ind, x) in enumerate(lines) if ind == 0 and x.split(":", 1)[0].strip() == "metadata"]
    if len(meta) > 1:
        return "unknown"
    if not meta:
        return "absent"
    i = meta[0]
    if lines[i][1].split(":", 1)[1].strip():
        return "unknown"   # metadata: {...} on one line
    block = []
    for ind, x in lines[i + 1:]:
        if ind == 0:
            break
        block.append((ind, x))
    if not block:
        return "absent"
    child = block[0][0]
    starts = [j for j, (ind, x) in enumerate(block) if ind == child and unquote(x.split(":", 1)[0]) == "labels"]
    if len(starts) > 1:
        return "unknown"
    if not starts:
        return "absent"
    j = starts[0]
    if block[j][1].split(":", 1)[1].strip():
        return "unknown"   # labels: {...} on one line
    found = None
    for ind, x in block[j + 1:]:
        if ind <= child:
            break
        if ":" not in x or ": " not in x + " ":
            return "unknown"
        key, value = (x.split(": ", 1) + [""])[:2] if not x.startswith(("'", '"')) else (
            x[:x.index(x[0], 1) + 1], x[x.index(x[0], 1) + 1:].lstrip(":").strip())
        if unquote(key.rstrip(":")) == INTERNET_LABEL:
            if found is not None:
                return "unknown"
            found = unquote(value)
    return "true" if found is not None and found.lower() == "true" else "absent"


def network_choice(a):
    """(hosts to pass with --egress-allow, one line that says what the job can reach). Sets a.pod_config for
    --full-internet. Exits 2, launching nothing, on a contradiction."""
    label = internet_label(a.pod_config) if a.pod_config and os.path.isfile(a.pod_config) else "absent"
    if label == "unknown":
        sys.stderr.write("REFUSED: your --pod-config %s names %s, but its metadata.labels cannot be read here (write them in\n"
                         "block form: metadata:, then labels:, then %s: 'true', one per line). Nothing was launched.\n"
                         % (getattr(a, "pod_config_shown", a.pod_config), INTERNET_LABEL, INTERNET_LABEL))
        sys.exit(2)
    label_in_file = label == "true"
    if a.full_internet:
        if a.egress_allow:
            sys.stderr.write("REFUSED: --full-internet opens the whole public internet, so --egress-allow adds nothing (and Lor refuses\n"
                             "the two together). Drop one of them. Nothing was launched.\n")
            sys.exit(2)
        if a.pod_config and not label_in_file:
            sys.stderr.write("REFUSED: --full-internet with your own --pod-config %s: add the label %s: \"true\" to its\n"
                             "metadata.labels (the launcher does not change your file). Nothing was launched.\n" % (getattr(a, "pod_config_shown", a.pod_config), INTERNET_LABEL))
            sys.exit(2)
        a.pod_config = a.pod_config or os.path.join(TOOLS, "templates", "internet.yaml")
        return [], "NETWORK: full public internet (--full-internet: use it only when your user has said so)."
    if label_in_file:
        sys.stderr.write("REFUSED: your --pod-config %s carries the label %s, which opens the full public internet.\n"
                         "Pass --full-internet as well, only if your user has said so; otherwise remove the label. Nothing was launched.\n"
                         % (getattr(a, "pod_config_shown", a.pod_config), INTERNET_LABEL))
        sys.exit(2)
    hosts = list(dict.fromkeys(DEFAULT_HOSTS + a.egress_allow))
    added = [h for h in a.egress_allow if h not in DEFAULT_HOSTS]
    return hosts, ("NETWORK: Lor's package hosts and the Hugging Face hosts%s; nothing else. A blocked host looks like a slow\n"
                   "  download: find it in the log and add it with --egress-allow <host> (stuck-jobs.md, J5)."
                   % ((", plus " + ", ".join(added)) if added else ""))


def write_key(path, data):
    """Write the request key file atomically: a reader sees the old file or the new one, never a part."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def remove_quietly(path):
    try:
        os.remove(path)
    except OSError:
        pass


def say(text):
    """Print a line that may not reach anyone (a closed pipe): nothing that must happen waits on it."""
    try:
        print(text, flush=True)
    except (BrokenPipeError, OSError):
        pass


def words_value(value, flag):
    """(the words, the file they were read from or None) for an option that takes your user's words or a reason: a value
    that begins with @ names a file to read them from (as lor's own commands do); @@ is a literal @. A file that cannot
    be read is refused here, before anything is created."""
    if not value.startswith("@"):
        return value, None
    if value.startswith("@@"):
        return value[1:], None
    path = value[1:]
    try:
        with open(path, errors="replace") as f:
            words = f.read().strip()
    except OSError as e:
        print(refused("%s %s: no readable file %s (%s)" % (flag, value, path, e.strerror or e),
                      "give the words themselves, or the path of a file that holds them (@@ for a literal @); nothing was launched"),
              flush=True)
        sys.exit(2)
    if not words:
        print(refused("%s %s: the file %s is empty" % (flag, value, path),
                      "write your user's words into it, or give them themselves; nothing was launched"), flush=True)
        sys.exit(2)
    return words, path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="lowercase letters, digits, dashes; starts with a letter; at most 18")
    ap.add_argument("--description", required=True, help="3-5 words, shown to your user")
    ap.add_argument("--resources", required=True, help="JSON or @file")
    ap.add_argument("--spec", required=True, help="JSON or @file (imageDigest, command, env, secretRefs)")
    ap.add_argument("--estimated-runtime-seconds", required=True, type=int)
    ap.add_argument("--max-runtime-seconds", required=True, type=int)
    ap.add_argument("--tier", choices=["preemptible", "nonpreemptible"], help="default preemptible; with --protect, nonpreemptible")
    ap.add_argument("--protect", type=int, metavar="SECONDS",
                    help="not stopped for other work: --tier nonpreemptible, at the nonpreemptible price for the first SECONDS of running")
    ap.add_argument("--max-restarts", default="0")
    ap.add_argument("--cluster")
    ap.add_argument("--gpu")
    ap.add_argument("--network")
    ap.add_argument("--pod-config")
    ap.add_argument("--bucket-mounts", action="append", default=[])
    ap.add_argument("--egress-allow", action="append", default=[], metavar="HOST",
                    help="a host the job may reach besides the default ones (repeatable)")
    ap.add_argument("--full-internet", action="store_true",
                    help="full public internet instead of the default hosts: only when your user has said so")
    ap.add_argument("--create-timeout", type=int, default=1800,
                    help="seconds to let create wait (approval or a slow server) before giving up; default 1800")
    ap.add_argument("--budget-usd", "--stop-at-usd", dest="budget_usd", type=float,
                    help="a spend at which the waiter stops this job (the wait command gets --stop-at-usd): a polled trigger, not a cap")
    ap.add_argument("--unit-seconds", type=float, help="seconds per unit of work (step, item, run), measured in the pilot")
    ap.add_argument("--units", type=int, help="how many units of work this job does (with lanes side by side: the units of the slowest lane)")
    ap.add_argument("--retry-unchanged", action="store_true",
                    help="launch although the last job FAILED with the same digest: for failures that were not in the code")
    ap.add_argument("--allow-kill", action="store_true",
                    help="launch although the code stops Ray or every Python process (on clusters that run on Ray, Lor then reruns the job)")
    ap.add_argument("--many", metavar="REASON",
                    help="launch although many jobs smaller than their node were launched here just now: your user's reason for separate jobs")
    ap.add_argument("--no-checkpoint", metavar="REASON",
                    help="launch a preemptible job over 30 minutes without a writable off-node checkpoint target (CKPT_REPO with HF_TOKEN secret, or CKPT_DIR under --bucket-mounts with a secret): reason recorded in jobs.tsv")
    ap.add_argument("--approved", metavar="ANSWER",
                    help="with a spending policy (.jobs/policy.json): your user's answer to the plan, quoted; with --plan-usd")
    ap.add_argument("--plan-usd", type=float, metavar="DOLLARS", help="the total of the plan your user approved (with --approved)")
    ap.add_argument("--no-gate", metavar="REASON", help="with a spending policy: launch past it although the gate record has not passed; recorded")
    ap.add_argument("--pilot-allowance-usd", dest="pilot_allowance", nargs=2, metavar=("DOLLARS", "WORDS"),
                    help="with a spending policy: another pilot allowance (what may be committed before the check of the pilot's"
                         " records has been run), set with your user's own words; recorded, the latest in force")
    ap.add_argument("--unpriced-ok", metavar="WORDS", help="your user's words that this launch may go although its price cannot be read; recorded")
    ap.add_argument("--waive-policy", metavar="WORDS", help="your user's words that this project needs no spending policy; recorded once")
    ap.add_argument("--manifest", metavar="FILE",
                    help="the outputs THIS job must print, when they differ from the bundle's manifest.json (a pilot of fewer units):"
                         " passed to the job as MANIFEST_JSON (the templates check it instead of code/manifest.json) and kept as"
                         " .jobs/<job-id>.manifest.json, which wait_job.py checks")
    ap.add_argument("--quote", action="store_true",
                    help="print the prices of this plan and of both tiers, and submit nothing: no create call, no key, no receipt")
    ap.add_argument("--new-key", action="store_true",
                    help="drop the saved key of an earlier attempt. Only when you know (your user looked at the Task's Compute section, or lor compute get on a job ID) that "
                         "the attempt made no job: an empty local record (jobs.tsv, my_jobs.py) is no proof, and a new key can "
                         "make a second, billed job")
    a = ap.parse_args()
    # Words and reasons given as @file (as lor's own commands take them) are read from the file; @@ is a literal @.
    a.words_from = []
    for flag, attr in (("--approved", "approved"), ("--no-gate", "no_gate"), ("--waive-policy", "waive_policy"),
                       ("--unpriced-ok", "unpriced_ok"), ("--many", "many"), ("--no-checkpoint", "no_checkpoint"),
                       ("--pilot-allowance-usd", "pilot_allowance")):
        v = getattr(a, attr, None)
        if attr == "pilot_allowance":
            if not v:
                continue
            words, path = words_value(v[1], flag)
            a.pilot_allowance = [v[0], words]
        else:
            if not isinstance(v, str):
                continue
            words, path = words_value(v, flag)
            setattr(a, attr, words)
        if path:
            a.words_from.append((flag, path))
    if a.no_checkpoint is not None and not a.no_checkpoint.strip():
        print(refused("--no-checkpoint needs a non-empty reason",
                      "give a reason (for example --no-checkpoint 'eval only, outputs pushed per unit') or configure off-node checkpoints; nothing was launched"),
              flush=True)
        sys.exit(2)
    for flag, v, above in (("--budget-usd", a.budget_usd, True), ("--plan-usd", a.plan_usd, False)):
        if v is not None and not (math.isfinite(v) and (v > 0 if above else v >= 0)):   # nan never triggers a stop
            print(refused("%s %s is not an amount %s" % (flag, v, "above 0" if above else "of 0 or more"),
                          "give a number of dollars, for example %s 20" % flag), flush=True)
            sys.exit(2)
    if a.pilot_allowance:
        try:
            if not math.isfinite(float(a.pilot_allowance[0])) or not float(a.pilot_allowance[0]) > 0 or not a.pilot_allowance[1].strip():
                raise ValueError
        except ValueError:
            sys.stderr.write("REFUSED: --pilot-allowance-usd needs dollars above 0 and your user's words, e.g. "
                             "--pilot-allowance-usd 15 '<their words>'. Nothing was launched.\n")
            sys.exit(2)
    if any(x == "--stop-at-usd" or x.startswith("--stop-at-usd=") for x in sys.argv[1:]):
        print("NOTE: --stop-at-usd is taken here as --budget-usd, the launcher's name for it; the waiter's command printed\n"
              "  below carries it as --stop-at-usd, the waiter's name.", flush=True)
    if skill_folder() and not a.quote:   # --quote submits and writes nothing: it may answer in place
        print(in_place_text(skill_folder(), sys.argv[1:]), flush=True)
        sys.exit(2)
    if not skill_folder() and not installed() and not a.quote:
        print(hand_copy_text(sys.argv[1:]), flush=True)
        sys.exit(2)
    if a.manifest and not os.path.isfile(a.manifest):
        sys.stderr.write("REFUSED: --manifest %s: no such file here. Nothing was launched.\n" % a.manifest)
        sys.exit(2)
    for flag, v in (("--spec", a.spec), ("--resources", a.resources)):
        if v.startswith("@") and not os.path.isfile(v[1:]):
            sys.stderr.write("REFUSED: %s %s: no file %s here. Nothing was launched.%s\n" % (flag, v, v[1:], (
                " Make the bundled spec first:\n  python3 %s/bundle_code.py code spec.json spec.bundled.json   (the experiment-jobs skill's job-example.md, section 1)"
                % SHOWN) if flag == "--spec" else ""))
            sys.exit(2)

    if a.protect is not None and not 1 <= a.protect <= 604800:
        sys.stderr.write("REFUSED: --protect %d: give seconds from 1 to 604800 (7 days). Nothing was launched.\n" % a.protect)
        sys.exit(2)
    if a.protect is not None and a.tier == "preemptible":
        sys.stderr.write("REFUSED: --protect launches on the nonpreemptible tier; drop --tier preemptible, or drop --protect. Nothing was launched.\n")
        sys.exit(2)
    spec_in = open(a.spec[1:]).read() if a.spec.startswith("@") and os.path.isfile(a.spec[1:]) else a.spec
    try:
        spec = json.loads(spec_in)
        spec_env = [e for e in spec.get("env", []) if isinstance(e, dict)]
    except (ValueError, AttributeError, TypeError):
        spec = None
    if spec is not None and not a.quote:
        # JOB_NAME: the templates end with JOB END exit=<n> job=<name>, the one line the waiter takes for the job's end.
        spec["env"] = [e for e in spec_env if e.get("name") not in ("JOB_NAME", "MANIFEST_JSON")] + [{"name": "JOB_NAME", "value": a.name}]
    if a.manifest and not a.quote:   # the job checks its own output against this manifest too: MANIFEST_JSON in its env (the templates read it)
        try:
            a.manifest_text = open(a.manifest).read()   # read once: the job's env and the waiter's copy use these bytes
            man = json.dumps(json.loads(a.manifest_text), separators=(",", ":"))
            if spec is None:
                raise ValueError("the spec is not JSON")
            spec["env"] = spec["env"] + [{"name": "MANIFEST_JSON", "value": man}]
        except (OSError, ValueError, AttributeError, TypeError) as e:
            sys.stderr.write("REFUSED: --manifest %s with --spec: one of them is not readable JSON (%s). Nothing was launched.\n" % (a.manifest, e))
            sys.exit(2)
        print("MANIFEST: this job checks its output against %s (MANIFEST_JSON in its env; the spec sent is %s)."
              % (a.manifest, os.path.join(".jobs", a.name + ".spec.json")), flush=True)
    if spec is not None and not a.quote:
        os.makedirs(".jobs", exist_ok=True)
        fd, path = tempfile.mkstemp(dir=".jobs", prefix=a.name + ".spec.", suffix=".json")   # this launch's own bytes
        path = os.path.relpath(path)
        with os.fdopen(fd, "w") as f:
            json.dump(spec, f)
        a.spec_given = a.spec[1:] if a.spec.startswith("@") else None   # the user's own file: never overwritten
        a.spec, a.spec_final = "@" + path, os.path.join(".jobs", a.name + ".spec.json")
        atexit.register(lambda p=path: os.path.exists(p) and os.remove(p))
    def snapshot_bytes(prefix, suffix, data):
        os.makedirs(".jobs", exist_ok=True)
        fd, snap = tempfile.mkstemp(dir=".jobs", prefix=prefix, suffix=suffix)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        snap = os.path.relpath(snap)
        atexit.register(lambda p=snap: os.path.exists(p) and os.remove(p))
        return snap
    if not a.quote:   # the other priced and checked inputs: read once, and create receives exactly these bytes
        for attr, at, suffix in (("resources", True, ".json"), ("pod_config", False, ".yaml")):
            v = getattr(a, attr) or ""
            src = v[1:] if at and v.startswith("@") else v if not at else ""
            if src and os.path.isfile(src):
                snap = snapshot_bytes("%s.%s." % (a.name, attr.replace("_", "-")), suffix, open(src, "rb").read())
                setattr(a, attr + "_shown", v)   # its own name in messages
                setattr(a, attr, ("@" if at else "") + snap)
    a.tier_stated = a.tier is not None or a.protect is not None   # the user's choice of tier is on the command line
    a.tier = "nonpreemptible" if a.protect is not None else a.tier or "preemptible"
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,17}", a.name):
        sys.exit("--name must be lowercase letters, digits and dashes, start with a letter, at most 18 characters.")
    raw_mounts, stdin_text, stdin_mount_snaps, resolved_mounts, mount_texts = list(a.bucket_mounts), None, set(), [], []
    for idx, m in enumerate(raw_mounts):
        if m == "@-":
            if stdin_text is None:
                stdin_text = sys.stdin.buffer.read().decode("utf-8-sig", errors="replace")
            text, data = stdin_text, stdin_text.encode("utf-8")
        elif m.startswith("@") and not m.startswith("@@"):
            try:
                data = open(m[1:], "rb").read()
            except OSError as e:
                if a.quote:
                    resolved_mounts.append(m)
                    mount_texts.append("")
                    continue
                sys.stderr.write("REFUSED: --bucket-mounts %s: cannot read %s (%s). Nothing was launched.\n" % (m, m[1:], e.strerror or e))
                sys.exit(2)
            text = data.decode("utf-8", errors="replace")
        else:
            resolved_mounts.append(m)
            mount_texts.append(m[1:] if m.startswith("@@") else m)
            continue
        mount_texts.append(text)
        snap_ref = m if a.quote else "@" + snapshot_bytes("%s.bucket-mount-%d." % (a.name, idx), ".json", data)
        resolved_mounts.append(snap_ref)
        if m == "@-" and not a.quote:
            stdin_mount_snaps.add(snap_ref)
    a.bucket_mounts, a.mount_texts = resolved_mounts, mount_texts
    egress, a.network_line = network_choice(a)
    cmd = ["compute", "create", "--name", a.name, "--run-description", a.description,
           "--resources", a.resources, "--spec", a.spec, "--tier", a.tier, "--max-restarts", a.max_restarts,
           "--estimated-runtime-seconds", str(a.estimated_runtime_seconds),
           "--max-runtime-seconds", str(a.max_runtime_seconds)]
    for flag, val in (("--nonpreemptible-time-limit-seconds", str(a.protect) if a.protect is not None else None),
                      ("--cluster", a.cluster), ("--gpu", a.gpu), ("--network", a.network), ("--pod-config", a.pod_config)):
        if val:
            cmd += [flag, val]
    for m in a.bucket_mounts:
        cmd += ["--bucket-mounts", m]
    for h in egress:
        cmd += ["--egress-allow", h]
    # Fingerprint of the request, including the contents of any @file, to catch a changed retry.
    def expand(v):
        return open(v[1:]).read() if v.startswith("@") and os.path.exists(v[1:]) else v
    if a.quote:
        return quote(a, expand)
    fp = hashlib.sha256(json.dumps([expand(c) for c in cmd]).encode()).hexdigest()[:16]
    legacy_fp = (hashlib.sha256(json.dumps(["@-" if c in stdin_mount_snaps else expand(c) for c in cmd]).encode()).hexdigest()[:16]
                 if stdin_mount_snaps else None)
    launch_lock()

    os.makedirs(".jobs", exist_ok=True)
    keyfile = os.path.join(".jobs", a.name + ".key")
    if a.new_key and os.path.exists(keyfile):
        os.remove(keyfile)
    saved = None
    if os.path.exists(keyfile):
        # A saved key is only a placeholder until the record that its request passed the spending check is in it
        # ("passed", or the "notes" an earlier version wrote at that same point): only then can it have reached Lor.
        try:
            saved = json.load(open(keyfile))
            if not (isinstance(saved, dict) and isinstance(saved.get("key"), str) and isinstance(saved.get("fingerprint"), str)):
                saved = None
        except (OSError, ValueError):
            saved = None
        if saved is None or not (isinstance(saved.get("passed"), dict) or "notes" in saved):
            remove_quietly(keyfile)
            say("NOT SUBMITTED EARLIER: an earlier attempt of %s stopped before it passed the spending check, so it never\n"
                "  reached Lor and no job can exist under its request key. That placeholder is dropped; this command goes on,\n"
                "  checked like a first attempt." % a.name)
            saved = None
    if saved is not None:
        if saved["fingerprint"] not in (fp, legacy_fp):
            sys.exit("UNCONFIRMED: an earlier launch of %s (key %s, %s) did not finish, and this command differs from it.\n"
                     "It passed the spending check and may have made a job, which may be running unwatched.\n"
                     "Rerun the earlier command unchanged: it reuses\n"
                     "that key, so Lor returns that job if there is one, and cannot make a second.\n"
                     "Or ask your user to look for a job named %s in the Task's Compute section. python3 %s/my_jobs.py %s\n"
                     "helps, but finding nothing there is no proof. Only when you know that no job named %s exists, add --new-key."
                     % (a.name, saved["key"], saved["time"], a.name, SHOWN, a.name, a.name))
        key, resumed = saved["key"], True
        print("Retrying the earlier launch of %s with the same request key %s (no duplicate possible)." % (a.name, key))
    else:
        busy = active_jobs_named(a.name)
        if busy:
            j = busy[0]
            sys.stderr.write("REFUSED: your job %s named %s is still %s. Wait for it, or pick another --name:\n"
                             "  python3 %s/wait_job.py %s --stop-after-end 5%s\n" % (j["job_id"], a.name, j["state"], SHOWN, j["job_id"],
                                                                                    receipt_budget(j["job_id"])))
            sys.exit(2)
        key, resumed = str(uuid.uuid4()), False
        write_key(keyfile, {"key": key, "fingerprint": fp, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    cmd += ["--request-key", key]

    spec_text = expand(a.spec)
    try:
        res = json.loads(expand(a.resources))
        acc = res.get("accelerator", {})
        workers, model = int(res.get("workers", 1)), acc.get("model")
        gpus = workers * int(acc.get("countPerWorker", acc.get("count_per_worker", 1)))
    except (ValueError, AttributeError, TypeError):
        workers, model, gpus = 1, None, 1
    # Everything that changes what the job can do or reach is part of the request: the hosts (the default list as
    # resolved, and those added), full internet, bucket mounts, a pod config, the network, the GPU type and the cluster
    # (the image and secrets are in the spec). A relaunch that changes one of them is not an unchanged relaunch.
    reach = ["hosts " + ",".join(egress), "full-internet" if a.full_internet else "", "mounts " + "|".join(raw_mounts),
             "pod " + (expand("@" + a.pod_config) if a.pod_config else ""), "network " + (a.network or ""),
             "gpu " + (a.gpu or ""), "cluster " + (a.cluster or "")]
    digest, request = launch_digest(spec_text, [expand(a.resources), a.tier, str(a.max_runtime_seconds)]
                                    + (["protect %d" % a.protect] if a.protect is not None else []) + reach)
    rows = history()
    for text in stale_waiters(rows):
        print(text, flush=True)
    hits = kill_lint(spec_text)
    if hits:
        print("\n".join(hits), flush=True)
        if not a.allow_kill:
            if not resumed:   # removed before anything is printed: a closed output cannot leave it behind
                remove_quietly(keyfile)
            say("REFUSED: remove these commands (or pass --allow-kill if you are sure). Nothing was submitted.")
            sys.exit(2)
    failed_same = unchanged_failure(rows, digest, request)
    if failed_same and not a.retry_unchanged and not resumed:
        remove_quietly(keyfile)
        say(refusal_text(failed_same, digest))
        sys.exit(2)
    sig = same_failure_twice(rows)
    if sig:
        print(signature_text(sig), flush=True)
    code, clusters_out, _ = lor(["compute", "clusters", "--json"], timeout=60)  # read, never printed: it lists other people's jobs
    shape, per_node, per_hour = node_shape(clusters_out if code == 0 else "", note_safe(a.cluster), note_safe(model), a.tier, gpus, workers)
    prices = tier_prices(clusters_out if code == 0 else "", a.cluster, model)
    advice = []   # the blocks printed, named in the receipt's note: how often each was heeded can be counted
    advice += ["words-from %s %s" % (flag, clean(path)) for flag, path in getattr(a, "words_from", [])]
    passed_before = saved.get("passed") if resumed and isinstance(saved.get("passed"), dict) else None
    if passed_before and isinstance(saved.get("notes"), list) and saved["notes"]:   # what the first attempt recorded before its create
        advice = list(saved["notes"])
        print("RECOVERED: this retry keeps what the first attempt recorded before its create: %s." % "; ".join(advice), flush=True)
    if not resumed and (not per_node or billed_gpus(gpus, per_node, workers) > gpus):
        recent, unfinished = many_counts(rows, time.time())
        if unfinished + 1 >= MANY_REFUSE:   # refused on jobs not ended only: quick retries of a job that failed pass
            if not a.many:
                remove_quietly(keyfile)
                say(ends_with_next(many_text(recent, unfinished, True)))
                sys.exit(2)
            advice.append("advice many-jobs-%d-overridden (--many: %s)" % (max(recent, unfinished) + 1, re.sub(LINE_BREAKS, ",", a.many)[:80]))
        elif recent + 1 >= MANY_WARN or unfinished + 1 >= MANY_WARN:
            print(many_text(recent, unfinished, False), flush=True)
            advice.append("advice many-jobs-%d" % (max(recent, unfinished) + 1))
    block, tag = main_run_block(rows, gpus, a.estimated_runtime_seconds) if not resumed and read_policy() is None else ("", "")
    if block:
        print(block, flush=True)
        advice.append("advice " + tag)
    hint = extra_words(protect_extra(gpus, per_node, prices, a.estimated_runtime_seconds, a.estimated_runtime_seconds, workers))
    ckpt_refusal = preemptible_checkpoint_refusal(a.tier, a.estimated_runtime_seconds, spec_text, hint, a.mount_texts, a.protect) if not resumed else ""
    if ckpt_refusal:
        if not a.no_checkpoint:
            remove_quietly(keyfile)
            say(ends_with_next(ckpt_refusal))
            sys.exit(2)
        advice.append("no-checkpoint (%s)" % clean(a.no_checkpoint))
    gpu_model = model
    if not gpu_model and a.cluster:   # the model is not in the resources: the cluster's, if it has one GPU type
        try:
            kinds = [g.get("model") for c in json.loads(clusters_out).get("clusters", []) if c.get("cluster_id") == a.cluster
                     for g in c.get("gpu_types", []) if my_jobs.is_gpu(g)]
            gpu_model = kinds[0] if len(set(kinds)) == 1 else None
        except (ValueError, AttributeError, TypeError):
            gpu_model = None
    ckpt_warn = preemptible_warning(a.tier, a.estimated_runtime_seconds, spec_text, hint, a.mount_texts)
    if ckpt_refusal:
        override_warn = ("WARNING: --no-checkpoint overrode the >30 min checkpoint check (%s).\n%s"
                         % (ckpt_refusal.splitlines()[0].split("ERROR: REFUSED, no job and no RECEIPT: ", 1)[-1].split(". NEXT:", 1)[0], RESUME_TEST))
        ckpt_warn = override_warn if (not ckpt_warn or a.tier != "preemptible") else ckpt_warn
    for text in [image_warning(spec_text, gpu_model), ckpt_warn] + runtime_warnings(
            a.estimated_runtime_seconds, a.max_runtime_seconds, a.unit_seconds, a.units, gpus, per_node, a.tier, workers):
        if text:
            print(text, flush=True)
    failed = recent_failures()
    if failed >= 2 and not sig:
        print("WARNING: the last %d finished jobs in jobs.tsv FAILED. If they died on setup (imports, paths, packages),\n"
              "stop paying for one fix at a time: run the job's command here on a tiny case (a few steps) until it gets past\n"
              "its set-up, then run one smoke job (running-jobs.md, \"Before the first real job\")." % failed, flush=True)
    mean_hour, protected = per_hour, ""   # mean_hour: the nodes' bill per hour, averaged over the estimated runtime
    if a.protect is not None:
        whole = whole_nodes(gpus, per_node, workers)
        print(protect_text(gpus, per_node, prices, a.estimated_runtime_seconds, a.protect, workers), flush=True)
        protected = "protected (--protect %d): %s; %s" % (
            a.protect,
            "nonpreemptible price for the first %d s of running, the preemptible price after" % a.protect if whole
            else "node size unknown" if not per_node
            else "smaller than its node, so planned at the nonpreemptible price throughout (the drop after %d s may not apply)" % a.protect,
            extra_words(protect_extra(gpus, per_node, prices, a.estimated_runtime_seconds, a.protect, workers)))
        mean_hour = planned_rate(a.protect, a.estimated_runtime_seconds, gpus, per_node, per_hour, prices, workers)
    scenarios, cost_note = cost_scenarios(gpus, per_node, mean_hour, a.estimated_runtime_seconds, workers)
    if scenarios:
        if mean_hour != per_hour:
            scenarios += ("\n  The price per GPU-hour above is the mean over the estimated runtime: $%.2f for the first %d s (--protect), $%.2f after."
                          % (prices[0], a.protect, prices[1]))
        elif a.protect is not None:
            scenarios += "\n  These use the nonpreemptible price for the whole estimated runtime (--protect)."
        print(scenarios, flush=True)
    choice = tier_choice(a.tier, a.protect, gpus, per_node, prices, a.estimated_runtime_seconds, workers, spec_text, a.mount_texts)
    if choice and not a.tier_stated:  # with --tier or --protect the choice was stated: nothing to show again
        print(choice, flush=True)
    budget_words, budget_warning = budget_text(a.budget_usd, per_hour,
                                               mean_hour * a.estimated_runtime_seconds / 3600.0 if mean_hour is not None else None)
    if budget_warning:
        print(budget_warning, flush=True)
    print(backstop_text(a, per_hour), flush=True)   # the tier's own rate over the whole time limit, never the blend
    this_usd = mean_hour * a.estimated_runtime_seconds / 3600.0 if mean_hour is not None else None
    gone = dropped_hosts(rows, a) if not resumed else []
    if gone:   # a host a job of this project needed, left off this one: its download would stall, not fail at once
        print("WARNING: HOSTS DROPPED. Earlier jobs of this project were given %s; this launch is not. A blocked download\n"
              "  stalls and looks like a passing failure. If this job downloads from it too, add: %s" % (
                  ", ".join("%s (%s)" % (h, j) for h, j in gone), " ".join("--egress-allow %s" % h for h, _ in gone)), flush=True)
        advice.append("advice hosts-dropped-%s" % ",".join(note_safe(h) for h, _ in gone))
    pol_now = read_policy() if not resumed else None
    if a.pilot_allowance and pol_now is not None:
        print("PILOT ALLOWANCE: $%.2f may be committed before the check of the pilot's records has been run, set with your\n"
              "  user's words: '%s' (recorded in jobs.tsv; the latest one is in force)." % (float(a.pilot_allowance[0]), clean(a.pilot_allowance[1])), flush=True)
    if isinstance(pol_now, dict) and pol_now.get("_removed"):   # deleting the file does not lift the hold
        print("POLICY REMOVED: .jobs/policy.json is gone since install; the launcher holds by the installed policy (%s).\n"
              "  A project without the hold: --waive-policy '<their words about the hold>'." % pol_now["_removed"], flush=True)
        advice.append("policy-removed (%s)" % pol_now["_removed"])
    edits = policy_edits() if not resumed else ""
    if edits:   # visible, never refused: an edit by hand shows on the receipt and in jobs.tsv
        print("POLICY EDITED: .jobs/policy.json changed by hand since install (%s). The launcher uses it as it is now;\n"
              "  your user should know. A pre-approval is recorded with --approved '<their words>' --plan-usd <amount>." % edits, flush=True)
        advice.append("policy-edited (%s)" % clean(edits))
    # A saved request key never by itself carries a launch past the policy: only the record, written below after the
    # checks and before the create, that THIS request (same code and request, same price, same committed totals)
    # passed lets a retry go on without checking again. Any other run is checked like a first attempt.
    try:
        done_usd, unknown_jobs = committed_usd(rows)
        state = {"request": "%s %s" % (digest, request), "usd": None if this_usd is None else round(this_usd, 2),
                 "committed": round(done_usd, 2), "unknown": unknown_jobs}
    except Exception:
        state = None
    # R1: a key with the pass record is bound by its fingerprint (the same command: checked above) and its saved
    # estimate only. Its rerun is not priced again: a price that cannot be read now, or that has changed, is no reason
    # to hold it; it goes to the create with the saved key, which returns the job Lor made or makes it once.
    saved_usd = passed_before["state"].get("usd") if passed_before and isinstance(passed_before.get("state"), dict) else None
    saved_usd = saved_usd if isinstance(saved_usd, (int, float)) and not isinstance(saved_usd, bool) else None
    if passed_before:
        print("POLICY: this command passed the spending policy on its first attempt (%s), before its create; it is not\n"
              "  checked again, and not priced again: the create with the same request key returns the job if Lor made it."
              % passed_before.get("time", "?"), flush=True)
    else:
        if resumed:
            print("RE-CHECKED: the earlier attempt with this request key recorded no pass of the spending check for this exact\n"
                  "  request and price: this retry is checked like a first attempt. The key is reused, so no second job\n"
                  "  can be made.", flush=True)
        try:
            refusal, policy_note = policy_check(a, rows, this_usd)
        except Exception as e:   # a reader that met something unforeseen: held, never let through
            refusal, policy_note = refused("the spending policy could not be checked (%s)" % type(e).__name__,
                                           "check .jobs/policy.json, the gate record and jobs.tsv, or ask your user"), []
        if refusal:
            if not resumed:   # removed before anything is printed: a closed output cannot leave it behind
                remove_quietly(keyfile)
            record_hold(refusal)   # S2j: every refusal at the spending policy is recorded (append only), before anything is printed
            say(ends_with_next(refusal))
            if resumed:   # an earlier attempt may have reached Lor: the key stays, so that no later run can make a second job
                say("  The request key .jobs/%s.key is kept: an earlier attempt passed its check with it." % a.name)
            sys.exit(2)
        advice += policy_note
        if a.approved and os.path.isfile("decisions.md"):   # the user's words, as recorded: advice, never a refusal
            def norm(t):
                return " ".join(re.sub(r"[\"'`]", "", t).lower().split())
            if norm(a.approved) not in norm(open("decisions.md", errors="replace").read()):
                print("CHECK: the words given with --approved are not in decisions.md. Write your user's words there as they wrote\n"
                      "  them, and pass the same words with --approved; nothing checks who said them.", flush=True)
                advice.append("advice approved-words-not-in-decisions")
        # The record that this exact request passed, with the notes it passed on (a retry after a lost reply records
        # them too): written atomically, after every check and before the create.
        write_key(keyfile, {"key": key, "fingerprint": fp, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                            "notes": advice, "passed": {"state": state, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}})
    print("LAUNCHING digest %s (%s), request %s; %s" % (
        digest, "code bundle" if "BUNDLE_SHA256" in spec_text else "spec text", request, shape), flush=True)
    print(a.network_line, flush=True)
    try:   # read before the create: nothing local is read after Lor accepts it
        manifest = (getattr(a, "manifest_text", None) or open(a.manifest).read()) if a.manifest else bundled_manifest(spec_text)
    except OSError as e:
        if not resumed:
            remove_quietly(keyfile)
        say("REFUSED: --manifest %s cannot be read (%s). Nothing was submitted." % (a.manifest, e))
        sys.exit(2)
    print("Submitting %s (request key %s)..." % (a.name, key), flush=True)
    p = subprocess.Popen(["lor"] + cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    start, told, reminded = time.time(), False, False
    while True:
        try:
            out, err = p.communicate(timeout=60 * SCALE)
            break
        except subprocess.TimeoutExpired:
            waited = int((time.time() - start) / SCALE)
            if not told and waiting_approvals(a.name):
                told = True
                print("APPROVAL WAIT: an approval card for %s appeared for your user. This is not a failure (automatic\n"
                      "approval still asks when Lor cannot read the balance or it does not cover the whole nodes). Tell your user that a card is\n"
                      "waiting. Keep this command running in the foreground: the card closes when this command ends. Do not\n"
                      "approve it yourself. If your user denies it, do not run this again without their word." % a.name, flush=True)
                # Also on stderr: a pipe of stdout (| tail, | head) holds everything back until this command ends.
                sys.stderr.write("APPROVAL WAIT: launch_job.py is waiting for your user to approve %s. Tell them now.\n" % a.name)
                sys.stderr.flush()
            if told and not reminded and waited >= 600:
                reminded = True
                print(approval_reminder(a.name, gpus, a.estimated_runtime_seconds,
                                        "about $%.2f" % (per_hour * a.estimated_runtime_seconds / 3600) if per_hour is not None else "cost unknown"), flush=True)
            if waited >= a.create_timeout:
                p.kill()
                p.communicate()
                print(unconfirmed_text("create still waiting after %ss; stopped it" % waited, a.name, key))
                sys.exit(3)
            print("  create still waiting (%ss)%s" % (waited, ", for approval" if told else ""), flush=True)
            if told:
                sys.stderr.write("  create still waiting for approval (%ss)\n" % waited)
                sys.stderr.flush()
    if p.returncode != 0:
        msg = (err or out).strip()
        print("create failed: %s" % msg)
        if msg.startswith(("invalid_argument", "failed_precondition", "permission_denied")):
            os.remove(keyfile)  # Lor refused the request outright: nothing was created.
            print("Lor refused the request; nothing was created. Fix it and run again (a new key is made).\n"
                  "If your user denied an approval for it, do not run it again without their word.")
        else:
            print(unconfirmed_text("create gave no job ID", a.name, key))
        sys.exit(1)

    try:
        resp = json.loads(out)
        job_id = str(resp.get("job", resp)["job_id"])
        if not job_id:
            raise ValueError("an empty job ID")
    except (ValueError, AttributeError, KeyError, TypeError):
        print("create printed no job ID that this tool can read (%d characters; not shown: it may hold the job's env)" % len(out))
        print(unconfirmed_text("no job ID was saved", a.name, key))
        sys.exit(1)
    # Lor has accepted the create. The hand-over comes first and depends on nothing that can fail: the jobs.tsv line
    # (its status is simply "created"), the JOB_ID line and the waiter command with its bound, flushed. Everything
    # after it is optional, each step in its own guard. The finally prints the hand-over if anything raised before it.
    waiter = "  python3 %s/wait_job.py %s%s%s" % (SHOWN, job_id, " --stop-after-end 5" if workers <= 1 else "",
                                               " --stop-at-usd %g" % a.budget_usd if a.budget_usd is not None else "")
    handed = False
    try:
        try:
            est = resp.get("estimate") if isinstance(resp, dict) else None
            est_txt = "est %s" % est.get("cost", "?") if isinstance(est, dict) else "est ?"
        except Exception:
            est_txt = "est ?"
        try:
            note = ["launched", "ledger-format 2", "digest %s request %s" % (digest, request), shape, cost_note] + ([protected] if protected else []) \
                + (["budget $%.2f" % a.budget_usd] if a.budget_usd is not None else []) \
                + (["workers %d" % workers] if workers > 1 else []) \
                + ["gpusec %d" % (gpus * a.estimated_runtime_seconds), "limit %d" % a.max_runtime_seconds] \
                + (["full-internet"] if a.full_internet else ["egress-added %s" % ",".join(note_safe(h) for h in a.egress_allow if h not in DEFAULT_HOSTS)]
                   if [h for h in a.egress_allow if h not in DEFAULT_HOSTS] else []) \
                + (["manifest %s" % clean(a.manifest)] if a.manifest else ["manifest bundled"] if manifest is not None else []) \
                + (["alone-usd %.2f" % this_usd, "rate-usd-h %.2f" % mean_hour] if this_usd is not None and mean_hour is not None
                   else ["alone-usd %.2f" % saved_usd, "rate-usd-h unknown"] if saved_usd is not None else []) \
                + (["part-node %s" % ("yes" if billed_gpus(gpus, per_node, workers) > gpus else "no")] if per_node else []) + advice
        except Exception:   # the line still goes in, with what the waiter and later launches need most
            note = ["launched"] + (["budget $%.2f" % a.budget_usd] if a.budget_usd is not None else []) + ["limit %d" % a.max_runtime_seconds]
        row = [datetime.datetime.now().astimezone().isoformat(timespec="seconds"), a.name, job_id, key, "created", est_txt, "; ".join(note)]
        written = False
        try:
            receipt(row)
            written = True
        except Exception as e:
            print("ERROR: the job %s was created, but its line could not be added to jobs.tsv (%s). Add it by hand:\n  %s"
                  % (job_id, e, "\t".join(str(x) for x in row)), flush=True)
        print("JOB_ID=%s  name=%s  state=created  %s" % (job_id, a.name, est_txt), flush=True)
        checked = "".join("; " + x for x in advice if x.startswith(("results-check ", "approved-after-hold ")))   # the check's outcome, as in jobs.tsv
        print("RECEIPT digest %s request %s; %s; %s; %s%s%s" % (digest, request, shape, cost_note, protected + "; " if protected else "", budget_words, checked))
        if manifest is not None:   # the launcher's own copy, by job ID, written (atomically) before the waiter command names it
            kept = os.path.join(".jobs", job_id + ".manifest.json")
            try:
                with open(kept + ".tmp", "w") as f:
                    f.write(manifest)
                os.replace(kept + ".tmp", kept)
                waiter += " --manifest %s" % kept
            except Exception as e:
                try:
                    os.path.isfile(kept + ".tmp") and os.remove(kept + ".tmp")   # our own half-written file only
                except OSError:
                    pass
                given = a.manifest if a.manifest and os.path.isfile(a.manifest) else None
                print("WARNING: the launcher's copy of the manifest, %s, could not be written (%s: %s); the waiter command below %s."
                      % (kept, type(e).__name__, e, "names your own file, %s: keep it until the job ends" % given if given else
                         "names none: give it --manifest <the manifest's file> yourself"), flush=True)
                if given:
                    waiter += " --manifest %s" % shlex_quote(given)
        print("Next, two commands, each once, %s (not through tail or head):" % WAKE)
        print(waiter, flush=True)
        handed = True

        def guarded(what, step):
            try:
                step()
            except Exception as e:   # an optional step after the create: say it, and go on
                print("WARNING: after the create, %s failed (%s: %s). The job, its jobs.tsv line and the waiter command above"
                      " are not affected." % (what, type(e).__name__, e), flush=True)

        def read_state():
            for delay in (0, 10, 30, 60):
                time.sleep(delay * SCALE)
                code, gout, gerr = lor(["compute", "get", "--job-id", job_id])
                try:
                    got = json.loads(gout) if code == 0 else None
                    print("STATE: %s (lor compute get)" % str(got["state"]).replace("COMPUTE_RUN_STATE_", ""), flush=True)
                    return
                except (ValueError, TypeError, KeyError):
                    continue
            print("STATE: not read yet (lor compute get failed or gave a reply that cannot be read); the waiter reads it.", flush=True)

        def save_create():
            with open(os.path.join(".jobs", a.name + ".create.json"), "w") as f:
                json.dump(plain_fields(resp), f, indent=1)  # the response's plain fields only (an allow-list): .jobs/ may be shared

        def save_spec():
            given = getattr(a, "spec_given", None)
            if given and os.path.exists(a.spec_final) and os.path.samefile(given, a.spec_final):
                print("NOTE: the spec sent is not copied to %s: that is the file you gave with --spec, and it is kept as it is."
                      % a.spec_final, flush=True)
            elif getattr(a, "spec_final", None) and a.spec.startswith("@") and os.path.exists(a.spec[1:]):
                shutil.copyfile(a.spec[1:], a.spec_final)   # the spec this job was created with, by its name

        def explain():
            if workers <= 1:
                print("      the waiter: it runs until the job ends, and stops a job that has printed its last line and still bills.")
            else:
                print("      the waiter: it runs until the job ends. No --stop-after-end: this job has %d workers, and one worker's\n"
                      "      JOB END is not the end of the job (the waiter does not tell the workers apart yet)." % workers)
            print("  python3 %s/wait_job.py %s --alarm" % (SHOWN, job_id))
            print("      the alarm: it exits (code 7) when the waiter has a warning that needs your decision. A command that exits\n"
                  "      wakes you; the waiter's printed warnings do not. The waiter keeps running.", flush=True)
        guarded("explaining the two commands", explain)
        guarded("reading the job's state", read_state)
        guarded("saving .jobs/%s.create.json" % a.name, save_create)
        guarded("recording the launch outside the project", lambda: my_jobs.record_launch(job_id, a.name))
        if written:   # K2b: the key goes only once the ledger holds the line; until then it counts the job as pending
            guarded("removing the request key .jobs/%s.key" % a.name, lambda: os.remove(keyfile))
        else:
            print("KEPT: the request key .jobs/%s.key stays, so later launches count this job as pending until its line is in "
                  "jobs.tsv. Once the disk can be written, run the same command again: Lor returns this job (nothing new is "
                  "created) and the line is written then." % a.name, flush=True)
        guarded("keeping the spec sent as .jobs/%s.spec.json" % a.name, save_spec)
    except Exception as e:   # the job exists: say what failed in one line, never a traceback; the hand-over follows
        print("ERROR: after the create of job %s, %s: %s." % (job_id, type(e).__name__, e), flush=True)
    finally:
        if not handed:   # something raised before the hand-over was printed: print it now, with no other step
            print("JOB_ID=%s  name=%s  state=created\nThe job was created; something after the create failed (above). Start the waiter:\n%s"
                  % (job_id, a.name, waiter), flush=True)
        else:   # S2i: the last lines are the two commands, ready to copy, also for output cut by tail
            print("NEXT (again): the two commands, each once, as its own shell call with notify_on_exit left on:\n%s\npython3 %s/wait_job.py %s --alarm"
                  % (waiter.strip(), SHOWN, job_id), flush=True)
    sys.exit(0)

if __name__ == "__main__":
    main()
