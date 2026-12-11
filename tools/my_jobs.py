#!/usr/bin/env python3
"""my_jobs.py: a script of the experiment-jobs skill. It runs on this machine; it reads your own jobs through the lor command.
It lists your own Lor compute jobs by name prefix, and nothing else.

Usage (from the project folder you launch from):
  python3 my_jobs.py <name-prefix>            # e.g. python3 my_jobs.py myexp-
  python3 my_jobs.py <name-prefix> --spend    # also each job's spend, and the total
  python3 my_jobs.py <name-prefix> --active   # only jobs that have not ended
  python3 my_jobs.py <name-prefix> --own-job <job-id>   # nothing launched from this machine yet: the ID of a job you launched yourself
  python3 my_jobs.py --clusters               # prices per cluster and GPU type, and nothing about anyone's runs

The job listing of Lor holds the jobs of your whole organisation, with their owners and their env. Never print it
raw: what you print goes into your agent trace. This tool prints a job only if both hold:
  - you created it. Who you are is read, through `lor compute get`, from a job that launch_job.py launched with
    this account on this machine (or --own-job), and the listing is then asked for that creator's jobs only. The
    creator's ID is never printed or saved.
  - its name starts with your prefix. So give every job of yours the same name prefix.
The launcher keeps the record of its own launches outside the project (launched.tsv under $XDG_STATE_HOME/experiment-jobs,
by default ~/.local/state/experiment-jobs; the folder repro-helper of earlier versions is still read). ./jobs.tsv is
not trusted for this: a project copied from, or shared with,
someone else carries their receipts. A receipt of ./jobs.tsv that is not a job you created is not listed, and one
line that starts with IGNORED says how many.
If who you are cannot be read, it shows only the jobs that the launcher launched from this folder (that record), says
so in a line that starts with RECEIPTS ONLY, and reads no listing at all. That record holds only launches whose job
ID was saved: finding nothing there does not show that no job exists (a line that starts with UNCONFIRMED says so).
Per job it prints only: job ID, state, cluster, name, and with --spend the spend that Lor reports. It prints no
owner, no description, no env, and no line about anyone else's job.
The total is over unique job IDs. A job for which Lor reports no spend (or one that is not a finite amount of 0 or
more) shows "unknown" and the total says how many such jobs it leaves out: unknown is not zero. A job that the
launcher recorded from this folder and that the listing lacks makes the list INCOMPLETE (exit 1). A --own-job job
whose creator differs from that of the jobs recorded on this machine is refused (exit 2).
It reads at most --max-pages pages of 100 jobs, newest first (default 20); if there are more, it says so.
--clusters prints one row per cluster and GPU type (clusters whose accelerators are not GPUs, by the accelerator kind
Lor reports, are named on one last line as not for a GPU job): GPUs per node, the
price per GPU-hour on each tier, and the GPUs your organisation holds there. Use it in place of
`lor compute clusters`, whose output also lists every running workload of the organisation by name, owner and
session, and has no flag that leaves them out: printed in your session, they end up in your trace.
Exit codes: 0 listed (also when no job matches); 1 the lor command failed, or the list is INCOMPLETE; 2 bad input.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

ACTIVE = ["accepted", "pending", "provisioning", "running", "recovering", "cancelling"]


def lor_json(args, timeout=120):
    """The JSON that a lor command prints, or None if it fails. Its output is never shown: it may name others."""
    try:
        p = subprocess.run(["lor"] + args, capture_output=True, text=True, errors="replace", timeout=timeout)
        return json.loads(p.stdout) if p.returncode == 0 else None
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return None


def receipts(path="jobs.tsv"):
    """[(job ID, name)] of the jobs launched from this folder (the launcher's receipts), newest first, each once."""
    out = []
    if os.path.exists(path):
        for line in open(path, errors="replace").read().splitlines():
            c = line.split("\t")
            if len(c) > 2 and c[2] and c[2] != "job_id" and (c[2], c[1]) not in out:
                out.append((c[2], c[1]))
    return out[::-1]


def record_path(folder="experiment-jobs"):
    """The launcher's record of its own launches: outside any project, so a copied repository does not carry it."""
    return os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state"),
                        folder, "launched.tsv")


OLD_FOLDER = "repro-helper"   # the record's folder of earlier versions: still read, never written


def record_shown():
    home = os.path.expanduser("~")
    return "~" + record_path()[len(home):] if record_path().startswith(home + os.sep) else record_path()


def record_launch(job_id, name):
    """launch_job.py calls this for a job it has just created: time, job ID, name, project folder."""
    os.makedirs(os.path.dirname(record_path()), exist_ok=True)
    with open(record_path(), "a") as f:
        f.write("\t".join([str(int(time.time())), job_id, name, os.path.abspath(".")]) + "\n")


def own_launches():
    """[(job ID, name, project folder)] of the jobs the launcher created with this account on this machine, newest first."""
    lines = []
    for path in (record_path(OLD_FOLDER), record_path()):   # oldest first: the old folder's launches came before
        if os.path.exists(path):
            lines += open(path, errors="replace").read().splitlines()
    out = []
    for line in lines[::-1]:
        c = line.split("\t")
        if len(c) > 3 and c[1] and c[1] not in [o[0] for o in out]:
            out.append((c[1], c[2], c[3]))
    return out


def own_creator(job_ids, tries=3):
    """(creator ID, the jobs read): who created the first of these jobs that `lor compute get` can read. Give it
    only jobs known to be the user's own (own_launches(), or --own-job), never the receipts of a project folder.
    (None, {}) if none can be read. The ID is for the listing's creator filter only: never print it, never save it."""
    read = {}
    for job_id in job_ids[:tries]:
        job = lor_json(["compute", "get", "--job-id", job_id])
        if isinstance(job, dict):
            read[job_id] = job
            if job.get("creator_user_id"):
                return str(job["creator_user_id"]), read
    return None, read


def who(own_job=()):
    """(creator ID or None, the jobs read, the launches recorded for this folder as [(job ID, name)]).
    The launches of this folder are asked first, then the other recorded launches."""
    launches, here_dir = own_launches(), os.path.abspath(".")
    here = [(job_id, name) for job_id, name, folder in launches if folder == here_dir]
    recorded = [j for j, _n in here] + [j for j, _n, folder in launches if folder != here_dir]
    creator, read = own_creator(list(own_job) + recorded)
    from_own_job = any(str((read.get(j) or {}).get("creator_user_id") or "") == creator for j in own_job)
    if from_own_job and recorded:   # a job named by hand must have the creator of the launcher's own record
        theirs, more = own_creator(recorded)
        read.update(more)
        if theirs and theirs != creator:
            print("ERROR: REFUSED, nothing listed: --own-job names a job of another account. NEXT: leave out --own-job, or give a job\n"
                  "  you launched yourself. (The jobs recorded on this machine, %s, were launched by another account than\n"
                  "  that job's; the listing would show that account's jobs.)" % record_shown(), flush=True)
            sys.exit(2)
    return creator, read, here


def ignored_line(n, why):
    return ("IGNORED: %d receipt(s) of ./jobs.tsv %s (a project copied from, or shared with, someone else carries their "
            "receipts): not listed." % (n, why)) if n else ""


def own_pages(creator, active=False, max_pages=20):
    """(pages, more): the listing of this creator's jobs only, as pages ({"jobs": [...]}). If a read failed, or the listing
    cannot be trusted to be whole (a reply without its list, a page token seen twice): (None, why)."""
    try:
        lists, more = lor_pages(lor_json, ["compute", "list", "--creator-user-id", creator, "--page-size", "100"]
                                + (sum([["--states", s] for s in ACTIVE], []) if active else []), "jobs", max_pages)
    except PagingError as e:   # {} is no answer, not "no jobs"; a token twice would never end
        return None, str(e)
    return [{"jobs": x} for x in lists], more


class PagingError(Exception):
    """A paged lor listing that cannot be trusted to be whole: a reply without its list, or a page token seen twice."""


def lor_pages(read, args, key, max_pages):
    """(the lists of each page, more): pages through a lor listing; the same code in each tool that pages. read(args)
    gives the reply as JSON (or None, or raises). A reply must hold its list under key; a page token seen twice raises
    PagingError (the listing would never end); more is True when max_pages pages were read and another is announced."""
    lists, tokens, token = [], set(), None
    while len(lists) < max_pages:
        d = read(args + (["--page-token", token] if token else []))
        if not isinstance(d, dict) or not isinstance(d.get(key), list):
            raise PagingError("lor %s printed no list of %s (page %d)" % (" ".join(args[:2]), key, len(lists) + 1))
        lists.append(d[key])
        token = d.get("next_page_token")
        if not token:
            return lists, False
        if token in tokens:
            raise PagingError("lor %s gave the same page token twice (page %d): the listing would never end"
                              % (" ".join(args[:2]), len(lists)))
        tokens.add(token)
    return lists, True


def shown(j):
    """Only the fields we print."""
    spend = (j.get("spend") or {}).get("amount") if isinstance(j.get("spend") or {}, dict) else None
    try:
        spend = float(spend) if spend not in (None, "") else None
    except (TypeError, ValueError):
        spend = None
    if spend is not None and not (math.isfinite(spend) and spend >= 0):   # NaN or negative: unknown, never a total
        spend = None
    return {"job_id": j.get("job_id"), "state": str(j.get("state", "")).replace("COMPUTE_RUN_STATE_", ""),
            "cluster": j.get("cluster_id") or "-", "name": j.get("name"), "spend": spend}


def matching(pages, prefix, creator):
    """The jobs that this creator made and whose name starts with the prefix, once per job ID, in the order given.
    A job of anyone else is dropped here too, whatever the listing returned; without a creator nothing matches."""
    seen, out = set(), []
    for page in pages:
        for j in page.get("jobs", []):
            if creator and j.get("creator_user_id") == creator and str(j.get("name", "")).startswith(prefix) \
                    and j.get("job_id") not in seen:
                seen.add(j.get("job_id"))
                out.append(shown(j))
    return out


def report(jobs, prefix, spend):
    lines = ["%s  %-12s %-26s %s%s" % (j["job_id"], j["state"], j["cluster"], j["name"],
                                       "" if not spend else "  spend " + ("unknown" if j["spend"] is None else "$%.2f" % j["spend"]))
             for j in jobs]
    lines.append("%d job(s) of yours with a name that starts with %s" % (len(jobs), prefix))
    if spend and jobs:
        known = [j["spend"] for j in jobs if j["spend"] is not None]
        unknown = len(jobs) - len(known)
        lines.append("TOTAL spend $%.2f over %d job(s)%s" % (
            sum(known), len(known), "; %d more job(s) with spend unknown (Lor reports none): not counted, not zero" % unknown if unknown else ""))
    return lines


def cluster_rows(listing):
    """One row per cluster and GPU type, from the fields of `lor compute clusters` that say nothing about runs:
    cluster_id, preemptible_only, gpu_types[].model, gpus_per_node, price_per_gpu_hour,
    preemptible_price_per_gpu_hour, and queue.sizes[].allocated_gpus (your organisation's GPUs in use)."""
    def price(v):
        try:
            return "$%.2f" % float(v)
        except (TypeError, ValueError):
            return "-"
    rows = [("cluster", "GPU", "GPUs/node", "$/GPU-h", "$/GPU-h preemptible", "your org holds")]   # Lor reports no free-GPU counts to agents
    other = []   # accelerators that are not GPUs (gpu_types[].kind, e.g. COMPUTE_ACCELERATOR_KIND_TPU): not for a GPU job
    for c in listing.get("clusters", []):
        held = {s.get("gpu_model"): s.get("allocated_gpus") for s in (c.get("queue") or {}).get("sizes", [])}
        for g in c.get("gpu_types", []):
            if not is_gpu(g):
                other.append("%s (%s)" % (c.get("cluster_id", "-"), str(g.get("kind", "")).replace("COMPUTE_ACCELERATOR_KIND_", "")))
                continue
            rows.append((str(c.get("cluster_id", "-")), str(g.get("model", "-")), str(g.get("gpus_per_node", "-")),
                         "preemptible only" if c.get("preemptible_only") else price(g.get("price_per_gpu_hour")),
                         price(g.get("preemptible_price_per_gpu_hour")), str(held.get(g.get("model"), "-"))))
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    out = ["  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip() for r in rows]
    if other:
        out.append("Not for a GPU job (their accelerators are not GPUs): %s" % ", ".join(dict.fromkeys(other)))
    return out


def is_gpu(gpu_type):
    """True unless `lor compute clusters` says this accelerator is not a GPU (gpu_types[].kind)."""
    kind = str(gpu_type.get("kind") or "")
    return not kind or kind == "COMPUTE_ACCELERATOR_KIND_GPU"


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the installer's check (install_check.py, beside)
    try:
        import install_check
    except ImportError:   # no install_check.py beside: the installer's record is checked here instead
        install_check = None
        _here = os.path.dirname(os.path.abspath(__file__))
        _tmp = os.path.realpath(__import__("tempfile").gettempdir()) + os.sep
        if not ({"-h", "--help"} & set(sys.argv[1:])) and not (os.environ.get("SKILL_TOOLS_IN_PLACE") == "1" and (os.path.realpath(os.getcwd()) + os.sep).startswith(_tmp)) and "--clusters" not in sys.argv[1:] and (os.path.basename(_here) == "tools" or (
                os.path.basename(_here) == "scripts" and os.path.isfile(os.path.join(os.path.dirname(_here), "SKILL.md")))):
            try:
                _listed = any(x.split()[-1:] == [os.path.basename(__file__)] for x in open(os.path.join(_here, ".installed-experiment-jobs")))
            except OSError:
                _listed = False
            if not _listed:
                print("ERROR: REFUSED, nothing was read or written: these tools were not installed here (no record lists %s). NEXT: if a skill "
                      "of your task has a Start here block, run that block now; else bash <the experiment-jobs skill's folder>/scripts/install_tools.sh"
                      % os.path.basename(__file__), flush=True)
                sys.exit(2)
    # --clusters reads only Lor's public state (prices, clusters), nothing of the project: it answers in place too, and
    # ends with the line that says to set up before launching. Every other call reads the project and refuses there.
    setup = install_check.problem("experiment-jobs", __file__) if install_check else ""
    if setup and "--clusters" not in sys.argv[1:]:
        print(setup, flush=True)
        sys.exit(2)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prefix", nargs="?", help="the start of your job names, at least 3 characters")
    ap.add_argument("--clusters", action="store_true", help="prices per cluster and GPU type, GPUs per node; no runs")
    ap.add_argument("--spend", action="store_true")
    ap.add_argument("--active", action="store_true", help="only jobs that have not ended")
    ap.add_argument("--max-pages", type=int, default=20)
    ap.add_argument("--own-job", metavar="JOB_ID", action="append", default=[],
                    help="the ID of a job you launched yourself, when the launcher has no record of one: tells the tool who you are")
    a = ap.parse_args()
    if a.clusters:
        listing = lor_json(["compute", "clusters", "--json"])
        if not isinstance(listing, dict):
            print("The cluster list could not be read; nothing listed. Try again.")  # its output is not shown: it names others' runs
            sys.exit(1)
        print("\n".join(cluster_rows(listing)))
        print("A node is billed whole while any run of your organisation uses it (launch_job.py prints the cost scenarios).")
        if setup:
            cmds = [x.strip() for x in setup.splitlines() if x.strip().startswith("bash ")]
            print("Before you launch: %s; else run %s, then use the tools from your project's tools/." % (
                install_check.START.split(";")[0], "; ".join(cmds) or "the installer of each skill your task uses"))
        return
    if not a.prefix or len(a.prefix) < 3:
        ap.error("the prefix must have at least 3 characters, so that it matches your jobs only")
    if a.max_pages < 1:
        ap.error("--max-pages must be 1 or more: with 0 pages nothing would be read, and 0 jobs would be shown")
    creator, read, here = who(a.own_job)
    recorded = {job_id for job_id, _name, _folder in own_launches()}
    if not creator:  # who the user is cannot be established: this folder's own recorded launches only, and no listing
        jobs = []
        for job_id, name in here:
            if name.startswith(a.prefix):
                job = read.get(job_id) or lor_json(["compute", "get", "--job-id", job_id])
                jobs.append(shown(dict(job, name=name, job_id=job_id)) if isinstance(job, dict) else
                            {"job_id": job_id, "state": "unreadable", "cluster": "-", "name": name, "spend": None})
        if a.active:
            jobs = [j for j in jobs if j["state"].lower() in ACTIVE + ["unreadable"]]
        print("\n".join(report(jobs, a.prefix, a.spend)))
        print("RECEIPTS ONLY: who you are could not be read from Lor (%s), so the job listing was not read. Shown: the jobs\n"
              "that launch_job.py launched from this folder with this account on this machine (its record is outside the\n"
              "project: %s). To list more, pass --own-job <the ID of a job you launched yourself>." % (
                  "no recorded launch could be read through lor compute get" if recorded or a.own_job
                  else "launch_job.py has launched nothing with this account on this machine", record_shown()))
        print("UNCONFIRMED: this does not show that no job exists. A launch whose job ID was never saved here (create\n"
              "timed out, or stopped before its answer) is not in this record. Ask your user to look in the Task's Compute\n"
              "section before you launch again with launch_job.py --new-key: a new key can make a second, billed job.")
        line = ignored_line(sum(1 for job_id, _n in receipts() if job_id not in recorded),
                            "are not in that record, so they are not confirmed as yours")
        if line:
            print(line)
        return
    pages, more = own_pages(creator, False, a.max_pages)  # every state: the receipts are checked against all of them
    if pages is None:
        print("The job listing could not be read; nothing listed. Try again.%s" % (" (%s)" % more if more else ""))  # its output is not shown: it may name others
        sys.exit(1)
    jobs = matching(pages, a.prefix, creator)
    listed = {j["job_id"] for j in jobs}
    if a.active:
        jobs = [j for j in jobs if j["state"].lower() in ACTIVE]
    print("\n".join(report(jobs, a.prefix, a.spend)))
    if more:
        print("Only your newest %d jobs were read; older jobs of yours may be missing (--max-pages)." % (100 * len(pages)))
    else:
        absent = [job_id for job_id, name in here if name.startswith(a.prefix) and job_id not in listed]
        if absent:   # the launcher's own record knows these: a listing without them is not the whole list
            print("INCOMPLETE: NEXT: run this again; the listing of your jobs lacks %d job(s) launched from this folder with this\n"
                  "  prefix (first: %s), so the list and the total above are not complete. If it stays so, look at them with\n"
                  "  lor compute get --job-id %s, or in the Task's Compute section." % (len(absent), absent[0], absent[0]))
            sys.exit(1)
        yours = {j.get("job_id") for page in pages for j in page.get("jobs", []) if j.get("creator_user_id") == creator}
        line = ignored_line(sum(1 for job_id, _n in receipts() if job_id not in yours and job_id not in recorded),
                            "are not jobs that you created")
        if line:
            print(line)

if __name__ == "__main__":
    main()
