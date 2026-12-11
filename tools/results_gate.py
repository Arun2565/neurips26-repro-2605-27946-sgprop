#!/usr/bin/env python3
"""results_gate.py: a script of the paper-reproduction skill. It runs on this machine; it reads your record files and calls no service.
It is the results gate: one table of evidence that the results are not empty. Run it before you scale up and
again before you write the verdict.

Usage (any working directory; records are JSON lines, such as collect_results.py of the experiment-jobs skill writes):
  python3 results_gate.py results.jsonl --group task --metric acc --untrained base \\
      --pred prediction --label truth --valid valid --out results/gate.json
  python3 results_gate.py results.jsonl train_log.jsonl --metric acc --trivial 0.5 \\
      --step step --loss loss --moved reward_mean --moved adv_std --update-fraction updated_fraction
  python3 results_gate.py results.jsonl --metric rmse --trivial-arm predict-mean
  python3 results_gate.py --replay scorer_cases.jsonl --scorer score:score_one

It prints one row per group, arm and seed: items, distinct predictions, the share of the most common
prediction, the fraction of outputs with a valid format, the metric, and how each training signal moved.
Then one PROBLEM line per failed check, and a last line that is one of three:
  GATE PASSED: ...       every core check was made and none failed. The line names the scores it covers.
  GATE FAILED: <n> PROBLEM line(s) ...
  GATE INCOMPLETE: ...   no PROBLEM line, but a core check could not be made; the line gives the flags to add.
                         It is not a pass, and neither is a scorer replay alone (--replay without records). The core checks: a score (--metric, or --pred with --label); for every
                         metric something trivial to compare it with (--trivial, --trivial-arm, --untrained, or
                         --label with --pred for the first metric) that does not score 0; a score for every
                         run in the table; the same runs and the same scored rows in every arm; and no record
                         left out for want of the arm or a group field.
Just before that last line, the line for the plan your user approves: "Results check on the small test: PASSED on
N run(s)", "... FAILED: <reason>" or "... INCOMPLETE: <reason>" (also in --out's file as "plan_line"). A failed or
incomplete check does not lock a launch: put that line on the plan, and if the result is expected, say why there.
A PROBLEM is a defect of your implementation or protocol until you have shown otherwise, not a result about the
paper. Read the table, not only the exit code: paste it (or --out's file) into your README.

Who is who:
  --by FIELD       the field that names the arm (default: arm).   --run FIELD   the run or seed (default: seed).
  --group FIELD    the task type, task or dataset; repeatable. Every check is made inside each group separately:
                   movement on one task must not hide a model that stands still on another.
  A dotted name such as metrics.accuracy reaches into nested JSON. Records without the arm or a group field
  are counted and left out.
  Every key that varies must be named. A field whose name says that it tells runs apart (a word such as seed, run,
  fold, split, source, checkpoint, config, variant, model, dataset, task, log, job in its name), that takes several
  values inside one run of the table (two or two thousand), and that no flag names, is a PROBLEM that starts with
  MERGED: different runs are then under one key and were averaged together. Either it tells runs apart: add --group
  FIELD (or name it with --by or --run). Or it is the test row's ID: --item FIELD. Or it varies inside a run by
  design (a category per test item):
  --varies-by-design FIELD   (repeatable) declares that. It is printed and written to --out's file.
  Such a field is only listed in a Note when it looks like a row ID: each value once per run, and the same values
  in every run of its group.
  With --item, the same item twice in one run is a PROBLEM that starts with DUPLICATE, and an ID that any record of
  a group names and that has no score in some run of the group is a PROBLEM that starts with UNMATCHED and names
  the first few: a join by ID fails when an ID on either side has no partner. The same for --train-labels: a
  group of the label file that no record has.
  Missing rows. Inside a group, an arm should not lack runs (seeds) that another arm has beside its own, and without
  --item every run should have the same number of scored records. If not, the last line is GATE INCOMPLETE and names
  the arm or run. Without --item, which rows each run scores is not compared: the output says so. Run or collect
  what is missing, or declare the difference:
  --unequal-rows "WHY"   the arms are scored on different runs or rows by design (also clears UNMATCHED). Printed
                   and written to --out.
  Scores are the fields you name with --metric, and nothing else: a number such as a seed or a step is never read
  as a score. --out's file lists them under "metrics"; the rows the gate adds itself (the trivial row, "always
  <answer>") carry "reference": true there.
  Any other text field that varies inside a run, and a field that differs between runs but not inside any run, is
  listed in a Note with what to check: nothing is failed on a guess.
  --expected-collapse ARM "WHY"   (repeatable) an arm whose outputs are expected to be constant, or to score what the
                   trivial answer scores (an ablation that removes the signal, a control at weight 0). Its collapse
                   is then printed as "collapsed: expected, acknowledged (ARM: WHY)", not as a PROBLEM, and is
                   written to --out's file. An arm that is named here and is in no record is a PROBLEM.
  In the table, "not evaluated" marks a check that could not be made for that run (no such field in its records).
The score:
  --metric FIELD   the score you report. Per run: without --step, the mean over the run's records that have it
                   (so one record per test item works, and so does one summary record per run); with --step,
                   the records of the run's last scored step (their mean if several; a STALE SCORE line says
                   when the run's records go on past it). The line above the table says
                   which rule was used, and the column "metric from" says how many records each number is the
                   mean of. PROBLEM if an arm has exactly the same number in every run, or if two arms have
                   identical numbers. A scored record whose metric is NaN, infinite, null or not a number is a
                   PROBLEM that starts with NOT FINITE and names the runs; it is left out of the mean.
                   Repeatable: every metric is checked on its own, in every group, so one metric that moves on
                   one task cannot carry the others. Name the accuracy first.
                   Without --metric, but with --pred and --label, the metric is the accuracy pred == label.
  --trivial X      what a constant or random answer scores (0.5 for two balanced classes). Repeatable: the first
                   --trivial belongs to the first --metric, and so on.
  --better higher|lower   which way the metric is better. Repeatable, in the order of the metrics. The gate then
                   prints a DIRECTION line per metric: which arms beat the trivial reference in that direction and
                   which do not. It is a diagnostic, not a verdict and not a PROBLEM: the other checks only show
                   that an arm differs from the trivial answer, not on which side of it the arm is.
  --label FIELD    with --pred: the true answer per item (a list of the same length as a list of predictions; a record
                   whose two lists differ in length is a PROBLEM that starts with UNPAIRED, and none of its pairs is
                   scored). Adds the row "trivial (most common label)": the accuracy of always giving the most
                   common label. With --train-labels FILE (JSON lines with the group
                   fields and the label field) that label is the most common one in the training data, so no test
                   label is used. Without it the test labels are used, which is an upper bound for a constant
                   answer; the output says so. It also adds a row "always <answer>" for every other answer (for
                   numeric labels with many values: "always the median", with its mean absolute error), scored
                   on the same test rows. These rows are accuracies: they are compared with the first --metric.
                   With --train-labels the majority of the test labels is shown as its own row, labelled as an
                   upper bound; it is not used as the baseline. The column balanced_acc is the balanced accuracy
                   over the classes present in the test rows (a constant answer scores 1 / number of classes).
  --item FIELD     the test row's ID. With --pred the answers of the arms of a group are compared row by row:
                   IDENTICAL ANSWERS: <group> arms a, b gave the same answer on all <n> rows   is a PROBLEM.
  --trivial-arm ARM  an arm you produced with a constant or no-input predictor and scored with your own scorer
                   (for metrics that are not accuracy).
                   PROBLEM for each arm whose metric is within --tol (default 0.005) of a trivial value in every
                   run. If that holds for every arm of a group: NO ARM DIFFERS FROM THE TRIVIAL BASELINE in <group>.
  --untrained ARM  the arm that was not trained (the base model). PROBLEM if a trained arm's numbers are identical
                   to it.
  --trivial-is-zero "WHY"  A reference that scores 0 is not accepted as the trivial answer: beating 0 does not
                   show that your arms beat a fixed answer, and the gate ends INCOMPLETE. Give a fixed answer
                   for the task, scored by the same scorer: for classes, the most common class of the
                   training labels; for a number, the training median or mean; otherwise an answer that ignores
                   the input. A measured trivial control that scores 0 (a do-nothing, constant or random
                   policy or predictor, scored by the same scorer) is a valid trivial reference: pass
                   --trivial-is-zero '<what the control was and what it scored>'. Without a measured control,
                   measure one first. The gate prints your statement and writes it to --out's file.
The outputs:
  --pred FIELD     the prediction per item (one record per item, or a list in a record). A run whose predictions
                   are all the same is printed as CONSTANT and is a PROBLEM. With --group, CONSTANT GROUPS
                   counts, per arm, the groups (datasets) in which its answers are constant.
  --valid FIELD    per item, true/false: the output had the required format (a fraction per run also works).
                   PROBLEM below --valid-min (default 0.9). A value that is not true/false or a number from 0 to 1
                   (text, null, NaN) is a PROBLEM that starts with NOT USABLE, and so is a run without a value.
Training (all with --step FIELD; a trained arm without a field named here is a PROBLEM):
  --loss FIELD     PROBLEM if not a finite number, or if it did not move.
  --moved FIELD    a signal that must change during training: loss, reward, advantage spread; repeatable.
                   PROBLEM if all its values are identical, if the last is within 1% of the first, if it is zero
                   at every step, or if it is zero from some step to the end. A trained arm without the field is
                   a PROBLEM too.
  --zero-share FIELD  reinforcement learning: per update, the share of groups (prompts) whose sampled rewards
                   are all equal. PROBLEM if it is 0.9 or more at most updates: there is nothing to learn from.
  --kl FIELD       reinforcement learning: the KL divergence from the starting (or sampling) policy per update.
                   PROBLEM if it is 0 at every update (the weights do not move), or above --kl-max (default 0.5)
                   at the last update (the policy ran away).
  --update-fraction FIELD  the fraction of parameters whose values changed, which your training script logs
                   (compare the weights before and after). PROBLEM if it is 0 or missing for a trained arm.
The scorer:
  --replay FILE    a replay of your scorer on answers you know: JSON lines with "pred", "label" and "expect"
                   ("correct", "wrong" or "invalid"). With --scorer module:function the function is imported from
                   the working directory and called as f(pred, label); it returns a number, or a dict with "score"
                   and optionally "valid"; an exception counts as invalid. Without --scorer each case carries the
                   "score" (and optionally "valid") that your scorer gave. PROBLEM if a correct case does not score
                   higher than every wrong case, if an invalid case scores as high as a correct one or is marked
                   valid, or if one of the three kinds has no case.
  --out FILE       also write the table, the PROBLEM lines and the statements as JSON, with "status": "passed",
                   "failed" or "incomplete", and "missing": what an incomplete gate lacks. An earlier FILE is removed
                   first, so a run that stops early leaves no gate file, not the last one. The file also holds
                   "gate_version" (2) and "checked_rows" (the rows of the table checked, one per group, arm and run,
                   without the rows the gate adds).
                   --out may not name one of the input files: that is refused before anything is read or removed.
                   Inside a project (a folder above with .jobs/), every run on records also appends one line to
                   .jobs/gate-runs.jsonl (time, status, --out, records, rows checked, reason), whatever --out says.
A field named on the command line and found in no record is a PROBLEM and exit 2: a check must not pass empty.
A record file that cannot be read, a line that is not a JSON object, or a check of this tool that fails on your records is a
PROBLEM too; the table of what could be read is still printed.
Exit codes: 0 passed; 1 at least one PROBLEM; 2 no records, or a named field found in no record; 3 incomplete.
"""
import argparse
import collections
import importlib
import json
import math
import os
import re
import sys
import time

GATE_VERSION = 2  # in --out's file: 2 = written by this tool, where "passed" needs at least one checked record row
TRIVIAL_ROW = "trivial (most common label)"
TEST_ROW = "majority of the TEST labels (upper bound)"
AFTER_PROBLEMS = """A PROBLEM is a defect of your implementation or protocol until you have shown otherwise. It is not a result about the paper.
Next: fix it, or run the one diagnostic that tells which of the two it is, before you compare arms or buy more seeds.
If the authors released code, run their smallest runnable example unchanged and compare: does it show the same symptom? Do that before you spend more."""


def log_run(a, status, checked_rows, reason, plan_line):
    """Append one line about this run to <project>/.jobs/gate-runs.jsonl (the nearest folder upwards from the working
    directory that has .jobs/), so that the launcher sees the latest check of each gate file, whatever --out says.
    Never fails the check: if the line cannot be written, it says so."""
    folder = os.path.abspath(os.getcwd())
    while not os.path.isdir(os.path.join(folder, ".jobs")):
        if os.path.dirname(folder) == folder:
            return
        folder = os.path.dirname(folder)

    def rel(path):
        full = os.path.abspath(path)
        return os.path.relpath(full, folder) if (full + os.sep).startswith(folder + os.sep) else full
    line = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": status,
            "out": rel(a.out) if a.out else None, "records": [rel(x) for x in a.records], "checked_rows": checked_rows,
            "reason": " ".join(reason.split())[:200], "try_out": bool(a.try_out), "checked_nothing": checked_rows == 0,
            "plan_line": plan_line, "gate_version": GATE_VERSION}
    path = os.path.join(folder, ".jobs", "gate-runs.jsonl")
    try:
        with open(path, "a") as f:
            f.write(json.dumps(line) + "\n")
    except OSError as e:
        print("Note: the run was not recorded in %s (%s)" % (path, e.strerror or e))


def dig(row, name):
    """row["a"]["b"] for the name "a.b"; None if it is not there."""
    cur = row
    for part in name.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def number(v):
    try:
        return None if isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def validity(v):
    """A --valid value as a number from 0 to 1: true/false (also the strings "true"/"false"), or a finite number in
    [0, 1] (a fraction per run). None for anything else: null, other text, NaN, infinite, out of range, a dict."""
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, str) and v.strip().lower() in ("true", "false"):
        return float(v.strip().lower() == "true")
    x = number(v) if isinstance(v, (int, float, str)) else None
    return x if x is not None and math.isfinite(x) and 0 <= x <= 1 else None


def has(row, name):
    """True if the record has the field "a.b" at all, whatever its value (also null)."""
    cur = row
    for part in name.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


def dotted_paths(obj, prefix=""):
    """Every dotted field name in a record, for the hint "did you mean"."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield prefix + k
            yield from dotted_paths(v, prefix + k + ".")


UNREAD = []  # what could not be read: each entry becomes a PROBLEM line
TEXT_SCORES = []  # "file:line field=value" of each score written as text
ORIGIN = {}  # id(record) -> "file:line", for the lines that name a record
KEY_WORDS = {"seed", "run", "fold", "split", "rep", "repeat", "trial", "ckpt", "checkpoint", "source", "variant", "config", "shard",
             "round", "log", "job", "model", "method", "arm", "setting", "dataset", "task", "condition", "cond", "subset", "domain", "env"}


def key_like(name):
    """True for a field whose name says that it tells runs apart: seed, run_id, source, checkpoint, log ..."""
    return any(part in KEY_WORDS for part in re.split(r"[^a-z0-9]+", name.lower()))


def read_jsonl(path):
    rows, bad, other = [], 0, []
    try:
        lines = open(path, errors="replace").read().splitlines()
    except OSError as e:
        UNREAD.append("%s cannot be read (%s): its records are not in the table" % (path, e.strerror or e))
        return rows
    for n, line in enumerate(lines, 1):
        if line.strip():
            try:
                row = json.loads(line)
            except ValueError as e:
                sys.stderr.write("%s:%d: not JSON (%s)\n" % (path, n, e))
                bad += 1
                continue
            if isinstance(row, dict):
                rows.append(row)
                ORIGIN[id(row)] = "%s:%d" % (path, n)
            else:  # valid JSON that is not a record: a list, a string, a number, true/false or null
                kind = "null" if row is None else type(row).__name__
                sys.stderr.write("%s:%d: JSON, but not an object (%s)\n" % (path, n, kind))
                other.append("%s:%d (%s)" % (path, n, kind))
    if bad:
        UNREAD.append("%d line(s) of %s are not JSON and were left out: the table misses them. Find what wrote them (a cut-off "
                      "line, two records glued together), then run this again" % (bad, path))
    if other:
        UNREAD.append("%d line(s) of %s are JSON but not a record (an object {...}) and were left out: the table misses them: %s%s. "
                      "Write one object per line (a list of records: one line each), then run this again"
                      % (len(other), path, ", ".join(other[:5]), " ..." if len(other) > 5 else ""))
    return rows


MULTI = []  # one line per declared unit with more than one record: every record's values and its log
UNIT_FIELDS = {"unit", "unit_records", "first", "superseded", "superseded_by", "superseded_reason"}  # the collector's
CHOSEN = []  # the reasons given with the collector's --use-latest


def unit_lines(rows):
    """The units that the collector found with more than one record (its fields "unit" and "unit_records", from keys the
    user declared with --expect or a manifest): each with every record's numbers and the log it came from. "first" is
    the collector's label by ledger order; nothing here chooses among them."""
    units = {}
    for r in rows:
        if isinstance(r.get("unit"), str) and isinstance(r.get("unit_records"), int) and r["unit_records"] > 1:
            units.setdefault(r["unit"], []).append(r)
    skip = UNIT_FIELDS | {"log"}
    out = []
    for unit, recs in units.items():
        keys = {kv.split("=", 1)[0] for kv in unit.split()}
        out.append("%s: %s" % (unit, "; ".join("%s from %s%s%s" % (
            ", ".join("%s %s" % (k, v) for k, v in r.items() if k not in skip | keys and isinstance(v, (int, float))
                      and not isinstance(v, bool)) or "no number", r.get("log") or "a log not named",
            " (first)" if r.get("first") is True else "",
            " (left out by choice)" if r.get("superseded") is True and str(r.get("superseded_reason") or "").strip() else "") for r in recs)))
    return out


def items(v):
    return v if isinstance(v, list) else [v]


def norm(v):
    return json.dumps(v, sort_keys=True) if not isinstance(v, str) else v.strip()


def fmt(v):
    return "-" if v is None else "%.4g" % v


def mean(vals):
    """The mean; exactly the common value when all are equal, so that equal runs compare as equal."""
    return vals[0] if max(vals) == min(vals) else math.fsum(vals) / len(vals)


def moved_problem(vals):
    """Why a training signal did not move ('' if it did). vals are in step order."""
    if any(v is None or not math.isfinite(v) for v in vals):
        return "is not a finite number at some step"
    if len(vals) < 2:
        return "has one value only: log it at several steps"
    if all(v == 0 for v in vals):
        return "is zero at every step (%d records): nothing was learned from it" % len(vals)
    if max(vals) == min(vals):
        return "is %.6g at every step (%d records): it did not move" % (vals[0], len(vals))
    tail = 0
    for v in reversed(vals):
        if v != 0:
            break
        tail += 1
    if tail >= 3:
        return "is zero in the last %d of %d records: it stopped moving" % (tail, len(vals))
    if abs(vals[-1] - vals[0]) <= 0.01 * abs(vals[0]):
        return "did not move (%.6g -> %.6g, within 1%%)" % (vals[0], vals[-1])
    return ""


def run_replay(path, scorer):
    """Replay the scorer on known cases. Returns (lines to print, case dicts, problems)."""
    lines, cases, problems = [], [], []
    fn = None
    if scorer:
        sys.path.insert(0, os.getcwd())
        try:
            mod, name = scorer.split(":", 1)
            fn = getattr(importlib.import_module(mod), name)
        except Exception as e:  # noqa: BLE001  (any import failure is the user's to see)
            return lines, cases, ["replay: cannot import the scorer %s (%s: %s)" % (scorer, type(e).__name__, e)]
    for i, case in enumerate(read_jsonl(path), 1):
        expect = case.get("expect")
        if expect not in ("correct", "wrong", "invalid"):
            problems.append("replay case %d: \"expect\" must be correct, wrong or invalid, not %r" % (i, expect))
            continue
        note = ""
        if fn:
            try:
                got = fn(case.get("pred"), case.get("label"))
            except Exception as e:  # noqa: BLE001  (an exception is how some scorers say "invalid")
                got, note = {"score": None, "valid": False}, " (the scorer raised %s)" % type(e).__name__
        else:
            got = {"score": case.get("score"), "valid": case.get("valid")}
            if "score" not in case:
                problems.append("replay case %d has no \"score\": give --scorer module:function, or add the score" % i)
        if not isinstance(got, dict):
            got = {"score": got}
        score, valid = number(got.get("score")), got.get("valid")
        if score is not None and not math.isfinite(score):  # NaN compares false with everything: it is no score
            note += " (the score %s is not a finite number: counted as no score)" % score
            score = None
        cases.append({"case": i, "expect": expect, "score": score, "valid": valid,
                      "pred": case.get("pred"), "label": case.get("label")})
        lines.append("replay %2d  expect %-7s  score %-6s valid %-5s  pred %s  label %s%s" % (
            i, expect, fmt(score), "-" if valid is None else valid, norm(case.get("pred"))[:30], norm(case.get("label"))[:20], note))
    kinds = {k: [c for c in cases if c["expect"] == k] for k in ("correct", "wrong", "invalid")}
    for k, found in kinds.items():
        if not found:
            problems.append("replay has no %s case: add one, so that the scorer is seen to tell the three apart" % k)
    good = [c["score"] for c in kinds["correct"] if c["score"] is not None]
    for c in kinds["correct"]:
        if c["score"] is None:
            problems.append("replay case %d is a correct answer and got no score (none, or not a finite number)" % c["case"])
    for c in kinds["wrong"]:
        if good and c["score"] is not None and c["score"] >= min(good):
            problems.append("replay case %d is a wrong answer and scores %s, as high as a correct answer (%s): "
                            "the scorer does not tell them apart" % (c["case"], fmt(c["score"]), fmt(min(good))))
    for c in kinds["invalid"]:
        if good and c["score"] is not None and c["score"] >= min(good):
            problems.append("replay case %d is an invalid output and scores %s, as high as a correct answer (%s)"
                            % (c["case"], fmt(c["score"]), fmt(min(good))))
        if c["valid"] is True:
            problems.append("replay case %d is an invalid output and the scorer marks it valid" % c["case"])
    return lines, cases, problems


def constant_answers(test, train_top):
    """[(row name, accuracy of always giving that answer)] on the test labels: the most common label first (the
    training data's, if given), then every other label value (at most 5); for numeric labels with many values, the median."""
    total = sum(test.values())
    top = train_top if train_top is not None else test.most_common(1)[0][0]
    out = [(TRIVIAL_ROW, top, test[top] / total)]
    if train_top is not None:  # shown apart: fitted on the test labels, so an upper bound, not a baseline
        best = test.most_common(1)[0][0]
        out.append((TEST_ROW, best, test[best] / total))
    nums = [number(v) for v in test.elements()]
    if len(test) > 10 and all(x is not None for x in nums):
        nums.sort()
        med = nums[len(nums) // 2]
        hits = sum(c for v, c in test.items() if number(v) == med)
        out.append(("always the median %s" % fmt(med), fmt(med), hits / total))
        return out, "always the median %s: mean absolute error %s" % (fmt(med), fmt(sum(abs(x - med) for x in nums) / total))
    for v, c in test.most_common(6):
        if v != top and len(out) < 7:
            out.append(("always %s" % v[:20], v, c / total))
    return out, ""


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
                _listed = any(x.split()[-1:] == [os.path.basename(__file__)] for x in open(os.path.join(_here, ".installed-paper-reproduction")))
            except OSError:
                _listed = False
            if not _listed:
                print("ERROR: REFUSED, nothing was read or written: these tools were not installed here (no record lists %s). NEXT: if a skill "
                      "of your task has a Start here block, run that block now; else bash <the paper-reproduction skill's folder>/scripts/install_tools.sh"
                      % os.path.basename(__file__), flush=True)
                sys.exit(2)
    if install_check:
        install_check.require("paper-reproduction", __file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("records", nargs="*", help="JSON-lines files")
    ap.add_argument("--by", default="arm")
    ap.add_argument("--run")
    ap.add_argument("--group", action="append", default=[])
    ap.add_argument("--metric", action="append", default=[])
    ap.add_argument("--trivial", type=float, action="append", default=[])
    ap.add_argument("--better", action="append", default=[], choices=["higher", "lower"])
    ap.add_argument("--unequal-rows", metavar="WHY")
    ap.add_argument("--trivial-arm")
    ap.add_argument("--tol", type=float, default=0.005, help="how close to a trivial value counts as equal (default 0.005)")
    ap.add_argument("--untrained")
    ap.add_argument("--trivial-is-zero", metavar="WHY")
    ap.add_argument("--loss")
    ap.add_argument("--step")
    ap.add_argument("--moved", action="append", default=[])
    ap.add_argument("--zero-share")
    ap.add_argument("--kl")
    ap.add_argument("--kl-max", type=float, default=0.5)
    ap.add_argument("--update-fraction")
    ap.add_argument("--pred")
    ap.add_argument("--label")
    ap.add_argument("--train-labels")
    ap.add_argument("--item")
    ap.add_argument("--valid")
    ap.add_argument("--valid-min", type=float, default=0.9)
    ap.add_argument("--replay")
    ap.add_argument("--scorer")
    ap.add_argument("--out")
    # Accepted, not shown: projects begun with versions 0.7.15 and 0.7.16 have a self-test that passes it; it marks
    # --out's file "try_out": true, which the readers of gate files take as no check.
    ap.add_argument("--try-out", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--varies-by-design", action="append", default=[], metavar="FIELD")
    ap.add_argument("--expected-collapse", action="append", default=[], nargs=2, metavar=("ARM", "WHY"))
    a = ap.parse_args()
    inputs = [x for x in a.records + [a.replay, a.train_labels] if x]
    if a.out and any(os.path.realpath(a.out) == os.path.realpath(x) or (os.path.exists(x) and os.path.exists(a.out)
                                                                       and os.path.samefile(a.out, x)) for x in inputs):
        print("ERROR: REFUSED, nothing was read, written or removed: --out %s is also an input of this run, and the gate "
              "would replace it. NEXT: give --out another file, e.g. results/gate.json" % a.out, flush=True)
        sys.exit(2)
    if a.out and os.path.lexists(a.out):  # an earlier gate file must not outlive a new attempt that stops early
        try:
            os.remove(a.out)
        except OSError as e:
            print("ERROR: REFUSED, nothing was checked: the earlier %s cannot be removed (%s), and it would stand for this run. "
                  "NEXT: remove it yourself, or give another --out, then run this again" % (a.out, e.strerror or e), flush=True)
            sys.exit(2)
    for flag, vals in (("--trivial", a.trivial), ("--tol", [a.tol]), ("--kl-max", [a.kl_max]), ("--valid-min", [a.valid_min])):
        if any(not math.isfinite(v) for v in vals):  # NaN compares false with everything: a check against it passes empty
            ap.error("%s must be a finite number (it is %s)" % (flag, ", ".join(str(v) for v in vals)))
    # The words of --trivial-is-zero, --unequal-rows and --expected-collapse may be given as @file (as lor's commands
    # accept): read from the file, with "(from <file>)"; @@ stands for a literal @.
    def words(v, flag):
        if not v.startswith("@") or v.startswith("@@"):
            return v[1:] if v.startswith("@@") else v
        try:
            text = " ".join(open(v[1:], errors="replace").read().split())
        except OSError as e:
            print("ERROR: REFUSED, nothing was checked: %s %s names no readable file (%s). NEXT: give the words, or @<a readable "
                  "file>, or @@ for a literal @" % (flag, v, e.strerror or e), flush=True)
            sys.exit(2)
        if not text:
            print("ERROR: REFUSED, nothing was checked: %s %s names an empty file. NEXT: write the words into it, or give them "
                  "directly" % (flag, v), flush=True)
            sys.exit(2)
        return "%s (from %s)" % (text, os.path.basename(v[1:]))
    a.trivial_is_zero = words(a.trivial_is_zero, "--trivial-is-zero") if a.trivial_is_zero else a.trivial_is_zero
    a.unequal_rows = words(a.unequal_rows, "--unequal-rows") if a.unequal_rows else a.unequal_rows
    a.expected_collapse = [[arm, words(why, "--expected-collapse")] for arm, why in a.expected_collapse]
    expected = {arm: why for arm, why in a.expected_collapse}
    acknowledged = []

    def collapsed(arm, text):
        """True if the collapse of this arm was declared with --expected-collapse; it is then recorded, not a PROBLEM."""
        if arm in expected:
            acknowledged.append("collapsed: expected, acknowledged (%s: %s): %s" % (arm, expected[arm], text))
        return arm in expected

    checks = a.metric + [a.loss, a.pred, a.valid, a.update_fraction, a.zero_share, a.kl] + a.moved
    if not a.records and not a.replay:
        ap.error("give record files, or --replay FILE")
    if a.records and not any(checks):
        ap.error("give at least one of --metric, --pred, --valid, --loss, --moved, --zero-share, --kl, --update-fraction")
    if a.label and not a.pred or a.train_labels and not a.label:
        ap.error("--label needs --pred, and --train-labels needs --label")
    if a.scorer and not a.replay:
        ap.error("--scorer needs --replay FILE")
    accuracy = bool(a.label and not a.metric)  # the metric is computed here, as pred == label
    metrics = a.metric or (["accuracy"] if accuracy else [])
    if (a.trivial or a.trivial_arm) and not metrics:
        ap.error("--trivial and --trivial-arm need --metric (or --pred with --label)")
    if len(a.trivial) > len(metrics) or len(a.better) > len(metrics):
        ap.error("more --trivial (or --better) values than --metric names: the first belongs to the first --metric, and so on")
    if (a.loss or a.moved or a.zero_share or a.kl) and not a.step:
        ap.error("--loss, --moved, --zero-share and --kl need --step FIELD")
    run_field = a.run or "seed"
    moved = list(dict.fromkeys(([a.loss] if a.loss else []) + a.moved))
    curves = moved + [f for f in (a.zero_share, a.kl) if f]

    problems, statements, absent, notes = [], [], [], []
    rows = [r for path in a.records for r in read_jsonl(path)]
    # Every record counts. Only the user's explicit choice (the collector's --use-latest '<reason>') leaves the earlier
    # records of a unit out; a record marked superseded without a reason (an older collector) is counted.
    chosen = [r for r in rows if r.get("superseded") is True and str(r.get("superseded_reason") or "").strip()]
    unchosen = [r for r in rows if r.get("superseded") is True and not str(r.get("superseded_reason") or "").strip()]
    CHOSEN[:] = list(dict.fromkeys(str(r["superseded_reason"]).strip() for r in chosen))
    MULTI[:] = unit_lines(rows)
    if MULTI:
        print("%d unit(s) have more than one record (%s):" % (len(MULTI), "the latest used, by choice: '%s'" % "'; '".join(CHOSEN)
                                                              if CHOSEN else "all counted"))
        for x in MULTI:
            print("  " + x)
    if chosen:
        print("The earlier records are left out by choice: '%s' (%d record(s); they stay in the records, marked superseded)."
              % ("'; '".join(CHOSEN), len(chosen)))
    if unchosen:
        print("%d record(s) are marked superseded with no reason (not chosen explicitly; an older collector?): they are counted. "
              "To use only the latest of each unit, collect again with --use-latest '<reason>'." % len(unchosen))
    left = {id(r) for r in chosen}
    rows = [r for r in rows if id(r) not in left]
    if a.records and not rows:
        for p in UNREAD:
            print("PROBLEM " + p)
        sys.stderr.write("results_gate: no records\n")
        log_run(a, "failed", 0, "no record could be read: %s" % (UNREAD[0] if UNREAD else "the files hold no record"), None)
        sys.exit(2)

    # A field that no record has: the check would pass empty.
    named = [a.by] + a.group + a.metric + [f for f in [a.run, a.step, a.pred, a.label, a.item, a.valid, a.update_fraction] if f] + curves
    for f in dict.fromkeys(named) if rows else []:
        if not any(dig(r, f) is not None for r in rows):
            ends = sorted({p for r in rows[:2000] for p in dotted_paths(r) if p.endswith("." + f)})
            absent.append("field %s is in no record%s: log it, then run this again" % (
                f, " (did you mean %s?)" % " or ".join(ends[:3]) if ends else ""))

    # A log path is shown by its file name, unless two different paths have the same file name: then in full, so that
    # two runs are never merged under one name.
    short = collections.defaultdict(set)
    for r in rows:
        if dig(r, run_field) is not None:
            short[os.path.basename(str(dig(r, run_field))) or str(dig(r, run_field))].add(str(dig(r, run_field)))

    def key(row):
        run = dig(row, run_field)
        if run is not None:
            name = os.path.basename(str(run)) or str(run)
            run = name if len(short[name]) == 1 else str(run)
        return tuple(str(dig(row, g)) for g in a.group), str(dig(row, a.by)), "-" if run is None else run

    def gname(group):
        return " ".join("%s=%s" % (g, v) for g, v in zip(a.group, group)) or "all records"

    def label(group, arm, run=None):
        return " ".join(["%s=%s" % (g, v) for g, v in zip(a.group, group)] + ["%s=%s" % (a.by, arm)]
                        + (["%s=%s" % (run_field, run)] if run is not None else []))

    def step_of(row):
        s = number(dig(row, a.step)) if a.step else None
        return s if s is not None else -1.0

    used = [r for r in rows if dig(r, a.by) is not None and all(dig(r, g) is not None for g in a.group)]
    runs = collections.OrderedDict()  # (group, arm, run) -> what was found
    for i, row in enumerate(used):
        d = runs.setdefault(key(row), {"metric": {}, "preds": [], "labels": [], "valid": [], "curves": collections.defaultdict(list),
                                       "update": None, "answers": {}, "bad": {}, "scored": set(), "ids": set(),
                                       "unpaired": [], "valid_bad": [], "scored_by": {}, "nolabel": 0})
        if a.step and number(dig(row, a.step)) is not None:
            d["maxstep"] = max(d.get("maxstep", step_of(row)), step_of(row))
        item = norm(dig(row, a.item)) if a.item and dig(row, a.item) is not None else None
        if item is not None:
            d["ids"].add(item)
            if not metrics and a.pred and dig(row, a.pred) is not None:
                d["scored"].add(item)
        for mi, m in enumerate(a.metric):
            raw = dig(row, m)
            v = number(raw)
            if isinstance(raw, str) and v is not None:  # scored, with a warning: the collector calls such a record INVALID
                TEXT_SCORES.append("%s %s=%s" % (ORIGIN.get(id(row), "a record"), m, json.dumps(raw)))
            if v is not None and math.isfinite(v):
                d["metric"].setdefault(m, []).append((step_of(row), v))
                if mi == 0 and item is not None:
                    d["scored"].add(item)
                elif item is not None:  # a later metric: its rows are compared across runs on their own
                    d["scored_by"].setdefault(m, set()).add(item)
            elif has(row, m):  # the field is there and is NaN, infinite, null or not a number
                d["bad"].setdefault(m, []).append(step_of(row))
        if accuracy and item is not None and dig(row, a.pred) is not None and dig(row, a.label) is not None:
            d["scored"].add(item)
        if a.pred and dig(row, a.pred) is not None:
            p = items(dig(row, a.pred))
            d["preds"] += p
            if a.item and dig(row, a.item) is not None:
                d["answers"][norm(dig(row, a.item))] = norm(p[0]) if len(p) == 1 else norm(p)
            if a.label and dig(row, a.label) is None:
                d["nolabel"] += len(p)
            if a.label and dig(row, a.label) is not None:
                labs = items(dig(row, a.label))
                if len(labs) == len(p):
                    d["labels"] += list(zip(p, labs))
                else:  # no pair is scored: which prediction belongs to which label is not known
                    d["unpaired"].append((len(p), len(labs)))
        if a.valid and has(row, a.valid):
            for x in items(dig(row, a.valid)):
                ok = validity(x)
                if ok is None:
                    d["valid_bad"].append(x)
                else:
                    d["valid"].append(ok)
        for f in curves:
            if dig(row, f) is not None:
                d["curves"][f].append((step_of(row), i, number(dig(row, f))))
        if a.update_fraction and dig(row, a.update_fraction) is not None:
            d["update"] = number(dig(row, a.update_fraction))

    # Every key that varies: a field that takes several values inside one run means that two runs share a key.
    named_keys = set(named) | {run_field} | set(a.varies_by_design)
    inside, overall = collections.defaultdict(dict), collections.defaultdict(set)   # field -> run -> Counter of its values
    # A unit declared to the collector with more than one record: its records differ in their log by declaration.
    multi_keys = {key(row) for row in used if isinstance(row.get("unit_records"), int) and row["unit_records"] > 1}
    for row in used:
        kk = None
        for k, v in row.items():
            if k in UNIT_FIELDS or (k == "log" and key(row) in multi_keys):
                continue
            if k in named_keys or isinstance(v, bool) or not (isinstance(v, str) or (isinstance(v, int) and key_like(k))):
                continue
            if not key_like(k):  # free text (answers, prompts): only fields with a few values are looked at
                if len(overall[k]) > 12:
                    continue
                overall[k].add(v)
            kk = kk or key(row)
            inside[k].setdefault(kk, collections.Counter())[v] += 1
    for k in sorted(inside):
        every = set().union(*inside[k].values())
        if len(every) < 2 or (not key_like(k) and len(every) > 12):
            continue
        mixed = [kk for kk, vals in inside[k].items() if len(vals) > 1]
        shown = ", ".join(str(v)[:20] for v in sorted(every, key=str)[:4]) + (" ... (%d values)" % len(every) if len(every) > 4 else "")
        per_group = collections.defaultdict(list)
        for kk, vals in inside[k].items():
            per_group[kk[0]].append(vals)
        row_id = bool(mixed) and all(n == 1 for vals in inside[k].values() for n in vals.values()) and all(
            len(found) >= 2 and all(set(f) == set(found[0]) for f in found) for found in per_group.values())
        if mixed and not key_like(k):
            notes.append("the field %s takes several values (%s) inside one run of the table, and no flag names it. If it is an "
                         "attribute of each test item, that is as it should be. If it tells runs apart (two sources, two "
                         "checkpoints), the runs were averaged together: add --group %s" % (k, shown, k))
        elif mixed and row_id:
            notes.append("the field %s takes several values (%s) inside one run of the table, each once per run and the same in "
                         "every run of its group: it looks like the test row's ID, so nothing was failed. If it is, name it: "
                         "--item %s. If it tells runs apart, the runs were averaged together: add --group %s" % (k, shown, k, k))
        elif mixed:
            problems.append("MERGED: the field %s takes several values (%s) inside one run of the table (%s%s): different runs "
                            "may be under one key, and their records were averaged together. If it tells runs apart, add --group %s "
                            "(or name it with --by or --run); if it is the test row's ID, --item %s; if it varies inside a run by "
                            "design, declare it: --varies-by-design %s"
                            % (k, shown, label(*mixed[0]), " and %d more" % (len(mixed) - 1) if len(mixed) > 1 else "", k, k, k))
        elif len(every) <= 12:
            notes.append("the records also vary in %s (%s), which is not among --by/--run/--group. No run of the table mixes its "
                         "values, so nothing was merged; but runs that differ in it are compared as if they did not. If it is a "
                         "condition, add --group %s" % (k, shown, k))
    if a.item:
        seen_items, repeated = collections.defaultdict(collections.Counter), {}
        for row in used:
            if dig(row, a.item) is not None and (dig(row, a.pred) is not None if a.pred else any(has(row, m) for m in a.metric)):
                seen_items[key(row)][norm(dig(row, a.item))] += 1
        for kk, c in seen_items.items():
            twice = [i for i, n in c.items() if n > 1]
            if twice:
                repeated[kk] = twice
        if repeated:
            kk = next(iter(repeated))
            problems.append("DUPLICATE: %s holds %d item(s) more than once (first: %s %s)%s: two runs are under one key, or one run "
                            "was collected twice. Collect each run once (one saved log per run), or name the field that tells "
                            "the runs apart with --group or --run" % (label(*kk), len(repeated[kk]), a.item, repeated[kk][0][:30],
                                                                      "; and %d more run(s)" % (len(repeated) - 1) if len(repeated) > 1 else ""))
    for arm in expected:
        if not any(k[1] == arm for k in runs):
            problems.append("--expected-collapse names the arm %s, which is in no record (the arms are: %s)"
                            % (arm, ", ".join(sorted({k[1] for k in runs}))[:200]))
    groups = list(dict.fromkeys(k[0] for k in runs))
    special = {a.untrained, a.trivial_arm} - {None}  # arms that are not trained
    table, per_arm, extra_rows = [], collections.defaultdict(list), collections.defaultdict(list)

    train = collections.defaultdict(collections.Counter)  # the training labels, per group
    for r in read_jsonl(a.train_labels) if a.train_labels else []:
        if dig(r, a.label) is not None:
            train[tuple(str(dig(r, g)) for g in a.group)].update(norm(x) for x in items(dig(r, a.label)))
    stray = sorted(g for g in train if g not in groups) if a.group else []
    if stray:  # the other side of that join: the records' groups without training labels are reported with the trivial row
        problems.append("UNMATCHED: %s holds labels for %d group(s) that no record has (%s%s): the two files do not name the "
                        "groups alike, or records are missing" % (a.train_labels, len(stray), "; ".join(gname(g) for g in stray[:5]),
                                                                  " ..." if len(stray) > 5 else ""))

    def label_rows(group):
        """The constant predictors: always the most common label, and always each other answer, on the test rows."""
        test = collections.Counter(norm(lab) for k, d in runs.items() if k[0] == group for _p, lab in d["labels"])
        if not test:
            return []
        top = train[group].most_common(1)[0][0] if train.get(group) else None
        if a.train_labels and top is None:
            problems.append("%s has no label in %s: the trivial row uses the test labels" % (gname(group), a.train_labels))
        found, extra = constant_answers(test, top)
        src = "the most common label in the training data" if top is not None else \
            "the most common TEST label: an upper bound for a constant answer"
        statements.append("TRIVIAL: %s: always answering %s scores %.4g (%s)%s" % (
            gname(group), found[0][1][:30], found[0][2], src,
            "".join("; %s scores %.4g" % (n, s) for n, _v, s in found[1:]) + ("; " + extra if extra else "")))
        extra_rows[group] = [(n, s, 1.0 / len(test)) for n, _v, s in found]
        return [(n, s) for n, _v, s in found if n != TEST_ROW]

    constant, constant_by_arm = collections.defaultdict(list), collections.defaultdict(set)
    not_finite, scored_n = collections.defaultdict(list), {}
    several = False  # some run's metric is the mean of several records: the table then gets the column "metric from"
    valid_logged = bool(a.valid) and any(dig(r, a.valid) is not None for r in used)  # else "in no record" says it once
    for (group, arm, run), d in sorted(runs.items(), key=lambda kv: (groups.index(kv[0][0]), kv[0][1:])):
        try:
            row = dict(zip(a.group, group))
            row.update({a.by: arm, run_field: run})
            name = label(group, arm, run)
            if a.pred:
                c = collections.Counter(norm(p) for p in d["preds"])
                n = sum(c.values())
                row.update({"items": n, "distinct": len(c), "majority_rate": c.most_common(1)[0][1] / n if n else None})
                if n >= 2 and len(c) == 1:
                    top = c.most_common(1)[0][0][:40]
                    text = "CONSTANT: %s %s %s=%s: every prediction is %s" % (gname(group), arm, run_field, run, top)
                    if not collapsed(arm, text):
                        statements.append(text)
                        constant[group].append("%s %s=%s" % (arm, run_field, run))
                        constant_by_arm[arm].add(group)
            if a.valid:
                v = d["valid"]
                row["valid"] = sum(v) / len(v) if v else None
                if v and row["valid"] < a.valid_min:
                    problems.append("%s only %.0f%% of the outputs have a valid format (limit %.0f%%): the score measures the format"
                                    % (name, 100 * row["valid"], 100 * a.valid_min))
                if d["valid_bad"]:
                    problems.append("NOT USABLE: %s %s holds %d value(s) that are not true/false or a number from 0 to 1 (first: %s): "
                                    "they are left out of the valid fraction. Log true or false per output (or the fraction per run)"
                                    % (name, a.valid, len(d["valid_bad"]), json.dumps(d["valid_bad"][0])[:40]))
                elif not v and valid_logged:
                    problems.append("%s has no %s value: its format was not checked. Log %s in this run's records too"
                                    % (name, a.valid, a.valid))
            if d["nolabel"] and accuracy:
                problems.append("UNPAIRED: %s has %d prediction(s) with no %s: they are left out of the accuracy. Log the label "
                                "beside every prediction" % (name, d["nolabel"], a.label))
            if d["unpaired"]:
                np_, nl = d["unpaired"][0]
                problems.append("UNPAIRED: %s has %d record(s) whose %s and %s lists differ in length (first: %d predictions, %d labels): "
                                "no pair of those records was scored. Log one label per prediction, in the same order"
                                % (name, len(d["unpaired"]), a.pred, a.label, np_, nl))
            if a.label and d["labels"]:  # balanced accuracy: the mean, over the classes in the test rows, of the share found
                right, seen = collections.Counter(), collections.Counter()
                for p, lab in d["labels"]:
                    seen[norm(lab)] += 1
                    right[norm(lab)] += norm(p) == norm(lab)
                row["balanced_acc"] = sum(right[c] / seen[c] for c in seen) / len(seen)
            used_n = {}  # per metric: how many of this run's records its number is the mean of
            for m in metrics:
                if accuracy:
                    v = sum(norm(p) == norm(lab) for p, lab in d["labels"]) / len(d["labels"]) if d["labels"] else None
                else:
                    v = None
                    last = max([st for st, _v in d["metric"].get(m, [])] + d["bad"].get(m, []), default=None)
                    vals = [x for st, x in d["metric"].get(m, []) if st == last]
                    if vals:  # with --step: the records of the last step; without: all of them. Their mean.
                        v = mean(vals)
                        used_n[m] = len(vals)
                    if a.step and last is not None and last != -1.0 and d.get("maxstep", last) > last:  # said, not failed: evaluations may be sparse
                        statements.append("STALE SCORE: %s %s is from step %s; the run's records go on to step %s, where it has no "
                                          "score: the number is not the last model's" % (name, m, fmt(last), fmt(d["maxstep"])))
                    n_bad = sum(1 for st in d["bad"].get(m, []) if st == last)
                    if n_bad:
                        not_finite[m].append((name, n_bad, len(vals) + n_bad))
                row[m] = v
                if v is not None:
                    per_arm[(m, group, arm)].append(v)
            if any(n > 1 for n in used_n.values()):
                several = True
            scored_n[(group, arm, run)] = len(d["labels"]) if accuracy else used_n.get(metrics[0], 0) if metrics else None
            if used_n:
                row["metric from"] = ("1 record" if set(used_n.values()) == {1} else "mean of %d records" % max(used_n.values())
                                      if len(set(used_n.values())) == 1 else ", ".join("%s %d" % (m, n) for m, n in used_n.items()) + " records")
            for f in curves:
                vals = [v for _s, _i, v in sorted(d["curves"][f], key=lambda t: t[:2])]
                if not vals:
                    row[("moved " if f in moved else "") + f] = "not evaluated"
                    if arm not in special:
                        problems.append("%s has no %s value: log it at every update (if this arm is not trained, name it with --untrained)"
                                        % (name, f))
                    continue
                if f in moved:
                    row["moved " + f] = "%s -> %s (%d)" % (fmt(vals[0]), fmt(vals[-1]), len(vals))
                    why = moved_problem(vals)
                    if why:
                        problems.append("%s %s %s" % (name, f, why))
                if f in (a.zero_share, a.kl) and any(v is None or not math.isfinite(v) for v in vals):
                    problems.append("NOT USABLE: %s %s is not a finite number at %d of %d updates: those updates were not checked. "
                                    "Log a number at every update" % (name, f, sum(1 for v in vals if v is None or not math.isfinite(v)), len(vals)))
                if f == a.zero_share:
                    high = sum(1 for v in vals if v is not None and v >= 0.9)
                    row[f] = "0.9 or more at %d of %d" % (high, len(vals))
                    if 2 * high > len(vals):
                        problems.append("%s %s is 0.9 or more at %d of %d updates: in most groups all rewards are equal, so there is "
                                        "nothing to learn from" % (name, f, high, len(vals)))
                if f == a.kl:
                    row[f] = "%s -> %s (%d)" % (fmt(vals[0]), fmt(vals[-1]), len(vals))
                    if all(v == 0 for v in vals):
                        problems.append("%s %s is 0 at every update (%d): the weights do not move" % (name, f, len(vals)))
                    elif vals[-1] is None or not math.isfinite(vals[-1]) or abs(vals[-1]) > a.kl_max:
                        problems.append("%s %s is %s at the last update (limit %g): the policy ran away from where it started"
                                        % (name, f, fmt(vals[-1]), a.kl_max))
            if a.update_fraction:
                row["updated"] = d["update"]
                if arm not in special and not d["update"]:
                    problems.append("%s %s: %s" % (name, a.update_fraction, "no value: log the fraction of parameters that changed"
                                                    if d["update"] is None else "is 0: no parameter changed, so nothing was trained"))
                elif arm not in special and not (0 < d["update"] <= 1):  # also NaN: a fraction is a number from 0 to 1
                    problems.append("NOT USABLE: %s %s is %s: not a fraction from 0 to 1. Log the fraction of parameters that changed"
                                    % (name, a.update_fraction, d["update"]))
            table.append(row)
        except Exception as e:  # noqa: BLE001  (a check that breaks must be reported, and the rest still shown)
            problems.append("the gate's own check of %s failed (%s: %s): this part was not evaluated. The rest of the table "
                            "is still valid. Look at the records of that run for a value of an unexpected type" % (label(group, arm, run), type(e).__name__, str(e)[:120]))
    if TEXT_SCORES:  # a warning, not a PROBLEM
        statements.append("WARNING: %d score(s) are written as text, not as numbers: %s%s. They are scored here, but the "
                          "collector (collect_results.py) calls such a record INVALID. Write scores as JSON numbers (0.7, not \"0.7\")"
                          % (len(TEXT_SCORES), "; ".join(TEXT_SCORES[:5]), "; and %d more" % (len(TEXT_SCORES) - 5) if len(TEXT_SCORES) > 5 else ""))
    for m, found in not_finite.items():
        problems.append("NOT FINITE: %s is NaN, infinite, null or not a number in %s%s. Those records are left out of the mean, "
                        "so the number in the table is not the run's score. Find what produced them (an empty batch, a division "
                        "by zero, an output that did not parse), fix it and score those rows again"
                        % (m, "; ".join("%d of %d scored record(s) of %s" % (n, total, name) for name, n, total in found[:4]),
                           "; and %d more run(s)" % (len(found) - 4) if len(found) > 4 else ""))
    # The same runs in every arm, and the same scored rows in every run, inside each group.
    unequal, unmatched = [], []
    for group in groups:
        here = [k for k in runs if k[0] == group]
        by_arm = collections.defaultdict(set)
        for _g, arm, run in here:
            if arm not in special:
                by_arm[arm].add(run)
        # An arm that lacks a run another arm has (a subset, or disjoint sets). When every arm is one run (each run its
        # own arm, as with --by run), there is nothing to pair, and different run names are not a gap.
        single = all(len(h) == 1 for h in by_arm.values())
        for arm, have in sorted(by_arm.items()):
            fuller = sorted(x for x, h in by_arm.items() if (h - have if not single else False))
            if fuller:
                lack = sorted(by_arm[fuller[0]] - have)
                unequal.append("%s has no %s %s, which %s has" % (label(group, arm), run_field, ", ".join(lack[:5]) + (" ..." if len(lack) > 5 else ""),
                                                                   ", ".join(fuller[:3])))
        if a.item and any(runs[k]["scored"] for k in here):
            # The join by ID: every ID that any record of the group names must have a score in every run of the group.
            roster = set().union(*(runs[k]["ids"] for k in here))
            for k in here:
                lack = sorted(roster - runs[k]["scored"])
                if lack and runs[k]["scored"]:  # a run with no score at all is named by the check of every run's score
                    unmatched.append("%s has a score for %d of the %d %s IDs of %s; without a score: %s%s" % (
                        label(*k), len(runs[k]["scored"]), len(roster), a.item, gname(group),
                        ", ".join(x[:30] for x in lack[:5]), " ... (%d)" % len(lack) if len(lack) > 5 else ""))
            for m in a.metric[1:]:  # a later metric may be logged on some rows only, but on the same rows in every run
                has_m = [k for k in here if runs[k]["scored_by"].get(m)]
                both = set().union(*(runs[k]["scored_by"][m] for k in has_m)) if has_m else set()
                for k in has_m:
                    lack = sorted(both - runs[k]["scored_by"][m])
                    if lack:
                        unmatched.append("%s has %s for %d of the %d %s IDs that %s has in some run of %s; without it: %s%s" % (
                            label(*k), m, len(runs[k]["scored_by"][m]), len(both), a.item, m, gname(group),
                            ", ".join(x[:30] for x in lack[:5]), " ... (%d)" % len(lack) if len(lack) > 5 else ""))
        elif not a.item:
            counts = collections.defaultdict(set)
            for k in here:
                if scored_n.get(k) and k[1] not in special and k not in multi_keys:  # a unit's records: all counted  # a reference arm may be one summary record
                    counts[scored_n[k]].add(k[1])
            if len(counts) > 1:
                unequal.append("the runs of %s are scored on different numbers of records (%s)" % (
                    gname(group), "; ".join("%d: %s" % (n, ", ".join(sorted(arms)[:4])) for n, arms in sorted(counts.items()))))
    for group in groups:
        if constant[group]:
            n = sum(1 for k in runs if k[0] == group)
            problems.append("%s: %d of %d runs give one constant prediction (the CONSTANT lines): %s" % (
                gname(group), len(constant[group]), n, ", ".join(constant[group][:6]) + (" ..." if len(constant[group]) > 6 else "")))
    if a.item:  # the answer vectors of the arms of a group, compared for exact agreement
        for group in groups:
            vectors = collections.defaultdict(list)
            for (g, arm, run), d in runs.items():
                if g == group and len(d["answers"]) >= 2:
                    vectors[tuple(sorted(d["answers"].items()))].append((arm, run))
            for vec, who in vectors.items():
                arms_here = sorted({arm for arm, _run in who})
                if len(arms_here) >= 2:
                    text = "IDENTICAL ANSWERS: %s arms %s gave the same answer on all %d rows" % (gname(group), ", ".join(arms_here), len(vec))
                    statements.append(text)
                    problems.append(text + " (%s): these arms do not differ" % ", ".join("%s %s=%s" % (arm, run_field, run) for arm, run in who[:6]))
    if a.group:
        for arm, where in sorted(constant_by_arm.items()):
            statements.append("CONSTANT GROUPS: %s=%s gives constant answers in %d of %d groups: %s" % (
                a.by, arm, len(where), len(groups), ", ".join(gname(g) for g in groups if g in where)))
    # Per metric and per arm, inside each group: the trivial value, no spread, identical arms, the untrained arm.
    against, zero_refs = {}, []
    for mi, metric in enumerate(metrics if rows else []):
        arms = sorted(k[1:] for k in per_arm if k[0] == metric)
        for group in groups:
            try:
                trivial = []
                if mi < len(a.trivial):
                    trivial.append(("the trivial value %g" % a.trivial[mi], a.trivial[mi]))
                base = per_arm.get((metric, group, a.trivial_arm)) if a.trivial_arm else None
                if a.trivial_arm and not base:
                    problems.append("%s has no %s of the trivial arm %s=%s: score a constant predictor with the same scorer"
                                    % (gname(group), metric, a.by, a.trivial_arm))
                if not any(g == group for g, _arm in arms):
                    problems.append("%s has no record with %s: run the gate for this group with its own --metric" % (gname(group), metric))
                    continue
                if a.label and mi == 0:  # the label rows are accuracies: they belong to the first metric
                    trivial += [("the row " + n, s) for n, s in label_rows(group)]
                # The references of this metric in this group, for the last line; one that scores 0 shows nothing.
                found = [("--trivial", a.trivial[mi])] if mi < len(a.trivial) else []
                found += [("trivial arm %s" % a.trivial_arm, mean(base))] if base else []
                if a.untrained and per_arm.get((metric, group, a.untrained)):
                    found.append(("untrained arm %s" % a.untrained, mean(per_arm[(metric, group, a.untrained)])))
                found += [("the most common label", t) for n, t in trivial if n == "the row " + TRIVIAL_ROW]
                against[(metric, group)] = found
                if found and all(v == 0 for _n, v in found):
                    zero_refs.append("%s%s (%s)" % (metric, " in " + gname(group) if a.group else "", ", ".join(n for n, _v in found)))
                at_trivial, flat, others = [], [], [arm for g, arm in arms if g == group and arm != a.trivial_arm]
                for arm in others:
                    vals = per_arm[(metric, group, arm)]
                    hit = next((n for n, t in trivial if all(abs(v - t) <= a.tol for v in vals)), None)
                    if hit is None and base and all(min(base) - a.tol <= v <= max(base) + a.tol for v in vals):
                        hit = "the trivial arm %s" % a.trivial_arm
                    if hit and arm != a.untrained and not collapsed(arm, "%s %s equals %s in every run (%s)" % (
                            gname(group), metric, hit, ", ".join(fmt(v) for v in vals[:4]))):
                        at_trivial.append((hit, "%s (%s)" % (arm, ", ".join(fmt(v) for v in vals[:4]))))
                    if len(vals) >= 2 and max(vals) == min(vals) and not collapsed(arm, "%s %s is exactly %.6g in all %d runs" % (
                            gname(group), metric, vals[0], len(vals))):
                        flat.append("%s (%.6g in %d runs)" % (arm, vals[0], len(vals)))
                if flat:
                    problems.append("%s %s is exactly the same in every run of %s: no spread across seeds (stuck.md, R1)"
                                    % (gname(group), metric, ", ".join(flat)))
                for hit in dict.fromkeys(h for h, _ in at_trivial):
                    names = [n for h, n in at_trivial if h == hit]
                    problems.append("%s %s equals %s in every run of %s: the model may predict a constant. If that is expected "
                                    "(the paper puts this arm near the trivial level, or the pilot is too short for it to move), "
                                    "declare it: --expected-collapse %s '<reason>'; and if the trivial value is a measured control "
                                    "that scored 0, also pass --trivial-is-zero '<the control and its score>'" % (
                                        gname(group), metric, hit, ", ".join(names), names[0].split(" (")[0]))
                if at_trivial and len(at_trivial) == len([arm for arm in others if arm != a.untrained and arm not in expected]):
                    text = "NO ARM DIFFERS FROM THE TRIVIAL BASELINE in %s%s" % (gname(group), " (%s)" % metric if len(metrics) > 1 else "")
                    statements.append(text)
                    problems.append(text + ": do not compare these arms")
                same, untouched = collections.defaultdict(list), []
                for arm in others:
                    vals = per_arm[(metric, group, arm)]
                    ref = per_arm.get((metric, group, a.untrained)) if a.untrained else None
                    if ref and arm != a.untrained and set(vals) == set(ref) and not collapsed(
                            arm, "%s %s is identical to the untrained arm %s" % (gname(group), metric, a.untrained)):
                        untouched.append(arm)
                    if len(vals) >= 2 and arm != a.untrained and arm not in expected:
                        same[tuple(sorted(vals))].append(arm)
                if untouched:
                    problems.append("%s %s is identical to the untrained arm %s: training changed nothing the metric sees"
                                    % (label(group, ", ".join(untouched)), metric, a.untrained))
                for names in same.values():
                    if len(names) >= 2:
                        problems.append("%s give identical %s in every run: these arms do not differ"
                                        % (label(group, ", ".join(names)), metric))
                if a.untrained and (metric, group, a.untrained) not in per_arm:
                    problems.append("%s has no %s of the untrained arm %s=%s: evaluate the base model with the same script"
                                    % (gname(group), metric, a.by, a.untrained))
            except Exception as e:  # noqa: BLE001  (a check that breaks must be reported, and the rest still shown)
                problems.append("the gate's own check of %s in %s failed (%s: %s): this part was not evaluated. The rest of the "
                                "table is still valid" % (metric, gname(group), type(e).__name__, str(e)[:120]))

    # Print: the table, the replay, the statements, the problems, the last line.
    if table:
        if not several:
            for row in table:
                row.pop("metric from", None)
        if a.metric:
            rule = ("the records of the run's last step (--step %s), their mean if several" % a.step if a.step
                    else "the mean over the run's records that have it (no --step given)")
            print("Metric per run (%s): %s." % (", ".join(a.metric), rule))
        cols = list(dict.fromkeys(c for row in table for c in row))
        checked_rows = {id(row) for row in table}  # the constant-answer rows added below have no other column: "-"
        for group in groups:  # the constant-answer rows go under their group
            for n, t, bal in extra_rows[group]:
                extra = dict(zip(a.group, group))
                extra.update({a.by: n, "balanced_acc": bal, metrics[0]: t, "reference": True})  # a row the gate added: not a run
                last = max(i for i, row in enumerate(table) if all(row.get(g) == v for g, v in zip(a.group, group)))
                table.insert(last + 1, extra)
        cells = [[c for c in cols]] + [[("not evaluated" if id(row) in checked_rows else "-") if row.get(c) is None else fmt(row[c]) if isinstance(row[c], float) else str(row[c])
                                        for c in cols] for row in table]
        widths = [max(len(line[i]) for line in cells) for i in range(len(cols))]
        for line in cells:
            print("  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip())
    replay_cases = []
    if a.replay:
        lines, replay_cases, more = run_replay(a.replay, a.scorer)
        print("\n".join(lines))
        problems += more
        if not more:
            statements.append("REPLAY: the scorer ranks %d known cases as expected (correct above wrong, invalid not valid)" % len(replay_cases))
    not_run = [flag for flag, on in (("--metric", metrics), ("a trivial baseline (--trivial, --label, --trivial-arm)",
                                                           a.trivial or a.label or a.trivial_arm),
                                     ("--untrained", a.untrained), ("--pred", a.pred), ("--valid", a.valid),
                                     ("--moved/--loss", moved), ("--zero-share", a.zero_share), ("--kl", a.kl),
                                     ("--update-fraction", a.update_fraction), ("--replay", a.replay),
                                     ("--item (which rows each run scores: only their number was compared)", a.item)) if not on]
    # What a pass needs and this run does not have: each entry is (what is missing, the flags to add).
    missing, direction, worse = [], [], []
    if rows:
        if not metrics:
            missing.append(("no score was checked", "--metric FIELD (the score you report), or --pred FIELD --label FIELD"))
        bare = [m for i, m in enumerate(metrics) if not (i < len(a.trivial) or a.trivial_arm or a.untrained or (a.label and i == 0))]
        if bare:
            missing.append(("%s was compared with no trivial answer" % ", ".join(bare),
                            "--trivial X once per metric, in the order of the metrics (what a constant or random answer scores), "
                            "or --trivial-arm ARM (an arm that answers without the input), or --untrained ARM"
                            + ("; --trivial-is-zero states why a measured reference scores 0, it is not a reference itself: "
                               "give the measured value with it, as in --trivial 0 --trivial-is-zero '<the control measured and "
                               "its score>'" if a.trivial_is_zero else "")))
        if zero_refs and a.trivial_is_zero:
            statements.append("TRIVIAL IS ZERO, by your statement (--trivial-is-zero): %s. It covers: %s" % (a.trivial_is_zero, "; ".join(zero_refs)))
        elif zero_refs:
            missing.append(("the trivial reference scores 0 for %s%s: a reference that scores 0 cannot show that your arms beat a fixed answer"
                            % ("; ".join(zero_refs[:4]), " and %d more" % (len(zero_refs) - 4) if len(zero_refs) > 4 else ""),
                            "a fixed answer for this task, scored by the same scorer, as --trivial-arm ARM or --trivial X (for "
                            "classes: the most common class of the training labels; for a number: the training median or mean; otherwise "
                            "an answer that ignores the input). A measured trivial control that scores 0 (a do-nothing, constant "
                            "or random policy or predictor, scored by the same scorer) is a valid trivial reference: pass --trivial-is-zero "
                            "'<what the control was and what it scored>'. Without a measured control, measure one first."))
        if unmatched and a.unequal_rows:
            statements.append("UNEQUAL ROWS, by your statement (--unequal-rows): %s. It covers: %s%s" % (
                a.unequal_rows, "; ".join(unmatched[:6]), "; and %d more" % (len(unmatched) - 6) if len(unmatched) > 6 else ""))
        elif unmatched:
            problems.append("UNMATCHED: the runs do not hold the same scored rows: %s%s. A mean over different rows is not the same "
                            "measure. Score the rows that lack a score (or find why their records have none), or leave those IDs "
                            "out of every run; if the runs are scored on different rows by design, declare it: --unequal-rows \"why\""
                            % ("; ".join(unmatched[:4]), "; and %d more run(s)" % (len(unmatched) - 4) if len(unmatched) > 4 else ""))
        if unequal and a.unequal_rows:
            statements.append("UNEQUAL ROWS, by your statement (--unequal-rows): %s. It covers: %s%s" % (
                a.unequal_rows, "; ".join(unequal[:6]), "; and %d more" % (len(unequal) - 6) if len(unequal) > 6 else ""))
        elif unequal:
            missing.append(("scored rows are missing: %s%s" % ("; ".join(unequal[:4]), "; and %d more" % (len(unequal) - 4) if len(unequal) > 4 else ""),
                            "the missing runs or rows (run them, or collect their logs%s); or, if the arms are scored on different "
                            "rows by design, --unequal-rows \"why\"" % ("" if a.item else "; --item FIELD names the rows")))
        for mi, metric in enumerate(metrics):
            for group in groups:
                refs = against.get((metric, group)) or []
                arms_here = [(arm, mean(v)) for (m, g, arm), v in sorted(per_arm.items()) if m == metric and g == group and arm not in special]
                where = "%s%s" % (metric, " in " + gname(group) if a.group else "")
                if not refs or not arms_here:
                    continue
                if mi >= len(a.better):
                    direction.append("DIRECTION not declared for %s: the checks show that an arm differs from the trivial reference, not "
                                     "that it is better. Add --better higher or --better lower (in the order of the metrics)" % where)
                    continue
                sign = 1 if a.better[mi] == "higher" else -1
                ref_name, ref = max(refs, key=lambda nv: sign * nv[1])  # the hardest reference to beat
                beat = ["%s %s" % (arm, fmt(v)) for arm, v in arms_here if sign * (v - ref) > a.tol]
                lose = ["%s %s" % (arm, fmt(v)) for arm, v in arms_here if sign * (v - ref) <= a.tol]
                direction.append("DIRECTION: %s (%s is better) against %s %s: %s%s. A diagnostic, not a verdict%s" % (
                    where, a.better[mi], ref_name, fmt(ref),
                    "better: %s" % ", ".join(beat) if beat else "NO ARM IS BETTER than the trivial reference",
                    "; not better: %s" % ", ".join(lose) if lose else "",
                    ": check the direction and the reference before you read the arms' difference as an effect" if lose else ""))
                if lose:
                    worse.append("%s: %s" % (where, ", ".join(lose)))
        for m in metrics:
            empty = [label(*k) for k in runs if k[1] not in (TRIVIAL_ROW, TEST_ROW)
                     and not any(r.get(m) is not None for r in table if all(r.get(f) == v for f, v in zip(a.group + [a.by, run_field], list(k[0]) + [k[1], k[2]])))]
            if empty:
                missing.append(("%d run(s) in the table have no %s (%s%s)" % (len(empty), m, ", ".join(empty[:3]), " ..." if len(empty) > 3 else ""),
                                "a score for every run (for --pred with --label: a prediction on every row), or leave those records out"))
        if len(used) < len(rows) and not absent:
            missing.append(("%d of %d records were left out because they have no %s field" % (
                len(rows) - len(used), len(rows), "/".join([a.by] + a.group)),
                "add the field%s %s to those records, or give their file to a run of its own"
                % ("s" if a.group else "", ", ".join([a.by] + a.group))))
        named_now = set(named) | {run_field, a.train_labels}
        loose = sorted({k for r in used[:2000] for k, v in r.items() if isinstance(v, float) and k not in named_now})
        if loose:
            notes.append("the records also hold the numbers %s%s, which no flag names: if you report one of them, it was not checked "
                         "here. Name it with --metric." % (", ".join(loose[:6]), " ..." if len(loose) > 6 else ""))
    for arm in expected:
        if any(k[1] == arm for k in runs) and not any(x.startswith("collapsed: expected, acknowledged (%s: " % arm) for x in acknowledged):
            notes.append("--expected-collapse %s: no collapse of that arm was found by the checks that ran. Remove the flag, or "
                         "add the check that would show it (--pred, --trivial)" % arm)
    problems += UNREAD
    if a.varies_by_design:
        statements.append("VARIES BY DESIGN, by your statement (--varies-by-design): %s. Records that differ in %s were "
                          "averaged inside each run" % (", ".join(a.varies_by_design), "it" if len(a.varies_by_design) == 1 else "them"))
    for n in notes:
        print("Note: " + n)
    for s in statements + acknowledged + direction:
        print(s)
    for p in problems:
        print("PROBLEM " + p)
    for p in absent:
        print("PROBLEM " + p)
    if not_run:
        print("Not checked (no such flag given): " + ", ".join(not_run))
    total = len(problems) + len(absent)
    if total:
        print(AFTER_PROBLEMS)
        status = "failed"
        verdict = ("GATE FAILED: %d PROBLEM line(s). Do not write a verdict from these numbers: fix each line, or show by a "
                   "diagnostic what it is (stuck.md, R9), then run this again. Where the authors released code, compare with their "
                   "smallest runnable example first. Report the PROBLEM lines beside the numbers.%s" % (
                       total, " Also missing: %s." % "; ".join(what for what, _add in missing) if missing else ""))
    elif missing:
        status = "incomplete"
        verdict = "GATE INCOMPLETE: %s. This is not a pass. Run this again and add: %s" % (
            "; ".join(what for what, _add in missing), "; ".join(add for _what, add in missing))
    elif not rows:  # a pass needs at least one checked record: the replay alone checks the scorer, not a result
        status = "incomplete"
        missing.append(("no result was checked (the scorer replay only, %d cases, without a problem)" % len(replay_cases),
                        "your record files (with --replay, or in a run of their own)"))
        verdict = ("GATE INCOMPLETE: the scorer replay only (%d cases, no problem). No result was checked: this is not a pass. "
                   "Run this on your records too." % len(replay_cases))
    else:
        status = "passed"
        pairs = []  # per metric and group: every arm's score next to the reference and its score
        for (metric, group), found in against.items():
            scores = ["%s %s" % (arm, fmt(mean(v))) for (m, g, arm), v in sorted(per_arm.items())
                      if m == metric and g == group and arm not in special]
            pairs.append("%s%s: %s against %s" % (metric, " in " + gname(group) if a.group else "", ", ".join(scores),
                                                  ", ".join("%s %s" % (n, fmt(v)) for n, v in found)))
        verdict = ("GATE PASSED: no problem found in %d row(s). %s%s. %sA score that is not named here was not checked. "
                   "Put this table in the README." % (
                       len(table), "; ".join(pairs[:8]), "; and %d more (the table)" % (len(pairs) - 8) if len(pairs) > 8 else "",
                       "NOT BETTER THAN THE TRIVIAL REFERENCE (the DIRECTION lines): %s. The gate checks that the results are not empty, "
                       "not which way they point. " % "; ".join(worse[:4]) if worse else
                       "" if a.better else "Direction not declared (--better): whether the arms beat the reference was not checked. "))
    # One line in the form of the launcher's plan card, to copy into the plan your user approves. None for a replay alone
    # or a try-out: those checked no result.
    first = (problems + absent)[0] if problems + absent else ""
    checked = sum(1 for row in table if not row.get("reference"))
    reason = ("" if status == "passed" else "%d problem(s); first: %s" % (total, first) if status == "failed"
              else "; ".join(what for what, _add in missing))[:200]
    plan_line = None if a.try_out or not rows else "Results check on the small test: " + (
        "PASSED on %d run(s)" % checked if status == "passed" else "%s: %s" % (status.upper(), reason))
    if plan_line and status != "passed":
        print("This does not lock the launch: put the line below on the plan you send your user. If the result is expected "
              "(a control that is truly zero, an arm that should collapse), say why on the plan; --trivial-is-zero and "
              "--expected-collapse record it, so that the check can pass.")
    if plan_line:
        print(plan_line)
    print(verdict)   # the last line, as before
    if a.out:
        if os.path.dirname(a.out):
            os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with open(a.out + ".tmp", "w") as f:   # written whole, then put in place: never a half-written gate file
            json.dump({"command": "results_gate.py " + " ".join(sys.argv[1:]), "status": status, "try_out": a.try_out,
                       "gate_version": GATE_VERSION, "checked_rows": sum(1 for row in table if not row.get("reference")),
                       "plan_line": plan_line,
                       "metrics": metrics, "rows": table, "units_with_more_than_one_record": len(MULTI), "unit_records": MULTI,
                       "left_out_by_choice": CHOSEN,
                       "statements": statements, "problems": problems + absent, "missing": ["%s. Add: %s" % m for m in missing],
                       "notes": notes, "trivial_is_zero": a.trivial_is_zero, "direction": direction, "unequal_rows": a.unequal_rows,
                       "varies_by_design": a.varies_by_design, "acknowledged": acknowledged, "replay": replay_cases, "not_checked": not_run, "gate": verdict}, f, indent=1)
            f.write("\n")
        os.replace(a.out + ".tmp", a.out)
    if a.records:  # a run on records, inside a project: one line in .jobs/gate-runs.jsonl
        log_run(a, status, checked if rows else 0, reason, plan_line)
    sys.exit(2 if absent else 1 if problems else 3 if missing else 0)


if __name__ == "__main__":
    main()
