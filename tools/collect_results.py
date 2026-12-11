#!/usr/bin/env python3
"""collect_results.py: a script of the experiment-jobs skill. It runs on this machine; it reads saved log files and calls no service.
It collects the RESULT lines of saved job logs into JSON lines, and lists the results still missing.

Usage (any working directory):
  python3 collect_results.py logs/*.log > results.jsonl
  python3 collect_results.py logs/*.log --expect run=seed0,seed1,seed2 --expect step=200 > results.jsonl
  python3 collect_results.py logs/*.log --marker PAIR --marker ROW > records.jsonl
  python3 collect_results.py logs/smoke.log --stage load --stage train --stage reload --stage score
  python3 collect_results.py logs/main.log --manifest code/manifest.json > results.jsonl

A job prints one line per result as soon as it has it, e.g. from Python:
  print("RESULT " + json.dumps({"run": "seed0", "step": 200, "acc": 0.712}), flush=True)
Each output line is that JSON object plus "log" (the file it came from). A marker line whose JSON cannot be read,
is not an object, or holds bytes that are not UTF-8 is reported on stderr as MALFORMED with its line number, and
makes the exit 2: it is never dropped silently. A record is found anywhere in a line: after a progress bar or a
carriage return ("...| 5/5 [00:03]RESULT {...}"), and with other text after it; the marker is a whole word
(NOTRESULT {...} is not a RESULT line).
Keep records small and one per line, with the keys that say which result it is: task, row, arm, seed, step, and a
"version" of your record format. Then the planned grid (--expect, or the manifest) can be counted, and a rerun
can be limited to what is MISSING. Before you rerun a job for a missing row, search its log for the row.
--marker NAME (repeatable) names the word your script prints before the JSON, if it is not RESULT. With a
marker other than RESULT, each output line also gets "marker". If no line has your marker, the other
"WORD {json}" markers found in the logs are listed, so a different convention is not read as "no results".
--expect KEY=V1,V2 (repeatable) names the grid you planned. Every case of that grid without a complete result
is printed on stderr as MISSING; rerun only those, not the whole job. A case is complete only when one of its
result lines carries its outputs: a key alone is not a result, and a record without a key (or with null) is in
no case. Records in no case of the grid are printed and named in one OUTSIDE THE PLAN line, not counted.
--output FIELD (repeatable) names the outputs every case must carry (the score you report): each must be there,
and a finite number (not null, not a string such as "not measured", not NaN or infinity). Without an --expect grid,
every result line must carry them: each line that does not is printed as INVALID, and a log with no result line
at all as MISSING; either is exit 2. Without --output a case needs at least one field besides its keys that holds a
value (a number, a text such as a prediction and its label, true/false; not null or ""), and no NaN or infinity; a
field that only identifies (a field with seed, run, step, epoch, id, index, item, fold or rank in its name) is never an
output. A case whose line is there without them is printed as
  MISSING arm=b: its RESULT line has no finite output (score is NaN)
A record of a planned unit whose promised output is there but null, a string or not finite (or with any NaN or
infinite number) is printed as INVALID and counted, also beside a good record of the same unit: exit 2.
A unit declared by --expect (or a manifest) with more than one record (run again in a later job, or printed twice)
keeps them all, and all are counted: each gets "unit" and "unit_records", the earliest by jobs.tsv's launch order
gets "first": true (a label), a MORE THAN ONE RECORD line lists every value and its log, and a last line says how
many units have more than one record. Nothing is marked superseded unless you say so: --use-latest '<reason>' marks
the earlier ones "superseded": true with "superseded_by" and "superseded_reason". Without declared units nothing is
marked, and one line says how to declare them.
Results are never dropped or overwritten.
Lines of a case without its outputs (a training-loss line before the score, with --output or a manifest) are not
counted as records of it.
--stage NAME (repeatable) names a stage that must have run: the log must hold a line "STAGE NAME OK", which
your job prints when that stage has finished on real inputs. After colour codes, the line may start with any
number of [...] or (...) prefixes, each perhaps followed by ':' (Ray's "(w, pid=1) ", the fan-out lane's "[gpu0 seed0] ",
torchrun's "[trainer0]: "); the rest must be exactly the marker. "STAGE NAME OK?", "WARNING: expected STAGE NAME OK"
and "[warning] STAGE NAME OK was never printed" do not count. Each stage without one is printed as MISSING STAGE.
--stage-per KEY  every value of that --expect key must have its own "STAGE NAME OK" line, with the value as a word
before STAGE in the line (the fan-out template prints "[gpu0 seed0] STAGE train OK"): a stage that ran for one
arm does not count for the others.
--manifest FILE reads the plan from a file instead of flags. Keep it in your code folder as manifest.json:
  {"marker": "RESULT", "expect": {"arm": ["a", "b"], "seed": [0, 1, 2]}, "outputs": ["acc"],
   "stages": ["load", "train", "score"], "stage_per": "arm"}
It means the same as --marker RESULT --expect arm=a,b --expect seed=0,1,2 --output acc --stage load --stage train
--stage score --stage-per arm ("marker" may be a list; every key is optional). With a manifest the check fails
closed: any missing result or stage, a promised output that is absent, a string, null or not finite (with or
without "expect"), or a manifest that cannot be read, is exit 2. The job templates run this check inside the job, on the
job's own output, before the job exits (bundle_code.py puts this file into the bundle when it sees manifest.json).
Exit codes: 0 all expected results found, each with finite outputs (or no --expect and at least one result line);
1 no result line; 2 a log file that is not there, a MALFORMED marker line, or some expected results or stages missing, or there without a
finite output, or (with --output) a result line without its finite outputs. With --stage, a missing result line
alone does not fail unless --output promises outputs: the exit code then reports the stages, the outputs and the
--expect grid.
"""
import argparse
import collections
import io
import itertools
import json
import math
import os
import re
import sys

ANY_MARKER = re.compile(r"(?:^|[\s)\]|])([A-Z][A-Z0-9_]{2,}) \{\"")
DECODER = json.JSONDecoder()

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("logs", nargs="+")
ap.add_argument("--expect", action="append", default=[], help="KEY=V1,V2,...; repeatable")
ap.add_argument("--marker", action="append", default=[], help="the word before the JSON (default RESULT); repeatable")
ap.add_argument("--stage", action="append", default=[], help="a stage that must print 'STAGE NAME OK'; repeatable")
ap.add_argument("--output", action="append", default=[], help="a field every expected result must carry, finite; repeatable")
ap.add_argument("--stage-per", metavar="KEY", help="the --expect key whose every value needs its own STAGE lines")
ap.add_argument("--manifest", help="a JSON file with marker, expect, outputs, stages and stage_per (see above)")
ap.add_argument("--use-latest", metavar="REASON", help="use only the latest record of each declared unit with more than "
                "one (the earlier ones are kept, marked superseded with this reason); needs --expect or a manifest")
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
a = ap.parse_args()
if a.manifest:
    try:
        plan = json.load(open(a.manifest))
        unknown = sorted(set(plan) - {"marker", "expect", "stages", "outputs", "stage_per"})
        if unknown:
            raise ValueError("unknown key(s) %s; allowed: marker, expect, outputs, stages, stage_per" % ", ".join(unknown))
        a.output += list(plan.get("outputs", []))
        a.stage_per = a.stage_per or plan.get("stage_per")
        a.marker += [plan["marker"]] if isinstance(plan.get("marker"), str) else list(plan.get("marker") or [])
        a.expect += ["%s=%s" % (k, ",".join(str(x) for x in (v if isinstance(v, list) else [v]))) for k, v in plan.get("expect", {}).items()]
        a.stage += list(plan.get("stages", []))
    except (OSError, ValueError, AttributeError, TypeError) as e:
        sys.stderr.write("MANIFEST UNREADABLE %s: %s\n" % (a.manifest, e))
        sys.exit(2)
markers = a.marker or ["RESULT"]
rows, others, stages, stage_lines, malformed = [], collections.Counter(), set(), [], []
MARK = re.compile(r"(?<![A-Za-z0-9_])(%s) \{" % "|".join(map(re.escape, markers)))   # a whole word: NOTRESULT is not RESULT
# A stage line: after colour codes are removed, any number of leading [...] or (...) prefixes (each may end in ':'),
# whatever they hold (Ray's '(w pid=9, ip=10.0.0.2) ', the lane's '[gpu0 seed0] ', torchrun's '[trainer0]: '), then
# exactly 'STAGE <name> OK' and nothing else up to the end of the line.
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
STAGE_OK = {s: re.compile(r"^(\s*(?:(?:\[[^\]\n]*\]|\([^()\n]*\)):?\s*)*)STAGE %s OK\s*$" % re.escape(s)) for s in a.stage}
for path in a.logs:
    if not os.path.isfile(path):
        sys.stderr.write("NO LOG %s: no such file. Give the log of a job (wait_job.py writes logs/<name>.log), or a "
                         "log of the job's command that you saved yourself. Nothing was collected.\n" % path)
        sys.exit(2)
    text = open(path, "rb").read().decode("utf-8", "surrogateescape")   # bytes that are not UTF-8 are kept apart, below
    for n, line in enumerate(io.StringIO(text, newline=None), 1):
        lossy = any("\udc80" <= ch <= "\udcff" for ch in line)
        if lossy:
            line = line.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
        for s in a.stage:
            m = STAGE_OK[s].match(ANSI.sub("", line))
            if m:
                stages.add(s)
                stage_lines.append((s, m.group(1)))
        found = [(m.start(), m.group(1)) for m in MARK.finditer(line)]
        if not found:
            others.update(m for m in ANY_MARKER.findall(line) if m not in markers)
            continue
        for at, mark in found:  # a record may follow a progress bar or a carriage return, and text may follow it
            try:
                row, _end = DECODER.raw_decode(line, at + len(mark) + 1)
            except json.JSONDecodeError as e:
                malformed.append("%s:%d: a %s line whose JSON cannot be read (%s)" % (path, n, mark, e))
                continue
            if not isinstance(row, dict):
                malformed.append("%s:%d: a %s line whose JSON is a %s, not an object" % (path, n, mark, type(row).__name__))
                continue
            if lossy:   # a byte that is not UTF-8 would change the record's keys (an arm, a seed) without a word
                malformed.append("%s:%d: a %s line with bytes that are not UTF-8" % (path, n, mark))
                continue
            row["log"] = path
            if mark != "RESULT":
                row["marker"] = mark
            rows.append(row)   # printed below, once re-run units are marked
sys.stderr.write("%d %s lines from %d log(s)\n" % (len(rows), "/".join(markers), len(a.logs)))
for x in malformed[:20]:
    sys.stderr.write("MALFORMED %s\n" % x)
if malformed:
    sys.stderr.write("MALFORMED: %d %s line(s) were not read as records (exit 2): a result there is lost, not checked. Fix what\n"
                     "  prints them (one JSON object per line, in UTF-8), or rerun that unit; the records that could be read are above.\n"
                     % (len(malformed), "/".join(markers)))
if not rows and others:
    sys.stderr.write("No %s line, but the logs hold other record lines: %s. If these are your results, pass --marker %s\n" % (
        "/".join(markers), ", ".join("%d x %s" % (c, m) for m, c in others.most_common(5)), others.most_common(1)[0][0]))
grid = [(k, v.split(",")) for k, v in (e.split("=", 1) for e in a.expect)]
NOT_OUTPUTS = {k for k, _ in grid} | {"log", "marker", "version", "unit", "unit_records", "first", "superseded", "superseded_by",
                                        "superseded_reason"}
IDENTIFIERS = {"seed", "run", "step", "steps", "epoch", "epochs", "id", "idx", "index", "item", "fold", "split", "rank", "gpu",
               "lane", "trial", "rep", "repeat", "shard", "worker", "pid", "port"}


def identifier(name):
    """True for a field that only identifies a record (seed, step, item_id): never an output."""
    return any(part in IDENTIFIERS for part in re.split(r"[^a-z0-9]+", name.lower()))


def dig(row, name):
    for part in name.split("."):
        row = row.get(part) if isinstance(row, dict) else None
    return row


def numbers(obj, prefix=""):
    """(dotted name, value) for every number in a record, nested dicts included; true/false is not a number."""
    for k, v in obj.items():
        if isinstance(v, dict):
            yield from numbers(v, prefix + k + ".")
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and prefix + k not in NOT_OUTPUTS and not identifier(k):
            yield prefix + k, v


def promised_problem(row, o):
    """'' if the promised output o of this line is a finite number; else what it is instead."""
    v = dig(row, o)
    if v is None:
        return "%s is %s" % (o, "absent" if o.split(".")[0] not in row else "null")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "%s is %s, not a number" % (o, "a string (%s)" % json.dumps(v)[:40] if isinstance(v, str) else type(v).__name__)
    if not math.isfinite(v):
        return "%s is %s" % (o, "NaN" if v != v else "infinite")
    return ""


def output_problem(row):
    """'' if this result line carries its outputs; else what is wrong with them, e.g. 'score is NaN'."""
    bad = ["%s is %s" % (k, "NaN" if v != v else "infinite") for k, v in numbers(row) if not math.isfinite(v)]
    if a.output:
        bad += [p for p in (promised_problem(row, o) for o in a.output) if p]
    elif not has_value(row):   # a text prediction and label, or a true/false flag, is a result too
        bad.append("no value besides its keys and identifiers such as seed or step; name its outputs with --output FIELD")
    return ", ".join(dict.fromkeys(bad))


def has_value(obj):
    """True if a field that is not a key or an identifier holds a value (not null, not ''), nested dicts included."""
    return any(has_value(v) if isinstance(v, dict) else v is not None and v != ""
               for k, v in obj.items() if k not in NOT_OUTPUTS and not identifier(k))


def present_problem(row):
    """What is wrong with a value that is there: a NaN or infinite number, or a promised output that is null, a string or
    not finite. A promised output that is absent is not counted here (a loss line printed before the score)."""
    bad = ["%s is %s" % (k, "NaN" if v != v else "infinite") for k, v in numbers(row) if not math.isfinite(v)]
    bad += [p for p in (promised_problem(row, o) for o in a.output) if p and not p.endswith(" is absent")]
    return ", ".join(dict.fromkeys(bad))


def unit_key(row):
    """The declared unit of a record: its --expect keys (or the manifest's), in the declared order."""
    return tuple("\0absent" if row.get(k) is None else str(row.get(k)) for k, _ in grid)   # no key never matches 'None'


def log_order():
    """Each log's place in the job order, from jobs.tsv only (never from file times): the waiter's end line names the
    log ('log <path>') and its job id, whose launch line gives the place. A log no end line names is logs/<name>.log of
    the job <name>, when that name was launched once. None when it cannot be read."""
    place, launched, by_name = {}, {}, collections.defaultdict(list)
    if os.path.exists("jobs.tsv"):
        rows_t = [line.rstrip("\n").split("\t") for line in open("jobs.tsv", errors="replace")]
        for n, c in enumerate(rows_t):
            if len(c) >= 7 and c[6].startswith("launched") and c[2] not in launched:
                launched[c[2]] = n
                by_name[c[1]].append(n)
        for c in rows_t:   # the waiter's field 'log <path>' among the note's '; ' fields, wherever it is
            logs = [f[4:].strip() for f in (c[6].split("; ") if len(c) >= 7 else []) if f.startswith("log ")]
            if logs and c[2] in launched and logs[0] not in ("not saved",) and not logs[0].startswith("none"):
                place[os.path.normpath(logs[0])] = launched[c[2]]
    out = {}
    for path in a.logs:
        base = os.path.basename(path)
        job = base[:-4] if base.endswith(".log") else base
        if os.path.normpath(path) in place:
            out[path] = place[os.path.normpath(path)]
            continue
        rows_n = by_name.get(job) or by_name.get(re.sub(r"-[0-9a-f]{8}$", "", job)) or []
        out[path] = rows_n[0] if len(rows_n) == 1 else None
    return out


# A unit with more than one record (declared units only): every record is kept and counted, labelled with its unit;
# the earliest gets "first": true when the ledger orders them. Only --use-latest '<reason>' marks earlier ones superseded.
place = log_order()
line_no = {id(r): i for i, r in enumerate(rows)}
multi = collections.OrderedDict()
if grid:
    for r in rows:
        if not output_problem(r):   # a line without the outputs (a loss line before the score) is not a record of the unit
            multi.setdefault(unit_key(r), []).append(r)
    multi = collections.OrderedDict((k, rs) for k, rs in multi.items() if len(rs) > 1)


def order_of(r):
    """(the job's place in the ledger, the line's place in its log), or None when the ledger does not say."""
    return None if place.get(r["log"]) is None else (place[r["log"]], line_no[id(r)])


def unit_words(k):
    return " ".join("%s=%s" % (n, "(absent)" if v == "\0absent" else v) for n, v in zip([g for g, _ in grid], k))


if a.use_latest is not None:
    unordered = [unit_words(k) for k, rs in multi.items() if any(order_of(r) is None for r in rs)]
    if not grid:
        why = "no unit is declared: give --expect KEY=V1,V2 (or a manifest) with --use-latest"
    elif not a.use_latest.strip():
        why = "--use-latest needs the reason, in quotes"
    elif unordered:
        why = "jobs.tsv does not say which job came later for %s" % unordered[0]
    else:
        why = ""
    if why:
        print("ERROR: REFUSED, nothing was written: %s. NEXT: run it from the project folder (beside jobs.tsv) with the"
              " declared units, or leave out --use-latest to keep and count every record" % why, flush=True)
        sys.exit(2)
for k, rs in multi.items():
    orders = [order_of(r) for r in rs]
    for r in rs:
        r["unit"], r["unit_records"] = unit_words(k), len(rs)
    if all(o is not None for o in orders):
        first = min(rs, key=order_of)
        first["first"] = True
        if a.use_latest is not None:
            latest = max(rs, key=order_of)
            for r in rs:
                if r is not latest:
                    r["superseded"], r["superseded_by"], r["superseded_reason"] = True, latest["log"], a.use_latest
for r in rows:
    print(json.dumps(r))


for k, rs in multi.items():
    sys.stderr.write("MORE THAN ONE RECORD %s: %s\n" % (unit_words(k), "; ".join(
        "%s from %s%s" % (", ".join("%s=%s" % (o, "%.4g" % r[o] if isinstance(r.get(o), float) else r.get(o)) for o in (a.output or [f for f in r if f not in NOT_OUTPUTS
                                    and isinstance(r.get(f), (int, float)) and not isinstance(r.get(f), bool)
                                    and not identifier(f)][:3])), r["log"], " (first)" if r.get("first") else "")
        for r in rs)))
if multi and a.use_latest is None:
    sys.stderr.write("%d unit(s) have more than one record: all are kept and counted. To use only the latest of each, say so\n"
                     "  with --use-latest '<reason>' (recorded).\n" % len(multi))
elif multi:
    sys.stderr.write("%d unit(s) have more than one record: the latest of each is used, by choice: '%s'. The earlier records are\n"
                     "  kept, marked superseded.\n" % (len(multi), a.use_latest))
if not grid and len(set(a.logs)) > 1:
    sys.stderr.write("Units are not declared, so records of one unit in two logs are not told apart: nothing is marked. To\n"
                     "  declare them: --expect KEY=V1,V2 (repeatable) or --manifest <file>.\n")
rows = [r for r in rows if not r.get("superseded")]   # the checks below count each unit's current record

cells = collections.defaultdict(list)
for r in rows:
    cells[unit_key(r)].append(r)
planned = list(itertools.product(*[vals for _, vals in grid])) if grid else []
outside = sum(len(rs) for c, rs in cells.items() if grid and c not in set(planned))
if outside:   # not an error: a grid may name only the units you check now
    sys.stderr.write("OUTSIDE THE PLAN: %d record(s) belong to no case of the --expect grid (a key absent, or another value); "
                     "they are printed, not counted\n" % outside)
missing = []
for c in planned:
    name = " ".join("%s=%s" % (k, v) for (k, _), v in zip(grid, c))
    why = [output_problem(r) for r in cells.get(c, [])]
    if c not in cells:
        missing.append(c)
        sys.stderr.write("MISSING %s\n" % name)
    elif all(why):
        missing.append(c)
        sys.stderr.write("MISSING %s: its %s line has no finite output (%s)\n" % (name, "/".join(markers), why[-1]))
invalid = []   # result lines with a value that is there but not usable; without a grid also those that lack one
for c in planned:
    for r in cells.get(c, []):
        if present_problem(r):   # an explicit null or NaN beside a good record of the same unit is not hidden by it
            invalid.append(r)
            sys.stderr.write("INVALID a %s line of %s for %s: %s\n" % ("/".join(markers), r["log"], " ".join(
                "%s=%s" % (k, v) for (k, _), v in zip(grid, c)), present_problem(r)))
if grid and invalid:
    sys.stderr.write("%d record(s) of planned units hold an output that is null, a string or not finite (exit 2)\n" % len(invalid))
if not grid:
    for r in rows:
        if output_problem(r) and a.output:
            invalid.append(r)
            sys.stderr.write("INVALID a %s line of %s: %s\n" % ("/".join(markers), r["log"], output_problem(r)))
        elif output_problem(r) and ("is NaN" in output_problem(r) or "is infinite" in output_problem(r)):
            invalid.append(r)
            sys.stderr.write("NOT FINITE a %s line of %s: %s\n" % ("/".join(markers), r["log"], output_problem(r)))
        elif output_problem(r):
            invalid.append(r)
            sys.stderr.write("INVALID a %s line of %s: %s\n" % ("/".join(markers), r["log"], output_problem(r)))
    if a.output and not rows:
        invalid.append(None)
        sys.stderr.write("MISSING: no %s line, so the promised output(s) %s are not there\n" % ("/".join(markers), ", ".join(a.output)))
if grid:
    sys.stderr.write("%d of %d expected results missing\n" % (len(missing), len(planned)))
no_stage = [s for s in a.stage if s not in stages]
for s in no_stage:
    sys.stderr.write("MISSING STAGE %s (no line 'STAGE %s OK'): this stage has not run here\n" % (s, s))
if a.stage_per:
    values = dict(grid).get(a.stage_per)
    if values is None:
        sys.stderr.write("MISSING STAGE: --stage-per %s names no --expect key (the keys: %s)\n" % (a.stage_per, ", ".join(k for k, _ in grid) or "none"))
        no_stage.append(a.stage_per)
    for v in values or []:
        word = re.compile(r"(?<![\w.-])%s(?![\w.-])" % re.escape(v))
        for s in a.stage:
            if s in stages and not any(st == s and word.search(before) for st, before in stage_lines):
                sys.stderr.write("MISSING STAGE %s for %s=%s (no line with %s before 'STAGE %s OK'): this stage ran, but not for "
                                 "this unit\n" % (s, a.stage_per, v, v, s))
                no_stage.append("%s %s" % (s, v))
if a.manifest and not (grid or a.stage or a.output):
    sys.stderr.write("The manifest names no expected results, no outputs and no stages: nothing was checked against it\n")
    sys.exit(2)
if a.stage:
    sys.exit(2 if no_stage or missing or invalid or malformed else 0)
sys.exit(2 if invalid or malformed else 1 if not rows else 2 if missing else 0)
