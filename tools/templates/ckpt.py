"""Checkpoints for a job that may be started again from the beginning: save, find the newest complete one, done record.

Lor starts a job again after a preemption, a lost machine or a runner restart. The new try has an empty disk, and
nothing tells it that it is a second try. A run that uses this module keeps its checkpoints in a place that outlives
the job, looks there at start, continues where it stopped, and is not run again once it has finished.
Copy this file next to your training script (run_one.py and train_ddp.py in this folder use it). No torch needed.

Settings, read from the environment:
  CKPT_REPO     <user or organisation>/<name>: a PRIVATE Hugging Face Hub repository (a model repository). Needs
                HF_TOKEN (a write token, passed as a secret), the huggingface_hub package, and the Hub's hosts.
                It is created private if it does not exist. Its visibility is never changed, and a repository that
                is not private is refused (exit 2): a checkpoint never becomes public through this module.
                Each run has its own folder there, <run name>-<8 characters from its settings>.
  CKPT_DIR      instead, a directory that outlives the job's machine (a mounted bucket path). One directory serves
                every run and every job of the study: each run keeps its files in its own folder inside it, with
                the same name, <run name>-<8 characters from its settings>. A restart of the same job has the same
                settings, so it finds its own folder; a run with any other setting gets another folder.
                With neither, nothing is saved, and begin() prints "NO CKPT_REPO or CKPT_DIR: this run cannot resume".
  CKPT_REQUIRED 1: a run that cannot save and resume (no place set, no token, no package, the repository cannot be
                read) stops with exit 2 before any work. Otherwise it prints one "NO RESUME: ..." line and runs.
  CKPT_MINUTES  save when this many minutes have passed since the last save. Default with CKPT_REPO: 10. Keep it
                at 10 or more there: each checkpoint is one commit, and the Hub limits commits per hour.
  CKPT_EVERY    save every this many steps (0: off). Default 100 with CKPT_DIR alone, 0 with CKPT_REPO.
  CKPT_RUN      the run's name in the repository (default: the "run" entry of the settings given to Run).
  CKPT_RETRIES  how often a commit that conflicts with another lane's commit is tried again (default 5).

Several runs at once (parallel lanes, or several jobs): give Run EVERY setting that differs between two runs (arm,
seed, learning rate, data subset), not the seed alone. The run's folder is named <run name>-<8 characters from all
its settings>, so two lanes never share a checkpoint folder, and ck.cache_dir() gives a folder of the same name for
anything else the run caches (features, tokenised data): a cache keyed by less than every setting that varies is
silently shared between lanes. Each lane commits only under its own folder in the repository, so commits never
overwrite each other; when two lanes commit at the same moment the Hub refuses one of them, and it is tried again
after a short wait ("CKPT COMMIT CONFLICT ...: retry"). After a unit of a fan-out job has ended,
  python3 ckpt.py put <file>          copies the file (the unit's result lines) to units/<file name> in CKPT_REPO,
with the same retry; job_fanout.sh does this for every unit when CKPT_REPO is set. It never fails the job.
  SMOKE=1       a smoke run: nothing is read, written or uploaded, and nothing is printed about checkpoints.

In your script:
  import ckpt
  ck = ckpt.Run({"run": name, "steps": steps})      # the settings that make this run this run
  first = ck.begin()                                # prints one of the lines below
  if first < 0:
      sys.exit(0)                                   # ALREADY DONE: its result lines were printed again
  if first:
      state = torch.load(ck.path(first))            # RESUMED from step <first>: load model, optimizer and RNG state
  for step in range(first + 1, steps + 1):
      ...
      ck.result("RESULT " + json.dumps({...}))      # prints the line, and keeps it for the done record
      if ck.due(step):
          ck.save(step, lambda tmp: torch.save(state_now(), tmp))
  ck.finish()                                       # the done record: the next start prints ALREADY DONE

What begin() prints:
  NO CKPT_REPO or CKPT_DIR: this run cannot resume
  NO RESUME: <why>           CKPT_REPO is set but cannot be used; the run goes on without it
  STARTED from step 0
  RESUMED from step <n> (from the Hub repository <repo>)     or (<local path>); then the result lines up to step
                             <n> again (the earlier try's log may be gone)
  ALREADY DONE               then every result line again; begin() returns -1 and the script exits 0
  DONE RECORD NOT USED       the done record holds no result line: the run is not skipped, it runs again
If a run's folder holds checkpoints saved with other settings (a folder you named yourself with Run(...,
directory=...)), begin() prints a PROBLEM line and exits 2: a run must never continue from, or be skipped because
of, another run's files.

With CKPT_REPO, save() writes the checkpoint locally, then uploads it and its record in one commit that also
removes this run's older checkpoints from the repository's files, so that at most two stay. (Removed files stay in
the repository's history and may still count as storage: delete the repository when the study is over.) The
training waits during an upload. An upload that fails never fails the run: save() prints
"CKPT UPLOAD FAILED <reason>" and the run goes on; finish() prints "CKPT UPLOADS: <n> ok, <m> failed".

How a file cut off by a kill is never loaded: a checkpoint is written under a temporary name, flushed to disk and
renamed to step-<n>.pt; then step-<n>.ok records its size and SHA-256. Only a checkpoint whose .ok record matches
the file is loaded; otherwise the one before it is used. The newest two complete checkpoints are kept. (On a
mounted bucket a rename is a copy, not atomic: the .ok record is what protects you there.)
Tested: with a stand-in for the Hub client (in the skill's own test suite), also two lanes that commit at once. Not tested yet: a real Hub repository, and
a real rerun of a job by Lor.
"""
import glob
import hashlib
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time

KEEP = 2


def write_atomic(path, write):
    """Write a file so that a reader never sees part of it: write(tmp) writes a temporary file, which is then
    flushed to disk and renamed to path."""
    tmp = "%s.tmp-%d" % (path, os.getpid())
    write(tmp)
    with open(tmp, "rb+") as f:
        os.fsync(f.fileno())
    os.replace(tmp, path)


def write_json(path, obj):
    def write(tmp):
        with open(tmp, "w") as f:
            json.dump(obj, f)
    write_atomic(path, write)


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def complete(directory):
    """The complete checkpoints of a directory, newest first: [(step, path, record)]. A checkpoint is complete
    when its .ok record parses and the file has the size and SHA-256 that the record names."""
    out = []
    for ok in glob.glob(os.path.join(directory, "step-*.ok")):
        m = re.fullmatch(r"step-(\d+)\.ok", os.path.basename(ok))
        rec = read_json(ok)
        path = ok[:-3] + ".pt"
        if not m or not isinstance(rec, dict) or not os.path.isfile(path):
            continue
        if os.path.getsize(path) != rec.get("bytes") or digest(path) != rec.get("sha256"):
            continue
        out.append((int(m.group(1)), path, rec))
    return sorted(out, reverse=True)


def prune(directory, keep=KEEP):
    """Delete all but the newest `keep` complete checkpoints, and files that an interrupted save left."""
    good = complete(directory)
    kept = {p for _step, p, _rec in good[:keep]}
    for path in glob.glob(os.path.join(directory, "step-*")):
        stale_tmp = ".tmp-" in os.path.basename(path) and time.time() - os.path.getmtime(path) > 3600
        if path.endswith(".pt") and path not in kept or path.endswith(".ok") and path[:-3] + ".pt" not in kept or stale_tmp:
            try:
                os.remove(path)
            except OSError:
                pass


def safe(e, limit=200):
    """The text of an error, cut to `limit` characters, fit for the job's log (which reaches agents' traces): a URL
    keeps its scheme, host and path but loses its query (a signed download or upload URL carries its signature
    there), and a Hugging Face token or an Authorization value is replaced."""
    text = str(e)
    text = re.sub(r"(https?://[^\s'\"?#]+)[?#][^\s'\")>,]*", r"\1?<query removed>", text)
    text = re.sub(r"(?i)(authorization['\"]?\s*[:=]\s*['\"]?)(bearer\s+)?[^\s'\",}]+", r"\1<removed>", text)
    text = re.sub(r"\bhf_[A-Za-z0-9]{6,}", "hf_<token removed>", text)
    return text[:limit]


def conflict(e):
    """True if a commit failed because another commit reached the repository first (HTTP 409 or 412)."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    return code in (409, 412) or bool(re.search(r"\b(409|412)\b|[Cc]onflict|[Pp]recondition|commit has happened", str(e)))


def commit_retrying(create, say=print, check=None):
    """Call create() (one Hub commit). A commit that conflicts with another lane's commit is tried again, up to
    CKPT_RETRIES times (default 5), after a wait that grows and differs between lanes. Other errors are raised.
    check(), if given, runs before every try (the repository is still private); what it raises is not retried."""
    tries = int(os.environ.get("CKPT_RETRIES", "5") or 0)
    for attempt in range(tries + 1):
        if check:
            check()
        try:
            return create()
        except Exception as e:
            if not conflict(e) or attempt == tries:
                raise
            wait = float(os.environ.get("CKPT_RETRY_SECONDS", "2")) * (attempt + 1) * (0.5 + random.random())
            say("CKPT COMMIT CONFLICT (another lane committed at the same moment: %s): retry %d of %d in %.1f s"
                % (safe(e, 80), attempt + 1, tries, wait))
            time.sleep(wait)


def put(path, name=None):
    """Copy one small file (a finished unit's result lines) to units/<name> in CKPT_REPO. Prints UNIT UPLOADED or
    UNIT UPLOAD FAILED; returns True or False and never raises: an upload must not fail the job."""
    repo, token, name = os.environ.get("CKPT_REPO", ""), os.environ.get("HF_TOKEN", ""), name or os.path.basename(path)
    try:
        if not repo or not token:
            raise RuntimeError("CKPT_REPO or HF_TOKEN is not set")
        hub = Hub(repo, "units", token)
        if not hub.open():
            raise RuntimeError("the repository %s is not private: nothing is uploaded to it" % repo)
        commit_retrying(lambda: hub.api.create_commit(
            repo, [hub.lib.CommitOperationAdd(path_in_repo="units/" + name, path_or_fileobj=path)],
            commit_message="results of unit %s" % name, repo_type="model"), check=hub.still_private)
    except Exception as e:
        print("UNIT UPLOAD FAILED %s: %s: %s (the lines are still in the job's log)" % (name, type(e).__name__, safe(e)), flush=True)
        return False
    print("UNIT UPLOADED %s to %s/units/%s" % (path, repo, name), flush=True)
    return True


def problem(text):
    print(text, flush=True)
    sys.exit(2)


class Hub:
    """One run's folder in a private Hub repository. Every method may raise; Run decides what a failure means."""

    def __init__(self, repo, folder, token):
        import huggingface_hub                                 # ImportError when the package is missing
        self.lib, self.repo, self.folder, self.say = huggingface_hub, repo, folder, print
        self.api = huggingface_hub.HfApi(token=token)
        self.steps = None                                      # steps in the repository; None: list it again

    def private(self):
        return getattr(self.api.repo_info(self.repo, repo_type="model"), "private", None) is True

    def still_private(self):
        """Raise unless the repository is private now: checked again before every try of a commit."""
        if not self.private():
            raise RuntimeError("the repository %s is no longer private: nothing more is uploaded to it" % self.repo)

    def open(self):
        """Create the repository, private, if it does not exist. Returns False if it is not private."""
        try:
            self.api.repo_info(self.repo, repo_type="model")
        except Exception as e:
            if type(e).__name__ != "RepositoryNotFoundError":
                raise
            self.api.create_repo(self.repo, repo_type="model", private=True, exist_ok=True)   # exist_ok: another run of this job may have just created it
        return self.private()

    def names(self):
        """This run's file names in the repository (without the folder)."""
        head = self.folder + "/"
        names = [f[len(head):] for f in self.api.list_repo_files(self.repo, repo_type="model") if f.startswith(head)]
        self.steps = sorted(int(m.group(1)) for m in (re.fullmatch(r"step-(\d+)\.ok", n) for n in names) if m)
        return names

    def fetch(self, name, directory):
        """Download one of this run's files into directory."""
        tmp = tempfile.mkdtemp(prefix=".hub-", dir=directory)
        try:
            got = self.api.hf_hub_download(self.repo, self.folder + "/" + name, repo_type="model", local_dir=tmp)
            shutil.move(os.path.realpath(got), os.path.join(directory, name))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def commit(self, directory, add, message, keep_steps=None):
        """One commit: add the named local files; with keep_steps, remove this run's other checkpoints."""
        ops = [self.lib.CommitOperationAdd(path_in_repo=self.folder + "/" + n, path_or_fileobj=os.path.join(directory, n))
               for n in add]
        if keep_steps is not None:
            if self.steps is None:
                self.names()
            old = [s for s in self.steps if s not in keep_steps]
            ops += [self.lib.CommitOperationDelete(path_in_repo="%s/step-%09d.%s" % (self.folder, s, ext))
                    for s in old for ext in ("pt", "ok")]
        try:
            commit_retrying(lambda: self.api.create_commit(self.repo, ops, commit_message=message, repo_type="model"),
                            self.say, check=self.still_private)
        except Exception:
            self.steps = None
            raise
        if keep_steps is not None:
            self.steps = sorted(keep_steps)


class Run:
    """One run's checkpoints. See the module text for how a script uses it."""

    def __init__(self, config, directory=None, quiet=False):
        self.config = json.loads(json.dumps(config))          # as it will read back from a file
        env = os.environ.get
        self.repo = env("CKPT_REPO", "") if directory is None else ""
        name = re.sub(r"[^A-Za-z0-9._-]+", "-", env("CKPT_RUN") or str(self.config.get("run", "run"))).strip("-.") or "run"
        key = hashlib.sha256(json.dumps(self.config, sort_keys=True).encode()).hexdigest()[:8]
        self.folder = "%s-%s" % (name, key)                    # this run's folder in the repository
        self.dir = directory if directory is not None else env("CKPT_DIR", "")
        if self.dir and directory is None:                     # CKPT_DIR holds one folder per run, named like the Hub's
            self.dir = os.path.join(self.dir, self.folder)
        if not self.dir and self.repo:                         # the local copy: on the job's own disk, lost with it
            self.dir = os.path.join(env("WORK") or tempfile.gettempdir(), "ckpt", self.folder)
        self.smoke = env("SMOKE") == "1"
        self.required = env("CKPT_REQUIRED") == "1"
        self.on = bool(self.dir) and not self.smoke
        self.every = int(env("CKPT_EVERY", "0" if self.repo else "100") or 0)
        self.minutes = float(env("CKPT_MINUTES", "10" if self.repo else "0") or 0)
        self.quiet = quiet                                     # for the ranks of a distributed run that do not print
        self.results = []
        self.last_save = time.time()
        self.hub = None
        self.uploads = [0, 0]                                  # ok, failed

    def say(self, text):
        if not self.quiet:
            print(text, flush=True)

    def cache_dir(self, base=None):
        """A folder for whatever else this run caches, named like its checkpoint folder: by the run's name and all
        its settings. Created under base (default: $WORK/cache, else the temporary folder). Lanes never share it."""
        d = os.path.join(base or os.path.join(os.environ.get("WORK") or tempfile.gettempdir(), "cache"), self.folder)
        os.makedirs(d, exist_ok=True)
        return d

    def path(self, step):
        return os.path.join(self.dir, "step-%09d.pt" % step)

    def other_run(self, found):
        problem("PROBLEM CKPT_DIR %s holds the checkpoints of another run: it was saved with %s, this run is %s.\n"
                "  Nothing was loaded. Give every run its own folder, or delete that folder if its run is obsolete."
                % (self.dir, json.dumps(found, sort_keys=True), json.dumps(self.config, sort_keys=True)))

    def no_resume(self, why):
        """CKPT_REPO cannot be used: an error with CKPT_REQUIRED=1, otherwise one line, and the run goes on."""
        if self.required:
            problem("PROBLEM CKPT_REQUIRED=1 and this run cannot save and resume: %s. Nothing was run." % why)
        self.hub = None
        self.say("NO RESUME: %s. This run goes on without the Hub repository%s." % (
            why, "" if os.environ.get("CKPT_DIR") else "; if the job is started again, it starts from step 0"))
        if not os.environ.get("CKPT_DIR"):
            self.on = False

    def open_hub(self):
        """Connect to CKPT_REPO and bring this run's done record or newest complete checkpoint to self.dir.
        Returns the set of file names that came from the repository."""
        token = os.environ.get("HF_TOKEN", "")
        if not token:
            return self.no_resume("CKPT_REPO=%s is set but HF_TOKEN is not (pass the token as a secret)" % self.repo)
        try:
            self.hub = Hub(self.repo, self.folder, token)
            self.hub.say = self.say
        except ImportError:
            return self.no_resume("CKPT_REPO=%s is set but the huggingface_hub package is not installed "
                                  "(python3 -m pip install huggingface_hub)" % self.repo)
        try:
            is_private = self.hub.open()
        except Exception as e:
            return self.no_resume("the Hub repository %s cannot be read or created (%s: %s)"
                                  % (self.repo, type(e).__name__, safe(e)))
        if not is_private:
            problem("PROBLEM CKPT_REPO %s is not a private repository. Checkpoints are uploaded only to a private\n"
                    "  repository, and this tool never changes a repository's visibility. Nothing was uploaded and\n"
                    "  nothing was run. Name another repository (one that does not exist is created private), or make\n"
                    "  this one private yourself if your user agrees." % self.repo)
        got = set()
        try:
            os.makedirs(self.dir, exist_ok=True)
            names = self.hub.names()
            if "done.json" in names:
                self.hub.fetch("done.json", self.dir)
                return {"done.json"}
            have = complete(self.dir)
            for step in sorted(self.hub.steps, reverse=True):
                pt = "step-%09d.pt" % step
                if have and have[0][0] >= step:
                    break
                if pt not in names:
                    continue
                self.hub.fetch(pt, self.dir)
                self.hub.fetch(pt[:-3] + ".ok", self.dir)
                if any(s == step for s, _p, _r in complete(self.dir)):
                    got.add(pt)
                    break
        except Exception as e:
            self.no_resume("the Hub repository %s cannot be read (%s: %s)" % (self.repo, type(e).__name__, safe(e)))
        return got

    def begin(self):
        """Print how this run starts. Returns the step to continue after (0: from the beginning), or -1 if the
        run had already finished (its result lines are printed again)."""
        if self.smoke:
            return 0
        if not self.dir:
            if self.required:
                problem("PROBLEM CKPT_REQUIRED=1 and neither CKPT_REPO nor CKPT_DIR is set. Nothing was run.")
            self.say("NO CKPT_REPO or CKPT_DIR: this run cannot resume")
            return 0
        fetched = self.open_hub() or set() if self.repo else set()
        if not self.on:
            return 0
        os.makedirs(self.dir, exist_ok=True)
        done = read_json(os.path.join(self.dir, "done.json"))
        if isinstance(done, dict) and isinstance(done.get("results"), list) and not (
                done["results"] and all(isinstance(x, str) for x in done["results"])):
            self.say("DONE RECORD NOT USED: %s holds no usable result line, so this run is not skipped: it runs again"
                     " (from a complete checkpoint in this folder, if any). Call ck.result(line) for each result before ck.finish()." % os.path.join(self.dir, "done.json"))
            done = None
        if isinstance(done, dict) and isinstance(done.get("results"), list):
            if done.get("config") != self.config:
                self.other_run(done.get("config"))
            where = "the Hub repository %s" % self.repo if "done.json" in fetched else os.path.join(self.dir, "done.json")
            self.say("ALREADY DONE: this run finished in an earlier try (%s). Its %d result line(s) again:"
                     % (where, len(done["results"])))
            for line in done["results"]:
                self.say(line)
            return -1
        good = complete(self.dir)
        if not good:
            self.say("STARTED from step 0")
            return 0
        step, path, rec = good[0]
        if rec.get("config") != self.config:
            self.other_run(rec.get("config"))
        self.results = list(rec.get("results", []))
        from_hub = os.path.basename(path) in fetched
        self.say("RESUMED from step %d (%s)" % (step, "from the Hub repository %s" % self.repo if from_hub else path))
        for line in self.results:
            self.say(line)
        return step

    def result(self, line):
        """Print a result line and keep it for the checkpoint and the done record."""
        self.say(line)
        self.results.append(line)

    def due(self, step):
        if not self.on:
            return False
        by_step = self.every > 0 and step % self.every == 0
        by_time = self.minutes > 0 and time.time() - self.last_save >= 60 * self.minutes
        return by_step or by_time

    def upload(self, what, add, keep_steps=None):
        """Upload to the repository. A failure is printed and counted, and never raised."""
        if not self.hub:
            return
        t0 = time.time()
        try:
            self.hub.commit(self.dir, add, "%s of %s" % (what, self.folder), keep_steps)
        except Exception as e:
            self.uploads[1] += 1
            self.say("CKPT UPLOAD FAILED %s: %s: %s" % (what, type(e).__name__, safe(e, 300)))
            return
        self.uploads[0] += 1
        self.say("CKPT UPLOADED %s to %s/%s (%.0f s)" % (what, self.repo, self.folder, time.time() - t0))

    def save(self, step, write):
        """Save a checkpoint: write(tmp) writes it to the temporary file tmp (e.g. torch.save(state, tmp))."""
        if not self.on:
            return
        path = self.path(step)
        write_atomic(path, write)
        write_json(path[:-3] + ".ok", {"step": step, "bytes": os.path.getsize(path), "sha256": digest(path),
                                       "config": self.config, "results": self.results})
        prune(self.dir)
        name = os.path.basename(path)
        kept = [int(m.group(1)) for m in (re.fullmatch(r"step-(\d+)\.ok", n) for n in os.listdir(self.dir)) if m]
        self.upload("step %d" % step, [name, name[:-3] + ".ok"], kept)
        self.last_save = time.time()

    def finish(self):
        """Write the done record. A later start of this run prints ALREADY DONE and its result lines."""
        if not self.on:
            return
        write_json(os.path.join(self.dir, "done.json"), {"config": self.config, "results": self.results})
        if self.hub:
            self.upload("the done record", ["done.json"])
            self.say("CKPT UPLOADS: %d ok, %d failed%s" % (self.uploads[0], self.uploads[1], "" if not self.uploads[1] else
                     ". The run itself is complete; what failed to upload is not in the repository, so a new try would repeat it"))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "put":
        sys.exit(0 if put(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None) else 1)
    sys.exit("usage: python3 ckpt.py put FILE [NAME]   (copies FILE to units/NAME in CKPT_REPO; see the text at the top of this file)")
