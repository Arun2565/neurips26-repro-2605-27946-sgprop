#!/usr/bin/env python3
"""wait_job.py: a script of the experiment-jobs skill. It runs on this machine; it reads your own job through the lor command.
It waits for one Lor compute job, gently, then saves its full log once and checks the outputs of every unit.

Usage (any working directory; the log goes to ./logs/<name>.log):
  python3 wait_job.py <job-id> --stop-after-end 5   # the waiter, as launch_job.py prints it; copy the ID, never retype it
  python3 wait_job.py <job-id> --alarm      # beside the waiter: exits 7 when a warning of the waiter needs your decision
  python3 wait_job.py <job-id> --stop-after-end 5 --stop-at-usd 20   # also stop the job when its spend is read at $20 or more
  python3 wait_job.py <job-id> --replace    # stop an earlier waiter of this job and take over
  python3 wait_job.py <job-id> --marker PAIR --marker ROW   # your result lines start with PAIR or ROW, not RESULT
  python3 wait_job.py <job-id> --manifest code/manifest.json   # the outputs every unit of the job must have printed
  python3 wait_job.py --list                # the waiters started from this folder

Run it once per job, as its own background command (in Lor, its own shell call). Do not pipe it through tail or
head: the lines in the middle are the warnings.
  - Being woken. An agent whose turn has ended is woken when a background command EXITS, not when it prints. The
    waiter exits only when the job ends: it must keep running, because it bounds the spend. So its ATTENTION lines
    do not wake you. Start the alarm beside it, as a second background command:
        python3 wait_job.py <job-id> --alarm
    It calls no service: it reads the waiter's files in .jobs/. At the first ATTENTION line (or SPEND UNKNOWN: a
    --stop-at-usd that cannot fire) that it has not reported yet it prints  ALARM: <the ATTENTION text>. The job is still watched by the waiter. Decide, then run
    this alarm again.  and exits 7. It exits 0 with one line when the waiter has printed its END line, and 4, with
    the command that starts the waiter again, when the waiter is not running and the job has no END line here.
    It remembers what it reported (.jobs/wait-<job-id>.alarmed): run again, it waits for the next one.
  - One waiter per job: a second one is refused (lock file .jobs/wait-<job-id>.lock holds the PID).
  - Polls `lor compute get` every 2 minutes, slowing to every 10 while nothing changes.
  - Prints only changes. ACCEPTED, PENDING, PROVISIONING and RECOVERING are normal waits: an 8-GPU job can
    wait hours for capacity. A pending reason that needs you (image not found, setup failed and so on) is printed
    as ATTENTION. So is a job that has not started --queue-minutes after the waiter began (default 45; 0: never):
    whether to go on waiting or to move to another cluster is your user's decision, not a reason to cancel.
  - An approval wait happens before the job exists, inside `lor compute create` (launch_job.py reports it).
  - Warnings are kept. Every SPEND CHECK, ATTENTION, restart and stop line is also appended to
    .jobs/<name>.warnings.txt, and all of them are printed again just before the last line. The last line starts
    with END and names that file.
  - --stop-at-usd X is a trigger for this job, not a cap. The spend that Lor reports is read at each poll (every
    2 minutes or less with this flag); when a poll reads X or more, the job is stopped (lor compute stop), which is
    printed, and its log is still saved. The final spend can pass X by up to one polling interval of the whole
    node's cost, plus what the shutdown costs: launch_job.py prints that margin in dollars; set X that much below
    your limit. It counts this job only, not your other jobs. A job that Lor restarts gets a new full time limit,
    so --max-runtime-seconds alone does not bound the total.
  - A live copy of the log is kept in logs/<name>.live.log while the job runs (turn it off with --no-follow). If
    the stream ends, the copy reconnects and adds only the lines it does not have yet. If the job is restarted,
    the new try follows after a line "---- ... (a new try) ----", so an earlier try's output is not lost: after
    a restart `lor compute logs` may hold the new try only.
    The live copy is a diagnostic file. Count results in the saved log, logs/<name>.log (collect_results.py),
    never in the live copy: it can hold the output of several tries.
  - Restarts: when the job goes from RUNNING to RECOVERING, or its log shows a second JOB START line, it prints
    ATTENTION: the command runs again from the beginning. Decide then, not at the end. From the second restart
    on it says that the job is looping and should be stopped; if the log shows FAILED_DRIVER or
    LocalRayletDiedError it names the cause: something in the job stopped Ray.
    The same when it has been RUNNING for longer than its time limit: Lor retries a job after a preemption or a
    lost machine, each try gets a new full limit, and not every retry is counted or shown.
  - Idle GPUs: the job templates print GPUSTAT lines (GPU index, utilisation, memory). If every reading of a GPU
    is 0 % for five minutes while the job runs, it prints ATTENTION: the work may be running on the CPU.
    (`lor compute get` reports no utilisation, so this needs the templates' GPUSTAT lines and the live copy.)
  - At the end it saves the full log once, also for a FAILED or CANCELLED job. It retries while the read fails
    or the log is still arriving; if `lor compute logs` gives nothing, the live copy is saved in its place.
    Then it prints the end state, spend and RESULT line count (or the count of your --marker lines; with none of
    those, it names the other "WORD {json}" lines it saw).
  - A job that ends FAILED gets a failure signature from the last 200 lines of its log (oom, killed, import,
    path, manifest, timeout, interrupted, or the class of the last Error line). It is printed, and written with
    the launch digest into the job's line in jobs.tsv, where launch_job.py reads it before the next launch.
  - A job that ends FAILED with result lines in its log (RESULT, or your --marker words; no other line counts)
    may have finished its work: count the results before you rerun anything (stuck-jobs.md, J10).
  - A job that has finished but still runs: when the live copy shows the job's last line (JOB END exit=<n> job=<name>,
    the templates' end marker with the job's name, as the last line of the log; a line of the run's own with the words
    JOB END is ignored, with one note) and Lor still shows the job as running 5 minutes later, it prints ATTENTION with the
    wait and the stop command: every further minute is billed for nothing. With --stop-after-end MINUTES the
    waiter stops the job itself after that many minutes (lor compute stop), says so, and still saves the log.
    A job that Lor is restarting (a new JOB START after the JOB END) is not stopped.
    Only a job known to have one worker is stopped this way: when neither lor compute get nor the launch receipt
    gives the worker count, --stop-after-end is off and one line says so.
    A job with more than one worker (resources.workers from lor compute get, or "workers N" in its launch receipt):
    --stop-after-end, the JOB END warning and restarts read from a second JOB START are off, and one line says so.
    Each worker prints its own JOB START and JOB END, and the waiter does not tell the workers apart yet.
  - Spend that Lor does not report is unknown, never zero: the END line and jobs.tsv say "spend unknown", and with
    --stop-at-usd a SPEND UNKNOWN line says that the trigger cannot fire until a spend is reported. So does a spend
    that stays the same for 10 minutes while the job runs, and a state the waiter does not know (warnings, not stops).
  - A job it cannot read is never stopped for that: the waiter keeps trying until the job's time limit has passed,
    and says so at once and about every 5 minutes (NOT WATCHED, with when Lor stops the job and the stop command).
    When a reading comes back, the bound is enforced on it at once.
  - The outputs of every unit. A job state is not a result: SUCCEEDED says that the command exited 0, not that every
    seed, arm or stage printed its result. After the log is saved it runs  collect_results.py --manifest  on it and
    prints OUTPUTS COMPLETE, or OUTPUTS MISSING with each missing unit: a unit whose result line is absent, or is
    there without a finite number (no value, NaN, infinity, null, a string), or OUTPUTS INVALID when, without an
    "expect" grid, a result line lacks a promised output or carries it as a string, null or not finite. Both are
    exit 6. The manifest is --manifest FILE, or the
    manifest.json of the code bundle that launch_job.py launched, or its --manifest (kept as .jobs/<job-id>.manifest.json). With
    neither it prints OUTPUTS NOT CHECKED and the command that checks them.
  - Before END it compares the job's spend with the estimate in its launch receipt (jobs.tsv), and prints
    ATTENTION when the spend is more than twice the estimate at the requested shape.
  - NEXT, after END, only when the project also has tools/results_gate.py: a job SUCCEEDED (exit 0) after an earlier
    one here did (so not the first, the smoke job), and results/gate.json does not say passed (a record marked as an
    older version's try-out does not count; a failed or incomplete one is named). It prints the two commands that check the job's records before a larger run, and says to send
    your user the plan card. The job's end line in jobs.tsv then carries "advice gate-next".
Exit codes: 0 SUCCEEDED (or stopped by --stop-after-end after "JOB END exit=0"), log saved, and no output of the
manifest missing; 1 FAILED; 2 CANCELLED (also when stopped at --stop-at-usd); 3 another waiter holds the lock;
4 job not found, or not readable until its time limit had passed (while it cannot be read, NOT WATCHED lines, at once
and about every 5 minutes, say when Lor stops it and what it can cost until then; the waiter never stops a job it cannot
read), or the waiter itself failed (ERROR: BOUND NOT WATCHED); --alarm: the waiter is not running and the job has no END line here); 5 job ended
but its log could not be saved (rerun this command later); 6 SUCCEEDED but outputs of the manifest are missing or
invalid (a string, null or not finite); 7 (--alarm only) a warning of the waiter needs your decision; 8 SUCCEEDED, but the check of the outputs
against the manifest could not run (outputs NOT CHECKED, with why; not missing). A job that was cancelled before it ever
ran has no log: that is exit 2, not 5.
"""
import argparse
import collections
import datetime
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
import uuid

TERMINAL = {"SUCCEEDED": 0, "FAILED": 1, "CANCELLED": 2}
WAITS = {"ACCEPTED": "accepted, waiting to be queued", "PENDING": "queued, waiting for GPUs",
         "PROVISIONING": "starting workers (node, image pull, setup)", "RUNNING": "running",
         "RECOVERING": "interrupted (e.g. preempted), restarting", "CANCELLING": "stopping"}
# Pending reasons that a wait will not fix. Others (WAITING_FOR_CAPACITY, WAITING_FOR_ADMISSION, LAUNCHING,
# SETTING_UP, and UNAVAILABLE, which a job showed for 2 minutes while its node booted) are normal waits.
KNOWN_STATES = set(TERMINAL) | set(WAITS) | {"QUEUED"}
NEEDS_YOU = ("IMAGE_PULL_DENIED", "IMAGE_NOT_FOUND", "IMAGE_PULL_FAILED", "IMAGE_PULL_STALLED", "SETUP_FAILED",
             "RESERVATION_GONE")
SHOWN = os.path.dirname(os.path.relpath(os.path.abspath(__file__))) or "."
if SHOWN.startswith(".."):
    SHOWN = os.path.dirname(os.path.abspath(__file__))


SCALE = float(os.environ.get("WAIT_JOB_TIME_SCALE", "1"))  # for the skill's test suite only: 0.001 makes a minute pass in 60 ms


SPEND_UNKNOWN_AFTER = 600   # seconds of RUNNING with no spend reported before SPEND UNKNOWN is said (and wakes the alarm)


def clock():
    return time.time() / SCALE


def pause(seconds):
    time.sleep(seconds * SCALE)


def lor(args, timeout=180):
    try:
        p = subprocess.run(["lor"] + args, capture_output=True, text=True, errors="replace", timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after %ss" % timeout


def now():
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


class Warnings:
    """Lines that must not be lost: printed, appended to a file, and printed again before the END line."""

    def __init__(self, path):
        self.path, self.lines = path, []

    def add(self, text):
        line = "%s  %s" % (now(), text)
        print(line, flush=True)
        self.lines.append(line)
        if self.path:
            with open(self.path, "a") as f:
                f.write(line + "\n")

    def repeat(self):
        if self.lines:
            print("WARNINGS of this job, repeated (%d, also in %s):" % (len(self.lines), self.path))
            print("\n".join("  " + line.replace("\n", "\n  ") for line in self.lines), flush=True)


def take_lock(job_id, replace):
    os.makedirs(".jobs", exist_ok=True)
    path = os.path.join(".jobs", "wait-%s.lock" % job_id)
    if os.path.exists(path):
        try:
            pid = int(open(path).read().strip())
            os.kill(pid, 0)
            alive = "wait_job" in open("/proc/%d/cmdline" % pid, "rb").read().decode(errors="replace") \
                if os.path.exists("/proc/%d" % pid) else True
        except (ValueError, ProcessLookupError, PermissionError, FileNotFoundError):
            alive = False
        if alive and not replace:
            print("REFUSED: waiter PID %d already watches job %s. Let it run (it exits when the job ends),\n"
                  "or stop it and take over with --replace." % (pid, job_id))
            sys.exit(3)
        if alive:
            os.kill(pid, signal.SIGTERM)
            print("Stopped the earlier waiter (PID %d)." % pid)
            pause(2)
        try:
            os.remove(path)   # a dead or replaced waiter's lock
        except FileNotFoundError:
            pass
    try:   # created only if absent: of two waiters started at once, one gets the lock
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        print("REFUSED: another waiter of job %s took the lock (%s) just now. Let it run, or take over with --replace." % (job_id, path))
        sys.exit(3)
    with os.fdopen(fd, "w") as f:
        f.write(str(os.getpid()))
    return path


BLIND_SAY_EVERY = 300   # seconds between the lines of a waiter that cannot read the job
BLIND_UNSEEN_CAP = 86400   # a job never seen running may still wait in a queue: keep trying this long past its time limit


def get_job(job_id, patient=True):
    """Read the job. A failed or unusable read is retried with back-off. Losing sight of the job is never by itself a
    reason to stop it: while it cannot be read, a line says so at once and about every five minutes (since when, that
    the bound is not watched meanwhile, the backstop, the command that stops it now), and the waiter keeps trying for as
    long as the job can still be running (until its time limit has passed). Exits 4 then, or at once for a job ID that
    Lor does not know and never showed. patient=False: six tries, then None (the job has ended; only its spend is read)."""
    blind_since, said, attempt = None, None, 0
    while True:
        code, out, err = lor(["compute", "get", "--job-id", job_id])
        if code == 0:
            try:
                job = json.loads(out)  # get returns the job itself (create wraps it in {job, ...})
                if isinstance(job, dict) and isinstance(job.get("state"), str):
                    if blind_since is not None:
                        gone = clock() - BOUND.get("last_read", blind_since)   # from the last good reading
                        amount, usd = spend_amount(job), BOUND.get("usd")
                        print("%s  READ AGAIN: job %s can be read again after %d min without a reading; its bound is enforced on this"
                              " reading.%s" % (now(), job_id, gone // 60,
                                               " Its spend, $%.2f, passed the bound ($%.2f) while it was not watched." % (amount, usd)
                                               if usd is not None and amount is not None and amount >= usd else ""), flush=True)
                    BOUND["last_read"] = clock()
                    BOUND["seen"] = True
                    return job
            except ValueError:
                pass
            err = "the reply could not be read"
        attempt += 1
        if not patient and attempt >= 6:
            return None
        if "not_found" in err and attempt >= 3 and not BOUND.get("seen") and receipt_field(job_id, r"^(launched)") is None:
            print("Job %s cannot be read (not_found). Copy the ID again from jobs.tsv or the launch output." % job_id)
            sys.exit(4)
        blind_since = clock() if blind_since is None else blind_since
        limit, since = BOUND.get("limit") or 0, BOUND.get("run_since")
        give_up_at = (since + limit) if since is not None and limit else blind_since + (limit or 0) + BLIND_UNSEEN_CAP
        if patient and clock() > give_up_at:
            print("ERROR: JOB NOT SEEN since %s: job %s could not be read, and its time limit has passed%s. The waiter ends\n"
                  "  without having seen its end; its bound (%s) was not watched meanwhile. Unless Lor restarted it, it has ended.\n"
                  "  NEXT: lor compute get --job-id %s; stop it if it still runs:\n"
                  "  lor compute stop --request-key \"$(python3 -c 'import uuid; print(uuid.uuid4())')\" --job-id %s"
                  % (BLIND_FROM[0] if BLIND_FROM else now(), job_id, "" if since is not None and limit else " (or the waiter's longest wait for it)",
                     BOUND.get("held") or "none", job_id, job_id), flush=True)
            sys.exit(4)
        if patient and (said is None or clock() - said >= BLIND_SAY_EVERY):
            first = said is None
            if first:
                BLIND_FROM[:] = [now()]
            said = clock()
            text = ("NOT WATCHED: job %s cannot be read since %s (%s); the waiter keeps trying and does not stop the job. Its\n"
                    "  bound (%s) is not watched until a reading comes back.\n%s"
                    % (job_id, BLIND_FROM[0], err.strip()[:200], BOUND.get("held") or "none", backstop(job_id)))
            if BOUND.get("warn") and first:
                BOUND["warn"].add("ATTENTION " + text)   # once: the alarm wakes; the repeats are printed only
            else:
                print("%s  %s" % (now(), text), flush=True)
        else:
            print("%s  lor compute get failed (%s); retrying" % (now(), err.strip()[:200]), flush=True)
        pause(min(30 * 2 ** min(attempt - 1, 4), 120 if BOUND.get("held") else BLIND_SAY_EVERY))   # with a bound: every 2 min


BLIND_FROM = []   # when the current spell without a reading began, as printed


def bound_lost(job_id, why):
    """The waiter itself failed: it ends, says that its bound is no longer watched, with the backstop and the command
    that stops the job now. It sends no stop: losing the watch is not a reason to cancel the job. Exit 4."""
    print("ERROR: BOUND NOT WATCHED: %s, so this waiter ends and its bound (%s) is no longer watched. The job was not\n"
          "  stopped. NEXT: start the waiter again (python3 %s/wait_job.py %s ...); stop the job now if your user says so.\n%s"
          % (why, BOUND["held"], SHOWN, job_id, backstop(job_id)), flush=True)
    sys.exit(4)


def receipt_field(job_id, pattern):
    """The first group of pattern in the note of this job's launch line in jobs.tsv, or None."""
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            m = re.search(pattern, c[6]) if len(c) > 6 and c[2] == job_id and c[6].startswith("launched") else None
            if m:
                return m.group(1)
    return None


def receipt_name(job_id):
    """The job's name in this folder's launch receipt (jobs.tsv), or None."""
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            if len(c) > 6 and c[2] == job_id and c[6].startswith("launched") and c[1]:
                return c[1]
    return None


def backstop(job_id):
    """The waiter's last words when it cannot watch the job: when Lor itself stops it (its time limit), the most it can
    cost until then (the launch receipt's node rate), and the one command that stops it now."""
    limit, since = BOUND.get("limit") or 0, BOUND.get("run_since")
    rate = number(receipt_field(job_id, r"(?:^|; )rate-usd-h ([0-9.]+)(?:;|$)"))
    if limit:
        left = max(0.0, limit - (clock() - since)) if since is not None else limit
        when = ("by about %s, %d min of running after this try began" % (
            (datetime.datetime.now().astimezone() + datetime.timedelta(seconds=left)).strftime("%Y-%m-%d %H:%M %Z"), limit // 60)
            if since is not None else "after %d min of running" % (limit // 60))
        text = "  BACKSTOP: Lor itself stops this job at its time limit, %s (a restart gets the full limit again)." % when
        text += ("\n  Until then it can cost up to $%.2f more (%d min at $%.2f/h, the node rate of its launch receipt)." % (
            rate * left / 3600.0, left // 60, rate) if rate is not None else
            "\n  What it can cost until then is unknown here: jobs.tsv in this folder has no launch receipt with its rate.")
    else:
        text = "  BACKSTOP: Lor itself stops this job only at its time limit, which this waiter could not read."
    return text + ("\n  Stop it now:  lor compute stop --request-key \"$(python3 -c 'import uuid; print(uuid.uuid4())')\" --job-id %s"
                   % job_id)


BOUND = {}   # "held": the bounds this waiter watches; "limit", "run_since": the job's time limit and when this try began


STOP_GRACE = 180   # seconds between a stop request and the next one while Lor still shows the job active
PLACEHOLDERS = ("Waiting for task to start", "No logs are available")  # Lor's text when there is no log yet
SAVE_DELAYS = (20, 40, 60, 120, 240, 480, 900, 1800)


def save_log(job_id, path, ran, read=None, delays=SAVE_DELAYS, live=None, name=None):
    """Save the full log once, for any end state. It retries (up to about an hour) while the read fails or is empty.
    A log is complete when its last line is this job's own end marker (JOB END exit=<n> job=<name>; a lane's or a
    nested script's JOB END line is not it) or it has Lor's "Job finished (status: ...)" line, or, for a
    job that was killed (FAILED at a time limit, CANCELLED) and so has neither, when two reads in a row return the
    same text. If nothing can be read and a live copy exists, the live copy is saved. A job that never ran has no log."""
    read = read or (lambda: lor(["compute", "logs", "--job-id", job_id, "--no-follow"], timeout=600))
    out, previous = "", None
    for attempt, delay in enumerate(delays):
        pause(delay)
        code, new, err = read()
        real = [line for line in new.splitlines() if line.strip() and not line.startswith(PLACEHOLDERS)]
        if code == 0 and len(new) >= len(out):
            out = new
        ran = ran or bool(code == 0 and real)   # output in the log: the job ran, even if no poll saw it running
        if not ran and (code == 0 or attempt >= 1 or "no provider identity" in err):
            break  # a job that never ran has no log: do not wait an hour for one
        if code == 0 and real and ("Job finished (status:" in new or (name and ended_at(new, name))):
            break   # without one of these lines, only two equal reads say the log has stopped growing
        if code == 0 and real and new == previous:
            break  # no JOB END line, and the log has stopped growing: the job was killed
        previous = new if code == 0 else previous
        why = ("failed: " + err.strip()[:200]) if code else "has no JOB END line yet" if real else "was empty"
        print("%s  log read %s; reading again in a while (the output is not lost)" % (now(), why), flush=True)
    else:
        if out.strip():
            print("%s  saving the log as it is; it may be incomplete" % now(), flush=True)
    if not [line for line in out.splitlines() if line.strip() and not line.startswith(PLACEHOLDERS)]:
        if live and os.path.exists(live) and len(open(live, errors="replace").read().splitlines()) > 1:
            print("%s  lor compute logs gave no log; saving the live copy %s in its place" % (now(), live), flush=True)
            out = open(live, errors="replace").read()
        else:
            return False   # nothing, or only Lor's "no log yet" text: no log is saved, and that is said (exit 5 for a job that ran)
    with open(path, "w") as f:
        f.write(out)
    return True


class LiveCopy:
    """Copies the output of `lor compute logs --follow` into the live log, each line once per try of the job.
    A stream ends now and then, and the next one starts again from the first line of the job's output. Each stream
    goes to its own file; from a later stream, the lines that repeat what the live log already has for this try are
    left out. When a later stream differs from what was copied, the job's output has started again (a new try): a
    line says so, and that try is copied from its first line."""

    def __init__(self, live_path, stream_path):
        self.live_path, self.stream_path = live_path, stream_path
        self.proc, self.streams = None, 0
        self.have = []       # the lines copied for the current try
        self.at = 0          # how many lines of the current stream were read
        self.pos = 0         # bytes of the current stream file that were read
        self.matching = False

    def ended(self):
        return self.proc is None or self.proc.poll() is not None

    def connect(self, job_id):
        self.drain(final=True)
        self.streams += 1
        self.at, self.pos, self.matching = 0, 0, bool(self.have)
        self.proc = subprocess.Popen(["lor", "compute", "logs", "--job-id", job_id, "--follow"],
                                     stdout=open(self.stream_path, "wb"), stderr=subprocess.STDOUT)

    def drain(self, final=False):
        """Copy what the current stream has delivered since the last call. final: also a last line without its end."""
        if self.proc is None or not os.path.exists(self.stream_path):
            return
        with open(self.stream_path, "rb") as f:
            f.seek(self.pos)
            data = f.read()
        if not final:
            data = data[:data.rfind(b"\n") + 1]    # whole lines only; the rest comes with the next call
        self.pos += len(data)
        out = []
        for line in data.decode(errors="replace").splitlines():
            if self.matching and self.at < len(self.have) and line == self.have[self.at]:
                self.at += 1                       # the live log has this line already
                continue
            if self.matching and self.at < len(self.have):
                out.append("---- %s log stream reconnected: the job's output starts again from its first line (a new try) ----" % now())
                out += self.have[:self.at]         # the lines this try shares with the one before
                self.have = self.have[:self.at]
            self.matching = False
            self.at += 1
            self.have.append(line)
            out.append(line)
        if out:
            with open(self.live_path, "a") as live:
                live.write("\n".join(out) + "\n")

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        self.drain(final=True)
        if os.path.exists(self.stream_path):
            os.remove(self.stream_path)


def accepted_hint(seconds, reason, job_id):
    """What to print, once, for a job that the cluster has not taken after ten minutes; '' before that."""
    if seconds < 600:
        return ""
    return ("ATTENTION ACCEPTED for %d min%s: the cluster has not taken the job yet. CLUSTER_UNREACHABLE means that Lor could\n"
            "    not hand the launch to that cluster's provider; it retries about every 10 seconds. It may still start, or sit\n"
            "    much longer. If you cannot wait: stop this job, check that it is gone, then launch again on\n"
            "    another cluster under a new name, and tell your user (stuck-jobs.md, J2):\n"
            "      lor compute stop --request-key \"$(python3 -c 'import uuid; print(uuid.uuid4())')\" --job-id %s\n"
            "      python3 tools/my_jobs.py --clusters   # then launch_job.py --name <new name> --cluster <another cluster>\n"
            "    (not `lor compute clusters`: it prints other people's job names into your session and your trace)"
            % (seconds // 60, " (%s)" % reason if reason else "", job_id))


def restart_text(n, why, live=""):
    """The ATTENTION text for restart number n. live is the live copy of the log so far."""
    text = ("ATTENTION restart %d (%s): the job was interrupted (for example preempted) and its command runs again from the\n"
            "    beginning, with a new full time limit. Unless it loads a checkpoint at start, the work so far is lost and is\n"
            "    paid for again. Decide now, not at the end: compare the cost of a full rerun with what is left of your budget.\n"
            "    Tell your user. The choice is to let it rerun, or to stop it and relaunch with --protect <seconds>\n"
            "    (running-jobs.md, \"Restarts\")." % (n, why))
    if n >= 2:
        text += ("\n    This is restart %d: THE JOB IS LOOPING. Each try starts from the beginning and gets a new full time limit, so\n"
                 "    it can run and bill without end. Stop it now, unless you have seen in the log that each try resumes from a\n"
                 "    checkpoint and gets further." % n)
    if "FAILED_DRIVER" in live or "LocalRayletDiedError" in live:
        text += ("\n    A likely cause: its log shows FAILED_DRIVER or LocalRayletDiedError, which is what follows when something in\n"
                 "    the job stopped Ray (ray stop, pkill or killall on ray or python); on this cluster the job runs on Ray. If the\n"
                 "    job's code has such a command, remove it, and stop this job.")
    return text


def job_starts(text):
    """The distinct JOB START lines of a log: the templates print one per attempt, with its time."""
    return list(dict.fromkeys(m.group(0) for m in re.finditer(r"JOB START \S+", text)))


GPUSTAT = re.compile(r"GPUSTAT (\d+), *(\d+) *%")


def idle_gpus(streaks, text, t, limit=300):
    """Update the per-GPU record of readings from new GPUSTAT lines and return the GPUs idle for `limit` seconds.
    streaks: {gpu: [time of the first 0 % reading of the current run of zeros, number of zeros in a row]}.
    A reading above 0 % ends a GPU's run of zeros. A GPU is idle when its run has at least two readings and
    began at least `limit` seconds ago."""
    for gpu, util in GPUSTAT.findall(text):
        if int(util) > 0:
            streaks.pop(gpu, None)
        else:
            run = streaks.setdefault(gpu, [t, 0])
            run[1] += 1
    return sorted((g for g, (t0, n) in streaks.items() if n >= 2 and t - t0 >= limit), key=int)


def failure_signature(text, timed_out=False):
    """A short name for why a job failed, from the last 200 lines of its log."""
    tail = "\n".join(text.splitlines()[-200:])
    end = re.findall(r"JOB END exit=(\d+)", tail)
    code = int(end[-1]) if end else None
    if re.search(r"CUDA out of memory|OutOfMemoryError", tail):
        return "oom"
    if code == 137 or re.search(r"(^|\s)Killed(\s|$)", tail):
        return "killed"
    if re.search(r"ModuleNotFoundError|ImportError", tail):
        return "import"
    if code == 127 or "No such file or directory" in tail or "FileNotFoundError" in tail:
        return "path"
    if code == 3 and "MANIFEST INCOMPLETE" in tail:
        return "manifest"
    if code is None and "JOB START" in text:
        return "timeout" if timed_out else "interrupted"
    errors = re.findall(r"^(?:.*\s)?([A-Za-z_][\w.]*(?:Error|Exception)):", tail, re.M)
    return errors[-1].split(".")[-1] if errors else "unknown"


SIGNATURE_HELP = {
    "oom": "the GPU ran out of memory",
    "killed": "the process was killed (exit 137 or 'Killed'): usually the machine's memory, not the GPU's",
    "import": "a Python module could not be imported",
    "path": "a file or command was not found",
    "manifest": "the work exited 0 but results or stages of manifest.json are missing",
    "timeout": "the log has no JOB END line and the job ran to its time limit",
    "interrupted": "the log has no JOB END line: the job was stopped from outside (preempted, node lost, cancelled)",
}


def gate_next(name, log_path):
    """The NEXT lines after a job that ended well, or ''. Only when the project has the results gate (results_gate.py
    beside this tool, or in tools/), an earlier job here SUCCEEDED (so the first one, the smoke job, gets nothing), and
    no passing gate record exists (results/gate.json; one marked as an older version's try-out, "try_out": true, does
    not count; a failed or incomplete one is named in the line)."""
    tool = next((os.path.join(shown, "results_gate.py") for folder, shown in
                 ((os.path.dirname(os.path.abspath(__file__)), SHOWN), ("tools", "tools"))
                 if os.path.isfile(os.path.join(folder, "results_gate.py"))), None)
    if not tool or not os.path.exists("jobs.tsv"):
        return ""
    if not any(len(c) > 4 and c[4] == "SUCCEEDED" for c in (line.split("\t") for line in open("jobs.tsv", errors="replace"))):
        return ""
    said = ""
    try:
        rec = json.load(open(os.path.join("results", "gate.json")))
        if not rec.get("try_out"):
            if rec.get("status") == "passed":
                return ""
            said = " (results/gate.json says %s)" % str(rec.get("status", "unreadable")).upper()
    except (OSError, ValueError, AttributeError):
        pass
    return ("NEXT: check these records before a larger run%s:\n" % said
            +
            "  mkdir -p results && python3 %s/collect_results.py %s > results/%s.jsonl\n"
            "  python3 %s results/%s.jsonl --by <arm field> --metric <your score> --better <higher or lower> --trivial <MEASURED> --out results/gate.json\n"
            "  <MEASURED> is a number you measure first, not a default: the score of one fixed answer on these records (always\n"
            "  the commonest label, or always the mean), with the same metric.\n"
            "  (job-example.md's records: --by run --metric test_loss --better lower --trivial <MEASURED: section 7 computes it>)\n"
            "Then send your user the plan card (reproducing.md) and wait for their answer." % (SHOWN, log_path, name, tool, name))


def launch_digest(job_id):
    """The 'digest ...' text that launch_job.py wrote for this job in jobs.tsv ('' if none)."""
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            m = re.search(r"digest \S+ request \w+", c[6]) if len(c) > 6 and c[2] == job_id else None
            if m:
                return m.group(0)
    return ""


# Hosts every node reaches without a list (Lor's package hosts, from its provisioning list): never a blocked host.
LOR_PACKAGE_HOSTS = {"archive.ubuntu.com", "astral.sh", "releases.astral.sh", "cdn-ubi.redhat.com", "deb.debian.org",
                     "security.debian.org", "developer.download.nvidia.com", "dl-cdn.alpinelinux.org", "download.docker.com",
                     "pypi.org", "files.pythonhosted.org", "github.com", "objects.githubusercontent.com",
                     "release-assets.githubusercontent.com", "mirror.umd.edu", "mirrors.wikimedia.org", "ports.ubuntu.com",
                     "security.ubuntu.com"}
NET_ERROR = re.compile(r"timed out|[A-Za-z]*Timeout(?:Error)?[:(]|Timeout was reached|Connection refused|Network is unreachable|Failed to establish a new connection|"
                       r"Could not resolve host|Temporary failure in name resolution|Name or service not known|Couldn't connect")
NAMED_HOST = re.compile(r"host='([A-Za-z0-9.-]+)'|Failed to connect to ([A-Za-z0-9.-]+)|Could not resolve host:? ([A-Za-z0-9.-]+)|"
                        r"Connection to ([A-Za-z0-9.-]+) timed out")
URL_HOST = re.compile(r"https?://([A-Za-z0-9.-]+)")


def job_hosts(job_id):
    """(the hosts this job may reach by its launch receipt, full internet?) or None when jobs.tsv has no receipt."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        from launch_job import DEFAULT_HOSTS
    except Exception:   # an older copy of the launcher: nothing to compare with
        return None
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            if len(c) > 6 and c[2] == job_id and c[6].startswith("launched"):
                added = re.search(r"(?:^|; )egress-added (\S+?)(?:;|$)", c[6])
                return list(DEFAULT_HOSTS) + (added.group(1).split(",") if added else []), "full-internet" in c[6].split("; ")
    return None


BOILERPLATE = re.compile(r"Running pip as the 'root' user")   # lines whose address says nothing about a download


def blocked_hosts(text, allowed):
    """[(host, named)]: hosts that an error line of the log names itself (named True) with a time-out, a refusal or a
    failed name lookup, or, when the error line names none, the address of a download on one of the two lines just
    before it (named False: possibly). Never a host on this job's list, Lor's package hosts, an address, or one
    taken from boilerplate (pip's warning for root) or from further back in the log. In order, each host once."""
    def covered(h):
        return h in LOR_PACKAGE_HOSTS or any(h == r or (r.startswith("*.") and h.endswith(r[1:]) and "." not in h[:-len(r) + 1])
                                             for r in allowed)
    out, last, last_at = [], None, -9
    for i, line in enumerate(text.splitlines()):
        if BOILERPLATE.search(line):
            continue
        urls = URL_HOST.findall(line)
        named = next((g for m in NAMED_HOST.finditer(line) for g in m.groups() if g), None) or (urls[-1] if urls else None)
        if NET_ERROR.search(line):
            h, sure = (named, True) if named else (last, False) if last and i - last_at <= 2 else ("", False)
            h = (h or "").rstrip(".").lower()
            if "." in h and not re.fullmatch(r"[0-9.]+", h) and h != "localhost" and not covered(h) and h not in [x for x, _ in out]:
                out.append((h, sure))
        elif urls:
            last, last_at = urls[-1], i
    return out


def blocked_text(host, named=True):
    if not named:
        return ("ATTENTION possibly a blocked host, %s: a time-out or refusal follows a download from it, and the error line does\n"
                "    not name the host. If it is not on this job's host list, add it and relaunch:\n"
                "      python3 %s/launch_job.py ... --egress-allow %s   (stuck-jobs.md, J5)" % (host, SHOWN, host))
    return ("ATTENTION blocked host %s: the log shows a download or connection to it timing out or refused, and it is not on\n"
            "    this job's host list. A blocked host stalls and looks like a passing failure. Add it and relaunch:\n"
            "      python3 %s/launch_job.py ... --egress-allow %s   (stuck-jobs.md, J5)" % (host, SHOWN, host))


def launch_estimate(job_id):
    """The dollars that launch_job.py estimated for this job at the requested shape, from jobs.tsv (None if not there)."""
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            m = re.search(r"\$([0-9.]+) at the requested shape", c[6]) if len(c) > 6 and c[2] == job_id else None
            if m:
                return number(m.group(1))
    return None


def number(v):
    """A finite number of 0 or more, else None (unknown): Lor's "NaN" or -1 is not a spend."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) and x >= 0 else None


def spend_amount(job):
    """The job's spend in USD, or None when it is not reported, not a number, or in another currency."""
    s = job.get("spend") or {}
    if not isinstance(s, dict) or str(s.get("currency") or "USD").upper() != "USD":
        return None
    return number(s.get("amount"))


def count_results(path, markers):
    """Count the lines that hold "<MARKER> {" for each marker, and other "WORD {json}" record lines."""
    counts, others = collections.Counter(), collections.Counter()
    any_marker = re.compile(r"(?:^|[\s)])([A-Z][A-Z0-9_]{2,}) \{\"")
    for line in open(path, errors="replace"):
        hit = [m for m in markers if m + " {" in line]
        counts.update(hit[:1])
        if not hit:
            others.update(m for m in any_marker.findall(line) if m not in markers)
    return counts, others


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


def job_workers(job, job_id):
    """How many workers the job has: resources.workers from lor compute get, else "workers N" in the launch
    receipt (jobs.tsv); None if neither says (unknown is not one)."""
    try:
        n = int((job.get("resources") or {}).get("workers") or 0)
    except (TypeError, ValueError):
        n = 0
    if n:
        return n
    if os.path.exists("jobs.tsv"):
        for line in open("jobs.tsv", errors="replace"):
            c = line.rstrip("\n").split("\t")
            m = re.search(r"(?:^|; )workers (\d+)(?:;|$)", c[6]) if len(c) > 6 and c[2] == job_id else None
            if m:
                return int(m.group(1))
    return None


def waiter_command(job_id):
    """The command that starts the waiter of this job again, with the budget of its launch receipt (jobs.tsv) if any:
    a restart must not drop the spend trigger."""
    budget = number(receipt_field(job_id, r"(?:^|; )budget \$([0-9.]+)(?:;|$)"))
    return "python3 %s/wait_job.py %s --stop-after-end 5%s" % (SHOWN, job_id, " --stop-at-usd %g" % budget if budget else "")


def list_waiters():
    """Print this folder's waiters (lock files) and whether each is still alive."""
    for name in sorted(os.listdir(".jobs")) if os.path.isdir(".jobs") else []:
        if name.startswith("wait-") and name.endswith(".lock"):
            pid = int(open(os.path.join(".jobs", name)).read().strip() or 0)
            alive = pid_alive(pid)
            print("%s  PID %d  %s" % (name[5:-5], pid, "running (stop it: kill %d)" % pid if alive else
                                      "stale (dead); start it again: %s" % waiter_command(name[5:-5])))


# What may come before a line of the job's output in Lor's log: blanks, and Ray's "(<task>, pid=<n>) " in colour codes.
LINE_START = r"^[ \t]*(?:(?:\x1b\[[0-9;]*m)*\([^()\n]*pid=\d+\)(?:\x1b\[[0-9;]*m)*[ \t]+)?"


def end_marker(name):
    """The end marker of this job: the templates' last line, JOB END exit=<n> job=<the job's name> (the launcher puts
    the name in the job's env as JOB_NAME), at the start of its line. A line that a run's own script prints with the
    words JOB END is not it, nor a line that only quotes the marker."""
    return re.compile(LINE_START + r"JOB END exit=(\d+) job=%s(\s|$)" % re.escape(name), re.M)


def ended_at(text, name):
    """True if the job's own end marker comes after its last JOB START and is the last line of the log: the job's
    command has finished. Anything printed after the marker means it has not."""
    lines = [x for x in text.splitlines() if x.strip()]
    return bool(lines) and bool(end_marker(name).search(lines[-1])) and text.rfind("JOB START") < text.rfind(lines[-1])


def stray_ends(text, name):
    """How many lines carry the words JOB END without being this job's end marker."""
    return sum(1 for x in text.splitlines() if "JOB END" in x and not end_marker(name).search(x))


def check_outputs(log, manifest, name):
    """Check the saved log against the manifest with collect_results.py. Returns (the line to print, complete or None).
    None with a PROBLEM line: the check could not run (for example the manifest cannot be read): not checked, not missing."""
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "collect_results.py")
    if not manifest:
        return ("OUTPUTS NOT CHECKED: no manifest for this job (no --manifest FILE, and no manifest.json in the launched code "
                "bundle). The job's state does not say that every unit printed its result. Check them now:\n"
                "    python3 %s/collect_results.py %s --expect <key>=<v1>,<v2> ...   (or write manifest.json; see its --help)"
                % (SHOWN, log), None)
    try:
        p = subprocess.run([sys.executable, tool, log, "--manifest", manifest], capture_output=True, text=True, errors="replace", timeout=600)
        code, err = p.returncode, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        code, err = -1, "%s: %s" % (type(e).__name__, e)
    lines = [x for x in err.splitlines() if x.strip()]
    missing = [x for x in lines if x.startswith("MISSING")]
    invalid = [x for x in lines if x.startswith("INVALID")]
    if code == 0:
        return "OUTPUTS COMPLETE: every result and stage of %s is in %s (%s)" % (manifest, log, lines[-1] if lines else "checked"), True
    if code == 2 and invalid and not missing:
        return ("OUTPUTS INVALID: %d result line(s) in %s lack a promised output of %s, or carry it as a string, null or a\n"
                "    number that is not finite:\n%s\n"
                "    A promised output must be a finite number. Read those lines in the log; fix the job, then rerun only those\n"
                "    units. Do not report the table as complete." % (
                    len(invalid), log, manifest, "\n".join("    " + x for x in invalid[:40])
                    + ("\n    ... and %d more" % (len(invalid) - 40) if len(invalid) > 40 else "")), False)
    if code == 2 and missing:
        return ("OUTPUTS MISSING: %d unit(s) named in %s are not in %s, or are there without a finite value:\n%s\n"
                "    Before you rerun anything, search the log and the live copy (logs/%s.live.log) for each one; then rerun only\n"
                "    what is missing. Do not report the table as complete.\n"
                "    If this job was meant to do less than %s (a pilot of fewer units), check it against its own manifest:\n"
                "    python3 %s/wait_job.py <job-id> --manifest <its manifest>, and launch such jobs with --manifest <file>." % (
                    len(missing), manifest, log, "\n".join("    " + x for x in missing[:40])
                    + ("\n    ... and %d more" % (len(missing) - 40) if len(missing) > 40 else ""), name, manifest, SHOWN), False)
    return ("PROBLEM the check of the outputs did not run (collect_results.py exit %d: %s). The outputs are NOT checked. The "
            "saved log is intact: fix the manifest %s and run\n    python3 %s/collect_results.py %s --manifest %s"
            % (code, (lines[-1] if lines else "no message")[:200], manifest, SHOWN, log, manifest), None)


def clean_note(text):
    """Free text for an item of jobs.tsv's note: no item separator and no line break of any kind, so that it can
    never begin an item or a line that a later launch reads as a field."""
    return re.sub(r"[;\t\r\n\x0b\x0c\x1c-\x1e\x85\u2028\u2029]+", ",", text).strip()[:200]


def state_path(job_id):
    return os.path.join(".jobs", "wait-%s.state" % job_id)


def write_state(job_id, **fields):
    """What the alarm reads: the waiter's own record of this job (.jobs/wait-<job-id>.state), rewritten whole."""
    path = state_path(job_id)
    with open(path + ".tmp", "w") as f:
        json.dump(fields, f)
    os.replace(path + ".tmp", path)


ENTRY = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \S*  ", re.M)  # how Warnings.add starts each entry


def attention_entries(text):
    """The texts of the warnings that need a decision (they start with ATTENTION or SPEND UNKNOWN), in order,
    without their time."""
    starts = [m for m in ENTRY.finditer(text)]
    out = []
    for i, m in enumerate(starts):
        body = text[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(text)].rstrip()
        if body.startswith(("ATTENTION", "SPEND UNKNOWN")):
            out.append(body)
    return out


def waiter_alive(job_id):
    try:
        pid = int(open(os.path.join(".jobs", "wait-%s.lock" % job_id)).read().strip())
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def alarm(job_id, start_wait=120, every=15):
    """The --alarm mode: watch the waiter's files in .jobs/ and exit when one of three things is true. No lor call.
    7: an ATTENTION (or SPEND UNKNOWN) line of the waiter that was not reported yet. 0: the waiter printed its END line.
    4: the waiter is not running and the job has no END line here (or no waiter was ever started in this folder)."""
    restart = waiter_command(job_id)
    again = "python3 %s/wait_job.py %s --alarm" % (SHOWN, job_id)
    begun = clock()
    while True:
        try:
            state = json.load(open(state_path(job_id)))
        except (OSError, ValueError):
            state = None
        if state is None:
            if clock() - begun < start_wait:
                pause(5)
                continue
            print("ALARM: no waiter of job %s was started in this folder (no %s): nothing watches the job or stops it at a\n"
                  "spend. Start the waiter, as its own background command, then this alarm again:\n  %s\n  %s"
                  % (job_id, state_path(job_id), restart, again))
            sys.exit(4)
        try:
            with open(state.get("warnings", "")) as f:
                f.seek(int(state.get("warnings_from", 0)))
                found = attention_entries(f.read())
        except (OSError, ValueError):
            found = []
        told_path = os.path.join(".jobs", "wait-%s.alarmed" % job_id)
        try:
            told = int(open(told_path).read().strip())
        except (OSError, ValueError):
            told = 0
        if len(found) > told:
            with open(told_path, "w") as f:
                f.write(str(told + 1))
            print("ALARM: %s. The job is still watched by the waiter. Decide, then run this alarm again.\n  %s%s"
                  % (found[told].rstrip("."), again,
                     "\n(%d more warning(s) wait: the next run of the alarm reports the next one at once.)" % (len(found) - told - 1)
                     if len(found) - told > 1 else ""), flush=True)
            sys.exit(7)
        if state.get("ended"):
            print("ALARM OFF: the waiter of job %s has ended (exit %s). Its last line: %s" % (job_id, state.get("exit"), state.get("end", "")))
            sys.exit(0)
        if not waiter_alive(job_id):
            pause(2)  # the waiter writes its END record just before it removes its lock: read once more
            try:
                if json.load(open(state_path(job_id))).get("ended"):
                    continue
            except (OSError, ValueError):
                pass
            print("ALARM: the waiter of job %s is not running, and the job has no END line here: nothing watches the job or\n"
                  "stops it at a spend. It may still run and bill. Start the waiter again, as its own background command,\n"
                  "then this alarm again:\n  %s\n  %s" % (job_id, restart if "--stop-at-usd" in restart and "--stop-at-usd" not in
                                                           state.get("command", "") else state.get("command") or restart, again))
            sys.exit(4)
        pause(every)


def stop_job(job_id):
    code, _out, err = lor(["compute", "stop", "--request-key", str(uuid.uuid4()), "--job-id", job_id])
    return code == 0, err.strip()[:200]


def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # the installer's check (install_check.py, beside)
    try:
        import install_check
    except ImportError:   # no install_check.py beside: the installer's record is checked here instead
        install_check = None
        _here = os.path.dirname(os.path.abspath(__file__))
        _tmp = os.path.realpath(__import__("tempfile").gettempdir()) + os.sep
        if not ({"-h", "--help"} & set(sys.argv[1:])) and not (os.environ.get("SKILL_TOOLS_IN_PLACE") == "1" and (os.path.realpath(os.getcwd()) + os.sep).startswith(_tmp)) and (os.path.basename(_here) == "tools" or (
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
    if install_check:
        install_check.require("experiment-jobs", __file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("job_id", nargs="?")
    ap.add_argument("--list", action="store_true", help="list the waiters started from this folder, then exit")
    ap.add_argument("--alarm", action="store_true",
                    help="do not wait for the job: watch the waiter's warnings in .jobs/ and exit 7 at one that needs a decision")
    ap.add_argument("--follow", action="store_true", help="(the default now) keep a live copy of the log in logs/<name>.live.log")
    ap.add_argument("--no-follow", action="store_true", help="keep no live copy (then no idle-GPU check and no copy of an earlier attempt)")
    ap.add_argument("--replace", action="store_true", help="stop an earlier waiter of this job and take over")
    ap.add_argument("--interval", type=int, default=120, help="first poll interval, seconds (minimum 120)")
    ap.add_argument("--stop-at-usd", type=float,
                    help="stop the job when a poll reads its spend at this many dollars or more (a trigger, not a cap)")
    ap.add_argument("--stop-after-end", type=float, metavar="MINUTES",
                    help="stop the job when it still runs this many minutes after its log showed its last line (JOB END)")
    ap.add_argument("--queue-minutes", type=float, default=45, metavar="MINUTES",
                    help="ATTENTION when the job has not started this long after the waiter began (default 45; 0: never)")
    ap.add_argument("--manifest", metavar="FILE", help="the outputs every unit must have printed (see collect_results.py --help)")
    ap.add_argument("--marker", action="append", default=[],
                    help="the word that starts your result lines (default RESULT); repeatable")
    a = ap.parse_args()
    if a.stop_at_usd is not None and not (math.isfinite(a.stop_at_usd) and a.stop_at_usd > 0):   # nan never triggers
        print("ERROR: REFUSED, nothing was read or written: --stop-at-usd %s is not an amount above 0. NEXT: give the spend"
              " at which to stop the job, in dollars, for example --stop-at-usd 20" % a.stop_at_usd, flush=True)
        sys.exit(2)
    if a.list or not a.job_id:
        return list_waiters()
    if a.alarm:
        return alarm(a.job_id)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so a stopped waiter still removes its lock
    lock = take_lock(a.job_id, a.replace)
    copy = None
    if a.manifest:   # said now, not only at the job's end: the check of the outputs needs it then
        try:
            json.load(open(a.manifest, errors="replace"))
        except (OSError, ValueError) as e:
            kept = os.path.join(".jobs", a.job_id + ".manifest.json")
            print("ATTENTION --manifest %s cannot be read (%s): the outputs cannot be checked at the end. Watching the job goes on. "
                  "NEXT: start the waiter again with --replace --manifest %s (collect_results.py --help)." % (
                      a.manifest, (e.strerror or type(e).__name__) if isinstance(e, OSError) else "not JSON",
                      "%s (the launcher's copy) or your own manifest" % kept if os.path.exists(kept) else "<your own manifest>"), flush=True)
    try:
        held = ", ".join(x for x in ("--stop-at-usd %g" % a.stop_at_usd if a.stop_at_usd is not None else "",
                                     "--stop-after-end %g" % a.stop_after_end if a.stop_after_end is not None else "") if x)
        if held:
            BOUND["held"], BOUND["usd"] = held, a.stop_at_usd   # armed before the first read: a waiter started during an outage keeps trying
        BOUND["limit"] = number(receipt_field(a.job_id, r"(?:^|; )limit (\d+)(?:;|$)")) or 0   # until a reading gives it
        name = None
        for name0 in (receipt_name(a.job_id) or a.job_id[:8], None):   # the state file is written before the first read (--alarm)
            if name0 is None:
                job = get_job(a.job_id)
                name0 = job.get("name") or name
                if name0 == name:
                    break
            name = name0
            warn = Warnings(os.path.join(".jobs", name + ".warnings.txt"))
            BOUND["warn"] = warn
            record = {"name": name, "warnings": warn.path, "warnings_from": os.path.getsize(warn.path) if os.path.exists(warn.path) else 0,
                      "command": "python3 %s/wait_job.py %s" % (SHOWN, " ".join(sys.argv[1:])), "ended": False}
            write_state(a.job_id, **record)  # for --alarm
        os.makedirs("logs", exist_ok=True)
        live_path = os.path.join("logs", name + ".live.log")
        head = "---- live copy of the log of job %s ----" % a.job_id
        if not a.no_follow and os.path.exists(live_path) and open(live_path, errors="replace").readline().strip() != head:
            os.replace(live_path, os.path.join("logs", "%s.live.%d.log" % (name, os.path.getmtime(live_path))))  # an earlier job's
        if not a.no_follow and not os.path.exists(live_path):
            with open(live_path, "w") as f:
                f.write(head + "\n")
        print("%s  waiting for %s (%s) on %s; polling every 2-10 min%s" % (
            now(), name, a.job_id, job.get("cluster_id"),
            "; the job is stopped when a poll reads its spend at $%.2f or more (a trigger, not a cap)" % a.stop_at_usd
            if a.stop_at_usd is not None else ""), flush=True)
        interval, last, first_run, checked, ran = max(120, a.interval), None, None, False, False
        last_queued = None
        stray_told = False
        hosts_ok, hosts_told = job_hosts(a.job_id), set()
        accepted_since, hinted, restarts, last_state = None, False, 0, None
        begun, queue_told = clock(), False
        live_told, end_seen, end_told, end_stopped = False, None, False, False
        live_pos, starts_seen, streaks, idle_told, stopped, last_amount, over_limit = 0, 0, {}, 0, None, (None, 0.0), False
        stop_sent, stop_tries = 0.0, 0
        spend_base, spend_unknown_told = None, False
        still, frozen_told, odd_told = None, False, set()
        r = job.get("resources", {})
        gpus = r.get("workers", 1) * r.get("accelerator", {}).get("count_per_worker", 1)
        workers = job_workers(job, a.job_id)
        if workers is None:   # the automatic stop is only for a job known to have one worker
            if a.stop_after_end is not None:
                print("%s  The worker count of this job is unknown (lor compute get and jobs.tsv do not say): --stop-after-end is\n"
                      "    off, so a JOB END line only warns. Stop the job yourself if it still runs after its end." % now(), flush=True)
            a.stop_after_end = None
            workers = 1       # the warnings read from the log stay on
        elif workers > 1:   # until the waiter tells the workers apart, one worker's JOB START or JOB END says nothing of the job
            print("%s  This job has %d workers: --stop-after-end, and restarts read from a second JOB START line, are off (one\n"
                  "    worker's JOB END is not the end of the job; the waiter does not tell the workers apart yet)." % (now(), workers), flush=True)
            a.stop_after_end = None
        while True:
            state = job["state"].replace("COMPUTE_RUN_STATE_", "")
            reason = (job.get("pending_reason") or "").replace("COMPUTE_PENDING_REASON_", "")
            phase = (job.get("launch_phase") or "").replace("COMPUTE_LAUNCH_PHASE_", "")
            seen = (state, reason, phase)
            if seen != last:
                extra = ", ".join(dict.fromkeys(x for x in (reason, phase) if x))
                if state in TERMINAL:
                    print("%s  %s%s" % (now(), state, " (%s)" % extra if extra else ""), flush=True)
                elif reason in NEEDS_YOU:
                    warn.add("ATTENTION %s: %s%s\n"
                             "    Waiting will not fix this. Check the image digest (and a registry credential for a private\n"
                             "    image), then tell your user. Cancel only this job, with its ID from jobs.tsv."
                             % (state, WAITS.get(state, ""), " (%s)" % extra if extra else ""))
                else:
                    print("%s  %s%s: %s%s" % (now(), "WAIT " if state != "RUNNING" else "", state, WAITS.get(state, ""),
                                              " (%s)" % extra if extra else ""), flush=True)
                    if phase == "CLOUD_QUOTA_FULL":
                        print("    The cluster cannot add a node now (cloud quota). The job may still start later. If it\n"
                              "    waits much longer than you can afford, tell your user; the choice is to keep waiting, or\n"
                              "    to cancel this job and launch on another cluster (python3 tools/my_jobs.py --clusters).", flush=True)
                last, interval = seen, max(120, a.interval)
            else:
                interval = min(600, int(interval * 1.5))
            if state in TERMINAL:
                if stopped and state == "CANCELLED":
                    final = spend_amount(job)
                    warn.add("STOPPED AT THE SPEND BOUND: spend $%.2f reached --stop-at-usd $%.2f, so this job was stopped (lor compute\n"
                             "    stop; Lor shows it CANCELLED, spend %s so far). The bound is a trigger, not a ceiling: a stop takes a minute\n"
                             "    or two of the node's cost. Its log is saved below. Tell your user before launching more."
                             % (stopped[0], stopped[1], "unknown" if final is None else "$%.2f, $%.2f over the bound" % (final, max(0.0, final - stopped[1]))
                                if final > stopped[1] else "$%.2f" % final))
                elif stopped:
                    warn.add("ATTENTION the job ended %s after a stop was requested at spend $%.2f (--stop-at-usd $%.2f): the stop did\n"
                             "    not end it, and it ran on to its own end. Read its spend (lor compute get --job-id %s) and tell your user."
                             % (state, stopped[0], stopped[1], a.job_id))
                BOUND["ended"] = True   # Lor shows the job ended: nothing is left to stop
                break
            accepted_since = (accepted_since or clock()) if state == "ACCEPTED" else None
            hint = accepted_hint(int(clock() - accepted_since), reason, a.job_id) if accepted_since and not hinted else ""
            if hint:
                hinted = True
                warn.add(hint)
            if accepted_since and not hinted:
                interval = min(interval, 180)  # look often enough to say so at about ten minutes
            if not ran and state not in ("RUNNING", "RECOVERING") and a.queue_minutes and not queue_told \
                    and clock() - begun >= 60 * a.queue_minutes:
                queue_told = True
                warn.add("ATTENTION not started after %d minutes: the job is still %s%s. Nothing is billed while it waits, and it may\n"
                         "    wait much longer. Tell your user and let them choose: keep waiting, or stop this job and launch it on\n"
                         "    another cluster that they approve (python3 %s/my_jobs.py --clusters shows the clusters and prices;\n"
                         "    stuck-jobs.md, J2). Do not move to another cluster or tier on your own."
                         % ((clock() - begun) // 60, state, " (%s)" % reason if reason else "", SHOWN))
            if state == "RECOVERING" and last_state != "RECOVERING":
                restarts += 1
                warn.add(restart_text(restarts, "the state went from %s to RECOVERING" % (last_state or "an earlier state"),
                                      open(live_path, errors="replace").read() if os.path.exists(live_path) else ""))
            BOUND["limit"] = number(job.get("max_runtime_seconds")) or BOUND.get("limit") or 0
            if state != "RUNNING" or last_state != "RUNNING":   # a try begins when the job goes to RUNNING (at the latest)
                BOUND["run_since"] = clock() if state == "RUNNING" else None
            last_state = state
            amount = spend_amount(job)   # None when Lor reports no usable spend: unknown, not zero
            ran = ran or state in ("RUNNING", "RECOVERING")
            if state in ("ACCEPTED", "PENDING", "PROVISIONING", "QUEUED"):
                last_queued = clock()   # the job had not started then: it ran at most from here to its end
            if state in ("RUNNING", "RECOVERING") and first_run is None:
                first_run = (clock(), amount)   # billed from here: the unknown-spend alarm counts from this reading
            if state == "RUNNING" and amount is not None and spend_base is None:
                spend_base = (clock(), amount)   # the first spend that Lor reports while the job runs
            if state == "RUNNING" and not checked and spend_base is not None and amount is not None \
                    and clock() - spend_base[0] >= 600:
                checked = True
                hours = (clock() - spend_base[0]) / 3600
                price = number((job.get("spend") or {}).get("price_per_gpu_hour")) or 0
                billed = (amount - spend_base[1]) / hours / price if price else 0
                text = "SPEND CHECK: $%.2f so far, $%.2f/hour = %.1f GPUs at $%.2f (you asked for %d)" % (
                    amount, (amount - spend_base[1]) / hours, billed, price, gpus)
                if billed > 1.3 * gpus:
                    text += ("\n    Billed for more GPUs than you asked: billing is per node, and your job holds a node\n"
                             "    alone. The %.1f GPUs you did not ask for cost $%.2f per hour. Tell your user; next time fill\n"
                             "    the node (more runs per job, or whole nodes)." % (billed - gpus, (billed - gpus) * price))
                warn.add(text)
            limit = job.get("max_runtime_seconds") or 0
            if state == "RUNNING" and first_run and limit and not over_limit and clock() - first_run[0] > limit + 120:
                over_limit = True
                warn.add("ATTENTION the job has been RUNNING for %d minutes, longer than its time limit of %d minutes. Lor has most\n"
                         "    likely run it again from the start (after a preemption or a lost machine; each try gets a new full time\n"
                         "    limit, and the retry is not always counted or shown as RECOVERING). Look for a second JOB START line in\n"
                         "    logs/%s.live.log. Decide now: let it rerun, or stop it; tell your user (running-jobs.md, \"Restarts\")."
                         % ((clock() - first_run[0]) // 60, limit // 60, name))
            # The bound on total spend.
            rate = 0.0
            if amount is not None:
                if last_amount[0] is not None and amount > last_amount[1] and clock() > last_amount[0]:
                    rate = (amount - last_amount[1]) / (clock() - last_amount[0])  # dollars per second, as Lor reports it
                last_amount = (clock(), amount)
            elif a.stop_at_usd is not None and ran and not spend_unknown_told and first_run \
                    and clock() - first_run[0] >= SPEND_UNKNOWN_AFTER:   # Lor reports spend some minutes after the start
                spend_unknown_told = True
                warn.add("SPEND UNKNOWN: Lor reports no spend for this job yet. Unknown is not zero: --stop-at-usd $%.2f cannot\n"
                         "    fire until a spend is reported. Check it yourself: lor compute get --job-id %s" % (a.stop_at_usd, a.job_id))
            # A spend that stands still while the job runs (0 or any figure) is not being reported: unknown, a warning, no stop.
            still = still if state == "RUNNING" and amount is not None and still and still[1] == amount else (clock(), amount)
            if a.stop_at_usd is not None and state == "RUNNING" and amount is not None and not frozen_told \
                    and clock() - still[0] >= SPEND_UNKNOWN_AFTER:
                frozen_told = True
                warn.add("SPEND UNKNOWN: Lor has reported the same spend, $%.2f, for %d minutes while the job runs: it is not being\n"
                         "    updated, so --stop-at-usd $%.2f may not fire in time. Check it yourself: lor compute get --job-id %s"
                         % (amount, (clock() - still[0]) // 60, a.stop_at_usd, a.job_id))
            if state not in KNOWN_STATES and state not in odd_told:
                odd_told.add(state)
                warn.add("SPEND UNKNOWN: Lor shows the job in a state this waiter does not know (%s): whether it runs and is billed\n"
                         "    is unknown, and the bound is watched only on the spend Lor reports. Check it: lor compute get --job-id %s"
                         % (state, a.job_id))
            if a.stop_at_usd is not None and not stopped and amount is not None and amount >= a.stop_at_usd:
                ok, err = stop_job(a.job_id)
                if ok:
                    stopped, stop_sent = (amount, a.stop_at_usd), clock()
                    print("%s  STOP REQUESTED: spend $%.2f reached --stop-at-usd $%.2f; lor compute stop was sent. The waiter reads the\n"
                          "    job until Lor shows it ended, and sends the stop again while it does not." % (now(), amount, a.stop_at_usd), flush=True)
                else:
                    warn.add("ATTENTION spend $%.2f reached --stop-at-usd $%.2f but lor compute stop failed (%s); trying again"
                             % (amount, a.stop_at_usd, err))
            if (stopped or end_stopped) and state not in TERMINAL and clock() - stop_sent >= STOP_GRACE:
                stop_tries += 1
                ok, err = stop_job(a.job_id)
                stop_sent = clock()
                warn.add("ATTENTION STILL RUNNING AFTER THE STOP: the job is %s %d minutes after the first lor compute stop (spend $%s,\n"
                         "    %s). The stop was sent again (%s). If it does not end, stop it in the Task's Compute section and\n"
                         "    tell your user.%s" % (state, (stop_tries * STOP_GRACE) // 60, "%.2f" % amount if amount is not None else "unknown",
                                                   "bound $%.2f" % a.stop_at_usd if stopped else "sent after its end, --stop-after-end",
                                                   "exit 0" if ok else "failed: %s" % err,
                                                   "\n" + backstop(a.job_id) if stop_tries == 1 else ""))
            if a.stop_at_usd is not None:
                interval = min(interval, 120 if not stopped else 60)
                if rate > 0 and not stopped and amount is not None:
                    interval = max(30, min(interval, int((a.stop_at_usd - amount) / rate)))
            # The live copy: reconnect when the stream has ended, and read what is new.
            if not a.no_follow and state in ("RUNNING", "RECOVERING") and (copy is None or copy.ended()):
                copy = copy or LiveCopy(live_path, os.path.join(".jobs", name + ".stream"))
                copy.connect(a.job_id)
                if not live_told:
                    live_told = True
                    print("%s  live copy of the log: logs/%s.live.log (each line once; a restart of the job is marked)" % (now(), name), flush=True)
            if copy:
                copy.drain()
            if not a.no_follow and os.path.exists(live_path):
                with open(live_path, errors="replace") as f:
                    whole = f.read()
                new, live_pos = whole[live_pos:], len(whole)
                starts = len(job_starts(whole)) if workers == 1 else 0
                if starts > max(1, starts_seen) and starts - 1 > restarts:
                    restarts = starts - 1
                    warn.add(restart_text(restarts, "the log shows JOB START %d times" % starts, whole))
                starts_seen = starts
                for h, named in blocked_hosts(whole, hosts_ok[0]) if hosts_ok and not hosts_ok[1] else []:
                    if h not in hosts_told:
                        hosts_told.add(h)
                        warn.add(blocked_text(h, named))
                # The job's command has finished (its last line is in the log) and the job still shows as running.
                end_seen = (end_seen or clock()) if workers == 1 and ended_at(whole, name) and state == "RUNNING" else None
                if not stray_told and stray_ends(whole, name):
                    stray_told = True
                    print("%s  Note: a line with the words JOB END that is not this job's end marker (JOB END exit=<n> job=%s)\n"
                          "    was ignored: the waiter acts only on the marker, the template's last line." % (now(), name), flush=True)
                if end_seen:
                    waited = (clock() - end_seen) / 60
                    interval = min(interval, 60)
                    stop_cmd = "lor compute stop --request-key \"$(python3 -c 'import uuid; print(uuid.uuid4())')\" --job-id %s" % a.job_id
                    if a.stop_after_end is not None and waited >= a.stop_after_end and not end_stopped and not stopped:
                        ok, err = stop_job(a.job_id)
                        end_stopped, stop_sent = ok, clock()   # requested; the loop sends it again while Lor shows the job running
                        warn.add("STOPPED AFTER ITS END: the job's log showed its last line (JOB END) %d minutes ago and the job still showed\n"
                                 "    as RUNNING, so a stop was sent (--stop-after-end %g; lor compute stop; sent again while Lor shows it running).\n"
                                 "    Its work was complete; its log is saved below. A state of CANCELLED is expected here: check the outputs, not the state."
                                 % (waited, a.stop_after_end) if ok else
                                 "ATTENTION the job still runs %d minutes after its last line and lor compute stop failed (%s); trying again.\n"
                                 "    By hand:  %s" % (waited, err, stop_cmd))
                    elif waited >= 5 and not end_told and not end_stopped:
                        end_told = True
                        warn.add("ATTENTION the job's log showed its last line (JOB END) at least %d minutes ago and the job still shows as RUNNING.\n"
                                 "    Its command has finished; every further minute is billed for nothing. %s\n"
                                 "      %s\n"
                                 "    The waiter then saves the log. (Next time: --stop-after-end 5 makes the waiter stop it.)"
                                 % (waited, "This waiter stops it at %g minutes (--stop-after-end)." % a.stop_after_end
                                    if a.stop_after_end is not None else "Waited 5 minutes; stop it now:", stop_cmd))
                idle = idle_gpus(streaks, new, clock()) if state == "RUNNING" else []
                longest = max((clock() - streaks[g][0] for g in idle), default=0)
                if idle and (idle_told == 0 or (idle_told == 1 and longest >= 1800)):
                    idle_told += 1
                    warn.add("ATTENTION idle GPU%s %s: GPUSTAT has read 0 %% for %d minutes while the job runs. If the job is still\n"
                             "    downloading or loading, wait for the next reading. Otherwise the work is not on the GPU (it may run on\n"
                             "    the CPU): you pay for GPUs that do nothing. Read logs/%s.live.log now; stop the job if it is so."
                             % ("s" if len(idle) > 1 else "", ", ".join(idle), longest // 60, name))
            pause(interval)
            job = get_job(a.job_id)

        if copy:
            if not copy.ended():
                pause(5)  # let the stream deliver its last lines
            copy.stop()
        path = os.path.join("logs", name + ".log")
        if os.path.exists(path):
            path = os.path.join("logs", "%s-%s.log" % (name, a.job_id[:8]))
        ran = ran or state in ("SUCCEEDED", "FAILED")
        saved = save_log(a.job_id, path, ran=ran, live=live_path, name=name)
        ran = ran or saved   # a saved log has the job's output: it ran (and was billed), seen running or not
        no_log = "none (the job never ran)" if not ran else "NOT SAVED (rerun this command later)"
        job = get_job(a.job_id, patient=False) or job   # the ended job's spend; if it cannot be read, the last reading's
        spend = job.get("spend") or {}  # spend can appear only after the job ends
        markers = a.marker or ["RESULT"]
        counts, others = count_results(path, markers) if saved else ({}, {})
        n_results = sum(counts.values())
        label = ", ".join("%s lines: %d" % (m, counts.get(m, 0)) for m in markers) \
            + (" (counted in the saved log; the live copy is for diagnosis only, never count results in it)" if saved and copy else "")
        known = spend_amount(job) is not None
        spend_txt = "spend $%s (%s GPU-hours)" % (spend["amount"], spend.get("gpu_hours")) if known \
            else "spend unknown: not reported yet, which is not zero (later: lor compute get --job-id %s)" % a.job_id
        text = open(path, errors="replace").read() if saved else ""
        if os.path.exists(live_path):
            text_all = text + "\n" + open(live_path, errors="replace").read()
        else:
            text_all = text
        if saved and n_results == 0 and others:
            print("Note: no %s line, but the log has other record lines: %s. If these are your results, count them with\n"
                  "  python3 %s/collect_results.py %s --marker %s" % (
                      "/".join(markers), ", ".join("%d x %s" % (c, m) for m, c in others.most_common(5)),
                      SHOWN, path, others.most_common(1)[0][0]))
        elif state == "SUCCEEDED" and saved and n_results == 0:
            print("Note: SUCCEEDED with no %s lines. Exit 0 is not a result: read the log." % "/".join(markers))
        starts = len(job_starts(text_all)) if workers == 1 else 0
        if starts > 1:
            if starts - 1 > restarts:
                warn.add(restart_text(starts - 1, "the log shows JOB START %d times" % starts, text_all))
            print("Note: the job started %d times. Check that the later starts resumed from a checkpoint, and count each planned\n"
                  "result once.%s" % (starts, " The saved log holds %d start(s); earlier output is in %s." % (len(job_starts(text)), live_path)
                                      if len(job_starts(text)) < starts else ""))
        if state == "FAILED" and saved and n_results:
            print("Note: FAILED, but the log holds result lines (%s). The work may be complete: count the results against your\n"
                  "design before you rerun anything, and read the end of the log for what failed (stuck-jobs.md, J10)."
                  % ", ".join("%d x %s" % (counts[m], m) for m in markers if counts.get(m)))
        for h, named in blocked_hosts(text_all, hosts_ok[0]) if hosts_ok and not hosts_ok[1] else []:
            if h not in hosts_told:
                hosts_told.add(h)
                warn.add(blocked_text(h, named))
        sig = ""
        if state == "FAILED" and "cannot enforce egress_allow" in (json.dumps(job) + "\n" + text_all):
            print("HOST LIST NOT ENFORCED HERE: this cluster cannot enforce a host list (cannot enforce egress_allow), so the job\n"
                  "    failed when it was dispatched. Two ways on: launch on another cluster (python3 %s/my_jobs.py --clusters), or,\n"
                  "    only on your user's word, the same launch with --full-internet." % SHOWN, flush=True)
        if state == "FAILED":
            limit = job.get("max_runtime_seconds") or 0
            ran_for = clock() - first_run[0] if first_run else 0
            sig = failure_signature(text, timed_out=bool(limit) and ran_for >= 0.9 * limit) if saved else "no-log"
            print("FAILURE SIGNATURE %s%s. Read the end of %s. To find a script error for free, run the job's own command on this\n"
                  "machine on a tiny case (a few steps; that cannot show image or GPU problems), fix it, then launch again.\n"
                  "launch_job.py refuses an unchanged relaunch of a failed job." % (
                      sig, ": " + SIGNATURE_HELP[sig] if sig in SIGNATURE_HELP else "", path if saved else "the log"))
        kept = os.path.join(".jobs", a.job_id + ".manifest.json")   # the manifest this job was launched with, by its job ID
        manifest = a.manifest or (kept if os.path.exists(kept) else None)
        outputs, complete = check_outputs(path, manifest, name) if saved and (ran or n_results) else ("", None)
        if complete and "MANIFEST INCOMPLETE" in text:   # the job's own check, against the manifest it had, disagrees
            outputs, complete = ("OUTPUTS DISAGREE: the job's own check printed MANIFEST INCOMPLETE (read it in %s), but %s finds\n"
                                 "    every unit. The job checked another manifest than this one. Do not report the table as complete:\n"
                                 "    relaunch with --manifest <file> so that the job and this check use the same one." % (path, manifest), False)
        if outputs:
            print(outputs, flush=True)
        unrun = re.match(r"PROBLEM the check of the outputs did not run \((.*)\)\. The outputs are NOT checked", outputs or "")   # not checked, not missing
        unrun = "the check could not run: %s" % unrun.group(1) if unrun else ""
        good = state == "SUCCEEDED" and saved and complete is not False and not unrun
        nxt = gate_next(name, path) if good else ""
        if os.path.exists("jobs.tsv"):
            note = ["log " + (clean_note(path) if saved else "not saved" if ran else "none: the job never ran")] + (["advice gate-next"] if nxt else []) + (["sig " + sig] if sig else []) \
                + ([launch_digest(a.job_id)] if launch_digest(a.job_id) else []) + (["stopped at the spend bound"] if stopped else []) \
                + (["stopped after its end"] if end_stopped else []) \
                + (["gpu-hours %s" % spend.get("gpu_hours")] if spend.get("gpu_hours") not in (None, "") else []) \
                + (["ran-s %d" % (clock() - first_run[0])] if not known and first_run else ["ran-s 0"] if not known and not ran
                   else ["ran-max-s %d" % (clock() - last_queued)] if not known and last_queued is not None else []) \
                + (["outputs complete" if complete else "OUTPUTS INVALID" if outputs.startswith("OUTPUTS INVALID")
                   else "OUTPUTS DISAGREE" if outputs.startswith("OUTPUTS DISAGREE") else "OUTPUTS MISSING"] if complete is not None else ["OUTPUTS NOT CHECKED (%s)" % clean_note(unrun)] if unrun else ["outputs not checked"] if outputs else [])
            with open("jobs.tsv", "rb") as f:   # K2c: never glue the end line to a last line without its newline
                size = f.seek(0, 2)
                lead = "\n" if size and f.seek(size - 1) is not None and f.read(1) != b"\n" else ""
            with open("jobs.tsv", "a") as f:
                f.write(lead + "\t".join([datetime.datetime.now().astimezone().isoformat(timespec="seconds"), name, a.job_id, "",
                                   state, "spend %s" % spend["amount"] if known else "spend unknown", "; ".join(note)]) + "\n")
        warn.repeat()
        estimate, final = launch_estimate(a.job_id), number((spend or {}).get("amount"))
        if estimate and final is not None:
            print("%s: the job cost $%.2f; the launch receipt estimated $%.2f at the requested shape (%.1f times the estimate).%s" % (
                "ATTENTION spend above twice the estimate" if final > 2 * estimate else "Spend against the estimate",
                final, estimate, final / estimate,
                " Find out why before the next launch (whole-node billing, a restart, or a longer run), and tell your user."
                if final > 2 * estimate else ""))
        end_line = "END %s  job %s  %s  log %s  %s  outputs %s  warnings %s" % (
            state, a.job_id, spend_txt, path if saved else no_log, label,
            "COMPLETE" if complete else "INVALID (see OUTPUTS INVALID above)" if outputs.startswith("OUTPUTS INVALID")
            else "MISSING (see OUTPUTS MISSING above)" if complete is False and outputs.startswith("OUTPUTS MISSING")
            else "NOT CHECKED (%s)" % unrun if unrun else "DISAGREE (see OUTPUTS DISAGREE above)" if outputs.startswith("OUTPUTS DISAGREE")
            else "not checked",
            "%d in %s" % (len(warn.lines), warn.path) if warn.lines else "none")
        code = TERMINAL[state] if saved or not ran else 5
        if end_stopped and state == "CANCELLED" and saved:  # the waiter stopped a job whose command had finished
            ends = [m.group(1) for m in end_marker(name).finditer(text_all)]
            code = 0 if ends and ends[-1] == "0" else 1
        code = 6 if code == 0 and complete is False else 8 if code == 0 and unrun else code
        write_state(a.job_id, **dict(record, ended=True, exit=code, end=end_line))
        print(end_line, flush=True)
        if nxt and code == 0:
            print(nxt, flush=True)
        sys.exit(code)
    except Exception as e:   # a fault of the waiter itself must not leave a bounded job unwatched in silence
        if not BOUND.get("held") or BOUND.get("ended"):
            raise
        bound_lost(a.job_id, "this waiter failed (%s: %s)" % (type(e).__name__, str(e)[:200]))
    finally:
        if copy:
            copy.stop()
        if os.path.exists(lock) and open(lock).read().strip() == str(os.getpid()):
            os.remove(lock)


if __name__ == "__main__":
    main()
