#!/usr/bin/env python3
"""final_checks.py: a script of the hf-repro-helper skill. It runs on this machine; it reads one commit of your git repository, and calls no service.
It is the hand-in check: one command that runs every check on the hand-in commit, the branch handin that
tools/make_handin.py builds. It reads the tree of that commit and nothing else: not the working folder, not the
history. Its positive result, NO PROBLEM FOUND, says what was checked in this exact commit; it is not a privacy
guarantee.

Usage (from the project root; the order of the hand-in):
  python3 tools/export_trace.py                                   # 1. the trace
  git add <the files of the hand-in, by name> trace decisions.md && git commit     # 2. everything that belongs in it
  python3 tools/make_handin.py                                    # 3. builds the branch handin: one commit, no parent
  python3 tools/final_checks.py                                   # 4. checks that commit
  python3 tools/final_checks.py --privacy-only                    # the privacy scan and the data rule alone, for a hand-in in your user's own format
  python3 tools/final_checks.py --private private/                # no line of a file under private/ may be published
  python3 tools/final_checks.py --no-dry-run "the run needs a GPU from its first step"   # skip the dry run, with the reason
  python3 tools/final_checks.py --me <your user's own address>    # asked of your user, never made up; or --me 'not known'
  python3 tools/final_checks.py --allow author@example.org        # an address that belongs in the hand-in
After any change (a line in the README, decisions.md): commit, then steps 3 and 4 again.
Publish only that commit, only when the result says NO PROBLEM FOUND and your user says so. The output prints one
command with the commit's id in it,  python3 tools/make_handin.py --publish <user>/<space> <id> , which exports exactly
the files of that commit, checks that the Space exists, uploads, downloads the Space again and compares every file's
size and sha256 with the manifest, stopping at the first step that fails. Never upload the working folder. A pass of
the full check writes a receipt for the commit (<the repository's git folder>/handin-receipts/<id>, never in the
working folder), with the version of the tools and what the check was run with (--me, --allow, --private, the dry
run's options); any later run that finds a PROBLEM for the commit, a --privacy-only run included, removes it. The
export works only with it, and --publish runs the full check again before it uploads. A receipt written by hand is
outside what these tools can prevent. (Tested once against a private static Space, 28 Nov 2026; other kinds of
Space are untested.)
What this check cannot see: a log, a result or a figure that was taken out of the hand-in and that nothing in the
README names. The organisers want the full logs of every run: do not remove one to clear a PROBLEM.

It prints one line that starts with PROBLEM for each defect, "not checked: <what>" for what it could not check, and
the result, which names the commit:
  FINAL CHECKS: NO PROBLEM FOUND: <p> check(s) passed, <u> not checked, <k> file(s) not inspected, <w> as written. Commit <id> (branch handin).
  This is not a privacy guarantee: read the cleaned trace and the file list before you make the Space public.        (exit 0)
  FINAL CHECKS: NO PROBLEM FOUND, WITH <n> OPEN CHECK(S) DISCLOSED: <the same counts and commit>, and the same line   (exit 0)
  FINAL CHECKS: PROBLEMS FOUND: do not publish. <n> PROBLEM line(s). <the same counts and commit>                    (exit 1)
<k> counts the files and archive members that no scan could read (images, binary or too large files): each is
listed, with why, in FINAL-CHECKS.md.
Fix each PROBLEM. There are three kinds, and this tool never says that your user agreed to anything:
  firm      the privacy scan, the data rule, a file in trace/ that the export did not write, and the hand-in commit
            itself (missing, stale, more than one commit, not matching HANDIN-MANIFEST.json). Nothing clears them.
  format    the codes LAYOUT, LABELS, VERDICT-LINE, COVERAGE, DRY-RUN, TRACE (your user's own layout, labels or
            verdict wording, the form of the coverage table, no dry run, no trace). The PROBLEM carries
            [format code: LAYOUT]. If your user wants it this way, one line in decisions.md clears it:
                FORMAT: LAYOUT LABELS | <their reason>
            It is printed as "as written, not checked": nothing verifies the line.
  open      every other check: a failed or missing results gate, verified without the method's own run, falsified
            without matched settings, a placeholder, a status word, a missing file, summary, log or script. Such a
            PROBLEM can stay open only if the hand-in says so: the PROBLEM ends with the exact line to put in the
            README's disclosure section,
                Open check at hand-in: <the problem in one sentence> [check <8 characters>]
            With that line in the README of the hand-in commit the check is printed as "open check, disclosed in
            README.md" and counted in the last line. The characters are made from the whole PROBLEM and what it
            found, so another failure needs its own line. Handing in with an open check is your user's decision:
            ask them, and record their answer in decisions.md; this tool does not verify it, the README shows it.
What is not checked is not a pass: say so.

It needs the tools of the paper-reproduction skill in the same tools/ folder (check_coverage.py, which it imports, and
results_gate.py, whose report results/gate.json it reads). Without them it says which skill to install, and checks
nothing else; --privacy-only does not need them.

What it checks (in README.md, lines are counted after the configuration block, --- to ---, that a Space's README
starts with):
  README.md and results/   no placeholder left (TODO, TBD, Pending, PLACEHOLDER); and in the README's first 20 lines
                           no status word in capitals (INCOMPLETE, DRAFT, WIP, NOT READY) that stands as a label
                           (alone at the start of a line, before a colon, after "Status:", inside ** **, [ ] or
                           ( ), or in a run of two or more words in capitals): finish and remove it, or, for work handed in as incomplete, keep it:
                           it is an open check that the README discloses
  README.md                one verdict in its first 6 lines (verified, falsified or inconclusive; supported and
                           contradicted, the paper-reproduction skill's words, are read as verified and falsified);
                           every file it names in backquotes exists
  README.md, three lines   in its first 20 lines, three lines that hold these labels (bold or not), each with your
                           text after the colon:
                               Answer on what we ran: <the answer to the assigned criterion on the data and settings run>
                               Is this the paper's own set-up: <yes or no, and the evidence>
                               What changes the answer: <the other implementation, scorer or control that would>
  the verdict falsified    needs matched settings: refused while coverage.md has a row that is not original (fewer
                           seeds count); an open check otherwise. And it needs its script: a README line (bold or not)
                               Script that shows the problem: <path>
                           whose file is committed.
  the verdict verified     needs the matched intervention: refused while coverage.md answers "no" to "Did the
                           matched intervention run?" or says "not run" for the method's number; an open check
                           otherwise. "not applicable" (a claim about a released end point)
                           passes.
  results/summary.json     valid JSON whose scored rows are complete. Declare its score fields in a top-level list,
                               "scores": ["acc"]
                           Without it, every numeric field is a score except those named like an identifier or a
                           count (seed, run, step, epoch, n, id, index, count, items, size, n_..., ..._id): the
                           output names the fields it took. A scored row is an object with a finite number in a
                           score field. PROBLEM: no scored row; NaN or infinity anywhere; null or NaN beside a
                           score (a field named note, reason, source and the like may be null); a row of a list,
                           or of an object of rows, with no score; a declared score that no row holds; an empty
                           list named rows, results, table, runs, arms or metrics; an arm of results/gate.json
                           (not its own reference rows) that no row names, when another is named; no arm of the
                           summary among the gate's arms (the gate was made on other records).
  the documented command   the command under the README's heading "How to run" (the first one in backquotes or in a
                           code block; without the heading: bash run.sh, or python3 run.py). Every .py or .sh file
                           that it, or a shell script it names, names must be committed. It is then run with
                           DRY_RUN=1 in a fresh clone of the branch handin, in a temporary folder, for at most --dry-run-timeout seconds
                           (default 300): it must exit 0 and print DRY RUN OK. So make it honour DRY_RUN=1:
                           everything up to the first training or evaluation step on a tiny case (environment,
                           imports, paths, data access, arguments), print DRY RUN OK, exit 0. A command whose files
                           never read DRY_RUN is not run at all (it could start the whole experiment), and the lor
                           command is not available inside the dry run: neither can launch a job.
                           --no-dry-run "<reason>" skips it. The dry run stops before training and evaluation, so
                           "the command reproduces the numbers" is always printed as not checked.
  the environment file     at the top of the hand-in: requirements.txt that names a package (pinned, from pip freeze
                           where the experiment ran), uv.lock, environment.yml, a lock file beside pyproject.toml, a
                           Dockerfile, or a job spec that pins its image by digest. A project that uses only Python's
                           standard library says so in requirements.txt, one line with the version it ran on:
                               # stdlib-only: Python 3.12.3
                           (or environment.yml that pins python=3.12.3); its imports are not checked.
  the Space's front matter when README.md starts with a configuration block (--- to ---): it can be read without
                           doubt (as YAML with PyYAML; else sdk: and app_file: as plain lines; a --- block that
                           never closes is a doubt), and the files it needs are in the hand-in: for sdk: docker a
                           Dockerfile at the top; else app_file, or index.html for sdk: static and app.py for
                           gradio and streamlit. An absolute or .. path is never in the hand-in.
  logs/ and trace/         not empty; trace/MANIFEST.json exists (tools/export_trace.py writes it), and
                           trace/EXPORT-STATUS.json says that the last export worked
  decisions.md             exists (it says "none" if your user decided nothing)
  run.sh or run.py         run.sh parses (bash -n), or run.py exists
  results/gate.json        exists (tools/results_gate.py --out results/gate.json), its "status" is "passed" and it
                           holds result rows. A file marked as a try-out's (the set-up self-test of 0.7.15 and 0.7.16), or without the form
                           of the gate tool's report (its fields, a command that calls results_gate.py, a last
                           line that agrees with the status), counts as no gate. This checks the format; it
                           cannot show who wrote the file. For a passed gate its
                           own last line is printed, and, as not checked: a direction that was not declared, arms
                           that are not better than the trivial reference, a trivial reference declared zero.
                           Otherwise: run the next diagnostic. Reporting a problem in the README is not
                           handling it; a hand-in that goes ahead all the same discloses it (above).
  coverage.md              tools/check_coverage.py --readme, on the README's first 6 lines, prints no PROBLEM
  the hand-in commit       the branch handin exists, its commit has no parent (read from the commit itself), holds
                           regular files only, matches its HANDIN-MANIFEST.json file by file (read from git's own
                           listing of the tree, by object id), and was built from the commit the working branch is at, with no
                           tracked file changed since. Otherwise:  python3 tools/make_handin.py
  the scan                 every file of the hand-in commit, for: an e-mail address, a user or organisation
                           identifier, a token or key, a personal folder, or a raw session export; and every file
                           under trace/ for its format, and against trace/MANIFEST.json (a file the export did
                           not write is a PROBLEM, also when there is no manifest); the names of the files
                           and HANDIN-MANIFEST.json too. It opens compressed files and code bundles. It never prints
                           what it found, only a masked form. The kinds are explained in tools/check_trace.py
                           --help. Also: the spending policy, .jobs/policy.json, the set-up's copy of it,
                           tools/.policy-installed.json, and the launcher's holds, .jobs/holds.jsonl, are never in
                           the hand-in (they hold your user's budget and approvals; the launcher reads them from the
                           working folder). --privacy-only runs this and the data rule
                           alone; its last line starts with PRIVACY SCAN:.
  the data rule            as tools/make_handin.py --help describes (one file above 5 MB, or a text log under logs/
                           above 9.5 MB; more than 20 data files,
                           or 10 MB of data files and records, in one top-level folder, results/, logs/, trace/
                           and figures included). It goes by size and by file name, not by where a file came
                           from: it is a prompt to look, and a file it does not name may still be an input.
                           The allowance, for your run's own outputs, in .final-checks-allow (a file line covers
                           that file only; a folder line ends with /):
                               handin-include: <path or folder/>  # what it is and why it is here
  private text             --private FOLDER (repeatable), and every folder named in the file .final-checks-private
                           (one per line): a line of 40 characters or more from a file under such a folder that
                           appears in any scanned file is a PROBLEM of the kind private-text.

E-mail addresses that are not a problem: your own (--me, repeatable; else git config user.email); addresses on
reserved test domains (example.com, .test and the like), which are counted in one line; and addresses that belong
in the hand-in (the paper's authors in a citation), allowed one by one with
--allow <address or @domain> or a line in the file .final-checks-allow:
    <address or @domain>  # reason
No line for a path or a folder allows a finding of the scan: fix the file, or take it out of the hand-in. One line
names a file under trace/ that the export did not write and that is meant to be published (a note for the reader);
the file is scanned like any other:
    trace/<file>  # what it is
Every allowed entry is printed with its reason: each exception is a decision on the record. Commit that file.
Binary files and files above 50 MB outside trace/ are not scanned, and are listed.
Exit codes: 0 no PROBLEM; 1 at least one PROBLEM; 2 wrong usage.
"""
import argparse
import collections
import contextlib
import glob
import gzip
import hashlib
import io
import json
import os
import math
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zlib

sys.dont_write_bytecode = True  # leave no __pycache__ in the project: it would be an uncommitted change
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import check_coverage  # noqa: E402  (a tool of the paper-reproduction skill, installed into the same tools/ folder)
except ImportError:
    check_coverage = None
import check_trace as ct  # noqa: E402  (this skill's own, from the same folder)

PLACEHOLDER = re.compile(r"TODO|TBD|Pending|PLACEHOLDER")
VERDICT = re.compile(r"(?i)verdict[^:\n]*: *\**(verified|falsified|inconclusive|supported|contradicted)")
# The hackathon's labels are the paper-reproduction skill's verdicts under other names: its tools write supported and
# contradicted; this tool reads both sets and speaks in the hackathon's labels.
LABEL = {"supported": "verified", "contradicted": "falsified"}
NEEDS = (("check_coverage.py", "paper-reproduction"), ("results_gate.py", "paper-reproduction"))
NAMED_FILE = re.compile(r"`([^` ]+\.(?:py|sh|json|jsonl|log|csv|png|txt))`")
SCRIPT_LINE = re.compile(r"(?im)^[\s>*_-]*Script that shows the problem\s*[*_]*\s*:[\s*_`]*([^\s`*]+)")
LABELS = ("Answer on what we ran:", "Is this the paper's own set-up:", "What changes the answer:")
HOW_TO_RUN = re.compile(r"(?im)^#{1,6}[ \t]*how to run\b.*$")
NOT_A_NUMBER = {"nan", "inf", "-inf", "+inf", "infinity", "-infinity", "null", "none"}
TEXT_KEYS = {"note", "notes", "comment", "comments", "reason", "why", "source", "url", "commit", "description", "error"}
TABLE_KEYS = {"rows", "results", "table", "scores", "runs", "arms", "metrics"}
NOT_A_SCORE = re.compile(r"(?i)^(?:seeds?|runs?|steps?|epochs?|n|k|id|idx|index|rank|count|items|size|total|num|trials?|folds?|shard|gpus?)$"
                         r"|^(?:n|num|number)_|_(?:ids?|idx|index|count|n)$")
LIST = "hf spaces list <user>/<space> -R -q | python3 tools/make_handin.py --compare-list -"
PUBLISH = """  Publish this commit and nothing else, and only when your user has said to publish (the decision is theirs; so are
  the login, hf auth login, done by them, privately, and the creation of the Space). One command does the whole
  route and stops at the first step that fails: the export of this commit, a check that the Space exists and that
  the README does not change its SDK, the upload, and a download of the Space that is compared with the manifest
  file by file:
    python3 tools/make_handin.py --publish <user>/<space> %(sha)s
  Upload to a private Space, read it there, then your user makes it public.
  Only its last line  PUBLISHED AND READ BACK: FOLDER MATCHES ...  shows that the hand-in arrived. If it stops, report
  what it says: never upload the working folder, a clone or an older export instead. (Tested once against a
  private static Space, 28 Nov 2026; other kinds of Space are untested.)"""
REBUILD = "commit what belongs in the hand-in, then build it again:  python3 tools/make_handin.py"
FORMAT_HINT = (" [format code: %s] If your user wants it this way, write in decisions.md:  FORMAT: %s | <their reason>  "
               "(it is then printed as written, not checked)")
OPEN_HINT = (" To hand in with this check open (your user's decision; this tool does not verify it, the README shows it), put this "
             "line in the README's disclosure section (alone on a line under a heading that holds the word Disclosure; not in a comment "
             "or a code block, with nothing added), commit, build the hand-in again and run this again:  %s")
CODES = {"README.md": "LAYOUT", "no placeholder": "PLACEHOLDER", "no status word": "STATUS-WORD", "one verdict": "VERDICT-LINE",
         "the files the README names": "FILES", "the three labelled lines": "LABELS", "results/summary.json": "SUMMARY",
         "logs/": "LOGS", "trace/": "TRACE", "decisions.md": "DECISIONS", "run.sh or run.py": "RUN-SCRIPT",
         "the results gate": "GATE", "every arm of the gate in the summary": "GATE-ARMS", "coverage.md": "COVERAGE",
         "falsified: matched settings": "VERDICT-FALSIFIED", "falsified: the script that shows the problem": "FALSIFIED-SCRIPT",
         "verified: the matched intervention": "VERDICT-VERIFIED", "the dry run": "DRY-RUN",
         "the scripts the command names": "SCRIPTS", "the verdict's evidence": "VERDICT-EVIDENCE",
         "the environment file": "ENVIRONMENT", "the disclosure section": "DISCLOSURE"}  # one code per kind of check that is not firm
# The format codes: a line FORMAT: <CODE> | <reason> in decisions.md clears them, as written. Every other code is an open check.
FORMAT_CODES = ("LAYOUT", "LABELS", "VERDICT-LINE", "COVERAGE", "DRY-RUN", "TRACE")
ENV_FILES = ("requirements.txt", "uv.lock", "Dockerfile", "environment.yml", "environment.yaml", "pyproject.toml", "poetry.lock", "Pipfile.lock")
DISCLOSURE_LINES = ("Agent and model: <...>.", "Help from my user: <each line of decisions.md, quoted from it; \"none\" only if it is empty>.",
                    "Other reproductions consulted: <none | which>.")
_WORD = r"(INCOMPLETE|DRAFT|WIP|NOT READY)"   # a status word counts where it stands as a label, not inside a sentence
STATUS_WORD = re.compile(r"^[\s#>*_|\-]*%s\s*(?:$|[:.!\u2013\u2014-])|(?i:status)[\s*_]*[:\u2013-][\s*_\[(]*%s\b|(?:\*\*|__|\[|\()\s*%s\s*(?:\*\*|__|\]|\))|\b%s\s*:"
                         % (_WORD, _WORD, _WORD, _WORD))
DATA_TYPES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp",                                      # images
              ".npy", ".npz", ".pt", ".pth", ".bin", ".safetensors", ".ckpt", ".h5", ".hdf5", ".pkl", ".pickle",    # arrays, weights
              ".parquet", ".arrow", ".feather", ".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".zst",        # tables, archives
              ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".mp4", ".avi", ".mov", ".mkv", ".webm"}                       # audio, video
COMPRESSED_TEXT = re.compile(r"(?i)\.(?:log|json|jsonl|txt|csv|tsv|md)\.gz$")  # a run's own compressed logs and records are not data
BY_SIZE = re.compile(r"(?i)\.(?:jsonl|csv|tsv)(?:\.gz)?$")  # tables and records: they count towards the size, not towards the number
DATA_FILES, DATA_BYTES, FILE_BYTES = 20, 10 * 1024 * 1024, 5 * 1024 * 1024
HANDIN, HANDIN_MANIFEST = "handin", "HANDIN-MANIFEST.json"
# A project's agent configuration (project skills, which Lor reads from .agents/skills/) is not part of a hand-in:
# make_handin.py leaves these folders out of the hand-in commit, and so out of the export and of every scan of it.
AGENT_CONFIG = (".agents/",)
# A text log under logs/ is wanted whole, so it may be larger: up to just under the 10 MiB above which the Hub refuses a
# plain file (it asks for its large-file storage there).
TEXT_LOG, LOG_BYTES = re.compile(r"(?i)^logs/.*\.(?:log|txt|out|err)(?:\.gz)?$"), 9500000
body_lines = check_coverage.body_lines if check_coverage else None


class Checks:
    """What each check found. A check passes when it leaves no PROBLEM, nothing cleared as written and nothing unchecked."""

    def __init__(self):
        self.names, self.found, self.firm, self.cleared, self.unchecked = [], {}, {}, {}, {}
        self.accepted = []  # the lines about what a FORMAT: line cleared, and about open checks that the README discloses
        self.said = []      # other lines to print: what a check read
        self.advice = []    # open checks of the checks that read free text: printed and listed in the summary, never a PROBLEM
        self.items, self.short, self.open = {}, {}, 0  # per PROBLEM text: its items, its one sentence; the open checks disclosed
        self.opened = set()  # the checks with an open check disclosed: not counted as passed
        self.not_inspected = []  # (path, why) of each file or archive member that no scan could read: counted apart, listed

    def ran(self, name):
        if name not in self.names:
            self.names.append(name)

    def problem(self, name, text, firm=False, items=(), short=""):
        """A PROBLEM of the check. firm: nothing clears it. items: what it found, one by one. short: the problem in one
        sentence, for the disclosure line (default: its first sentence)."""
        self.ran(name)
        (self.firm if firm else self.found).setdefault(name, []).append(text)
        self.items[text], self.short[text] = list(items), short

    def not_checked(self, name, what):
        self.ran(name)
        self.unchecked.setdefault(name, []).append(what)

    def disclosure(self, name, text):
        """The line that discloses this open check in the README: the problem in one sentence, and a mark made from the
        whole PROBLEM and its items, so that another failure of the same check needs its own line."""
        first = text.split("\n")[0]
        short = self.short.get(text) or re.split(r"\. |: (?=(?:run|write|replace|fix|commit|add|make|remove|finish|copy|export|no|if)\b)", first)[0]
        mark = hashlib.sha256("\n".join([name, text] + self.items.get(text, [])).encode()).hexdigest()[:8]
        return "Open check at hand-in: %s [check %s]" % (" ".join(short.split())[:300].rstrip(" .:;"), mark)

    def settle(self, readme):
        """Clear what may be cleared: a PROBLEM of a format code by a line FORMAT: <CODE> | <reason> of decisions.md (as
        written: nothing checks it); any other PROBLEM that is not firm by its disclosure line in the README."""
        formats = {}
        for line in decided("FORMAT:"):
            codes, _bar, reason = line.split(":", 1)[1].partition("|")
            for code in re.findall(r"[A-Z][A-Z-]+", codes):
                if code in FORMAT_CODES and reason.strip():
                    formats.setdefault(code, line)
                else:
                    self.said.append("not used: %s  (%s)" % (line[:200], "a FORMAT: line needs a reason after |" if code in FORMAT_CODES else
                                                              "a FORMAT: line clears only the format codes (%s), not %s" % (", ".join(FORMAT_CODES), code)))
        disclosed, used = disclosures(readme or ""), set()
        for name in self.names:
            code = CODES.get(name, "")
            for text in list(self.found.get(name, [])):
                first = text.split("\n")[0]
                if code in FORMAT_CODES:
                    if code not in formats:
                        continue
                    label = "as written, not checked [decisions.md: %s]" % formats[code][:300]
                else:
                    want = squeeze(self.disclosure(name, text))
                    if want not in disclosed:
                        continue
                    used.add(want)
                    label, self.open = "open check, disclosed in README.md", self.open + 1
                    self.opened.add(name)
                self.found[name].remove(text)
                self.cleared[name] = self.cleared.get(name, 0) + (code in FORMAT_CODES)
                self.accepted.append("%s: %s" % (label, first[:300]))
                self.accepted += ["  with it: %s" % x[:300] for x in self.items.get(text, [])]
        stale = [x for x in disclosed if x not in used]
        if stale:
            self.said.append("note: README.md holds %d line(s) \"Open check at hand-in:\" that match no open check of this run: remove "
                             "them, or replace them by the lines printed here" % len(stale))

    def lines(self):
        out = []
        for name in self.names:
            for text in self.found.get(name, []):
                first, nl, rest = text.partition("\n")
                code = CODES[name]
                hint = FORMAT_HINT % (code, code) if code in FORMAT_CODES else OPEN_HINT % self.disclosure(name, text)
                out.append("PROBLEM %s%s%s%s" % (first, hint, nl, rest))
            out += ["PROBLEM " + text for text in self.firm.get(name, [])]
        return out

    def counts(self):
        """(checks passed, cleared as written by a FORMAT: line, not checked): each check is counted once, by the worst of its lines."""
        bad = {n for n in self.names if self.found.get(n) or self.firm.get(n)}
        unchecked = {n for n in self.names if n in self.unchecked} - bad
        written = {n for n in self.names if self.cleared.get(n)} - bad - unchecked
        return len(self.names) - len(bad | unchecked | written | self.opened), len(written), len(unchecked)


def squeeze(text):
    """A line as it is compared: lower case, single spaces, no backquotes, stars or list marks."""
    return " ".join(re.sub(r"[`*>]|^\s*[-+]\s+", "", text.split("\n")[0]).lower().split())


def disclosures(readme):
    """The lines "Open check at hand-in: ..." that a reader of the README sees in its disclosure section: whole lines
    (a list mark, bold or a quote mark around the line is fine) under a heading that holds the word Disclosure, not in
    an HTML comment, not in a code block (fenced with any character and length, or indented by four spaces or a tab).
    As a set of squeezed lines."""
    text = re.sub(r"<!--.*?(?:-->|\Z)", "", "\n".join(body_lines(readme)), flags=re.S)
    out, inside, level, fence = set(), False, 0, ""
    for line in text.splitlines():
        line = re.sub(r"^ {0,3}(?:> ?)+", "", line)  # a quoted block is read as its content: code quoted is still code
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:  # inside a fenced block: it closes with the same character, at least as many of them, and nothing after
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""
            continue
        if m:
            fence = m.group(1)
            continue
        if re.match(r"(?: {4}|\t)", line):
            continue  # an indented block is code (or a continuation line): not a line of prose of its own
        m = re.match(r"\s{0,3}(#{1,6})\s+(.*)", line)
        if m:
            if "disclos" in m.group(2).lower():
                inside, level = True, len(m.group(1))
            elif len(m.group(1)) <= level:
                inside = False
            continue
        clean = re.sub(r"^\s*(?:>\s*)*(?:[-*+]\s+|\d+[.)]\s+)?", "", line).strip().strip("*_").strip()
        if inside and clean.lower().startswith("open check at hand-in:"):
            out.add(squeeze(clean))
    return out


CLAIM_WORDS = {"on", "of", "for", "about", "the", "this", "our", "paper", "papers", "paper's", "central", "main", "assigned", "final",
               "overall", "primary", "headline", "claim", "claims", "verdict", "is", "as", "a", "whole", "hand-in", "submission"}
VERDICT_LINE = re.compile(r"(?i)^(?:(?:the|our|final|overall|main|headline)\s+)*verdict\b([^:\n]*):\s*(verified|falsified|inconclusive|supported|contradicted)\b")  # hf-repro-helper: and the synonyms


VERDICT_LABEL = re.compile(r"(?i)^(?:(?:the|our|final|overall|main|headline)\s+)*verdict\b([^:\n]*):?$")


def contradictions(readme, headline):
    """The statements in the README that give a verdict on the paper's claim other than the headline's:
    [(line number, word)]. Every line outside code blocks and comments is read, each cell of a table row too, after
    quotation marks are made straight and emphasis, list and quote marks are taken off. A statement is 'Verdict
    <label>: <word>' (also 'Final verdict', 'Overall verdict'). It is about the claim UNLESS its label names another
    subject in words: a label is another subject when it holds a word that is not one of CLAIM_WORDS ('released code',
    'the method as printed', a result's name). No label, 'on the paper's claim', '(assigned)', 'on the claim': the claim.
    In a table row the label may stand in one cell and the word at the start of the next ('| Verdict | falsified |')."""
    out, fence = [], ""
    text = re.sub(r"<!--.*?(?:-->|\Z)", lambda m: "\n" * m.group(0).count("\n"), "\n".join(body_lines(readme)), flags=re.S)
    for n, line in enumerate(text.splitlines(), 1):
        line = re.sub(r"^ {0,3}(?:> ?)+", "", line)
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""
            continue
        if m:
            fence = m.group(1)
            continue
        if re.match(r"(?: {4}|\t)", line):
            continue
        plain = re.sub(r"[*_`]", "", line.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"'}))
        cells = [re.sub(r"^[\s#>]*(?:[-+]\s+|\d+[.)]\s+)?", "", c).strip() for c in plain.split("|")]
        stated = [(v.group(1), v.group(2)) for v in (VERDICT_LINE.match(c) for c in cells) if v]
        for label, value in zip(cells, cells[1:]):  # a table row: the label in one cell, the word at the start of the next
            a, b = VERDICT_LABEL.match(label), re.match(r"(?i)(verified|falsified|inconclusive|supported|contradicted)\b", value)
            if a and b:
                stated.append((a.group(1), b.group(1)))
        # hf-repro-helper 0.7.4 (adaptation layer): the paper-reproduction skill's words are read as the labels they stand for.
        for label, word in ((label, LABEL.get(word.lower(), word.lower())) for label, word in stated):
            if word != headline and all(w in CLAIM_WORDS for w in re.findall(r"[a-z][a-z'-]*", label.lower())):
                out.append((n, word.lower()))
    return out


def decided(tag):
    """The lines of decisions.md that start with tag (FORMAT:) and say something after it."""
    if not os.path.isfile("decisions.md"):
        return []
    return [re.sub(r"^\s*(?:[-*]\s+)?", "", x).strip() for x in open("decisions.md", errors="replace")
            if re.match(r"\s*(?:[-*]\s+)?%s\s*\S" % re.escape(tag), x)]


def committed(path):
    """'blob' or 'tree' if the hand-in commit holds the path (the checks run in a copy of its tree), else ''."""
    path = os.path.normpath(path)
    if os.path.isabs(path) or path == ".." or path.startswith(".." + os.sep):  # outside the copy of the tree: not in the commit
        return ""
    return "blob" if os.path.isfile(path) else "tree" if os.path.isdir(path) else ""


def pyproject_pinned():
    """True when pyproject.toml lists its dependencies ([project] dependencies), each pinned with ==; False when it
    cannot be read (no tomllib before Python 3.11) or does not."""
    try:
        import tomllib
        deps = tomllib.load(open("pyproject.toml", "rb")).get("project", {}).get("dependencies")
    except Exception:  # noqa: BLE001  (no tomllib, or not valid TOML: not shown pinned)
        return False
    return isinstance(deps, list) and bool(deps) and all(isinstance(d, str) and "==" in d for d in deps)


def three_lines(readme):
    """The labels of LABELS that have no filled line in the README's first 20 lines."""
    head, lacking = body_lines(readme)[:20], []
    for label in LABELS:
        rx = re.compile(re.escape(label[:-1]).replace("'", "['\u2019]") + r"\s*:([^\n]*)", re.I)
        said = [m.group(1).strip(" *_`") for m in (rx.search(line) for line in head) if m]
        if not any(x and not re.fullmatch(r"<[^>]*>|\.\.\.|TODO|TBD", x) for x in said):
            lacking.append(label)
    return lacking


def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def no_number(v):
    """True for what stands where a number is missing: NaN, infinity, null, or one of those as a word."""
    return v is None or (isinstance(v, float) and not math.isfinite(v)) or (isinstance(v, str) and v.strip().lower() in NOT_A_NUMBER)


def declared_scores(summary):
    """The score fields that the summary declares in a top-level list "scores": ["acc", ...], lower case; else None."""
    got = summary.get("scores") if isinstance(summary, dict) else None
    return {x.strip().lower() for x in got} if isinstance(got, list) and got and all(isinstance(x, str) for x in got) else None


def summary_problems(obj, where="", scores=None, used=None):
    """(number of scored rows, places where a score is missing) in a parsed results/summary.json. A scored row is an
    object that holds a finite number, or a list of finite numbers, in a score field: one of scores (the declared
    names) or, with scores None, any field not named like an identifier or a count. used collects the fields taken."""
    at = lambda k: "%s.%s" % (where, k) if where else str(k)  # noqa: E731
    used = set() if used is None else used
    if isinstance(obj, list):
        rows, bad = 0, []
        for i, v in enumerate(obj):
            n, b = summary_problems(v, "%s[%d]" % (where, i), scores, used)
            rows, bad = rows + n, bad + b
            if isinstance(v, dict) and not n and not b:
                bad.append("%s[%d] (a row with no score)" % (where, i))
            elif not isinstance(v, (dict, list)) and no_number(v):
                bad.append("%s[%d]" % (where, i))
        return rows, bad
    if not isinstance(obj, dict):
        return 0, []
    is_score = lambda k: str(k).lower() in scores if scores is not None else not NOT_A_SCORE.search(str(k))  # noqa: E731
    scored = [k for k, v in obj.items() if is_score(k) and (finite(v) or (isinstance(v, list) and v and all(finite(x) for x in v)))]
    used.update(str(k) for k in scored)
    rows, bad = (1 if scored else 0), []
    if scored and scores is not None:  # a declared score that a row holds is a number (rows may hold different scores)
        have = {str(k).lower(): k for k in obj}
        bad += ["%s (not a number or a list of numbers)" % at(have[x]) for x in sorted(scores & set(have)) if have[x] not in scored
                and (isinstance(obj[have[x]], (dict, list)) or not no_number(obj[have[x]]))]  # NaN, null: named below
    table = bool(obj) and all(isinstance(v, dict) for v in obj.values())  # an object of rows, keyed by name
    for k, v in obj.items():
        if isinstance(v, (dict, list)):
            if not v and str(k).lower() in TABLE_KEYS:
                bad.append("%s (an empty table)" % at(k))
            n, b = summary_problems(v, at(k), scores, used)
            rows, bad = rows + n, bad + b
            if table and not n and not b:
                bad.append("%s (a row with no score)" % at(k))
        elif (isinstance(v, float) and not math.isfinite(v)) or (no_number(v) and (is_score(k) if scores is not None else scored and str(k).lower() not in TEXT_KEYS)):
            bad.append(at(k))
    if not where and scores is not None:
        bad += ["scores: %s (declared, and no row holds it)" % x for x in sorted(scores - {u.lower() for u in used})]
    return rows, bad


def labelled_arms(obj, fields=("arm",)):
    """The values of every explicit arm label in a parsed summary (a field named "arm", or the field the gate grouped by),
    lower case. No arm is inferred from a section name, a key or a group."""
    out = set()
    if isinstance(obj, dict):
        for f in fields:
            arm = obj.get(f)
            if isinstance(arm, (str, int)) and not isinstance(arm, bool) and str(arm).strip():
                out.add(str(arm).strip().lower())
        for v in obj.values():
            out |= labelled_arms(v, fields)
    elif isinstance(obj, list):
        for v in obj:
            out |= labelled_arms(v, fields)
    return out


def gate_by(gate):
    """The field that results/gate.json grouped its arms by: the --by of the command it records (default: arm)."""
    words = shell_words(str(gate.get("command", "")), "") if isinstance(gate, dict) else []
    for i, w in enumerate(words):
        if w == "--by" and i + 1 < len(words):
            return words[i + 1]
        if w.startswith("--by="):
            return w[len("--by="):]
    return "arm"


CLONE_VALUE_OPTS = {"--depth", "--branch", "-b", "--origin", "-o", "--reference", "--separate-git-dir", "-c", "--config",
                    "--jobs", "-j", "--template", "--shallow-since", "--shallow-exclude", "-u", "--upload-pack"}


def clone_target(words):
    """The folder that 'git clone [options] <url> [folder]' makes: options and their values are skipped, whatever
    their order (--depth 1, -b main, --filter=blob:none, --single-branch, -q ...). '' when no URL is given."""
    rest, skip = [], False
    for w in words[2:]:
        if skip:
            skip = False
            continue
        if w in CLONE_VALUE_OPTS:
            skip = True
            continue
        if w.startswith("-"):
            continue
        rest.append(w)
    if not rest:
        return ""
    return rest[1] if len(rest) > 1 else re.sub(r"\.git$", "", rest[0].rstrip("/").split("/")[-1])


def unquoted(line):
    """A command line without its quoted strings: a name inside a message or an existence test is not a needed input."""
    line = re.sub(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'", " ", line)
    return re.sub(r"(?:\[\[?|\btest)\s+!?\s*-[efxsrdLh]\s+\S+", " ", line)  # an existence test names a file it does not need


def shell_words(part, strip):
    """A command's words as the shell splits them (a quoted name with spaces is one word), each stripped of the
    characters in strip; the plain split when the line is not one the shell would parse (an open quote)."""
    try:
        return [w.strip(strip) for w in shlex.split(part, comments=False)]
    except ValueError:
        return [w.strip(strip) for w in part.split()]


def fetched_paths(text, folder=""):
    """The files and folders that a script's lines clone or download (git clone's target, or the file or folder after
    -o, -O, -P, --output or --local-dir of curl, wget or hf download), as normalised paths."""
    made = set()
    for line in text.splitlines():
        for part in re.split(r"&&|\|\||;|\|", line.split(" #")[0]):
            words = shell_words(part, "\"'")
            if words[:2] == ["git", "clone"]:
                if clone_target(words):
                    made.add(os.path.normpath(os.path.join(folder, clone_target(words))))
            elif words and words[0] == "tar" and "-C" in words[:-1]:
                made.add(os.path.normpath(os.path.join(folder, words[words.index("-C") + 1])))
            elif words and words[0] in ("curl", "wget", "hf", "huggingface-cli"):
                for k, w in enumerate(words[:-1]):
                    if w in ("-o", "-O", "-P", "--output", "--output-document", "--local-dir", "--directory-prefix"):
                        made.add(os.path.normpath(os.path.join(folder, words[k + 1])))
    return made


def named_scripts(cmd):
    """The .py and .sh files that the command, or a committed shell script it names, names: (missing in the last
    commit, not checked because their folder is not committed either), each as 'name (named in where)'."""
    missing, unknown, seen, todo = [], [], set(), [("the documented command", cmd, "", 0)]
    while todo:
        where, text, folder, depth = todo.pop(0)
        made = fetched_paths(text, folder)  # what the script clones or downloads is not the hand-in's to hold
        for line in text.splitlines():
            for w in re.split(r"[\s;&|()<>=\"']+", unquoted(line.split(" #")[0]) if not line.lstrip().startswith("#") else ""):
                if not re.search(r"\.(?:py|sh)$", w) or re.search(r"[$*{}~]|://|^/|^-", w) or (where, w) in seen:
                    continue
                seen.add((where, w))
                path = next((x for x in (w, os.path.join(folder, w)) if committed(x) == "blob"), None)
                if path is None and any(os.path.normpath(x) == m or os.path.normpath(x).startswith(m + os.sep)
                                        for x in (w, os.path.join(folder, w)) for m in made):
                    continue
                if path is None:
                    known = os.path.dirname(os.path.normpath(w)) in ("", ".") or committed(os.path.dirname(w)) == "tree"
                    (missing if known else unknown).append("%s (named in %s)" % (w, where))
                elif path.endswith(".sh") and depth < 3:
                    body = open(os.path.normpath(path), errors="replace").read()
                    todo.append((path, body, os.path.dirname(path), depth + 1))
    return missing, unknown


def run_command(readme):
    """The command under the README's heading "How to run": the first in backquotes or in a code block. None if none."""
    m = HOW_TO_RUN.search(readme or "")
    if not m:
        return None
    rest = readme[m.end():]
    nxt = re.search(r"(?m)^#{1,6}[ \t]+\S", rest)
    section = rest[:nxt.start()] if nxt else rest
    block = re.search(r"(?ms)^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", section)
    span = re.search(r"(?<!`)`([^`\n]+)`(?!`)", section)
    if block and (not span or block.start() < span.start()):
        for line in block.group(1).splitlines():
            line = re.sub(r"^\$\s+", "", line.strip())
            if line and not line.startswith("#"):
                return line
    return span.group(1).strip() if span else None


def package_lines(path):
    """The lines of a requirements file that name a package (not blank, not a comment)."""
    try:
        return [x.strip() for x in open(path, errors="replace") if x.strip() and not x.strip().startswith("#")]
    except OSError:
        return []


SPACE_BLOCK = re.compile(r"\A\ufeff?---[ \t]*\r?\n(.*?)^---[ \t]*\r?$", re.S | re.M)  # the configuration block a Space's README starts with


SDK_PAGE = {"static": "index.html", "gradio": "app.py", "streamlit": "app.py"}  # the app file the Hub uses when none is named


def space_files_needed(config):
    """[(path, how the front matter asks for it)]: the files a Space of this configuration needs in the hand-in. For
    sdk: docker, a Dockerfile at the top, which the Hub builds the Space from (app_file is not used there); else its
    app_file if it names one, else the SDK's own (index.html for static, app.py for gradio and streamlit)."""
    sdk, app = config.get("sdk"), config.get("app_file")
    if sdk == "docker":
        return [("Dockerfile", "declares sdk: docker (which the Hub builds from a Dockerfile at the top)")]
    if app:
        return [(app, "names app_file: %s" % app)]
    if sdk in SDK_PAGE:
        return [(SDK_PAGE[sdk], "declares sdk: %s (whose %s is %s)" % (sdk, "page" if sdk == "static" else "app file", SDK_PAGE[sdk]))]
    return []


def space_config(text):
    """The configuration block that a Space's README.md starts with (--- to ---), which sets the Space's SDK and app
    file: ({"sdk": ..., "app_file": ...} with the keys it declares, lower-case SDK; {} without a block), or (None, why)
    when it cannot be read without doubt. With PyYAML, the block is read as YAML (as the Hub reads it); without it,
    sdk: and app_file: must each be one plain line at the left margin of the block (a key inside a multi-line
    value, or twice, is a doubt). The caller refuses on None: a guess could change the kind of Space."""
    m = SPACE_BLOCK.match(text or "")
    if not m:
        if re.match(r"\A\ufeff?---[ \t]*\r?$", text or "", re.M):  # an opening --- line, and no closing one
            return None, "the block has no closing --- line"
        return {}, ""
    try:
        import yaml  # optional: where this Python has PyYAML
    except ImportError:
        yaml = None
    if yaml is not None:
        try:
            meta = yaml.safe_load(m.group(1))
        except yaml.YAMLError as e:
            return None, "it is not valid YAML (%s)" % " ".join(str(e).split())[:160]
        meta = {} if meta is None else meta
        if not isinstance(meta, dict):
            return None, "it is not a list of key: value lines"
        got = {k: meta.get(k) for k in ("sdk", "app_file") if meta.get(k) is not None}
    else:
        got = {}
        for key in ("sdk", "app_file"):
            lines = [x for x in m.group(1).splitlines() if re.match(r"[ \t]*%s[ \t]*:" % key, x)]
            if len(lines) > 1 or (lines and lines[0][:1] in " \t"):
                return None, "%s: is there %s (PyYAML is not installed to read it as the Hub does)" % (
                    key, "more than once" if len(lines) > 1 else "indented, inside another value")
            if lines:
                v = re.sub(r"(?:^|[ \t])#.*$", "", lines[0].split(":", 1)[1]).strip()
                if v[:1] in "|>[{&*!":
                    return None, "%s: has a value that is not a plain word (PyYAML is not installed to read it as the Hub does)" % key
                v = v[1:-1] if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'" else v
                if v:
                    got[key] = v
    for key, v in got.items():
        if not isinstance(v, str) or not v.strip():
            return None, "%s: is not a plain name (%r)" % (key, v)
    if "sdk" in got:
        got["sdk"] = got["sdk"].strip().lower()
    if "app_file" in got:
        got["app_file"] = got["app_file"].strip()
    return got, ""


STDLIB_ONLY = re.compile(r"(?im)^[ \t]*#[ \t]*stdlib[- _]only[ \t]*:[ \t]*python[ \t]*(?:==?[ \t]*)?v?(\d+\.\d+(?:\.\d+)?)\b")
STDLIB_LINE = "# stdlib-only: Python 3.12.3"  # the form of the declaration, with the version the experiment ran on


def stdlib_only():
    """(file, Python version) when a requirements file at the top of the hand-in names no package and declares, in one
    comment line, that the project uses only Python's standard library, on that version:  # stdlib-only: Python 3.12.3
    None otherwise."""
    for x in sorted(os.listdir(".")):
        if re.fullmatch(r"requirements[\w.-]*\.txt", x) and os.path.isfile(x) and not package_lines(x):
            m = STDLIB_ONLY.search(open(x, errors="replace").read())
            if m:
                return x, m.group(1)
    return None


def pinned_image():
    """A committed job spec (a .json file at the top or one folder down, not under tools/) whose image is pinned by
    digest: a key "image" or "imageDigest", at any depth, whose value ends in @sha256:<64 hex digits>."""
    def pinned(obj):
        if isinstance(obj, dict):
            return any((k in ("image", "imageDigest") and isinstance(v, str) and re.search(r"@sha256:[0-9a-f]{64}$", v.strip()))
                       or pinned(v) for k, v in obj.items())
        return isinstance(obj, list) and any(pinned(x) for x in obj)
    for path in glob.glob("*.json") + glob.glob("*/*.json"):
        if path.startswith("tools" + os.sep):
            continue
        try:
            if os.path.getsize(path) < 1 << 20 and pinned(json.load(open(path, errors="replace"))):
                return path
        except (OSError, ValueError, RecursionError):
            pass
    return None


def disclosure_section(readme):
    """The text under the README's headings that hold the word Disclosure, each up to the next heading."""
    out, inside = [], False
    for line in (body_lines(readme) if body_lines else readme.splitlines()):
        if re.match(r"^#{1,6}\s", line):
            inside = "disclos" in line.lower()
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def quoted_user(section):
    """Text in quotation marks, of four words or more, on the disclosure's lines about the user ("Help from my user",
    "my user said" and the like): what the README says the user said."""
    found = []
    for line in section.splitlines():
        if re.search(r"(?i)\buser\b", line):
            found += [q.strip() for q in re.findall(r"[\"\u201c]([^\"\u201c\u201d]{12,})[\"\u201d]", line) if len(q.split()) >= 4]
    return found


def dry_run_lines(script):
    """The two lines that make a script honour DRY_RUN=1, for its language, as one sentence of a PROBLEM."""
    if script.endswith(".py"):
        return ("For example, near the top of %s, after its imports and argument parsing:  if os.environ.get(\"DRY_RUN\") == \"1\":  "
                "and under it  <the first step on a tiny case>; print(\"DRY RUN OK\"); sys.exit(0)" % script)
    return ("For example, in %s after its set-up lines:  if [ \"${DRY_RUN:-}\" = 1 ]; then <the first step on a tiny case>; "
            "echo \"DRY RUN OK\"; exit 0; fi" % script)


RUNNERS = {"bash", "sh", "source", ".", "python", "python3", "pypy3"}
OUT_FLAGS = {">", ">>", "-o", "-O", "-P", "--out", "--output", "--output-dir", "--out-dir", "--outdir", "--save", "--into", "--local-dir"}
CONFIG_FLAGS = {"--config", "-c", "--cfg", "--spec", "--config-file", "--input", "-i", "--in"}  # flags that mean an input


FETCH = re.compile(r"\bgit clone\b|\bwget\b|\bcurl\b|\bhf download\b|huggingface-cli download|snapshot_download|git\+https://")


def fetches(readme):
    """The first command that fetches code or data, under the README's "How to run" or in run.sh, or ''."""
    m = HOW_TO_RUN.search(readme or "")
    text = readme[m.end():] if m else ""
    text += "\n" + (open("run.sh", errors="replace").read() if os.path.isfile("run.sh") else "")
    hit = FETCH.search(text)
    return text[hit.start():].splitlines()[0].strip()[:80] if hit else ""


def command_files(readme, made_out=None):
    """What the commands under the README's heading "How to run" plainly read and the hand-in lacks:
    ([the program a command runs, or a file given through a flag that means input (--config, --input...)], [other
    files they name that are not here]).
    Only commands count: the lines of its code blocks, and the backquoted spans there that start with a runner (bash,
    python3, ./...) or with cd. Paths are resolved after any cd of the same block; a file that a command under the heading writes
    (after >, -o, --out and the like, or by tee, mkdir, touch) is never asked for. The second list is advice only:
    a file named there may be one that the run writes."""
    m = HOW_TO_RUN.search(readme or "")
    if not m:
        return [], []
    rest = readme[m.end():]
    nxt = re.search(r"(?m)^#{1,6}[ \t]+\S", rest)
    section = rest[:nxt.start()] if nxt else rest
    blocks = [b.splitlines() for b in re.findall(r"(?ms)^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", section)]
    prose = re.sub(r"(?ms)^[ \t]*```.*?^[ \t]*```", "", section)
    blocks += [[x] for x in re.findall(r"(?<!`)`([^`\n]+)`(?!`)", prose)
               if re.match(r"\s*(?:[A-Z_]+=\S*\s+)*(?:bash |sh |python3? |source |\./|cd )", x)]
    certain, maybe, made, said = [], [], set(), []  # what any command of the section writes counts for all of them
    for block in blocks:
        cwd = "."
        for line in block:
            line = re.sub(r"^\$\s+", "", line.split(" #")[0].strip())
            if not line or line.startswith("#"):
                continue
            for part in re.split(r"&&|\|\||;|\|", line):
                words = shell_words(part, "\"'`(),")
                while words and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S*", words[0]):
                    words.pop(0)  # VAR=value before the command
                if not words:
                    continue
                if words[0] == "cd" and len(words) > 1:
                    cwd = os.path.normpath(os.path.join(cwd, words[1]))
                    continue
                if words[:2] == ["git", "clone"]:  # what a clone brings is not the hand-in's to hold
                    if clone_target(words):
                        made.add(os.path.normpath(os.path.join(cwd, clone_target(words))))
                    continue
                if words[0] == "tar" and "-C" in words[:-1]:  # what an archive unpacks into
                    made.add(os.path.normpath(os.path.join(cwd, words[words.index("-C") + 1])))
                    continue
                program = None
                if words[0] in RUNNERS:
                    rest_w = [w for w in words[1:] if not w.startswith("-")]
                    if words[0].startswith("python") and ("-m" in words or "-c" in words):
                        rest_w = []
                    program = rest_w[0] if rest_w else None
                elif words[0].startswith("./"):
                    program = words[0]
                for k, w in enumerate(words):
                    before = words[k - 1] if k else ""
                    if before in OUT_FLAGS or words[0] in ("tee", "mkdir", "touch") and k or w.startswith(">"):
                        made.add(os.path.normpath(os.path.join(cwd, w.lstrip(">"))))
                        continue
                    if re.search(r"[$*{}~<>|&@]|://|^/|^-|=", w) or not re.search(r"[A-Za-z]", w) or not (
                            "/" in w or re.search(r"\.(?:py|sh|json|jsonl|log|csv|tsv|txt|yaml|yml|toml|cfg|ini|npz|npy|pt|pkl|parquet|gz)$", w)):
                        continue
                    path = os.path.normpath(os.path.join(cwd, w))
                    if os.path.exists(path) or path in made or any(path.startswith(x + os.sep) for x in made):
                        continue
                    plain = w == program or before in CONFIG_FLAGS  # a suffix alone never makes a file an input
                    said.append((path, plain))
    for path, plain in said:
        if path in made or any(path.startswith(x + os.sep) for x in made):
            continue  # written by another command under the same heading
        (certain if plain else maybe).append(path) if path not in certain + maybe else None
    if made_out is not None:
        made_out.update(made)
    return certain, maybe


CREDENTIAL_ENV = re.compile(r"(?i)token|key|secret|passw|credential|cookie|session|auth|_pat$|^netrc$|^kubeconfig$|^docker_config$"
                            r"|^git_askpass$|^ssh_askpass$|^pip_index_url$|^pip_extra_index_url$|^uv_index_url$|^uv_extra_index_url$")
# What a variable is, never its vendor: a token, key, secret, password, credential, cookie, session or authorisation, or a
# known variable that points at one. Mode and offline switches (HF_HUB_OFFLINE, WANDB_MODE) are kept. A value that
# carries a login in a URL (scheme://user:password@host) is withheld too.
CREDENTIAL_URL = re.compile(r"://[^/@\s:]+:[^/@\s]+@")


GIT_CONFIG_FAMILY = re.compile(r"GIT_CONFIG_(?:COUNT|KEY_[0-9]+|VALUE_[0-9]+|PARAMETERS)")


def git_config_env(env):
    """git's settings given in the environment (GIT_CONFIG_COUNT, GIT_CONFIG_KEY_<n>, GIT_CONFIG_VALUE_<n>,
    GIT_CONFIG_PARAMETERS) are left out whole: a login can sit in a key, a value, a proxy or a user name, so no pair is
    kept or sorted. Returns (the environment, the notice: how many pairs there were, never a key or a value)."""
    out = {k: v for k, v in env.items() if not GIT_CONFIG_FAMILY.fullmatch(k)}
    if len(out) == len(env):
        return out, []
    pairs = sum(1 for k in env if re.fullmatch(r"GIT_CONFIG_KEY_[0-9]+", k))
    what = ["%d pair(s)" % pairs] if pairs or "GIT_CONFIG_PARAMETERS" not in env else []
    what += ["GIT_CONFIG_PARAMETERS"] if "GIT_CONFIG_PARAMETERS" in env else []
    return out, ["the session's git settings from the environment (%s)" % " and ".join(what)]


def dry_run(cmd, top, limit):
    """Run cmd with DRY_RUN=1 in a fresh clone of the branch handin of the repository top. Returns (PROBLEM text or '', note)."""
    tmp = tempfile.mkdtemp(prefix="final-checks-")
    try:
        clone = os.path.join(tmp, "clone")
        got = subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--branch", HANDIN, "--single-branch", top, clone], capture_output=True, text=True)
        if got.returncode != 0:  # a repository that cannot be cloned (a partial clone, say): the same tree, copied
            shutil.rmtree(clone, ignore_errors=True)
            shutil.copytree(os.getcwd(), clone, symlinks=True)
        files = [w for w in dict.fromkeys(re.split(r"[\s;&|=]+", cmd) + shell_words(cmd, "")) if w and os.path.isfile(os.path.join(clone, w))]
        if not any("DRY_RUN" in open(os.path.join(clone, f), errors="replace").read() for f in files):
            return ("the documented command `%s` does not read DRY_RUN (%s), so it was not run: it could start the whole experiment. "
                    "The documented command is the first command in backquotes or in a code block under the README's heading "
                    "\"How to run\"; if `%s` is not the command that runs your experiment, put that one first there. With "
                    "DRY_RUN=1 it must run everything up to the first training or evaluation step on a tiny case, print "
                    "DRY RUN OK and exit 0. %s If that is not possible:  --no-dry-run \"<reason>\""
                    % (cmd, "no DRY_RUN in " + ", ".join(files) if files else "the command names no file of the repository", cmd,
                       dry_run_lines(files[0] if files else "run.sh")), "")
        stub = os.path.join(tmp, "bin")
        os.makedirs(stub)
        with open(os.path.join(stub, "lor"), "w") as f:
            f.write("#!/bin/sh\necho 'the lor command is not available in a dry run (DRY_RUN=1): a dry run launches nothing' >&2\nexit 97\n")
        os.chmod(os.path.join(stub, "lor"), 0o755)
        # The project's own command: run without the variables that look like credentials. It is not cut off from the
        # network or from this machine's files: a command that reads them directly is not stopped (the guide says so).
        dropped = sorted(k for k, v in os.environ.items() if (CREDENTIAL_ENV.search(k) or CREDENTIAL_URL.search(v))
                         and not GIT_CONFIG_FAMILY.fullmatch(k))
        env, held = git_config_env({k: v for k, v in os.environ.items() if k not in dropped})
        dropped += held  # a count only, never a key or a value
        env.update(DRY_RUN="1", PATH=stub + os.pathsep + os.environ.get("PATH", ""), PYTHONDONTWRITEBYTECODE="1")
        for k, v in ct.GIT_ENV_BEFORE.items():  # the documented command runs with the caller's own git settings, not the checks'
            env.pop(k, None)
            env.update({k: v} if v is not None else {})
        t0 = time.time()
        proc = subprocess.Popen(["bash", "-c", cmd], cwd=clone, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True)
        try:
            out, timed_out = proc.communicate(timeout=limit)[0], False
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            out, timed_out = proc.communicate()[0], True
        try:  # what the command left running in the background ends with it (and before its copy is removed)
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        tail = " | ".join(x.strip()[:160] for x in out.strip().splitlines()[-3:]) or "(it printed nothing)"
        said = any(x.strip().startswith(("DRY RUN OK", "DRY_RUN OK")) for x in out.splitlines())  # its own line, not words inside a usage text
        fix = ("Fix the command or the README so that the documented command is the one that runs; it must honour DRY_RUN=1 "
               "(everything up to the first training or evaluation step on a tiny case, then print DRY RUN OK and exit 0). It ran "
               "without these environment variables, withheld as credentials: %s" % (", ".join(dropped) or "none"))
        if timed_out:
            return ("the dry run of the documented command `%s` (DRY_RUN=1, a fresh clone) was stopped after %d s%s. Its last lines: %s. "
                    "A dry run stops before the first training or evaluation step; or give it longer with --dry-run-timeout SECONDS"
                    % (cmd, limit, ", after it printed DRY RUN OK" if said else " without DRY RUN OK", tail), "")
        if proc.returncode != 0:
            return ("the documented command `%s` fails in a fresh clone (DRY_RUN=1): exit %d %s. Its last lines: %s. %s"
                    % (cmd, proc.returncode, "after DRY RUN OK" if said else "before DRY RUN OK", tail, fix), "")
        if not said:
            return ("the documented command `%s` exited 0 in a fresh clone (DRY_RUN=1) without printing DRY RUN OK: it did not reach "
                    "the step before training, or it ignores DRY_RUN. Its last lines: %s. %s" % (cmd, tail, fix), "")
        return "", ("dry run: `%s` with DRY_RUN=1 in a fresh clone printed DRY RUN OK and exited 0 (%.0f s). It ran the project's own "
                    "command, with these left out of its environment as credentials: %s; it was not cut off from the network or "
                    "from this machine's files" % (cmd, time.time() - t0, ", ".join(dropped) or "none"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def status_word(line):
    """The status word that a line of the README holds as a label, or ''. A label: the forms of STATUS_WORD, or the
    word in a run of two or more words in capitals (RESULTS INCOMPLETE). One capital word among ordinary words is a name."""
    m = STATUS_WORD.search(line)
    if m:
        return next(g for g in m.groups() if g)
    for run in re.findall(r"(?<![A-Za-z0-9])[A-Z][A-Z0-9]+(?:[ \t]+[A-Z][A-Z0-9]+)+(?![A-Za-z0-9])", line):
        m = re.search(r"\b%s\b" % _WORD, run)
        if m:
            return m.group(1)
    return ""


def filled(path):
    return os.path.isfile(path) and os.path.getsize(path) > 0


def files_in(folder):
    return [os.path.join(root, f) for root, _dirs, names in os.walk(folder) for f in names]


def layout_checks(ck, readme):
    """The checks on what the hand-in holds. Returns the verdicts found in the README's first 6 lines."""
    ck.ran("no placeholder")
    if readme is None:
        ck.problem("README.md", "README.md is missing")
    for path in (["README.md"] if readme is not None else []) + sorted(files_in("results")):
        try:
            lines = [n for n, line in enumerate(open(path, errors="replace"), 1) if PLACEHOLDER.search(line)]
        except OSError:
            lines = []
        if lines:
            ck.problem("no placeholder", "placeholder: %s has TODO, TBD, Pending or PLACEHOLDER in %d line(s), first at line %d" % (path, len(lines), lines[0]))
    verdicts = set()
    if readme is not None:
        ck.ran("no status word")
        words = [(n, word) for n, line in enumerate(body_lines(readme)[:20], 1) for word in [status_word(line)] if word]
        if words:
            ck.problem("no status word", "status word: README.md says %s in line %d of its first 20 lines. If the work is finished, remove the "
                       "word. If it is handed in as incomplete, keep the word: this line is then expected, the hand-in says that it is "
                       "incomplete, as an open check that the README discloses (below). (If the word is a name here, not a status: "
                       "it is read as a status where it stands as a label, alone at the start of a line, before a colon, after "
                       "\"Status:\", inside ** **, [ ] or ( ), or beside another word in capitals; reword the line.)" % (words[0][1], words[0][0]))
        ck.ran("one verdict")
        written = {v.lower() for v in VERDICT.findall("\n".join(body_lines(readme)[:6]))}
        verdicts = {LABEL.get(v, v) for v in written}
        # hf-repro-helper 0.7.2 (adaptation layer): the headline takes the hackathon's word. A synonym is read as its label
        # (so the other checks run) and reported, firm, with the line that fixes it.
        for v in sorted(written & set(LABEL)):
            ck.problem("one verdict", "not the hackathon's word: README.md's headline verdict says %s, the paper-reproduction skill's word "
                       "for %s (read as %s). The submission form takes verified, falsified or inconclusive: write  Verdict (assigned): %s"
                       % (v, LABEL[v], LABEL[v], LABEL[v]), firm=True)
        if len(verdicts) != 1:
            ck.problem("one verdict", "no single verdict in the first 6 lines of README.md (%s): write "
                       "'Verdict (assigned): verified.' (or falsified, or inconclusive).%s"
                       % ("it has " + " and ".join(sorted(verdicts)) if verdicts else "none found",
                          " If the paper's text and its code differ and you give two verdicts: keep in these lines the one that the "
                          "submission form reports, and put both, each with its numbers, below the three labelled lines." if verdicts else ""))
        ck.ran("the files the README names")
        fetched, made = fetches(readme), set()
        command_files(readme, made)  # what the commands under "How to run" write
        m = HOW_TO_RUN.search(readme or "")
        run_text = (readme[m.end():] if m else "") + "\n" + (open("run.sh", errors="replace").read() if os.path.isfile("run.sh") else "")
        made |= fetched_paths(run_text)  # what the documented commands clone or download
        for name in sorted(set(NAMED_FILE.findall(readme))):
            # FU2b, in this order: (a) the literal name is in the hand-in; (b) a token that begins with a shell assignment
            # (AGENT=code/agent.py): its value, then (a) again; (c) a glob that matches a file; (d) the very file that a
            # documented command writes (>, -o, --output, tee, touch, a download to that name); else the PROBLEM. A folder
            # that a command makes (mkdir, a clone) does not vouch for the files the README names inside it.
            if os.path.exists(name):
                continue
            assign = re.match(r"[A-Za-z_][A-Za-z0-9_]*=", name)
            if assign:
                name = name[assign.end():]
                if name and os.path.exists(name):
                    continue
            path = os.path.normpath(name) if name else ""
            if not name or re.search(r"[$~{}|<>]|\.\.\.", name):  # a variable, ~, alternatives or an ellipsis: the parse cannot decide
                ck.advice.append("README names %s, which this check cannot resolve (a variable, ~, alternatives or ...): possibly a file "
                                 "that is not in the hand-in: look that it is there, or made by the run" % (name or "an empty path"))
                continue
            if re.search(r"[*?\[]", name) and glob.glob(name, recursive=True):
                continue  # a glob that matches a file of the hand-in
            if path in made:
                continue  # the documented command writes or downloads that very file
            if "/" not in name and name in {os.path.basename(t) for t, _size in tree_files()}:
                continue  # a bare name in the README's prose (driver `run_seed.py`) that a file of the hand-in carries, in its folder
            if fetched:
                ck.said.append("check: README names %s, which is not in the hand-in; the run fetches code (%s): if it is a file of "
                               "that code, nothing to do, else commit it" % (name, fetched))
            else:
                ck.problem("the files the README names", "README names a missing file: %s" % name)
        ck.ran("the disclosure section")
        section = disclosure_section(readme)
        if not section.strip():
            ck.problem("the disclosure section", "README.md has no disclosure section. Add, at the end of the README, a section whose "
                       "heading contains the word Disclosure (## Disclosure), and under it these three lines, filled in:\n%s"
                       % "\n".join("    " + x for x in DISCLOSURE_LINES))
        else:
            quoted = quoted_user(section)
            log = " ".join(open("decisions.md", errors="replace").read().split()).lower() if os.path.isfile("decisions.md") else None
            off = [q for q in quoted if log is not None and " ".join(q.split()).lower() not in log]
            if off:
                ck.said.append("check: the disclosure quotes words that are not in decisions.md (%s): quote your user only from decisions.md, "
                               "word for word; nothing checks who said them" % "; ".join('"%s"' % q[:80] for q in off[:3]))
        ck.ran("the three labelled lines")
        lacking = three_lines(readme)
        if lacking:
            ck.problem("the three labelled lines",
                       "README.md has no filled line, in its first 20 lines, for: %s (missing or empty). Copy the three lines below under "
                       "the verdict line and write your text after each colon.\n%s" % ("  ".join(lacking), "\n".join("    **%s** <...>" % x for x in LABELS)))
    ck.ran("the environment file")
    top_req = [x for x in os.listdir(".") if re.fullmatch(r"requirements[\w.-]*\.txt", x) and package_lines(x)]
    stdlib = stdlib_only() if not top_req else None  # a requirements file that names packages is the environment
    if stdlib:
        ck.said.append("environment: %s declares that the project uses only Python's standard library, on Python %s (its imports "
                       "are not checked)" % stdlib)
    if not any(os.path.isfile(x) for x in ENV_FILES if not x.startswith("requirements")) and not top_req and not stdlib and not pinned_image():
        deeper = sorted(x for x in glob.glob("*/requirements*.txt") + glob.glob("*/*/requirements*.txt") if os.path.isfile(x))
        found = "; ".join("%s pins %d of its %d package line(s) to an exact version (==)" % (
            x, sum("==" in y for y in package_lines(x)), len(package_lines(x))) for x in deeper[:3])
        ck.problem("the environment file", "%s: the hackathon asks for the exact environment. Commit one at the top of the "
                   "hand-in: requirements.txt with exact versions, from pip freeze > requirements.txt where the experiment ran (the job can "
                   "write it beside its results; a freeze of the agent's machine is not that environment); or uv.lock, environment.yml, "
                   "pyproject.toml with a lock file; or a Dockerfile (FROM <image>@sha256:<digest>); or a committed job spec that pins its "
                   "image by digest (\"image\": \"<name>@sha256:<digest>\"). A project that uses only Python's standard library says so "
                   "in requirements.txt, in one line with the Python version the experiment ran on (python3 --version there):  %s  ; or "
                   "commits environment.yml that pins that version (dependencies: [python=3.12.3])" % (
                       "no environment file at the top of the hand-in (found %s)" % found if found else
                       "no environment file" if not os.path.isfile("requirements.txt") else
                       "requirements.txt names no package", STDLIB_LINE))
    elif not any(os.path.isfile(x) for x in ENV_FILES if x != "pyproject.toml" and not x.startswith("requirements")) and not top_req \
            and not stdlib and not pinned_image() and not pyproject_pinned():
        ck.not_checked("the environment file", "that the environment can be recreated exactly: pyproject.toml is the only environment "
                       "file, with no lock file (uv.lock, poetry.lock) and not every dependency pinned (==)")
    config, why = space_config(readme)
    if config is None or config:  # the README configures a Space: the files it needs must be in the hand-in
        ck.ran("the Space's front matter")
        if config is None:
            ck.problem("the Space's front matter", "README.md starts with a configuration block (--- to ---) that cannot be read without "
                       "doubt: %s. The Hub reads the Space's SDK and app file from it. Write each as one plain line, for a static "
                       "page:  sdk: static  and  app_file: index.html" % why, firm=True)
        else:
            for path, what in space_files_needed(config):
                if committed(path) != "blob":  # in the hand-in: an absolute or .. path is not, whatever this host has
                    ck.problem("the Space's front matter", "README.md's front matter %s, and the hand-in has no %s: %s (a publish with "
                               "--replace deletes the Space's own). Commit that file%s, or correct the front matter" % (
                                   what, path, "the Space could not be built" if config.get("sdk") == "docker" else "the Space would show no page",
                                   " (for a static Space, a page of the saved results that links to the README and the evidence)"
                                   if config.get("sdk") == "static" else ""), firm=True)
    name = "results/summary.json"
    ck.ran(name)
    summary = None
    if not filled(name):
        ck.problem(name, "results/summary.json is missing or empty")
    else:
        try:
            summary = json.load(open(name))
            scores, used = declared_scores(summary), set()
            rows, bad = summary_problems(summary, "", scores, used)
            ck.said.append("summary: the score fields read in results/summary.json: %s (%s)" % (
                ", ".join(sorted(used)) or "none",
                "declared in its \"scores\" list" if scores is not None else
                "no \"scores\" list declares them: every numeric field not named like an identifier or a count. To declare: \"scores\": [\"acc\"]"))
        except (ValueError, RecursionError):
            rows, bad = None, []
            ck.problem(name, "results/summary.json is not valid JSON")
        if bad:
            ck.problem(name, "results/summary.json has no finite number where a score is expected (%s%s): no verdict from an empty "
                       "table. Find why that score is missing and run it again; or remove the entry, say in the README what was "
                       "not measured, and do not base the verdict on it. If the score is there under another name, declare it: "
                       "\"scores\": [\"<field>\"]." % (", ".join(bad[:5]), " and %d more" % (len(bad) - 5) if len(bad) > 5 else ""))
        elif rows == 0:
            ck.problem(name, "results/summary.json holds no number: no verdict from an empty table. Run the scoring so that it writes the "
                       "numbers the README reports; if nothing could be measured, the verdict is inconclusive and the README says why. "
                       "(Fields named like an identifier or a count, such as seed, are not scores unless \"scores\": [...] declares them.)")
    ck.ran("logs/")
    if not files_in("logs"):
        ck.problem("logs/", "logs/ is missing or empty")
    unlogged = jobs_without_log()  # logs matched to jobs by name: free text, so advice in this release
    if unlogged:
        ck.advice.append("jobs in jobs.tsv started and no log of them was found in the hand-in: %s. Commit each job's log under logs/, "
                         "or write for each one line \"<job name>: no log: <reason>\" in logs/no-logs.txt" % ", ".join(unlogged[:8]))
    elsewhere = {}
    gone = cited_logs_missing(elsewhere)
    if elsewhere:  # which file a record means is read from its text: advice in this release
        ck.advice.append("the records in results/ cite logs outside the hand-in, which a reader cannot get: %s. Commit each log under logs/ "
                         "and cite it by that path" % "; ".join("%s (in %s)" % kv for kv in list(elsewhere.items())[:6]))
    if gone:
        ck.problem("logs/", "the records in results/ cite job logs that are not in the hand-in: %s. Commit them (git add -f <log> && "
                   "git commit): a record whose log is missing cannot be checked" % "; ".join("%s (in %s)" % kv for kv in list(gone.items())[:6]))
    ck.ran("trace/")
    status = None
    if os.path.isfile("trace/EXPORT-STATUS.json"):
        try:
            status = json.load(open("trace/EXPORT-STATUS.json"))
        except ValueError:
            status = {}
    if not files_in("trace"):
        ck.problem("trace/", "trace/ is missing or empty: export the trace with  python3 tools/export_trace.py")
    elif not filled("trace/MANIFEST.json"):
        ck.problem("trace/", "no trace/MANIFEST.json: export the trace with  python3 tools/export_trace.py")
    elif status is None:
        ck.problem("trace/", "no trace/EXPORT-STATUS.json: the trace was not written by this version of tools/export_trace.py. "
                   "Export it again:  python3 tools/export_trace.py")
    elif not isinstance(status, dict) or status.get("status") != "ok":
        why = str(status.get("why", ""))[:200] if isinstance(status, dict) else ""
        ck.problem("trace/", "the last trace export FAILED (trace/EXPORT-STATUS.json%s): the files in trace/ are not a complete trace. "
                   "Fix the cause and run  python3 tools/export_trace.py  again." % (": " + why if why else ""))
    elif status.get("manifest_sha256") != ct.file_sha256("trace/MANIFEST.json"):
        ck.problem("trace/", "trace/EXPORT-STATUS.json says ok, but not for this trace/MANIFEST.json (%s): the status may be left from "
                   "an earlier export. Export again:  python3 tools/export_trace.py" % (
                       "it names no manifest: written by an earlier version" if not status.get("manifest_sha256") else "another manifest"))
    ck.ran("decisions.md")
    if not filled("decisions.md"):
        ck.problem("decisions.md", "decisions.md is missing (it says 'none' if your user decided nothing)")
    ck.ran("run.sh or run.py")
    if os.path.isfile("run.sh"):
        if subprocess.run(["bash", "-n", "run.sh"], capture_output=True).returncode != 0:
            ck.problem("run.sh or run.py", "run.sh does not parse (bash -n run.sh)")
    elif not os.path.isfile("run.py"):
        ck.problem("run.sh or run.py", "no run.sh or run.py")
    gate_check(ck, summary)
    return verdicts


def gate_form(gate):
    """'' if a parsed results/gate.json has the form of the report that tools/results_gate.py writes, else what is
    wrong with it. A check of the format: it cannot show who wrote the file."""
    need = {"command": str, "status": str, "rows": list, "problems": list, "missing": list, "gate": str}
    lacking = [k for k, kind in need.items() if not isinstance(gate.get(k), kind)]
    if lacking:
        return "it lacks %s" % ", ".join('"%s"' % k for k in lacking)
    if gate["command"].split(" ")[0] != "results_gate.py":
        return "its \"command\" is not a call of results_gate.py"
    word = {"passed": "GATE PASSED", "failed": "GATE FAILED", "incomplete": "GATE INCOMPLETE"}.get(gate["status"])
    if word is None or not gate["gate"].startswith(word):
        return "its last line (\"gate\") does not say what its \"status\" says"
    return ""


TRIVIAL_ZERO = ("A measured trivial control that scores 0 (a do-nothing, constant or random policy or predictor, scored by the same "
                "scorer) is a valid trivial reference: pass --trivial-is-zero '<what the control was and what it scored>'. Without a "
                "measured control, measure one first.")


def gate_check(ck, summary):
    """results/gate.json: passed; and its arms against the summary."""
    name, gate, items, firm = "the results gate", {}, [], None
    ck.ran(name)
    if not filled("results/gate.json"):
        what = "no results/gate.json"
    else:
        try:
            gate = json.load(open("results/gate.json"))
            found, status = gate.get("problems"), gate.get("status")
        except (ValueError, AttributeError):
            gate, found, status = {}, None, None
        lacking = [str(x) for x in gate.get("missing") or []]
        if gate.get("try_out") is True:
            what, gate = "results/gate.json was made by the try-out, not on your results", {}
        elif gate_form(gate):
            what, gate = "results/gate.json does not have the form of the report that tools/results_gate.py writes (%s)" % gate_form(gate), {}
        elif not isinstance(found, list):
            what = "the results gate found problems (results/gate.json, no \"problems\" list)"
        elif found or status == "failed":
            what, items = "the results gate found problems (results/gate.json: %d)" % len(found), [str(x) for x in found] + lacking
        elif status == "incomplete" or lacking:  # a "passed" that lists what is missing is not a pass
            what, items = "the results gate is incomplete (results/gate.json: %s)" % ("; ".join(lacking)[:300] or "see its last line"), lacking
        elif status != "passed":
            what, firm = None, ("results/gate.json has no \"status\": it was written by an older tools/results_gate.py, which could pass "
                                "without a trivial reference. Run the gate again with --out results/gate.json")
        elif not gate.get("rows"):
            what, firm = None, ("results/gate.json holds no result row (a scorer replay only): run tools/results_gate.py on your records "
                                "with --out results/gate.json")
        else:
            what = None
    if firm:
        ck.problem(name, firm)
    elif what and (what == "no results/gate.json" or "try-out" in what or "the form of" in what):
        ck.problem(name, what + ": run tools/results_gate.py with --out results/gate.json.", short=what)
    elif what:
        zero = any(x.startswith("the trivial reference scores 0") for x in items)  # the gate's own line says what qualifies
        ck.problem(name, what + ": run the next diagnostic (fix it, or show which defect it is). Reporting a problem is not handling it."
                   + (" See the gate's line: " + TRIVIAL_ZERO if zero else ""),
                   items=items, short="%s: %s" % (what.split(" (results/gate.json")[0], "; ".join(items)) if items else what)
    elif isinstance(gate.get("gate"), str):  # a passed gate: what it passed, in its own words, and what it did not check
        last, about = gate["gate"], "what the gate passed"
        ck.said.append("gate: results/gate.json has the form of the gate tool's report (a check of its format, not proof of who wrote it)")
        ck.said.append("gate: its own last line: " + last[:600])
        lines = [str(x) for x in gate.get("direction") or []]
        if "Direction not declared" in last or any(x.startswith("DIRECTION not declared") for x in lines):
            ck.not_checked(about, "whether the arms beat the trivial reference: the gate ran without --better, so no direction was declared")
        if "NOT BETTER THAN THE TRIVIAL REFERENCE" in last or any("NO ARM IS BETTER" in x for x in lines):
            ck.not_checked(about, "that the results point the way the claim says: the gate passed (the results are not empty), and its "
                           "own lines say that arms are NOT BETTER THAN THE TRIVIAL REFERENCE")
        if gate.get("trivial_is_zero"):
            ck.not_checked(about, "that the arms beat a meaningful fixed answer: the trivial reference was declared to score zero "
                           "(--trivial-is-zero: %s)" % str(gate["trivial_is_zero"])[:160])
        ck.ran(about)
    rows = gate.get("rows") if isinstance(gate, dict) else None
    by = gate_by(gate)
    arms = sorted({str(r[by]) for r in rows or [] if isinstance(r, dict) and r.get(by) not in (None, "") and not r.get("reference")})
    if arms and summary is not None:  # the gate's own reference rows ("reference": true) are not arms
        # Advice in every case in this release: which row is which arm cannot be read from a summary's structure without guessing.
        labels = labelled_arms(summary, tuple(dict.fromkeys(("arm", by))))
        absent = [x for x in arms if x.lower() not in labels]
        if not labels:  # nothing to compare with: said, and counted as not checked; nothing is asked of the user
            ck.not_checked("every arm of the gate in the summary", "gate arms against the summary: not compared: the summary has no arm labels")
        elif absent:
            ck.advice.append("an arm of results/gate.json is not the value of an \"arm\" label in results/summary.json: %s. Look: write "
                             "each arm's score there as a row with \"arm\": \"<name>\"%s, the untrained arm too"
                             % (", ".join(absent[:8]), " (or \"%s\", the field the gate grouped by)" % by if by != "arm" else ""))
        else:
            ck.ran("every arm of the gate in the summary")


def falsified_checks(ck, readme, gaps):
    """A default falsified hand-in: matched settings, and the script that shows the problem."""
    name = "falsified: matched settings"
    ck.ran(name)
    if gaps not in ("", "none"):
        ck.problem(name, "the verdict is falsified, but these rows of coverage.md are not the paper's own setting: %s. Falsified "
                   "needs matched settings. Next: run the missing original setting; or write the verdict inconclusive and "
                   "say what was shown on what you ran." % gaps,
                   short="the verdict is falsified, but these rows of coverage.md are not the paper's own setting: %s" % gaps)
    name = "falsified: the script that shows the problem"
    ck.ran(name)
    m = SCRIPT_LINE.search("\n".join(body_lines(readme)))
    if not m:
        ck.problem(name, "the verdict is falsified, and README.md has no line that names the script that shows the problem. Add the "
                   "line  Script that shows the problem: <path>  and commit that script: one command that prints the paper's "
                   "number next to yours.")
    elif committed(m.group(1)) != "blob":
        ck.problem(name, "the script that shows the problem, %s (README.md), is not a committed file: commit it, or correct the path." % m.group(1))


def verified_check(ck, problems):
    """verified needs the matched intervention: the PROBLEM lines of check_coverage.py about it. Returns the other
    coverage problems."""
    name, mine = "verified: the matched intervention", [x for x in problems if x.startswith("coverage: the verdict is verified, but")]
    for x in mine:
        ck.problem(name, x[len("coverage: "):] + ". To hand in verified all the same is your user's decision, and it is disclosed: "
                   "tools/final_checks.py prints the line", short=x[len("coverage: "):].split(". Verified needs")[0].split(": no verified for")[0])
    return [x for x in problems if x not in mine]


def includes(said=None):
    """The paths that .final-checks-allow (in the hand-in) allows for the data rule, each with its reason: lines
    handin-include: <path or folder/>  # what it is. A line without a reason allows nothing. The privacy scan does not
    read these lines, and the data rule reads no other."""
    out = {}
    if os.path.isfile(ct.ALLOW_FILE):
        for line in open(ct.ALLOW_FILE, errors="replace"):
            entry, _, reason = line.partition("#")
            m = re.match(r"\s*(handin-include|data-folder):\s*(.+?)\s*$", entry)
            if m and m.group(1) == "handin-include" and reason.strip():
                out[m.group(2)] = reason.strip()
            elif m and said is not None:
                said.append("not used: %s: %s in %s: %s" % (m.group(1), m.group(2), ct.ALLOW_FILE, "it has no reason after #: write what it is and why "
                            "it is in the hand-in" if m.group(1) == "handin-include" else "the line is now  handin-include: <path or folder/>  # reason"))
    return out


def is_data(path):
    """'file' for a data file by its type, 'size' for a table or records file (it counts towards the size only), ''
    for anything else. Every folder counts, the results, logs, trace and figures too."""
    if BY_SIZE.search(path):
        return "size"
    return "file" if os.path.splitext(path)[1].lower() in DATA_TYPES and not COMPRESSED_TEXT.search(path) else ""


def where(files, tree):
    """What to take out of the hand-in to take these files out: the deepest folder that holds them, if it holds
    nothing else; otherwise the files by pattern (or by name, at the top level), so that no other file goes with them."""
    folder = os.path.commonpath([os.path.dirname(f) for f in files]) if all("/" in f for f in files) else ""
    if folder and not any(t.startswith(folder + "/") and t not in files for t in tree):
        return folder + "/", [folder + "/"]
    if not folder:
        names = sorted(f for f in files if "/" not in f) + sorted({f.rpartition("/")[0] + "/" for f in files if "/" in f})
        return "the top level", names
    return folder + "/", sorted({"%s/*%s" % (folder, os.path.splitext(f)[1]) for f in files})


def tree_files():
    """Every file of the tree the checks run in (the working folder is a copy of one commit's tree): [(path, size)]."""
    out = []
    for root, _dirs, names in os.walk("."):
        for f in names:
            path = os.path.normpath(os.path.join(root, f)).replace(os.sep, "/")
            if path != HANDIN_MANIFEST:
                out.append((path, os.path.getsize(path) if os.path.isfile(path) else 0))
    return sorted(out)


OUT = ("  git rm -r -q --cached %s && git commit -q -m \"out of the hand-in\"  (the files stay on disk; nothing untracked is ever in "
       "the hand-in)")
OWN_OUTPUT = ("logs", "results", "figures", "plots", "figs")  # where a run's own outputs lie: there the include line is the first way out


def ways_out(path, quoted, include):
    """The two ways out of a data rule PROBLEM, in the order that fits where the files lie."""
    keep = ("a line in %s (commit it):  handin-include: %s  # what it is and why it is here" % (ct.ALLOW_FILE, include))
    if path.partition("/")[0] in OWN_OUTPUT and "/" in path:
        return ("This folder is for your run's own outputs. If that is what this is, keep it: %s  (The organisers want the full logs and "
                "results of every run: do not take those out, split or truncate them. A log that is too large: compress it "
                "with gzip. Another file that is too large to keep here: a dataset, with a link and a checksum in the README.) Only if it is an input "
                "or a copy of data: load it at run time, say in the README where it comes from, and take it out of the hand-in:%s"
                % (keep, OUT % quoted))
    return ("If these are inputs, load them at run time, say in the README where they come from, and take them out of the hand-in:%s  "
            "If they are your run's own outputs (plots, samples that the run made), %s" % (OUT % quoted, keep))


def data_rule(ck):
    """The data rule on the tree, every folder of it: one file above FILE_BYTES; more than DATA_FILES files of a data
    type, or more than DATA_BYTES of data files and records, in one top-level folder (or at the top level). A line
    handin-include: of .final-checks-allow, with its reason, takes a file or a folder out of the count."""
    name, files, allowed, used = "the data rule", tree_files(), includes(ck.said), {}
    ck.ran(name)
    tree = {p for p, _s in files}

    def cover(path):
        key = next((k for k in allowed if path == k or (k.endswith("/") and path.startswith(k))), None)  # a file line is exact
        if key is not None:
            used.setdefault(key, []).append(path)
        return key is not None
    left = [(p, size) for p, size in files if (size > (LOG_BYTES if TEXT_LOG.search(p) else FILE_BYTES) or is_data(p)) and not cover(p)]
    for path, size in left:
        if TEXT_LOG.search(path) and size > LOG_BYTES:
            gz = path.lower().endswith(".gz")
            ck.problem(name, "data rule: the log %s is %.1f MB, above the %.1f MB that a text log under logs/ may have (the Hub keeps plain "
                       "files up to 10 MiB). %s"
                       % (path, size / 1e6, LOG_BYTES / 1e6,
                          ("It is compressed already. Do not split or truncate it: put it in a dataset, with a link and a checksum in the "
                           "README, and take it out of the hand-in:%s  Or, a line in %s (commit it):  handin-include: %s  # what it is and "
                           "why it is here" % (OUT % shlex.quote(path), ct.ALLOW_FILE, path)) if gz else
                          ("Keep the whole log: do not split or truncate it. Compress it and commit the compressed file in its place:  "
                           "gzip %s && git add -u %s && git add %s.gz && git commit -q -m \"the log, compressed\"  (the compressed file is "
                           "scanned like any other, and has the same limit; if the README or another file names the log, write its new "
                           "name, %s.gz, there)" % (shlex.quote(path), shlex.quote(path), shlex.quote(path), path))), firm=True)
        elif size > FILE_BYTES and not TEXT_LOG.search(path):
            ck.problem(name, "data rule: %s is %.1f MB, above the limit of %d MB for one file (a limit by size: it is a prompt to look, "
                       "not a judgement of what the file is). %s"
                       % (path, size / 1048576, FILE_BYTES // 1048576, ways_out(path, shlex.quote(path), path)), firm=True)
    groups = {}
    for path, size in left:
        if size <= FILE_BYTES and is_data(path):
            groups.setdefault(path.partition("/")[0] if "/" in path else "", []).append((path, size))
    for top, group in sorted(groups.items()):
        n, size = len([p for p, _s in group if is_data(p) == "file"]), sum(s for _p, s in group)
        if n <= DATA_FILES and size <= DATA_BYTES:
            continue
        if size <= DATA_BYTES:  # too many files of a data type: they are what is named, not the records beside them
            group = [(p, s) for p, s in group if is_data(p) == "file"]
            size = sum(s for _p, s in group)
        place, items = where(sorted(p for p, _s in group), tree)
        ck.problem(name, "data rule: %s holds %d data file(s), %.1f MB (the limits for one top-level folder, results/, logs/, trace/ and "
                   "figures included: %d files of a data type, %d MB of data files and records; by size and file name, a prompt to "
                   "look). %s" % ("the folder " + place if place.endswith("/") else place, len(group), size / 1048576, DATA_FILES,
                                  DATA_BYTES // 1048576, ways_out(group[0][0], " ".join(shlex.quote(x) for x in items),
                                                                  place if place.endswith("/") else "<path or folder/>")), firm=True)
    for key in sorted(allowed):
        ck.said.append("allowed: handin-include: %s (%s: %s): %d file(s), for the data rule only" % (key, ct.ALLOW_FILE, allowed[key], len(used[key])) if key in used else
                       "not used: handin-include: %s (%s: %s): it covers no file that the data rule names" % (key, ct.ALLOW_FILE, allowed[key]))
    return files


def hackathon_words(line):
    """A line of check_coverage.py (the paper-reproduction skill's words) in the hackathon's labels: supported is
    verified, contradicted is falsified."""
    line = re.sub(r"\b([Ss])upported\b", lambda m: "Verified" if m.group(1) == "S" else "verified", line)
    line = re.sub(r"\b([Cc])ontradicted\b", lambda m: "Falsified" if m.group(1) == "C" else "falsified", line)
    line = re.sub(r"^README verdict: (\w+) \(written \1\)$", r"README verdict: \1", line)
    if line.startswith("Check: falsified needs matched settings"):
        line += " tools/final_checks.py refuses falsified here, unless the README discloses it as an open check (it prints the line)"
    return line


# hf-repro-helper 0.7.4 (adaptation layer): the facts each verdict needs from coverage.md, and their states, as the hand-in
# tools' own check_coverage.py (0.6.3) gives them. The paper-reproduction skill's check_coverage.py has neither, so they are
# kept here, read with its ROWS, QUESTIONS, ANSWERS and blank(). A fact is present only if EVERY row that matches it is
# wholly valid and none says "not run"; else it is the worst of its rows: not run, invalid, or absent (no such row).
REQUIRED = {"verified": ("method", "population", "scorer", "controls", "matched intervention"),
            "falsified": tuple(key for key, _label in (check_coverage.ROWS if check_coverage else ()))}


def required_facts(table="coverage.md"):
    """{row label: present | not run | absent | invalid}, for the rows and questions of check_coverage.py, read from table."""
    rows, unread = table_rows(table)
    blank, states = check_coverage.blank, {}
    is_question = lambda name: any(key in name.lower() for key, _label in check_coverage.QUESTIONS)  # noqa: E731
    for key, label in check_coverage.ROWS:
        matching = [cells for name, cells in rows if key in name.lower() and not is_question(name)]
        kinds, bad = [], False
        for paper, ours, kind, reason in matching:
            kind = kind.lower().strip(" .*`")
            kinds.append(kind)
            bad = bad or all(blank(c) for c in (paper, ours, kind, reason)) or kind not in ("original", "substitute", "not run") \
                or (blank(paper) and blank(reason)) or (kind == "not run" and blank(reason)) \
                or (kind != "not run" and blank(ours)) or (kind == "substitute" and blank(reason))
        states[label] = "absent" if not matching else "not run" if "not run" in kinds else "invalid" if bad else "present"
    for key, label in check_coverage.QUESTIONS:
        matching = [cells for name, cells in rows if key in name.lower()]
        given = [c[2].lower().strip(" .*`") for c in matching]
        bad = any(g not in check_coverage.ANSWERS or (g != "yes" and blank(c[3])) for g, c in zip(given, matching)) or len(set(given)) > 1
        states[label] = "absent" if not matching else "invalid" if bad else "present"
    if unread:
        states["table not readable"] = ", ".join(str(n) for n in unread[:6])
    return states


def table_rows(table):
    """([(first cell, the four other cells)], [line numbers inside the table that are not a row]). The table starts at
    its header row (first cell 'What') and runs to the first blank line. A row may have or lack its leading and trailing
    pipes, and may leave out its empty last cell (the reason); a line inside the table that still does not give at least
    four cells, other than the separator, is not readable. Without a header, lines that start with a pipe are read."""
    rows, unread, inside = [], [], False
    lines = open(table, errors="replace").read().splitlines() if os.path.isfile(table) else []
    header = any(re.match(r"\s*\|?\s*what\s*\|", x, re.I) for x in lines)
    for n, line in enumerate(lines, 1):
        text = line.strip()
        if header and not inside:
            inside = bool(re.match(r"\|?\s*what\s*\|", text, re.I))
            continue
        if header and not text:
            if rows or unread:
                break
            continue
        if not header and not text.startswith("|"):
            continue
        body = text[1:] if text.startswith("|") else text
        body = body[:-1] if body.endswith("|") and not body.endswith("\\|") else body
        cells = [c.strip() for c in body.split("|")]
        if all(set(c) <= set("-: ") for c in cells) and "-" in text:
            continue  # the separator
        if len(cells) == 4:
            cells.append("")  # the empty reason cell left out
        if len(cells) < 5:
            unread.append(n)
            continue
        rows.append((cells[0], cells[1:5]))
    return rows, unread


def coverage_problems():
    """Runs check_coverage.py --readme on the README's first 6 lines (after its configuration block), where the verdict
    that the form reports stands; returns (PROBLEM texts, its other lines), in the hackathon's labels. A second verdict
    lower down (the paper's text and its code differ) is not this table's."""
    if not os.path.isfile("README.md"):
        return [], []
    head = tempfile.mkdtemp(prefix="final-checks-head-")
    with open(os.path.join(head, "README.md"), "w") as f:
        f.write("\n".join(body_lines(open("README.md", errors="replace").read())[:6]) + "\n")
    buf, err, argv = io.StringIO(), io.StringIO(), sys.argv
    sys.argv = ["check_coverage.py", "--readme", os.path.join(head, "README.md"), "--any-verdict"]  # final_checks reads the verdict lines itself
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            check_coverage.main()
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 2)
    except Exception as e:  # noqa: BLE001  (a check that breaks is a PROBLEM, and the other checks still run)
        sys.argv = argv
        return ["coverage: the check of coverage.md itself failed (%s: %s): coverage was NOT checked. Run  python3 "
                "tools/check_coverage.py --readme README.md  and fix what it reports" % (type(e).__name__, str(e)[:160])], []
    finally:
        sys.argv = argv
        shutil.rmtree(head, ignore_errors=True)
    lines = [hackathon_words(x.replace(os.path.join(head, "README.md"), "README.md")) for x in buf.getvalue().splitlines()]
    problems = ["coverage: " + x[len("PROBLEM "):] for x in lines if x.startswith("PROBLEM ")]
    if code == 2:
        problems.append("coverage: no coverage.md with a filled table. Make one with  python3 tools/check_coverage.py --new")
    elif code == 0 and not any(re.search(r"\d+ of \d+ rows original", x) for x in lines):  # no result line: not a coverage result
        return [], ["NOT CHECKED: the check of coverage.md exited 0 and printed nothing that can be read, so coverage was not checked. Run  "
                    "python3 tools/check_coverage.py --readme README.md  to see why"]
    elif code not in (0, 1) or (code == 1 and not problems):  # an exit that names no PROBLEM is not a clean result
        problems.append("coverage: the check of coverage.md ended with exit %s and named no PROBLEM: coverage was NOT checked. Run  python3 "
                        "tools/check_coverage.py --readme README.md  and fix what it reports" % code)
    return problems, [x for x in lines if not x.startswith(("PROBLEM ", "NEXT:"))]  # NEXT: is for the agent at the close, not here


def scan(ck, allow, private, sessions):
    """The privacy scan of every file of the tree, and the files of trace/ against its manifest. Returns the ct.Scan."""
    s = ct.Scan(allow, private=private, sessions=sessions)
    ck.ran("the scan")
    listed = None
    for path, size in tree_files():
        raw = open(path, "rb").read() if size <= ct.MAX_BYTES and os.path.isfile(path) else None
        s.add(path, raw, path, size)
        if path == "trace/MANIFEST.json" and raw:
            s.manifest(path, raw)
            try:
                listed = {str(f.get("file")) for f in json.loads(raw).get("files", [])} | {"MANIFEST.json", "EXPORT-STATUS.json"}
            except (ValueError, AttributeError, TypeError):
                listed = None
    names = "\n".join(path for path, _size in tree_files()).encode("utf-8", "replace")
    s.add("the names of the files", names, "FILE-NAMES", len(names))  # a name is published too
    if os.path.isfile(HANDIN_MANIFEST):
        s.add(HANDIN_MANIFEST, open(HANDIN_MANIFEST, "rb").read(), HANDIN_MANIFEST, os.path.getsize(HANDIN_MANIFEST))
    for x in s.lines():
        ck.problem("the scan", x[len("PROBLEM "):], firm=True)
    for x in getattr(s, "possible", []) or []:  # a letters-only keyed value: free text, so advice to read, never a PROBLEM
        ck.not_checked("possible secrets (letters only)", "possible secret (letters only): %s: read it; if it is not a secret, a line in "
                       "%s settles it:  not-a-secret: <that file>  # reason" % (x, ct.ALLOW_FILE))
    ni = getattr(s, "not_inspected", None)  # an image, an archive member that cannot be opened, a file too large: published, not read
    ck.not_inspected = [(str(p), str(w)) for p, w in (ni() if callable(ni) else ni or [])]
    if listed is None:  # no readable manifest: no file under trace/ is a file of an export
        listed = set()
    there = {path[len("trace/"):] for path, _size in tree_files() if path.startswith("trace/")}
    for name, want in trace_counts():  # each listed trace file holds as many records as the manifest says, and at least one
        if name not in there:
            continue
        try:
            raw = open(os.path.join("trace", name), "rb").read()
            have = len([x for x in (gzip.decompress(raw) if name.endswith(".gz") else raw).splitlines() if x.strip()])
        except (OSError, EOFError, gzip.BadGzipFile, zlib.error):
            have = None
        if have is None or not isinstance(want, int) or isinstance(want, bool) or have != want or have == 0:
            ck.problem("the scan", "trace/%s holds %s record(s), and trace/MANIFEST.json says %s: the trace is not the one exported (or is "
                       "empty). Export it again (python3 tools/export_trace.py), commit trace/, and build the hand-in again"
                       % (name, "an unreadable number of" if have is None else have, want if isinstance(want, int) else "no number"), firm=True)
    absent = sorted(x for x in listed - {"MANIFEST.json", "EXPORT-STATUS.json"} if x not in there)
    if absent:  # the manifest the other way round: every file it lists is in the hand-in
        ck.problem("the scan", "trace/MANIFEST.json lists %s, which the hand-in does not hold: the trace is not complete. Export it again "
                   "(python3 tools/export_trace.py), commit trace/, and build the hand-in again" % ", ".join(absent[:6]), firm=True)
    for path, _size in tree_files():
        named = allow.files.get(path)  # the file itself, by its path, letter for letter: a folder line does not cover what lies in trace/
        if named:
            named[2] += 1
        if path.startswith("trace/") and path[len("trace/"):] not in listed and not named:
            ck.problem("the scan", "%s: not a file of the export: trace/MANIFEST.json does not list it (or is not there), and what lies in trace/ is published "
                       "with the trace. Take it out of the hand-in:%s  Or, if it is written to be published, name it in %s (commit it):  "
                       "%s  # what it is" % (path, OUT % shlex.quote(path), ct.ALLOW_FILE, path), firm=True)
    return s


CREDENTIAL_FILE = re.compile(r"(?:^|/)(?:\.env(?:\.(?!example$|sample$|template$|dist$)[^/]+)?|\.netrc|_netrc|\.git-credentials|\.pypirc|\.npmrc"
                             r"|\.htpasswd|id_(?:rsa|dsa|ecdsa|ed25519)|\.aws/credentials|\.aws/config|\.ssh/[^/]+|\.kube/config"
                             r"|\.docker/config\.json|\.config/gh/hosts\.yml|\.cache/huggingface/(?:token|stored_tokens)|\.huggingface/token"
                             r"|\.config/gcloud/[^/]+|\.lor/[^/].*|\.codex/auth\.json|\.claude/\.credentials\.json)$")


KEPT = []  # (path, reason): files named like a login store that the user kept, read, with a line in .final-checks-allow


def credential_files(ck, allow):
    """A file of the tree that is, by its path, a store of logins or local session state (.env, .netrc, a key, a token
    file, a cloud or agent login folder): a PROBLEM, unless .final-checks-allow (committed) names that file, letter for
    letter, with the reason (the user read it, and it holds no login). .env.example and the like are samples."""
    del KEPT[:]
    found = []
    for path, _size in tree_files():
        if not CREDENTIAL_FILE.search(path):
            continue
        rec = allow.files.get(path)
        if rec and rec[1] and rec[1] != "NO REASON GIVEN":
            rec[2] += 1
            KEPT.append((path, rec[1]))
        else:
            found.append(path)
    for path, why in KEPT:
        ck.said.append("KEPT BY YOUR USER (in FINAL-CHECKS.md): %s, named like a store of logins, kept with the line in %s: %s" % (path, ct.ALLOW_FILE, why))
    if found:
        ck.problem("the scan", "%s %s named like a store of logins, keys or local session state. Read %s: if it holds no login and belongs in "
                   "the hand-in, keep it with a line in %s (commit it):  %s  # what it holds, and that your user read it  ; otherwise take it "
                   "out of the hand-in:%s  (A sample with no real value can be committed as .env.example.)"
                   % (", ".join(found[:6]), "is" if len(found) == 1 else "are", "it" if len(found) == 1 else "each",
                      ct.ALLOW_FILE, found[0], OUT % " ".join(shlex.quote(x) for x in found)), firm=True)


POLICY_FILES = (".jobs/policy.json", "tools/.policy-installed.json")  # the spending policy and the installer's copy of it
HOLDS_FILE = ".jobs/holds.jsonl"  # the launcher's holds: amounts, the pilot allowance, approvals in your user's words


def policy_files(ck):
    """The spending policy (.jobs/policy.json) or the installer's copy of it (tools/.policy-installed.json) in the tree,
    and the launcher's holds (.jobs/holds.jsonl): a PROBLEM that nothing clears. They hold your user's budget, pilot
    allowance and approvals, and the launcher and these checks read them from the working folder, never from git; the
    set-up command keeps them out of git add (.git/info/exclude), which does not take out a file already committed."""
    found = [p for p in POLICY_FILES if os.path.isfile(p)]
    if found:
        ck.problem("the scan", "%s %s in the hand-in: the spending policy holds your user's budget and pilot allowance, which are not "
                   "for publication, and the launcher reads it from the working folder, not from git. Take it out of the hand-in:%s"
                   % (" and ".join(found), "is" if len(found) == 1 else "are", OUT % " ".join(found)), firm=True)
    if os.path.isfile(HOLDS_FILE):
        ck.problem("the scan", "%s is in the hand-in: the launcher's holds name your user's budget, pilot allowance and approvals "
                   "(amounts and their words), which are not for publication, and the launcher and these checks read them from the "
                   "working folder, not from git. Take it out of the hand-in:%s" % (HOLDS_FILE, OUT % HOLDS_FILE), firm=True)


def trace_counts():
    """[(file, the number of records the manifest says it holds)] for each file that trace/MANIFEST.json lists."""
    try:
        files = json.load(open("trace/MANIFEST.json")).get("files", [])
        return [(f["file"], f.get("events_written")) for f in files if isinstance(f, dict) and isinstance(f.get("file"), str)]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def publish_checks(ck, allow_args, private, sessions, gitdir):
    """The checks that decide whether a tree may be published at all, run in a copy of that tree: the data rule and the
    privacy scan. tools/make_handin.py runs them before it builds; this tool runs them on what was built."""
    ct.TOP["top"] = os.getcwd()
    os.environ["GIT_DIR"] = gitdir  # only for git config user.email and user.name: your own address is not a finding
    try:
        allow = ct.Allow(allow_args.me, allow_args.allow, ct.ALLOW_FILE, git_email=True)
        allow.show_includes = False  # the data rule below lists its own lines, with their use
        for x in allow.me_open:
            ck.not_checked("your user's own address", x)
    finally:
        del os.environ["GIT_DIR"]
    data_rule(ck)
    credential_files(ck, allow)
    policy_files(ck)
    return scan(ck, allow, private, sessions)


def receipt(gitdir, sha):
    """Where the full check records that it found no PROBLEM in a commit: a file in the repository's git folder,
    never in the working folder or in the hand-in. tools/make_handin.py --export and --publish work only with it."""
    return os.path.join(gitdir, "handin-receipts", sha)


def version():
    """The version of the tools: the VERSION line of export_trace.py, beside this file."""
    try:
        return re.search(r'(?m)^VERSION = "([^"]+)"', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "export_trace.py")).read()).group(1)
    except (OSError, AttributeError):
        return "unknown"


def file_hash(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.isfile(path) else ""


def read_receipt(gitdir, sha):
    """(the receipt of a commit, '') if it is there and well formed for this version of the tools and this commit,
    else (None, why not). A receipt records what the full check was run with: the privacy inputs and the dry run."""
    path = receipt(gitdir, sha)
    if not os.path.isfile(path):
        return None, "there is no receipt for it"
    try:
        got = json.load(open(path))
        inputs = got["inputs"]
        fine = (got["commit"] == sha and isinstance(got["result"], str) and got["result"].startswith("NO PROBLEM FOUND")
                and all(isinstance(inputs[k], list) and all(isinstance(x, str) for x in inputs[k]) for k in ("me", "allow", "private"))
                and isinstance(inputs["dry_run_timeout"], int) and (inputs["no_dry_run"] is None or isinstance(inputs["no_dry_run"], str)))
    except (OSError, ValueError, LookupError, TypeError):
        return None, "its receipt cannot be read"
    if not fine:
        return None, "its receipt is not the receipt of this commit, or is not complete"
    if got.get("version") != version():
        return None, "its receipt was written by another version of the tools (%s; these are %s)" % (got.get("version"), version())
    return got, ""


def private_set(private, top):
    """The private comparison set that a check used, for its receipt: each folder (real path) and a short digest of each
    line compared. The receipt stays in the repository's git folder; it is never part of a hand-in."""
    return {"folders": sorted({os.path.realpath(os.path.join(top, f)) for f in private.folders}),
            "lines": sorted({hashlib.sha256(x.encode("utf-8", "replace")).hexdigest()[:16] for x in private.lines})}


def private_weakened(got, top):
    """'' when the private comparison set declared now (the receipt's --private folders and .final-checks-private as it is
    now) still holds every folder and every line that the receipt's check compared; else why not (a refusal)."""
    again = "run  python3 tools/final_checks.py  again (it compares the hand-in with the private set as it is now), then this"
    want = got["inputs"].get("private_set")
    if not (isinstance(want, dict) and isinstance(want.get("folders"), list) and isinstance(want.get("lines"), list)):
        return "its receipt does not record the private comparison set (written by an earlier run): %s" % again
    listed = os.path.join(top, ct.PRIVATE_FILE)
    try:
        named = [x.split("#")[0].strip() for x in open(listed, errors="replace")] if os.path.isfile(listed) else []
    except OSError as e:
        return "%s cannot be read (%s): %s" % (ct.PRIVATE_FILE, e.strerror, again)
    now = list(dict.fromkeys(list(got["inputs"]["private"]) + [os.path.join(top, x) for x in named if x]))
    gone = [f for f in now if not os.path.isdir(f)] + [f for f in want["folders"] if f not in {os.path.realpath(x) for x in now}]
    if gone:
        return ("the private comparison set is weaker than the one the check used: %s %s no longer declared or not there "
                "(--private, %s): %s" % (", ".join(gone[:4]), "is" if len(gone) == 1 else "are", ct.PRIVATE_FILE, again))
    have = private_set(ct.Private(now), top)
    lost = set(want["lines"]) - set(have["lines"])
    if lost:
        return ("the private comparison set is weaker than the one the check used: %d line(s) it compared are no longer in the "
                "private files: %s" % (len(lost), again))
    return ""


def git(*args, text=True):
    p = subprocess.run(["git", *args], capture_output=True, text=text)
    return p.returncode, (p.stdout.strip() if text else p.stdout)


def changed_files():
    """The tracked files that differ from HEAD, but for the agent configuration, which is not part of a hand-in."""
    return [x[3:] for x in subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.splitlines()
            if x[3:] and not x[3:].strip('"').startswith(AGENT_CONFIG)]


def inventory(rev):
    """The files of a commit as git itself lists them (git ls-tree -r -z: no attribute, filter or archive rule stands
    between): ([(path, mode, object id)], [what cannot be in a hand-in: links, submodules, a path listed twice])."""
    p = subprocess.run(["git", "ls-tree", "-r", "-z", rev], capture_output=True)
    if p.returncode != 0:
        return None, ["its tree cannot be read (git ls-tree failed)"]
    entries, bad, seen = [], [], set()
    for entry in p.stdout.decode("utf-8", "surrogateescape").split("\0"):
        meta, tab, path = entry.partition("\t")
        if not tab:
            continue
        mode, kind, sha = meta.split()[:3]
        if kind != "blob" or mode not in ("100644", "100755"):
            bad.append("%s is a %s" % (path, "submodule" if kind == "commit" else "symbolic link" if mode == "120000" else "entry of mode " + mode))
        elif path in seen:
            bad.append("%s is listed twice" % path)
        else:
            seen.add(path)
            entries.append((path, mode, sha))
    return entries, bad


def materialise(entries, folder):
    """Writes each file of an inventory to folder, read by its object id. Returns the paths whose object is not in
    this copy of the repository (written empty)."""
    missing, blobs = [], ct.Blobs()
    for path, mode, sha in entries:
        raw = blobs.read(sha, limit=1 << 62)[0]
        if raw is None:
            missing.append(path)
        full = os.path.join(folder, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(raw or b"")
        if mode == "100755":
            os.chmod(full, 0o755)
    blobs.close()
    return missing


def handin_state(folder, sha=None):
    """A hand-in commit (the branch handin, or the commit sha), written to folder from git's own listing of its tree:
    (its id or '', the firm PROBLEMs about it). With sha: the commit alone is judged, not whether it is stale."""
    again, named = "Build it again:  python3 tools/make_handin.py", sha
    if sha is None:
        code, sha = git("rev-parse", "--verify", "-q", "refs/heads/" + HANDIN)
        if code != 0:
            return "", ["no hand-in commit: there is no branch %s. Build it:  python3 tools/make_handin.py" % HANDIN]
    what = "the commit %s" % sha[:12] if named else "the commit of the branch %s" % HANDIN
    header = git("cat-file", "-p", sha)[1].split("\n\n")[0].splitlines()
    if not header or not header[0].startswith("tree "):
        return "", ["%s cannot be read as a commit. %s" % (what, again)]
    bad = []
    if any(x.startswith("parent ") for x in header):  # the commit's own header: a shallow clone hides no parent from it
        bad.append("%s has a parent commit, so it holds more than what was checked. %s" % (what, again))
    entries, wrong = inventory(sha)
    if entries is None:
        return sha, bad + ["%s: %s. %s" % (what, wrong[0], again)]
    if wrong:
        bad.append("%s holds what a hand-in cannot hold (%s%s). %s" % (what, "; ".join(wrong[:4]), " and %d more" % (len(wrong) - 4) if len(wrong) > 4 else "", again))
    missing = materialise(entries, folder)
    if missing:
        bad.append("%d file(s) of %s are not in this copy of the repository (%s): they cannot be checked. %s" % (len(missing), what, ", ".join(missing[:4]), again))
    try:
        manifest = json.load(open(os.path.join(folder, HANDIN_MANIFEST)))
        listed = [(str(f["path"]), int(f["size"]), str(f["sha256"])) for f in manifest["files"]]
        extra = sorted(set(manifest) - {"tool", "source_commit", "count", "bytes", "files"}) + sorted({k for f in manifest["files"] for k in f} - {"path", "size", "sha256"})
    except (OSError, ValueError, LookupError, TypeError):
        return sha, bad + ["%s holds no readable %s: it was not built by tools/make_handin.py. Build it:  "
                           "python3 tools/make_handin.py" % (what, HANDIN_MANIFEST)]
    want, have = {path: (size, digest) for path, size, digest in listed}, {}
    for path, _mode, _sha in entries:
        if path != HANDIN_MANIFEST:
            raw = open(os.path.join(folder, path), "rb").read()
            have[path] = (len(raw), hashlib.sha256(raw).hexdigest())
    differ = sorted(set(want) ^ set(have)) + sorted(k for k in set(want) & set(have) if want[k] != have[k])
    form = (["it holds fields that the tool does not write (%s)" % ", ".join(extra[:4])] if extra else []) + \
           (["it lists a path twice"] if len(want) != len(listed) else []) + \
           (["its count or its total size is not that of its list"] if manifest.get("count") != len(listed) or manifest.get("bytes") != sum(x[1] for x in listed) else [])
    if differ or form:
        bad.append("%s does not match its %s (%s). %s" % (what, HANDIN_MANIFEST, "; ".join(
            (["%d file(s) differ, first: %s" % (len(differ), differ[0])] if differ else []) + form), again))
    if named:
        return sha, bad
    head = git("rev-parse", "--verify", "-q", "HEAD")[1]
    changed = changed_files()
    if head != sha and str(manifest.get("source_commit")) != head:
        bad.append("the hand-in is stale: it was built from commit %s, and the working branch is now at %s. Build it again:  "
                   "python3 tools/make_handin.py" % (str(manifest.get("source_commit"))[:12], head[:12]))
    elif changed:
        bad.append("the hand-in is stale: tracked files changed since it was built (%s%s): %s"
                   % (", ".join(changed[:4]), " and %d more" % (len(changed) - 4) if len(changed) > 4 else "", REBUILD))
    return sha, bad


def main():
    ct.require_installed(__file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ct.add_allow_arguments(ap)
    ap.add_argument("--dry-run-timeout", type=int, default=300, metavar="SECONDS", help="the time limit of the dry run (default 300)")
    ap.add_argument("--no-dry-run", metavar="REASON", help="skip the dry run of the documented command; the reason is printed")
    ap.add_argument("--privacy-only", action="store_true", help="run the privacy scan and the data rule alone (no check of layout, results, gate or trace)")
    a = ap.parse_args()
    if a.no_dry_run is not None and not a.no_dry_run.strip():
        ap.error("--no-dry-run needs the reason, in quotes")
    only, word = a.privacy_only, "PRIVACY SCAN" if a.privacy_only else "FINAL CHECKS"
    here = os.path.dirname(os.path.abspath(__file__))
    missing = [(f, skill) for f, skill in NEEDS if not os.path.isfile(os.path.join(here, f))] if not only else []
    if missing or (not only and check_coverage is None):
        for f, skill in missing or [("check_coverage.py", "paper-reproduction")]:
            print("PROBLEM tools/%s is missing: it is a tool of the %s skill. Install the %s skill's tools into this project "
                  "(from the project root:  bash <the %s skill's folder>/scripts/install_tools.sh), then run this again."
                  % (f, skill, skill, skill))
        print("%s: PROBLEMS FOUND: do not publish. %d PROBLEM line(s). Nothing was checked: a tool it needs is missing."
              % (word, len(missing) or 1))
        sys.exit(1)
    code, top = git("rev-parse", "--show-toplevel")
    early = ""
    if code != 0 or git("rev-parse", "--verify", "-q", "HEAD")[0] != 0:
        early = "not a git repository with a commit: commit the hand-in, build it (python3 tools/make_handin.py), then run this again"
    elif os.path.realpath(top) != os.path.realpath(os.getcwd()):
        early = "run this from the project root (%s), not from a folder inside it" % top
    gitdir = os.path.abspath(git("rev-parse", "--git-dir")[1]) if not early else ""
    tmp = tempfile.mkdtemp(prefix="final-checks-tree-")
    try:
        sha, bad = ("", [early]) if early else handin_state(tmp)
        if not sha or not os.listdir(tmp):
            for x in bad:
                print("PROBLEM " + x)
            print("%s: PROBLEMS FOUND: do not publish. %d PROBLEM line(s). Nothing was checked: there is no hand-in commit to read." % (word, len(bad)))
            sys.exit(1)
        private, sessions = ct.Private(a.private, ct.PRIVATE_FILE), ct.Sessions()  # read in the working folder: what must not be published
        os.chdir(tmp)  # from here on every check reads the tree of the hand-in commit, and nothing else
        allow_hash = file_hash(ct.ALLOW_FILE)
        try:
            sessions.add(open("trace/MANIFEST.json", "rb").read())
        except OSError:
            pass
        lines, tail = checks(a, only, top, bad, private, sessions, gitdir, sha)
    finally:
        os.chdir(top if not early else os.getcwd())
        shutil.rmtree(tmp, ignore_errors=True)
    path = receipt(gitdir, sha)  # written only by a full check that judged the commit fit; removed by any run that finds a PROBLEM
    if lines:
        if os.path.exists(path):
            os.remove(path)
    elif WRITTEN:
        if os.path.exists(path):
            os.remove(path)
    elif not only:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump({"tool": "final_checks.py", "version": version(), "commit": sha, "result": tail[0], "checks": tail[1],
                       "inputs": {"me": a.me, "allow": a.allow, "private": [os.path.abspath(x) for x in a.private],
                                  "private_file_sha256": file_hash(os.path.join(top, ct.PRIVATE_FILE)), "allow_file_sha256": allow_hash,
                                  "no_dry_run": a.no_dry_run, "dry_run_timeout": a.dry_run_timeout,
                                  "private_set": private_set(private, top)}}, f, indent=1)
            f.write("\n")
    commit = "Commit %s (branch %s)." % (sha, HANDIN)
    if only:
        print("PRIVACY SCAN: %s. The other checks were not run. %s" % ("PROBLEMS FOUND: do not publish. %d PROBLEM line(s)" % len(lines) if lines else "no PROBLEM", commit))
    else:
        print("FINAL CHECKS: %s%s %s" % ("PROBLEMS FOUND: do not publish. %d PROBLEM line(s). " % len(lines) if lines else tail[0] + (": " if tail[0].startswith("NO PROBLEM FOUND") else ". "), tail[1], commit))
        if not lines and not WRITTEN:
            print(NOT_A_GUARANTEE)
        if WRITTEN and not lines:
            print("WRITTEN: %s: commit it and run the final checks again:  git add %s && git commit -m \"the checks' summary\" && "
                  "python3 tools/make_handin.py && python3 tools/final_checks.py" % (SUMMARY_FILE, SUMMARY_FILE))
    sys.exit(1 if lines else 0)


SUMMARY_FILE = "FINAL-CHECKS.md"
OVERCLAIM = re.compile(r"(?i)\ball (?:the )?(?:\d+ )?(?:final )?checks? (?:have |were |are )?(?:passed|pass|green)\b|\bno open (?:findings?|checks?|issues?|items?)\b"
                       r"|\b0 open\b(?! check\(s\) disclosed)|\bnone (?:are |is )?open\b|\bnothing (?:is |was )?(?:left )?open\b"
                       r"|\beverything (?:was |is |has been )?checked\b|\ball checked\b|\bnothing (?:was )?(?:left )?unchecked\b")


ABOUT_CHECKS = re.compile(r"(?i)final[ _-]?checks|hand-in checks?|\bthe checker\b|FINAL-CHECKS|open findings?|not checked")


LABELLED = re.compile(r"Result:|FINAL-CHECKS|final[ _-]?checks", re.I)


def labelled_lines(readme):
    """The README's lines whose counts are the hand-in's final checks by their own label: the quoted Result line, or a
    line that names the final checks or FINAL-CHECKS.md. The hard count comparison reads these and nothing else."""
    return [x for x in (readme or "").splitlines() if LABELLED.search(x)]


def about_checks(readme):
    """The README's lines about the final checks or the hand-in's own verification: its disclosure section, and any
    line that names the final checks, the hand-in checks, the checker, FINAL-CHECKS.md, open findings or not checked.
    A sentence elsewhere (a test of the paper's, a unit test) is not about them."""
    section = disclosure_section(readme or "").splitlines()
    return section + [x for x in (readme or "").splitlines() if ABOUT_CHECKS.search(x) and x not in section]


WRITTEN = []  # FINAL-CHECKS.md written by the first run, for the hand-in to carry: no receipt until the next run
ADVICE = "OPEN CHECK (advice, listed in FINAL-CHECKS.md; not a PROBLEM): "


def summary_readme_problems(readme, summary):
    """What the README says about the final checks that the committed summary does not bear out: no pointer to
    FINAL-CHECKS.md and no quote of its Result line; or a sentence that claims everything passed while the summary
    lists checks not checked or open. [] when there is no summary."""
    if not summary or "Result:" not in summary or not summary.split("Result:", 1)[1].strip():
        return []
    result = summary.split("Result:", 1)[1].strip().splitlines()[0].strip()
    text = readme or ""
    out = []
    if SUMMARY_FILE not in text and " ".join(result.split()) not in " ".join(text.split()):
        out.append("README.md neither points to %s nor quotes its Result line: write in its disclosure section the line  Checks: "
                   "%s  (or quote the line  Result: %s )" % (SUMMARY_FILE, SUMMARY_FILE, result))
    m = re.search(r"(\d+) not checked", result)
    o = re.search(r"(\d+) open check\(s\) disclosed", result)
    if (m and int(m.group(1))) or (o and int(o.group(1))):
        lines = [x for x in about_checks(text) if "Result:" not in x and " ".join(result.split()) not in " ".join(x.split())]
        said = [mm.group(0) for x in lines for mm in [OVERCLAIM.search(x)] if mm]
        if said:
            out.append("README.md says \"%s\", and %s lists %s not checked and %s open: say what it says instead, for "
                       "example by quoting its Result line:  Result: %s" % (said[0], SUMMARY_FILE, m.group(1) if m else "0",
                                                                            o.group(1) if o else "0", result))
    return out


NOT_A_GUARANTEE = "This is not a privacy guarantee: read the cleaned trace and the file list before you make the Space public."


def result_sentence(ck, problems=0):
    """The result in one sentence: the SAY TO YOUR USER line's words, and the Result line of FINAL-CHECKS.md."""
    passed, written, unchecked = ck.counts()
    names = [n for n in ck.names if n in ck.unchecked and not (ck.found.get(n) or ck.firm.get(n))]
    return "%s: %d check(s) passed, %d not checked%s, %d file(s) not inspected, %d cleared by a FORMAT: line, %d open check(s) disclosed." % (
        "PROBLEMS FOUND, do not publish: %d PROBLEM line(s)" % problems if problems else
        "no problem found, with %d open check(s) disclosed" % ck.open if ck.open else "no problem found",
        passed, unchecked, " (%s)" % "; ".join(names) if names else "", len(ck.not_inspected), written, ck.open)


LEDGER = "jobs.tsv"  # S2d: the ledger the disclosure lines read; the working folder's when the hand-in's lacks or differs


def ledger_rows(path="jobs.tsv"):
    """The rows of a ledger, split at tabs. The header is known by its content (a first line that starts "time<TAB>name"),
    not by its place: a ledger begun without one (an empty file before the first launch) keeps its first row."""
    rows = [x.rstrip("\n").split("\t") for x in open(path, errors="replace") if x.strip()]  # an empty line is no row (K2c)
    return rows[1:] if rows and rows[0][:2] == ["time", "name"] else rows


def amount(text):
    """A recorded amount (dollars, GPU-hours) as a finite number of at most 9 digits before the point, else None
    (unknown: never zero, never infinite)."""
    return float(text) if re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]+)?", text) else None


def ledger_compute():
    """(the compute line of FINAL-CHECKS.md, (GPU-hours or None, dollars or None)): from jobs.tsv of the hand-in, each
    ended job once: its GPU-hours as Lor reported them (the end line's "gpu-hours <x>"; 0 for a job that never ran),
    never derived from dollars or from time in the queue, and its reported spend. A total with a job not recorded is
    None, and the README is compared only with a complete one."""
    nothing = ("Compute: %s, so it shows no job started through the launcher. Any GPU job run for this project otherwise, or recorded "
               "only outside the hand-in, is NOT CHECKED here: its cost, approvals and outputs.")
    if not os.path.isfile("jobs.tsv"):
        return nothing % "the hand-in holds no jobs.tsv", (None, None)
    rows = ledger_rows("jobs.tsv")
    rows = [r + [""] * (7 - len(r)) for r in rows if len(r) > 4]
    if not any(r[6].startswith("launched") for r in rows):
        return nothing % "jobs.tsv holds no launch line", (None, None)
    end = {}
    for r in rows:
        if r[4] in ("SUCCEEDED", "FAILED", "CANCELLED"):
            end[r[2] or r[1]] = r  # the job's last end line, as the launcher reads it (a later line updates an earlier one)
    running = sorted({r[2] or r[1] for r in rows if r[6].startswith("launched")} - set(end))
    hours = dollars = 0.0
    no_hours = no_spend = 0
    for _job, r in end.items():
        fields = [f.strip() for f in r[6].split("; ")]
        never = any(f == "log none: the job never ran" or f == "ran-s 0" for f in fields)
        g = next((amount(m.group(1)) for f in fields for m in [re.fullmatch(r"gpu-hours (\S+)", f)] if m), None)
        if never:
            pass
        elif g is not None:
            hours += g
        else:
            no_hours += 1
        m = re.match(r"spend \$?(\S+)$", r[5].strip())
        if m and amount(m.group(1)) is not None:
            dollars += amount(m.group(1))
        elif not never:
            no_spend += 1
    line = ("Compute (jobs.tsv): %d job(s) ended; %s; $%.2f reported spend%s." % (
        len(end), "%.2f GPU-hours (Lor's record of each job; a job that never ran counts 0)" % hours if not no_hours else
        "GPU-hours not recorded for %d job(s), so no total (%.2f for the others, as Lor recorded them)" % (no_hours, hours),
        dollars, ", and %d job(s) with no spend reported" % no_spend if no_spend else ""))
    if running:  # a job launched and not ended: what it costs is not known yet, so there is no total
        line = line[:-1] + ("; %d job(s) launched with no end line (%s), so these are not totals." % (len(running), ", ".join(running[:6])))
    return line, (None if no_hours or running else hours, None if no_spend or running else dollars)


def result_records():
    """Every JSON record of results/ (its .jsonl files, one object per line), as (file, record)."""
    out = []
    for path in sorted(glob.glob("results/**/*.jsonl", recursive=True)):
        for line in open(path, errors="replace"):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                out.append((path, row))
    return out


def units_text():
    """(the line of FINAL-CHECKS.md on units with more than one record, one line per such unit, the reasons of a choice):
    from the collector's fields of the records of results/ ("unit", "unit_records" from declared keys; "superseded"
    with "superseded_reason" only by the collector's --use-latest). Every record counts unless the user chose."""
    recs = [r for _p, r in result_records()]
    units = {}
    for r in recs:
        if isinstance(r.get("unit"), str) and isinstance(r.get("unit_records"), int) and r["unit_records"] > 1:
            units.setdefault(r["unit"], []).append(r)
    chosen = list(dict.fromkeys(str(r.get("superseded_reason")).strip() for r in recs
                                if r.get("superseded") is True and str(r.get("superseded_reason") or "").strip()))
    loose = sum(1 for r in recs if r.get("superseded") is True and not str(r.get("superseded_reason") or "").strip())
    lines = ["%s: %s" % (u, "; ".join("%s%s" % (x.get("log") or "a log not named", " (first)" if x.get("first") is True else "")
                                      for x in rs)) for u, rs in units.items()]
    if loose:
        lines.append("%d record(s) marked superseded with no reason (not chosen explicitly): counted" % loose)
    line = "Units with more than one record: %d (%s)" % (len(units), "the latest used, by choice: '%s'" % "'; '".join(chosen)
                                                        if chosen else "all counted")
    return line, lines, chosen


NO_LOG = re.compile(r"^\s*[-*]?\s*(\S+): no log: \S")


def jobs_without_log():
    """The jobs of jobs.tsv that started and have neither a log in the hand-in nor a line "<job name>: no log: <reason>"
    in a file under logs/. Each job is taken by its ID: the log its end line names ("log <path>") first; then a file
    under logs/ named exactly as the job (<name>.log, .txt, .gz ...) or a log with the marker JOB END ... job=<name>,
    the name matched whole, and only when no other job of the ledger has that name. A job whose end line says it never
    ran (log none: the job never ran) needs no log."""
    if not os.path.isfile("jobs.tsv"):
        return []
    rows = ledger_rows("jobs.tsv")
    rows = [r + [""] * (7 - len(r)) for r in rows if len(r) > 4]
    launches = list(dict.fromkeys((r[2] or r[1], r[1]) for r in rows if r[6].startswith("launched")))
    ends = {}
    for r in rows:
        if r[4] in ("SUCCEEDED", "FAILED", "CANCELLED"):
            ends.setdefault(r[2] or r[1], []).append(r[6])
    logs = [os.path.join(d, f) for d, _s, fs in os.walk("logs") for f in fs] if os.path.isdir("logs") else []
    text = {}
    for f in logs:
        try:
            text[f] = open(f, errors="replace").read(1 << 20)
        except OSError:
            text[f] = ""
    excused = {m.group(1) for t in text.values() for line in t.splitlines() for m in [NO_LOG.match(line)] if m}
    count = collections.Counter(name for _i, name in launches)
    missing = []
    for job, name in launches:
        notes = ends.get(job, [])
        if any(re.search(r"(?:^|; )log none: the job never ran|(?:^|; )ran-s 0(?:;|$)", n) for n in notes) or name in excused or job in excused:
            continue
        named = [m.group(1) for n in notes for m in [re.search(r"(?:^|; )log ([^;\s]+)", n)] if m]
        if any(os.path.isfile(p) for p in named):
            continue
        if count[name] == 1 and (any(re.sub(r"(\.(?:log|txt|out|gz|jsonl))+$", "", os.path.basename(f)) == name for f in logs)
                                 or any(re.search(r"JOB END exit=\S+ job=%s(?=\s|$)" % re.escape(name), t, re.M) for t in text.values())):
            continue
        missing.append(name if count[name] == 1 else "%s (%s)" % (name, job))
    return missing


def cited_logs_missing(outside=None):
    """The job logs that the records of results/ cite ("log", "superseded_by") and the hand-in does not hold. A local
    path outside the hand-in (absolute, ~/, ../) goes to outside, when given: a reader cannot get it either."""
    missing = {}
    for path, r in result_records():
        for k in ("log", "superseded_by"):
            v = r.get(k)
            if not (isinstance(v, str) and v.strip()) or "://" in v:
                continue
            v = v.strip()
            if v.startswith(("/", "~")) or not committed(v) and os.path.normpath(v).startswith(".."):
                if outside is not None:
                    outside.setdefault(v, path)
            elif not os.path.exists(v):
                missing.setdefault(v, path)
    return missing


RECORDED = [(re.compile(r"approved-usd (\S+) \(approved: (.*)\)"), lambda m: "approved $%s: \"%s\"" % (m.group(1), m.group(2))),
            (re.compile(r"no-gate \((.*)\)"), lambda m: "launched without a passed gate: \"%s\"" % m.group(1)),
            (re.compile(r"policy-waived \((.*)\)"), lambda m: "spending policy waived: \"%s\"" % m.group(1)),
            (re.compile(r"policy-edited \((.*)\)"), lambda m: "spending policy edited by hand since install (%s)" % m.group(1)),
            (re.compile(r"pilot-allowance-usd (\S+) \(words: (.*)\)"), lambda m: "pilot allowance set to $%s: \"%s\"" % (m.group(1), m.group(2))),
            (re.compile(r"policy-removed \((.*)\)"), lambda m: "spending policy removed by hand since install; the launcher held by %s" % m.group(1)),
            (re.compile(r"unpriced-ok \((.*)\)"), lambda m: "launched without a known price: \"%s\"" % m.group(1)),
            (re.compile(r"advice approved-words-not-in-decisions"), lambda m: "the --approved words are not in decisions.md")]


def approval_form(text):
    """Words in one comparable form, whichever release's launcher cleaned them for jobs.tsv: every item separator,
    comma, line break and run of white space is one space; lower case."""
    return " ".join(re.sub(r"[;,\t\r\n\x0b\x0c\x1c-\x1e\x85\u2028\u2029]+", " ", text or "").split()).lower()


def recorded_for_user(path="jobs.tsv"):
    """What the agent recorded on its user's behalf, from the launch lines of jobs.tsv (a note that starts with
    "launched": fields separated by "; "), in order: each approval with its amount and words, each launch without a
    passed gate and its reason, a waiver, a policy edited by hand, approval words that decisions.md does not hold."""
    if not os.path.isfile(path):
        return []
    out = []
    for r in ledger_rows(path):
        if len(r) > 6 and r[6].startswith("launched"):
            for field in r[6].split("; "):
                if field.strip() == "advice approved-words-not-in-decisions":  # looked at again now, at hand-in
                    words = next((m.group(1) for f in r[6].split("; ") for m in [re.fullmatch(r"approved-usd \S+ \(approved: (.*)\)", f.strip())] if m), "")
                    # like with like: jobs.tsv keeps the words cleaned (';' and line breaks to ',') and cut at 160 characters
                    said, cut = approval_form(words), len(words) >= 160
                    now = os.path.isfile("decisions.md") and said and said in approval_form(open("decisions.md", errors="replace").read())
                    out.append("%s: at launch (%s) the launcher did not find the --approved words in decisions.md; %s" % (
                        r[1], r[0], ("they are there now (their first 160 characters, as jobs.tsv keeps them)" if cut else "they are there now")
                        if now else "they are still not there"))
                    continue
                for pattern, say in RECORDED:
                    m = pattern.fullmatch(field.strip())
                    if m:
                        out.append("%s: %s" % (r[1], say(m)))
    none = no_policy_line() if path == LEDGER else ""
    out += [none] if none else []
    return list(dict.fromkeys(out))


GATE_AT_LAUNCH = re.compile(r"results-check (failed|incomplete) at launch \((.*)\)")
# S2h: the note names the latest failed or incomplete run first, with its file and time; older notes hold the reason only.
GATE_RUN = re.compile(r"(\S+), (\d{1,2}:\d{2}(?: UTC)?): (.*)")  # "<file>, <HH:MM>: <reason>[, PASSED on N run(s) (<file>[, <HH:MM>])]" (619142d9 wrote "PASSED earlier")


def gate_at_launch_lines(path="jobs.tsv"):
    """S2: each launch that the launcher let go past the pilot allowance with a results check that had failed or was
    incomplete (its note "results-check failed at launch (<reason>)"): the reason, and the approval that covered it,
    with its words and the time of the launch line that recorded it, or the waiver. An open check for the user to
    decide; one line per such launch whenever the ledger has the note."""
    if not os.path.isfile(path):
        return []
    out, approval, waiver = [], None, None
    for r in ledger_rows(path):
        if len(r) < 7 or not r[6].startswith("launched"):
            continue
        fields = [f.strip() for f in r[6].split("; ")]
        for f in fields:
            m = re.fullmatch(r"approved-usd (\S+) \(approved: (.*)\)", f)
            approval = (m.group(1), m.group(2), r[0]) if m else approval
            m = re.fullmatch(r"policy-waived \((.*)\)", f)
            waiver = (m.group(1), r[0]) if m else waiver
        for f in fields:
            m = GATE_AT_LAUNCH.fullmatch(f)
            if not m:
                continue
            if approval:
                cover = "the latest approval in jobs.tsv up to that launch: $%s, recorded at %s with the words \"%s\"" % (approval[0], approval[2], approval[1])
            elif waiver:
                cover = "none in jobs.tsv; the spending policy waived at %s with the words \"%s\"" % (waiver[1], waiver[0])
            else:
                cover = "none in jobs.tsv"
            # S2d: "past the pilot allowance" only where it was: without a waiver the launcher lets a priced launch go
            # with this note only past the allowance; under a waiver (this launch's or an earlier one) it does not look.
            how = ("under the waiver of the spending policy" if waiver else
                   "with a price not known (--unpriced-ok)" if any(f.startswith("unpriced-ok (") for f in fields) else
                   "past the pilot allowance")
            run = GATE_RUN.fullmatch(m.group(2))
            which = " (its latest run, %s, %s)" % (run.group(1), run.group(2)) if run else ""
            out.append("%s, launched %s %s, with the results check %s at launch%s: %s. Approval: %s. "
                       "Decide with your user whether the results stand" % (r[1], r[0], how, m.group(1), which,
                                                                          # S2h-1: no ordering word that the launcher did not compute
                                                                          (run.group(3) if run else m.group(2)).replace(", PASSED earlier on ", ", PASSED on "),
                                                                          cover))
    return out


LEDGER_GAP = ([], [])  # (lines to print, lines for FINAL-CHECKS.md): set by checks() from ledger_gap()
HOLDS = []  # S2j: the holds after a check that ran after the approved plan, and how each was passed: set by checks()


def valid_hold(h):
    """S2j-1 (H2): a line of .jobs/holds.jsonl as the launcher validates it: a dict, a time it can parse (with or without
    sub-seconds), a known kind, every field of its type, amounts finite and not negative, an id of 12 hex characters and
    asks_answer a bool where present. Anything else: None (the line is ignored whole)."""
    def amount_ok(x, none=False):
        return (none and x is None) or (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x >= 0)
    if not isinstance(h, dict) or not isinstance(h.get("time"), str) or h.get("kind") not in ("s2j", "policy"):
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", h["time"]):
        return None
    try:
        time.strptime(h["time"].split(".")[0].rstrip("Z"), "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return None
    if not (isinstance(h.get("plan_line"), (str, type(None))) and amount_ok(h.get("total_usd")) and amount_ok(h.get("allowance_usd"))
            and amount_ok(h.get("approved_usd"), none=True) and isinstance(h.get("approved_words"), (str, type(None)))):
        return None
    if "id" in h and not (isinstance(h["id"], str) and re.fullmatch(r"[0-9a-f]{12}", h["id"])):
        return None
    if "asks_answer" in h and not isinstance(h["asks_answer"], bool):
        return None
    return h


def s2j_lines(top):
    """S2j: each hold of the launcher because a results check failed (or was incomplete) after the plan the user approved
    ("s2j" lines of .jobs/holds.jsonl: the hand-in's, else the working folder's), and how it was passed: the launch whose
    ledger note says "approved-after-hold <time> id <id>" with that hold's id (S2j-1: by id only), with the approval's
    amount and words and the launch's time. Older lines and notes without an id are matched by time, unless two holds
    share that time: then the attribution is said to be ambiguous. A malformed line is ignored whole; no holds.jsonl and
    no such note: [] (as before)."""
    holds = []
    for path in (os.path.join(".jobs", "holds.jsonl"), os.path.join(top, ".jobs", "holds.jsonl")):
        if os.path.isfile(path):
            for line in open(path, errors="replace"):
                try:
                    h = valid_hold(json.loads(line))
                except (ValueError, RecursionError):
                    h = None
                if h is not None:
                    holds.append(h)
            break
    notes = []  # (hold time, hold id or None, job, launch time, amount, words)
    for r in (ledger_rows(LEDGER) if os.path.isfile(LEDGER) else []):
        if len(r) < 7 or not r[6].startswith("launched"):
            continue
        fields = [f.strip() for f in r[6].split("; ")]
        m = next((m for f in fields for m in [re.fullmatch(r"approved-after-hold (\S+)(?: id ([0-9a-f]{12}))?", f)] if m), None)
        if m:
            ap = next((a for f in fields for a in [re.fullmatch(r"approved-usd (\S+) \(approved: (.*)\)", f)] if a), None)
            notes.append((m.group(1), m.group(2), r[1], r[0], ap.group(1) if ap else "?", ap.group(2) if ap else ""))
    times = collections.Counter(h["time"] for h in holds)
    used, out = set(), []
    for h in holds:
        if h["kind"] != "s2j":
            continue
        if h.get("id"):
            hits = [n for n in notes if n[1] == h["id"]]
        else:
            hits = [n for n in notes if n[1] is None and n[0] == h["time"]]
        what = "%s: a results check ran after the plan your user approved (%s; a total of $%.2f)" % (  # 0.8.6: no allowance (it shows the budget)
            h["time"] + (" (id %s)" % h["id"] if h.get("id") else ""), h.get("plan_line") or "no plan line recorded", h["total_usd"])
        if hits and not h.get("id") and times[h["time"]] > 1:
            used.update(hits)
            out.append("held at %s; which launch answered it is ambiguous (%d holds share that time and the note names no id): %s"
                       % (what, times[h["time"]], ", ".join("%s, launched %s" % (n[2], n[3]) for n in hits)))
            continue
        used.update(hits)  # S2j-2 (H1b): every launch that cites this hold, each with its own approval
        out.append("held at %s; %s" % (what, "; and by ".join("%s, launched %s, with your user's new approval $%s: \"%s\"" % n[2:] for n in hits)
                                        .join(["passed by ", ""]) if hits else "no launch in jobs.tsv answers it"))
    out += ["held at %s%s (the hold is not in .jobs/holds.jsonl): passed by %s, launched %s, with your user's new approval $%s: \"%s\""
            % ((n[0], " (id %s)" % n[1] if n[1] else "") + n[2:]) for n in notes if n not in used]
    return out


def working_ledger(top):
    """S2d: when the working folder holds a jobs.tsv that the judged commit lacks, or one that differs from the committed
    one, the disclosure lines (approvals, waivers, launches past a failed check) are read from the working folder's
    (LEDGER is set to it), and one open check says so. [] when the hand-in's ledger is the working one."""
    global LEDGER
    LEDGER = "jobs.tsv"
    work = os.path.join(top, "jobs.tsv")
    if os.path.realpath(work) == os.path.realpath("jobs.tsv") or not os.path.isfile(work):
        return []
    mine = open(work, "rb").read()
    hand = open("jobs.tsv", "rb").read() if os.path.isfile("jobs.tsv") else None
    if hand == mine:
        return []
    LEDGER = work
    state = ("missing (not committed, or ignored by git)" if hand is None else
             "older than the working folder's (it holds only its first lines)" if mine.startswith(hand) else
             "not the same as the working folder's")
    return ["the hand-in's jobs.tsv is %s: the lines on approvals, waivers and launches past a failed check are read from the "
            "working folder's jobs.tsv. To hand in the ledger itself: git add -f jobs.tsv, commit, and build the hand-in again" % state]


def ledger_gap(top):
    """The hand-in's ledger (jobs.tsv of the hand-in commit) against two independent witnesses, which never stand in for
    it: the launcher's own record outside the project (my_jobs.own_launches(), the jobs launched from this folder) and
    the working folder's jobs.tsv. What either holds and the hand-in's lacks is a gap to show: the jobs, what was
    recorded on the user's behalf, and the jobs Lor lists for the names' prefix (my_jobs.py, read only), or that this
    list could not be read. ([], []) when nothing lacks."""
    def launch_rows(path):
        rows = ledger_rows(path) if os.path.isfile(path) else []
        return [r for r in rows if len(r) > 6 and r[6].startswith("launched")]
    hand = launch_rows("jobs.tsv")
    ids, names = {r[2] for r in hand}, {r[1] for r in hand}
    state = ("missing" if not os.path.isfile("jobs.tsv") else "emptied (no launch line)" if not hand else
             "shortened (%d launch line(s))" % len(hand))
    out, unread = [], ""
    try:
        import my_jobs  # the experiment-jobs skill's tool, beside this one
        here = os.path.realpath(top)
        rec = [(i, n) for i, n, f in my_jobs.own_launches() if os.path.realpath(f) == here][::-1]  # oldest first
    except Exception as e:  # noqa: BLE001  (no tool, or a record that cannot be read: said, not taken as empty)
        rec, unread = [], type(e).__name__
    lacking = [(i, n) for i, n in rec if i not in ids and n not in names]
    if lacking or (rec and len(hand) < len(rec)):
        out.append("the ledger jobs.tsv is %s: the launcher recorded %d job(s) launched from this project folder, and it lacks %s. "
                   "Committed spend and recorded approvals count only what jobs.tsv holds" % (
                       state, len(rec), ", ".join("%s (%s)" % (n, i) for i, n in lacking[:8]) or "none of them by name"))
    work = os.path.join(top, "jobs.tsv")
    if os.path.realpath(work) != os.path.realpath("jobs.tsv") and os.path.isfile(work):
        extra = [r for r in launch_rows(work) if r[2] not in ids]
        said = [x for x in recorded_for_user(work) if x not in recorded_for_user("jobs.tsv")]
        if extra or said:
            out.append("the working folder's jobs.tsv holds what the hand-in's (%s) lacks: %s%s%s" % (
                state if (not hand or not os.path.isfile("jobs.tsv")) else "%d launch line(s)" % len(hand),
                "%d launch line(s) (%s)" % (len(extra), ", ".join(r[1] for r in extra[:8])) if extra else "",
                "; " if extra and said else "", "recorded on your user's behalf there: " + "; ".join(said[:8]) if said else ""))
    if unread:  # the witness could not be read: the comparison was not made, and that is said, also in FINAL-CHECKS.md
        out.append("the launcher's own record of launches from this folder could not be read (%s): jobs.tsv was not compared with "
                   "it (not checked)" % unread)
    if not out:
        return [], []
    if rec:
        allnames = [n for _i, n in rec]
        prefix = os.path.commonprefix(allnames)
        if len(prefix) < 3:
            prefix = allnames[0].split("-")[0] + "-" if "-" in allnames[0] else allnames[0][:3]
        try:
            got = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "my_jobs.py"), prefix],
                                 cwd=top, capture_output=True, text=True, timeout=120)
            listed = sorted({w.strip(",;:") for x in got.stdout.splitlines() for w in x.split() if w.startswith(prefix)} - names - set(allnames)) \
                if got.returncode == 0 and "RECEIPTS ONLY" not in got.stdout and "could not be read" not in got.stdout else None
            partial = " (Lor's listing was not complete: only the newest jobs were read)" if listed is not None and "Only your newest" in got.stdout else ""
        except (OSError, subprocess.SubprocessError):
            listed, partial = None, ""
        # Lor lists every job of the account under that prefix, other projects' too: only their count is shown, here and in
        # FINAL-CHECKS.md (what the agent is shown can reach the trace).
        if listed is None:
            out.append("Lor's jobs for the prefix %s could not be read (my_jobs.py)" % prefix)
            return ["LEDGER (in FINAL-CHECKS.md; tell your user): " + x for x in out], out
        out.append("Lor lists %d more job(s) of this account for the prefix %s, beyond jobs.tsv (their names are not shown: they may "
                   "be other projects'; your user can look in the Task's Compute section)%s" % (len(listed), prefix, partial))
    return ["LEDGER (in FINAL-CHECKS.md; tell your user): " + x for x in out], out


def policy_terms():
    """The allowance and budget of the spending policy that the hand-in holds (.jobs/policy.json, else the installer's
    copy tools/.policy-installed.json), as words; '' when it holds neither."""
    for path in (".jobs/policy.json", "tools/.policy-installed.json"):
        try:
            pol = json.load(open(path))
        except (OSError, ValueError):
            continue
        if isinstance(pol, dict) and pol.get("pilot_allowance_usd") is not None:
            return "allowance $%s%s" % (pol["pilot_allowance_usd"], ", budget $%s" % pol["budget_usd"] if pol.get("budget_usd") else "")
    return ""


def launch_fields(pattern, path=None):
    """(job name, the field's group) for each launch line of jobs.tsv whose note has a field that matches pattern."""
    path = path or LEDGER
    if not os.path.isfile(path):
        return []
    rows = ledger_rows(path)
    return [(r[1], m.group(1) if m.groups() else "") for r in rows if len(r) > 6 and r[6].startswith("launched")
            for f in r[6].split("; ") for m in [re.fullmatch(pattern, f.strip())] if m]


WORK = {"top": ""}  # the working folder (the project root), set by checks(): the spending policy lies there, out of the hand-in


def no_policy_line():
    """When the hand-in shows the reproduction tools installed by an installer that writes a spending policy, launches
    in jobs.tsv and no waiver, and the working folder has its .jobs/ folder but neither policy file (the installer
    writes them there; they are kept out of the hand-in): one line that says so and how to restore it; '' otherwise.
    A folder without .jobs/ (a fresh clone, which never holds the policy) gives '': the line must not depend on where
    the check runs, since the hand-in carries it."""
    try:
        head = open("tools/.installed-paper-reproduction", errors="replace").readline()
    except OSError:
        return ""
    if re.search(r"version 0\.1\.0\b", head) or not WORK["top"] or not os.path.isdir(os.path.join(WORK["top"], ".jobs")) \
            or any(os.path.isfile(os.path.join(d, p)) for d in (".", WORK["top"]) for p in POLICY_FILES):
        return ""
    if launch_fields(r"launched.*") and not launch_fields(r"policy-waived \((.*)\)") and not launch_fields(r"policy-removed \((.*)\)"):
        return ("the reproduction tools are installed and jobs.tsv records launches and no waiver, but the working folder holds no "
                "spending policy (.jobs/policy.json, tools/.policy-installed.json): whether a launch ran under the hold is not shown "
                "here. To restore it, run the set-up again:  bash <the hf-repro-helper skill's folder>/scripts/install_tools.sh "
                "--budget-usd N  (your user's budget)")
    return ""


def waiver_line():
    """The first waiver of jobs.tsv: its words, when it was given, and the launches and reported spend from then on (the
    waiver lifts the hold for every later launch of the project)."""
    rows = [r + [""] * (7 - len(r)) for r in ledger_rows(LEDGER) if len(r) > 4]
    launch = [r for r in rows if r[6].startswith("launched")]
    first = next((i for i, r in enumerate(launch) for f in r[6].split("; ") if re.fullmatch(r"policy-waived \((.*)\)", f.strip())), None)
    if first is None:
        return "waived"
    words = next(m.group(1) for f in launch[first][6].split("; ") for m in [re.fullmatch(r"policy-waived \((.*)\)", f.strip())] if m)
    after = launch[first:]
    ids = {r[2] or r[1] for r in after}
    ends = {}
    for r in rows:
        if r[4] in ("SUCCEEDED", "FAILED", "CANCELLED") and (r[2] or r[1]) in ids:
            ends[r[2] or r[1]] = r
    spend = [amount(m.group(1)) for r in ends.values() for m in [re.match(r"spend \$?(\S+)$", r[5].strip())] if m]
    known = [x for x in spend if x is not None]
    return ("waived at the launch of %s (%s), recorded with the words \"%s\"; from then on %d launch(es), that one included, with "
            "$%.2f reported spend for %d of them%s" % (launch[first][1], launch[first][0], words[:200], len(after), sum(known), len(known),
                                                 " (the others: no spend reported)" if len(known) < len(after) else ""))


def policy_line():
    """One line on the spending policy, from the launch lines of jobs.tsv (the last launch that recorded the policy file
    edited or removed by hand since install) and the policy the hand-in holds (its allowance and budget)."""
    terms = policy_terms()
    if not os.path.isfile(LEDGER):
        return "Spending policy: no launch recorded (no jobs.tsv in the hand-in)%s." % ("; " + terms if terms else "")
    launches = launch_fields(r"launched.*")
    removed = launch_fields(r"policy-removed \((.*)\)")
    edited = launch_fields(r"policy-edited \((.*)\)")
    if removed:
        return "Spending policy: removed by hand since install; the launcher held by %s (the launch of %s)." % (removed[-1][1], removed[-1][0])
    if edited:
        return "Spending policy: edited by hand since install (%s), as the launch of %s recorded it%s." % (
            edited[-1][1], edited[-1][0], "; " + terms if terms else "")
    waived = launch_fields(r"policy-waived \((.*)\)")
    if waived:  # a launch that recorded a waiver did not run under the hold: never "as installed, at each launch"
        return "Spending policy: %s%s." % (waiver_line(), "; " + terms if terms else "")
    if no_policy_line():
        return "Spending policy: none in the working folder, and no waiver in jobs.tsv (not shown whether a launch ran under the hold)."
    return ("Spending policy: as installed%s, at each of the %d launch(es) in jobs.tsv." % (" (%s)" % terms if terms else "", len(launches))
            if launches else "Spending policy: no launch recorded in jobs.tsv%s." % ("; " + terms if terms else ""))


DEVICE_BEFORE = re.compile(r"(?i)\b(?:RTX|GTX|Quadro|Tesla|Titan|Radeon|Instinct|MI|Arc)\s*$")
# FU12b: between the number and "GPU-hours", each optional and in this order: one qualifier word, one device name
# (0.25 billed H100 GPU-hours). The device name is never the quantity.
GH_BETWEEN = (r"(?:(?:billed|metered|charged|used|total)\s+)?"
              r"(?:(?:(?:RTX|GTX|Quadro|Tesla|Titan|Radeon|Instinct|MI|Arc)\s*[A-Z]{0,2}[0-9]{2,4}[A-Z]{0,3}|[A-Z]{1,3}[0-9]{1,4}[A-Z]{0,2})\s+)?")


def cost_advice(readme, numbers):
    """A check: line when the README's Cost section states GPU-hours or dollars of compute far from the ledger's."""
    if not numbers or not readme or numbers == (None, None):
        return ""
    m = re.search(r"(?ims)^#{1,6}[ \t]*cost\b.*?$(.*?)(?=^#{1,6}[ \t]+\S|\Z)", readme)
    if not m:
        return ""
    text = m.group(1)
    gh = next((m for m in re.finditer(r"(?<![\w.])([0-9]+(?:\.[0-9]+)?)\s*" + GH_BETWEEN + r"GPU[- ]hours?", text, re.I)  # a number standing alone,
               if not DEVICE_BEFORE.search(text[:m.start()])), None)                         # not a device's (H100, RTX 4090)
    usd = re.search(r"\$\s*([0-9]+(?:\.[0-9]+)?)", text)
    hours, dollars = numbers
    off = []
    if gh and hours is not None and abs(float(gh.group(1)) - hours) > max(0.25, 0.25 * hours):
        off.append("%s GPU-hours (the ledger: %.2f)" % (gh.group(1), hours))
    if usd and dollars is not None and abs(float(usd.group(1)) - dollars) > max(0.10, 0.10 * dollars):
        off.append("$%s of compute (the ledger: $%.2f reported)" % (usd.group(1), dollars))
    return ("check: the README's Cost says %s: give the ledger's numbers (FINAL-CHECKS.md), or say why yours differ" % "; ".join(off)) if off else ""


def gate_line():
    """What the passed results gate covered, from results/gate.json: its runs and its arms (the --by field of its rows,
    the gate's own reference rows left out), so that a gate run on a subset of arms shows; '' otherwise."""
    try:
        gate = json.load(open("results/gate.json"))
    except (OSError, ValueError):
        return ""
    if not isinstance(gate, dict) or gate.get("status") != "passed" or not isinstance(gate.get("rows"), list):
        return ""
    by = gate_by(gate)
    rows = [r for r in gate["rows"] if isinstance(r, dict) and not r.get("reference")]
    arms = sorted({str(r[by]) for r in rows if r.get(by) not in (None, "")})
    n = gate.get("checked_rows") if isinstance(gate.get("checked_rows"), int) and not isinstance(gate.get("checked_rows"), bool) else len(rows)
    return "Gate (results/gate.json): passed on %d run(s) of arm(s) %s." % (n, ", ".join(arms) or "none named")


def summary_text(ck):
    """The checks' summary that the hand-in carries: the result in the words of the SAY TO YOUR USER line, what was not
    checked, and what was cleared or disclosed. It names no commit, so that the commit that carries it gets the same."""
    out = ["# Final checks", "", "Written by tools/final_checks.py on the hand-in commit that carries this file. Do not edit it.", "",
           "Result: " + result_sentence(ck), "", NOT_A_GUARANTEE, "", ledger_compute()[0], policy_line()] + [x for x in [gate_line()] if x]
    units, unit_list, chosen = units_text()
    out += [units + "."] + ["- " + x for x in unit_list]
    if ck.advice:
        out += ["", "Open checks (advice: in this release a check that reads free text does not decide the result; look at each):"] + \
            ["- " + " ".join(x.split()) for x in ck.advice]
    out += ["",
           "## Recorded on your user's behalf: read it, and confirm with your user that they said this", ""]
    said = recorded_for_user(LEDGER) + HOLDS + LEDGER_GAP[1] + ["kept by your user: %s: %s (named like a store of logins; read and kept)" % kv for kv in KEPT] + ["Only the latest record of each unit is used, by the choice --use-latest '%s': the "
                                                  "earlier records stay in results/, marked superseded" % x for x in units_text()[2]]
    out += ["- " + x for x in said] if said else ["Nothing: no approval, launch without a passed gate, waiver or policy edit in jobs.tsv."]
    texts = [x for name in ck.names for x in ck.unchecked.get(name, [])]
    if texts:
        out += ["", "Not checked:"] + ["- " + " ".join(x.split()) for x in texts]
    if ck.not_inspected:
        out += ["", "Files not inspected (no scan could read them; look at each yourself before the Space is public):"] + \
            ["- %s: %s" % (p, w) for p, w in ck.not_inspected]
    if ck.accepted:
        out += ["", "Cleared as written, or open and disclosed:"] + ["- " + " ".join(x.split()) for x in ck.accepted if not x.startswith("  ")]
    return "\n".join(out) + "\n"


def checks(a, only, top, bad, private, sessions, gitdir, sha):
    """Every check, in a copy of the hand-in commit's tree (the current folder); prints all but the last line. Returns
    (the PROBLEM lines, (the words of a pass, the counts))."""
    ck, notes = Checks(), []
    WORK["top"] = top
    ck.ran("the hand-in commit")
    for x in bad:
        ck.problem("the hand-in commit", x, firm=True)
    readme = open("README.md", errors="replace").read() if os.path.isfile("README.md") else None
    if not only:
        verdicts = layout_checks(ck, readme)
        ck.ran("coverage.md")
        more, notes = coverage_problems()
        for x in [n for n in notes if n.startswith("NOT CHECKED: ")]:
            ck.not_checked("coverage.md", x[len("NOT CHECKED: "):])
        notes = [n for n in notes if not n.startswith("NOT CHECKED: ")]
        more = verified_check(ck, more)
        for x in more:
            if not ((x == "coverage: no verdict found in README.md" or " verdict lines in README.md say different things" in x)
                    and ck.found.get("one verdict")):  # one cause, one line
                ck.problem("coverage.md", x)
        gaps = next((m.group(1).strip() for m in (re.search(r"not original: (.*)", x) for x in notes) if m), "")
        if verdicts == {"falsified"}:
            falsified_checks(ck, readme, gaps)
        read = any("rows original" in x for x in notes)  # the table was read: its rows say what ran
        if verdicts == {"verified"} and not read:  # missing evidence is an open check of substance, whatever FORMAT: line there is
            ck.problem("verified: the matched intervention", "the verdict is verified, but no coverage table could be read (coverage.md, in the "
                       "form that tools/check_coverage.py --new writes), so nothing here shows that the method's own run and its matched "
                       "intervention ran. A FORMAT: line settles the form of the table, not this. Ways out: give the table in coverage.md; "
                       "or the verdict is not verified (inconclusive, say), and what was verified is stated apart.",
                       short="the verdict is verified, and no coverage table that the check can read shows that the method's own run and its matched intervention ran")
        if verdicts == {"falsified"} and not read:
            ck.problem("falsified: matched settings", "the verdict is falsified, but no coverage table could be read (coverage.md, in the form "
                       "that tools/check_coverage.py --new writes), so nothing here shows matched settings. A FORMAT: line settles the form "
                       "of the table, not this. Ways out: give the table in coverage.md; or write the verdict inconclusive and say what "
                       "was shown on what you ran.",
                       short="the verdict is falsified, and no coverage table that the check can read shows matched settings")
        facts = dict(kv.rsplit(" = ", 1) for x in notes if x.startswith("Required facts: ") for kv in x[len("Required facts: "):].split("; "))
        facts = facts or required_facts()  # hf-repro-helper 0.7.4 (adaptation layer): the paper-reproduction skill's tool prints no such line
        if facts.get("table not readable") and verdicts & {"verified", "falsified"}:  # hf-repro-helper 0.7.4: never read as absent
            ck.problem("the verdict's evidence", "coverage.md is not readable as a table: line(s) %s inside it are not a row (a row is  | What "
                       "| The paper | This reproduction | Original or substitute | Reason |, the outer pipes optional). A fact on such a "
                       "line was not read, so the verdict's evidence was not checked. Write each line as a row of five cells." % facts["table not readable"],
                       short="coverage.md is not readable as a table (line(s) %s)" % facts["table not readable"])
        labels, verdict = dict(check_coverage.ROWS + check_coverage.QUESTIONS), next(iter(verdicts)) if len(verdicts) == 1 else ""
        for key in REQUIRED.get(verdict, ()) if read else ():  # each fact the verdict needs: present, absent or invalid
            name = "verified: the matched intervention" if verdict == "verified" else "falsified: matched settings"
            state, label = facts.get(labels[key], "absent"), labels[key]
            if state == "present" or (key == "method" and any("the method's number is missing" in x for x in ck.found.get(name, []))) \
                    or (state == "not run" and verdict == "falsified"):  # refused apart, with the rows that are not original
                continue
            if state == "not run" and key == "controls":
                ck.problem(name, "the verdict is verified, but the coverage table's row '%s' says not run. Ways out: run them; if the paper "
                           "itself has no control, write none in both cells and original (you did what the paper did); if the claim's "
                           "criterion does not rest on the controls, hand in with this check disclosed." % label,
                           short="the verdict is verified, and the controls were not run")
                continue
            if state == "not run":
                ck.problem(name, "the verdict is verified, but the coverage table's row '%s' says not run: an essential part of the claim was "
                           "not tested, so what you ran may be verified and the claim itself is not. Ways out: run it; or write the verdict "
                           "inconclusive, and say what was verified on what you ran." % label,
                           short="the verdict is verified, and the coverage table's row '%s' says not run" % label)
                continue
            ck.problem(name, "the verdict is %s, but the coverage table's row '%s' is %s, and %s needs it: without it nothing here shows "
                       "%s. A FORMAT: line settles the layout of the table, not a fact that is missing. Ways out: fill that row in "
                       "coverage.md; or write the verdict inconclusive and say what was shown on what you ran."
                       % (verdict, label, "not there" if state == "absent" else "there and not valid (a cell is empty or cannot be read, or a reason is missing)", verdict,
                          "that the method's own run and its matched intervention ran" if key in ("method", "matched intervention") else
                          "what the claim was tested on" if verdict == "verified" else "matched settings for it"),
                       short="the verdict is %s, and the coverage table's row '%s' is %s" % (verdict, label, "missing" if state == "absent" else "not valid"))
        for n, word in contradictions(readme or "", verdict) if verdict else ():
            ck.problem("the verdict's evidence", "README.md line %d gives another verdict on the paper's claim (%s) than its first lines (%s): one "
                       "claim has one verdict. Keep the one that your evidence supports. A verdict on something else names its subject in "
                       "its label, as in  Verdict (released code): %s" % (n, word, verdict, word),
                       short="README.md line %d gives the verdict %s on the paper's claim, and its first lines give %s" % (n, word, verdict))
        if len(verdicts) != 1:  # a verdict in another wording: its evidence cannot be checked, and a FORMAT: line settles only the wording
            ck.problem("the verdict's evidence", "the verdict could not be read (no single line 'Verdict (assigned): verified.', "
                       "falsified or inconclusive, in the first 6 lines of README.md), so whether it has its evidence was not checked: the "
                       "method's own run for verified, matched settings for falsified. Write the verdict line in that form; a FORMAT: "
                       "line settles its wording, not this.",
                       short="the verdict is not written in the form the check reads, so whether it has its evidence (the method's own run for verified, matched settings for falsified) was not checked")
        notes = ["coverage: " + x for x in notes]
    scanned = publish_checks(ck, a, private, sessions, gitdir)
    if not only:
        cmd = run_command(readme) or ("bash run.sh" if os.path.isfile("run.sh") else "python3 run.py" if os.path.isfile("run.py") else None)
        name = "the dry run"
        ck.ran(name)
        if cmd is None:
            ck.problem(name, "no command to dry-run: the README has no heading \"How to run\" with a command in backquotes, and there "
                       "is no run.sh or run.py")
        else:
            ck.ran("the scripts the command names")
            missing, unknown = named_scripts(cmd)
            if missing:
                ours = set(os.listdir(os.path.dirname(os.path.abspath(__file__))))  # the skills' tools, beside this one
                helpers = []
                for x in missing:
                    w, where = re.match(r"(.*) \(named in (.*)\)$", x).groups()
                    if os.path.basename(w) in ours:
                        dest = os.path.dirname(where) if where != "the documented command" else ""
                        helpers.append("%s is a tool of the skills (the job bundler adds it to a job; a fresh clone has only what is "
                                       "committed): copy it beside what calls it,  cp tools/%s %s/  then commit it, and call it there"
                                       % (os.path.basename(w), os.path.basename(w), dest or "."))
                ck.problem("the scripts the command names", "the documented command `%s` needs a script that is not committed: %s. A fresh "
                           "clone cannot run past it: commit the file, or correct the name.%s" % (cmd, "; ".join(missing[:6]),
                                                                                                 "".join(" " + h + "." for h in helpers[:3])))
            if unknown:
                ck.not_checked("the scripts the command names", "whether these scripts exist when `%s` reaches them (their folder is not "
                               "committed; made or fetched at run time?): %s" % (cmd, "; ".join(unknown[:6])))
            absent, maybe = command_files(readme)
            if absent:
                ck.problem("the scripts the command names", "the commands under the README's heading \"How to run\" run or are given files "
                           "that are not in the hand-in: %s. A reader cannot run them: commit those files, or correct the commands."
                           % ", ".join(absent[:6]))
            if maybe:
                ck.said.append("check: the commands under \"How to run\" name files that are not in the hand-in (%s): if a command reads "
                               "one, commit it; one that the run writes needs nothing" % ", ".join(maybe[:6]))
            if a.no_dry_run:
                ck.not_checked(name, "dry run: skipped by --no-dry-run: %s" % a.no_dry_run.strip())
            else:
                problem, note = dry_run(cmd, top, a.dry_run_timeout)
                if problem:
                    ck.problem(name, problem)
                notes += [note] if note else []
            ck.not_checked("the command reproduces the numbers", "that `%s` reproduces results/summary.json: a dry run stops before "
                           "training and evaluation. To check the scoring step in a fresh clone: submission-details.md, \"Before you say it is done\"" % cmd)
        ck.settle(readme)
        global LEDGER_GAP
        LEDGER_GAP = ledger_gap(top)
        ck.advice += working_ledger(top)  # S2d: the hand-in's ledger missing or not the working folder's: that one is read
        ck.said += LEDGER_GAP[0]
        ck.said.append(policy_line())
        units, unit_list, chosen = units_text()
        if unit_list or chosen:
            ck.said += [units + " (in FINAL-CHECKS.md; report every value, with the reason)"] + ["  " + x for x in unit_list]
        global HOLDS
        HOLDS = s2j_lines(top)
        ck.said += ["RECORDED FOR YOUR USER (confirm with your user that they said this): " + x for x in recorded_for_user(LEDGER) + HOLDS]
        at_launch = gate_at_launch_lines(LEDGER)  # S2: a launch past the allowance with a failed or incomplete results check
        ck.advice += at_launch
        ck.open += len(at_launch) + (LEDGER != "jobs.tsv")  # S2d: open checks for the user, counted in the result line
        advice = cost_advice(readme, ledger_compute()[1])
        if advice:
            ck.said.append(advice)
        # The README's sentences about the checks are free text: advice in this release, read against this run's Result line.
        ck.advice += summary_readme_problems(readme, summary_text(ck))
        if not ck.lines():  # all else fit: the hand-in must carry this result, word for word, where the user reads it
            body = summary_text(ck)
            have = open(SUMMARY_FILE, errors="replace").read() if os.path.isfile(SUMMARY_FILE) else None
            if have is None and not os.path.exists(os.path.join(top, SUMMARY_FILE)):  # the first run: a step, not a PROBLEM
                with open(os.path.join(top, SUMMARY_FILE), "w") as f:
                    f.write(body)
                WRITTEN.append(SUMMARY_FILE)
            elif have != body:
                with open(os.path.join(top, SUMMARY_FILE), "w") as f:
                    f.write(body)
                old_lines, new_lines = (have or "").splitlines(), body.splitlines()
                diff = next(((i + 1, o, n) for i, (o, n) in enumerate(zip(old_lines + [""] * len(new_lines), new_lines + [""] * len(old_lines)))
                             if o != n), None) if have is not None else None
                ck.problem("the checks' summary", "%s, the checks' summary that the hand-in carries, is %s: this run wrote this run's "
                           "result in your project's folder. Commit that file, build the hand-in again and run the checks once more, "
                           "in one go:  git add %s && git commit -m \"the checks' summary\" && python3 tools/make_handin.py && python3 "
                           "tools/final_checks.py   That run passes when nothing else changed. The README's disclosure points to it; any "
                           "count the README states must be the file's.%s" % (
                               SUMMARY_FILE, "missing" if have is None else "not this run's result", SUMMARY_FILE,
                               " (First difference, line %d: the hand-in's says \"%s\", this run's says \"%s\".)" % (
                                   diff[0], diff[1][:160], diff[2][:160]) if diff else ""), firm=True)
    lines = ck.lines()
    for x in notes + ck.accepted + ck.said:
        print(x)
    for x in ck.advice:
        print(ADVICE + x)
    print("scan: %d file(s) of the hand-in commit and archive members read (the working folder and git history are not part of the "
          "hand-in, and were not read)" % scanned.checked)
    for x in scanned.notes():
        print("scan: " + x)
    for texts in ck.unchecked.values():
        for x in texts:
            print("not checked: " + x)
    for x in lines:
        print(x)
    if any(": raw-export:" in x or ": %s:" % ct.UNKNOWN in x for x in lines):
        print("  A trace is fixed by exporting it again:  python3 tools/export_trace.py   (never by editing the file)")
    if any(": email:" in x for x in lines):
        print("  An address that belongs in the hand-in (a cited author's public address): a line in %s:  <that address>  # reason"
              "   Anything else: fix the file, or take it out of the hand-in (git rm --cached <path>, commit). No line for a path "
              "or a folder allows a finding of the scan." % ct.ALLOW_FILE)
    if any(": home-path:" in x for x in lines):
        print(ct.HOME_HINT)
    if any(": identity:" in x for x in lines):
        print("  A field of a public dataset that is named like a user identifier and holds the dataset's own values: a line in %s:  "
              "identity-field: <that file, or its folder/>: <the field as it is written>  # reason   Otherwise fix the file, or take it "
              "out of the hand-in." % ct.ALLOW_FILE)
    if lines:
        print("  After a fix: %s" % REBUILD)
    elif not only and not WRITTEN:
        print(PUBLISH % {"sha": sha})
    said = "NO PROBLEM FOUND, WITH %d OPEN CHECK(S) DISCLOSED" % ck.open if ck.open else "NO PROBLEM FOUND"
    if WRITTEN and not lines:  # the summary is not in the hand-in yet: no result, and no sentence for the user
        said = "PENDING: commit %s and run again" % SUMMARY_FILE
    elif not only:
        print("SAY TO YOUR USER, as written: " + result_sentence(ck, len(lines)))
    passed, written, unchecked = ck.counts()
    return lines, (said, "%d check(s) passed, %d not checked, %d file(s) not inspected, %d as written." % (passed, unchecked, len(ck.not_inspected), written))


if __name__ == "__main__":
    main()
