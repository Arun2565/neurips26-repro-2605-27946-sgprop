#!/usr/bin/env python3
"""check_coverage.py: a script of the paper-reproduction skill. It runs on this machine; it reads coverage.md and calls no service.
It checks the claim-coverage table: what the paper's claim needs, next to what this reproduction actually ran.

Usage (from the project root):
  python3 tools/check_coverage.py --new            # writes coverage.md, a table to fill in (never overwrites)
  python3 tools/check_coverage.py                  # checks coverage.md
  python3 tools/check_coverage.py --readme README.md   # at the close: also reads the verdict in the README
  python3 tools/check_coverage.py coverage-<name>.md --readme README.md --verdict-label <name>
                                                   # one table and one verdict line per result or claim

A paper with several results or claims gets one table each (--new coverage-<name>.md) and one verdict line each in
the README, with its label in parentheses before the colon: "Verdict (<name>): supported". --verdict-label <name>
reads that line only: the name in the parentheses, exactly (case too); "median" does not read "Verdict (median-shift)".
Without it, verdict lines that say different things are a PROBLEM: the tool does not guess which one is meant.

Fill the table when you plan, and again when you close, when "This reproduction" must say what actually ran.
One row per thing the claim depends on, and a last row for the cheapest test still open that could tell the
claim true from false:
  | What | The paper | This reproduction | Original or substitute | Reason, if not run or different |
The fourth cell is one word: original (the paper's own model, data, metric or baseline), substitute (something
else in its place), or not run. A run can work technically and still miss the comparison.
Then three question rows, which --new writes too. Their fourth cell is yes, no or not applicable, and the last cell
gives the reason whenever the answer is not yes (the second and third cells may say what was run):
  | Do the released end points reproduce? | | | yes | |      the authors' released weights or outputs, scored here
  | Did the matched intervention run? | | | no | <why> |      two runs that differ only in the method's change
  | Was the baseline reproduced? | | | not applicable | <why> |   the paper's baseline number, obtained here
At the close (with --readme), the rows of the baseline, the method and the controls that say original or substitute
each name the record they rest on, in "This reproduction" or the reason (a path such as `results/main.jsonl`, a
folder, or a pattern such as results/seed-*.json, below the table's folder or the current one, links resolved): one of
them must be there and not empty. That is all it checks of a record: that it is there, not what it holds.
A row with nothing to name is not run ("none" in both cells, original: the paper has none). A row that says original while its "This reproduction" says part of it was not
run is a PROBLEM too: it is a substitute, with what did not run in the reason.
It prints one PROBLEM line for each: a row that is missing; an empty "paper" or "reproduction" cell without a
reason; a fourth cell that is not one of the allowed words; a substitute, a row not run, or a question not
answered yes, without a reason; a line inside the table that is not a row (the table is then not readable); a row
whose first cell names two of the rows (it stands for none). A row
may leave out the leading or the trailing pipe, and its empty reason cell.
With --readme it also prints which rows are not original and the three answers next to the README's verdict (a line
or table cell that starts with "Verdict", after the configuration block, --- to ---, that some READMEs start with, and
outside code blocks), a
PROBLEM if the verdict is "supported" while the method's number is missing or "Did the matched intervention run?" is
answered no (not applicable passes), and a line to check if the baseline was
not reproduced, or if the verdict is "contradicted" while a row is not original.
The verdict may also be written in another set of words for the same verdicts (listed in the code); it is read, and
checked, as the one it stands for.
When it passes with --readme and tools/next_after_close.txt exists (a project file of next steps, which another
skill's installer may write), it prints that file's first line last; a line "label: <name>" in the file limits this
to the check with --verdict-label <name>, and makes <name> the label that --readme reads when none is given
(--any-verdict reads any verdict line instead).
A reason makes a gap honest; it does not make it disappear. Exit codes: 0 no problem; 1 at least one PROBLEM;
2 no table found.
"""
import argparse
import glob
import os
import re
import sys

ROWS = [("checkpoint", "Model and starting checkpoint"),
        ("population", "Test population (data, split, size)"),
        ("scorer", "Primary scorer, and how it is averaged"),
        ("baseline", "Baseline: the paper's number, and the number reproduced here"),
        ("method", "The method's number"),
        ("controls", "Controls actually run"),
        ("seeds", "Seeds per arm")]
NEXT = ("cheapest", "Cheapest remaining test that would discriminate, and its cost")  # not a row of the claim: a plan
QUESTIONS = [("end points reproduce", "Do the released end points reproduce?"),
             ("matched intervention", "Did the matched intervention run?"),
             ("baseline reproduced", "Was the baseline reproduced?")]
ANSWERS = ("yes", "no", "not applicable")
VERDICTS = ("supported", "contradicted", "inconclusive")
SYNONYMS = {"verified": "supported", "falsified": "contradicted"}  # another set of words for the same verdicts
HEADER = "| What | The paper | This reproduction | Original or substitute | Reason, if not run or different |"
SUPPORTED_WAYS = ("Supported needs the method's own change, run here beside its matched control. Ways out: the verdict is not supported "
                  "(inconclusive, say), and what was verified is stated apart; or, only if the claim is about a released end point and "
                  "no intervention belongs to it, answer 'not applicable' in that row, with that reason")
NUMBER_WAYS = ("Ways out: run the method here and write its number in the row; or the verdict is not supported (inconclusive, say), "
               "and what was verified is stated apart")


def supported_problem(what):
    """The PROBLEM text for a verdict of supported that lacks something, with the ways out that fit it."""
    return "the verdict is supported, but %s. %s" % (what, NUMBER_WAYS if what.startswith("the method's number") else SUPPORTED_WAYS)


NEXT_FILE = "next_after_close.txt"  # a project file of next steps, beside this tool; another skill's installer may write it
EMPTY = {"", "-", "?", "tbd", "todo", "n/a", "...", "<...>"}


def body_lines(readme):
    """The README's lines after a leading YAML block (--- ... ---), which some READMEs start with. Other tools
    (another skill's checks) read these lines too, code blocks included: unfenced_lines() leaves those out."""
    lines = readme.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return lines[i + 1:]
    return lines


def unfenced_lines(lines):
    """lines without fenced code blocks (``` or ~~~): a verdict line in an example is not the README's verdict."""
    out, fence = [], ""
    for line in lines:   # as in CommonMark: a fence of N marks closes on a line of N or more of the same mark alone
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""
        elif m:
            fence = m.group(1)
        else:
            out.append(line)
    return out


def read_rows(path):
    """The table's rows, {first cell: [paper, reproduction, kind, reason]}, and the lines inside the table that are not
    rows. A row may have or leave out the leading and the trailing pipe, and a missing last cell (the reason) reads as
    empty. Inside a table (after its header or separator line, up to a blank line) every other line is not readable."""
    rows, bad, in_table = {}, [], False
    for n, line in enumerate(open(path, errors="replace"), 1):
        s = line.strip()
        if not s:
            in_table = False
            continue
        body = s[1:] if s.startswith("|") else s
        body = body[:-1] if body.endswith("|") else body
        cells = [c.strip() for c in body.split("|")]
        if "|" not in s:
            if in_table:
                bad.append((n, s))
            continue
        if all(set(c) <= set("-: ") for c in cells):
            in_table = True                                  # the separator line
            continue
        if cells[0].lower() == "what":
            in_table = True                                  # the header
            continue
        if len(cells) == 4:
            cells.append("")                                 # the reason cell left out
        if len(cells) >= 5 and cells[0]:
            rows[cells[0]] = cells[1:5]
        elif in_table:
            bad.append((n, s))
    return rows, bad


BACKED = ("baseline", "method", "controls")  # the rows that report runs: at the close each must rest on a record
PATH = re.compile(r"`([^`]+)`|((?:[\w.-]+/)*[\w*.-]+(?:/|\.(?:jsonl?|csv|tsv|txt|log|md|npz|npy|pt|pkl|parquet|ya?ml|gz|zip)))(?![\w/])")
NOT_RAN = re.compile(r"(?i)\bnot (?:been )?(?:run|launched|trained|evaluated|scored)\b")


def records(cells, folder):
    """The paths named in cells (in backticks, or a word with a folder or a file ending), and those of them that are
    there, below folder or the current folder, and not empty (a folder: one file in it, below it, not empty)."""
    named = list(dict.fromkeys(m.group(1) or m.group(2) for c in cells for m in PATH.finditer(c)))
    named = [x.strip().rstrip(".,;:") for x in named if "://" not in x and not x.strip().startswith(("http", "~", "<"))
             and "=" not in x and re.search(r"[A-Za-z]", x) and re.search(r"/|\.\w{1,8}$", x.strip().rstrip(".,;:"))]

    def below(path, base):  # the real path, links resolved, is inside base: '../notes.txt' is not a record of the project
        return (os.path.realpath(path) + os.sep).startswith(os.path.realpath(base) + os.sep)

    def record(path, base):  # a regular file, readable and not empty, whose real path is inside base
        real = os.path.realpath(path)
        return below(real, base) and os.path.isfile(real) and os.access(real, os.R_OK) and os.path.getsize(real) > 0

    def full(path, base):  # a record, or a folder inside base that holds one (each file checked where it really is)
        if os.path.isdir(path):
            return below(path, base) and any(record(os.path.join(r, f), base) for r, _d, fs in os.walk(path) for f in fs)
        return record(path, base)
    there = [x for x in named if any(full(p, base) for base in (folder, ".") for p in glob.glob(os.path.join(base, x)))]
    return named, there


def blank(cell):
    return cell.strip().lower() in EMPTY or bool(re.fullmatch(r"<[^>]*>", cell.strip()))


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
    ap.add_argument("table", nargs="?", default="coverage.md")
    ap.add_argument("--new", action="store_true", help="write an empty table to fill in")
    ap.add_argument("--readme", nargs="?", const="README.md", help="the README whose verdict to read (default README.md)")
    ap.add_argument("--verdict-label", metavar="NAME", help="read the verdict line that names this result or claim, exactly, in "
                    "parentheses before its colon: 'Verdict (NAME): supported'; needed when the README holds several verdicts that differ")
    ap.add_argument("--any-verdict", action="store_true", help="read any verdict line, even when the project file of next steps names "
                    "a default label")
    a = ap.parse_args()
    nxt = os.path.join(os.path.dirname(os.path.abspath(__file__)), NEXT_FILE)
    if a.readme and a.verdict_label is None and not a.any_verdict and os.path.isfile(nxt):
        a.verdict_label = next((x.strip()[len("label:"):].strip() for x in open(nxt, errors="replace") if x.strip().startswith("label:")), None) or None
        if a.verdict_label:
            print("Verdict label: %s, the project's default (%s); --verdict-label <name> reads another" % (a.verdict_label, "tools/" + NEXT_FILE))
    if a.new:
        if os.path.exists(a.table):
            sys.exit("check_coverage: %s exists; not overwritten" % a.table)
        with open(a.table, "w") as f:
            f.write("# Claim coverage\n\n%s\n|---|---|---|---|---|\n" % HEADER)
            f.writelines("| %s | | | | |\n" % label for _key, label in ROWS + [NEXT])
            f.writelines("| %s | | | <yes, no or not applicable> | <the reason, when not yes> |\n" % label for _key, label in QUESTIONS)
        print("Wrote %s: fill every row now, and again before the verdict." % a.table)
        return
    if not os.path.exists(a.table):
        sys.stderr.write("check_coverage: no %s. Make one with:  python3 tools/check_coverage.py --new\n" % a.table)
        sys.exit(2)
    rows, unreadable = read_rows(a.table)
    if not rows:
        sys.stderr.write("check_coverage: no table rows in %s (five cells per row, as --new writes)\n" % a.table)
        sys.exit(2)
    problems, found = [], {}
    for n, s in unreadable:
        problems.append("the table is not readable at %s line %d (%s): write it as a row of five cells, What | The paper | "
                        "This reproduction | Original or substitute | Reason, or end the table with a blank line before it"
                        % (a.table, n, s[:60]))
    # Each row stands for one thing only: a first cell that names two of the claim's rows (or two questions) stands for
    # none, so that one row cannot fill several ("baseline method controls ...").
    qk = {n: [k for k, _label in QUESTIONS if k in n.lower()] for n in rows}
    ck = {n: [] if qk[n] else [k for k, _label in ROWS + [NEXT] if k in n.lower()] for n in rows}
    for n in rows:
        if len(qk[n]) > 1 or len(ck[n]) > 1:
            problems.append("the row '%s' names several rows of the table (%s), so it stands for none of them: write one row "
                            "for each, its first cell as --new writes it" % (n[:60], ", ".join(qk[n] or ck[n])))
    asked = {key: next((n for n in rows if qk[n] == [key]), None) for key, _label in QUESTIONS}
    for key, label in ROWS:
        name = next((n for n in rows if ck[n] == [key]), None)
        if name is None:
            problems.append("row missing: %s" % label)
            continue
        paper, ours, kind, reason = rows[name]
        kind = kind.lower().strip(" .*`")
        found[key] = (kind, ours, reason)
        if all(blank(c) for c in rows[name]):
            problems.append("%s: the row is empty: fill it in" % label)
            continue
        if kind not in ("original", "substitute", "not run"):
            problems.append("%s: the fourth cell must be original, substitute or not run (it says '%s')" % (label, kind[:30]))
        if blank(paper) and blank(reason):
            problems.append("%s: 'The paper' is empty: write what the paper used, or the reason you cannot tell" % label)
        if (blank(ours) or kind == "not run") and blank(reason):
            problems.append("%s: not run or empty, and no reason given" % label)
        elif kind == "substitute" and blank(reason):
            problems.append("%s: a substitute, and no reason given: why not the original, and what the substitute cannot show" % label)
        if kind == "original" and NOT_RAN.search(ours):
            problems.append("%s: marked original, but 'This reproduction' says part of it was not run. Mark it substitute and "
                            "name in the reason what did not run" % label)
        if a.readme and key in BACKED and kind in ("original", "substitute") and not (ours.strip(" .").lower() == "none" == paper.strip(" .").lower()):
            named, there = records([ours, reason], os.path.dirname(os.path.abspath(a.table)))
            if not there:
                problems.append("%s: marked %s, but %s. Write in 'This reproduction' the path of the result record it rests on "
                                "(e.g. `results/<run>.jsonl`), or mark it not run with the reason"
                                % (label, kind, "none of the files it names is here and not empty (%s)" % ", ".join(named[:3])
                                   if named else "it names no result record"))
    name = next((n for n in rows if ck[n] == [NEXT[0]]), None)
    if name is None or all(blank(c) for c in rows[name]):
        problems.append("%s: write the test and what it costs, or 'none' with the reason no further test could change "
                        "the answer (any cell of the row)" % NEXT[1])
    answers = []
    for key, label in QUESTIONS:
        if asked[key] is None:
            problems.append("row missing: %s Add this line to the table, with the fourth cell yes, no or not applicable, and the "
                            "reason in the last cell when it is not yes:  | %s | | | yes | |" % (label, label))
            answers.append("%s not answered" % label)
            continue
        _paper, _ours, answer, reason = rows[asked[key]]
        answer = answer.lower().strip(" .*`")
        answers.append("%s %s" % (label, answer if answer in ANSWERS else "not answered"))
        if answer not in ANSWERS:
            problems.append("%s the fourth cell must be yes, no or not applicable (it says '%s')" % (label, answer[:30]))
        elif answer != "yes" and blank(reason):
            problems.append("%s answered '%s', and no reason given: write in the last cell why, and what the verdict "
                            "cannot say because of it" % (label, answer))
    not_original = [label for key, label in ROWS if key in found and found[key][0] != "original"]
    print("%d of %d rows original; not original: %s" % (len(found) - len(not_original), len(ROWS), "; ".join(not_original) or "none"))
    if a.readme and not os.path.isfile(a.readme):
        problems.append("%s is missing, so its verdict was not read: write it, or give its path "
                        "after --readme" % a.readme)
    elif a.readme:
        words = "|".join(VERDICTS + tuple(SYNONYMS))
        # With a label: only the documented line "Verdict (<name>): ...", the name whole and exact (case kept) inside
        # the parentheses, so that "median" never reads the line of "median-shift", nor the other way round.
        label = r"\s*\(\s*(?-i:%s)\s*\)" % re.escape(a.verdict_label.strip()) if a.verdict_label else ""
        # A verdict line starts with the word verdict (after list, quote, heading and emphasis marks, or at the start of
        # a table cell; 'Final verdict' too): a sentence that only mentions a verdict ('this is not a verdict:
        # supported') is not one.
        line_re = re.compile(r"(?i)(?:(?:the|our|final|overall|main|headline)\s+)*verdict%s[^:\n]*:\s*(%s)\b" % (label, words))
        found_all = [m.group(1).lower() for line in unfenced_lines(body_lines(open(a.readme, errors="replace").read()))
                     for cell in re.sub(r"[*`]", "", line).split("|")
                     for m in [line_re.match(re.sub(r"^[\s#>]*(?:[-+]\s+|\d+[.)]\s+)?_*", "", cell))] if m]
        written = found_all[0] if found_all else ""
        verdict = SYNONYMS.get(written, written)
        print("README verdict%s: %s%s" % (" for %s" % a.verdict_label if a.verdict_label else "", verdict or "not found",
                                          " (written %s)" % written if written != verdict else ""))
        print("The three questions: %s" % "; ".join(answers))
        if not verdict and a.verdict_label:
            problems.append("no verdict for %s found in %s: write a line such as 'Verdict (%s): inconclusive', or give "
                            "the label it has" % (a.verdict_label, a.readme, a.verdict_label))
        elif not verdict:
            problems.append("no verdict found in %s" % a.readme)
        differ = list(dict.fromkeys(SYNONYMS.get(w, w) for w in found_all))
        if len(differ) > 1:
            problems.append("%d verdict lines in %s say different things (%s): name the one this table is for with "
                            "--verdict-label <its label>, one table and one verdict line per result or claim"
                            % (len(found_all), a.readme, ", ".join(differ)))
            verdict = ""  # no checks against a verdict that may belong to another table
        if verdict == "supported":
            kind, ours, _reason = found.get("method", ("", "", ""))
            without = []
            if kind == "not run" or blank(ours):
                without.append("the method's number is missing: no supported for something you did not measure")
            if any(x == "%s no" % QUESTIONS[1][1] for x in answers):
                without.append("the matched intervention did not run (the row '%s' says no)" % QUESTIONS[1][1])
            problems += [supported_problem(x) for x in without]
            kind, ours, _reason = found.get("baseline", ("", "", ""))
            if kind == "not run" or blank(ours):
                print("Check: supported, and the baseline was not reproduced here. That is fine if the claim is about the "
                      "method's own number; if it is about a gain over the baseline, you did not measure the gain.")
            if not_original:
                print("Check that the verdict sentence names these as limits: %s" % "; ".join(not_original))
        if verdict == "contradicted" and not_original:
            print("Check: contradicted needs matched settings (claims-and-verdicts.md), and these rows are not the paper's: %s."
                  % "; ".join(not_original))
    for p in problems:
        print("PROBLEM " + p)
    if a.readme and not problems and os.path.isfile(nxt):
        lines = [x.strip() for x in open(nxt, errors="replace") if x.strip()]
        only = next((x[len("label:"):].strip() for x in lines if x.startswith("label:")), None)
        text = next((x for x in lines if not x.startswith("label:")), "")
        if text and (only is None or only == a.verdict_label):
            print(text)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
