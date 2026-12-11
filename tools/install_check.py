"""install_check.py: shared by the tools of the experiment-jobs and paper-reproduction skills (the same file in both).
The installers run it only to list the skills that build on theirs (--builds-on). Each tool calls require() at the top of its main: a tool that works on a project runs from
the project's tools/, where the skill's installer put it. Run from the skill's own folder (scripts/ beside its
SKILL.md), or from a tools/ folder whose installer record does not list it (copied by hand), it prints what to run
and exits 2, doing nothing else. --help still answers. A tool run from any other folder (a job's code/ folder, a tiny
case run here) is not checked.
The skills' own test suites run the tools in place, in folders under the system's temporary folder.
"""
import os
import shlex
import sys
import tempfile

DEPENDS_ON = {"experiment-jobs": ["paper-reproduction"], "paper-reproduction": ["experiment-jobs"]}
START = "if a skill of your task has a Start here block, run that block now; else the lines below"


MARKER = "BUILDS-ON"   # a file a skill that builds on this one carries: the names of the skills it builds on


def builds_on(skill_dir, skill):
    """The folders of the skills that say, in their BUILDS-ON file, that they build on this one: those beside it, and
    the skill whose bundled/ folder holds it. Only a skill folder with a SKILL.md and scripts/install_tools.sh counts."""
    parent = os.path.dirname(os.path.abspath(skill_dir))
    try:
        near = [os.path.join(parent, d) for d in sorted(os.listdir(parent))]
    except OSError:
        near = []
    if os.path.basename(parent) == "bundled":
        near.append(os.path.dirname(parent))
    found = []
    for d in near:
        try:
            names = [w for line in open(os.path.join(d, MARKER)) for w in line.split("#")[0].split()]
        except (OSError, UnicodeDecodeError):
            continue
        if skill in names and os.path.isfile(os.path.join(d, "SKILL.md")) and os.path.isfile(os.path.join(d, "scripts", "install_tools.sh")):
            found.append(d)
    return found


def start_next(skill_dir, skill):
    """The NEXT words of a refusal in place: the set-up command of the one skill that builds on this one, when exactly
    one is found; else the general words (START)."""
    found = builds_on(skill_dir, skill) if skill_dir else []
    if len(found) == 1:
        return "from your project's root, run the set-up command of %s, which builds on this skill (it installs these tools too):  bash %s" % (
            os.path.basename(found[0]), shlex.quote(os.path.join(found[0], "scripts", "install_tools.sh")))
    return START


def first_line(what, nxt=START):
    """The first line of every such refusal: ERROR survives a filter of the output, with one next action. (The launcher
    has its own first line, which also says that no job was made.)"""
    return "ERROR: REFUSED, nothing was read or written: %s. NEXT: %s" % (what, nxt)


def in_place_text(skill_dir, skill, tool, argv):
    parent = os.path.dirname(skill_dir)
    nxt = start_next(skill_dir, skill)
    if nxt != START:   # one skill here builds on this one: its Start here block, and no other way
        again = "python3 tools/%s %s" % (tool, " ".join(shlex.quote(x) for x in argv))
        return "\n".join([first_line("run from your project's tools/, not the skill folder", nxt),
                          "  Then the same command through tools/:", "    " + again.rstrip(),
                          "NEXT (again): %s, then the same command through tools/: %s" % (nxt, again.rstrip())])
    deps = [d for d in DEPENDS_ON.get(skill, []) if os.path.isfile(os.path.join(parent, d, "SKILL.md"))
            and os.path.isfile(os.path.join(parent, d, "scripts", "install_tools.sh"))]
    lines = [first_line("run from your project's tools/, not the skill folder"),
             "  A Start here block (in that skill's SKILL.md, wherever it is installed) sets up everything the project needs.",
             "  Without one, from the root of your project:",
             "    bash %s" % shlex.quote(os.path.join(skill_dir, "scripts", "install_tools.sh"))]
    lines += ["    bash %s" % shlex.quote(os.path.join(parent, d, "scripts", "install_tools.sh")) for d in deps]
    again = "python3 tools/%s %s" % (tool, " ".join(shlex.quote(x) for x in argv))
    lines += ["  Then the same command through tools/:", "    " + again]
    installers = " && ".join("bash %s" % shlex.quote(os.path.join(parent if d else skill_dir, d or "", "scripts", "install_tools.sh").replace("/./", "/"))
                             for d in [None] + deps)
    lines.append(last_line(installers, again))
    return "\n".join(lines)


def last_line(installers, again):
    """The last line of a refusal: the next step again, whole, for output cut by tail as well as head or grep."""
    return ("NEXT (again): if a skill of your task has a Start here block, run that block now; else, from your project's"
            " root: %s, then the same command through tools/: %s" % (installers, again.rstrip()))


# Tools of earlier versions that this version no longer ships: (skill, the sentence that replaces it). A project set up
# with an earlier version still has them in tools/; they are left there (an older job script may use one), and the
# installer and this check say what replaces them instead of sending the agent back to the installer.
REMOVED = {
    "try_out.sh": ("experiment-jobs", "the set-up's self-test is gone: the installer's INSTALLED line and your first smoke job "
                   "test the set-up."),
    "rehearse.py": ("experiment-jobs", "to find a script error for free, run the job's own command here on a tiny case (a few "
                    "steps); that cannot show image or GPU problems."),
    "check_fires.py": ("experiment-jobs", "count, per arm, from your own records, how often the method's step actually "
                       "happened; if never, or always, you are not testing the method."),
    "preflight.sh": ("experiment-jobs", "an older templates/job_smoke.sh still runs it (so it is left in tools/); the new "
                     "templates/job_smoke.sh does its checks itself."),
    "find_sources.py": ("paper-reproduction", "list every public repository and model of each author's own GitHub and Hugging "
                        "Face accounts (the account pages, or gh repo list <account> --limit 200), newest first, and note what "
                        "you searched."),
}


def listed(folder, skill, tool):
    """True when the installer's record of skill in folder lists tool."""
    try:
        return any(line.split()[-1:] == [tool] for line in open(os.path.join(folder, ".installed-" + skill)))
    except OSError:
        return False


def leftovers(folder, skill):
    """The lines that name the tools of earlier versions of skill still in folder (a project's tools/), with what replaces
    each; nothing is deleted."""
    return ["LEFTOVER %s: a tool of an earlier version, not installed by this one and left as it was. Instead: %s"
            % (os.path.join(os.path.relpath(folder) if not os.path.relpath(folder).startswith("..") else folder, t), why)
            for t, (owner, why) in sorted(REMOVED.items())
            if owner == skill and os.path.isfile(os.path.join(folder, t)) and not listed(folder, skill, t)]


def removed_text(shown, tool):
    return ("ERROR: REFUSED, nothing was read or written: %s/%s is a tool of an earlier version, removed in this one (it is "
            "left in %s/, not deleted). NEXT: %s" % (shown, tool, shown, REMOVED[tool][1]))


def hand_copy_text(shown, skill, tool, argv):
    return "\n".join([
        first_line("these tools were copied by hand, not installed (no %s/.installed-%s)" % (shown, skill)),
        "  The installer writes the record that the project's checks rely on. From the root of your project:",
        "    bash <the %s skill's folder>/scripts/install_tools.sh   (it replaces identical copies; edited ones: --overwrite)" % skill,
        "  and the installer of each other skill your task uses. Then the same command:",
        "    python3 tools/%s %s" % (tool, " ".join(shlex.quote(x) for x in argv)),
        last_line("bash <the %s skill's folder>/scripts/install_tools.sh" % skill,
                  "python3 tools/%s %s" % (tool, " ".join(shlex.quote(x) for x in argv)))])


def in_temp():
    """True when the current folder is inside the system's temporary folder (where the tests run)."""
    here, tmp = os.path.realpath(os.getcwd()), os.path.realpath(tempfile.gettempdir())
    return here == tmp or here.startswith(tmp + os.sep)


def problem(skill, script, argv=None):
    """The refusal text for this tool, or '' when it may run."""
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv or (os.environ.get("SKILL_TOOLS_IN_PLACE") == "1" and in_temp()):
        return ""
    folder = os.path.dirname(os.path.abspath(script))
    tool = os.path.basename(script)
    up = os.path.dirname(folder)
    if os.path.basename(folder) == "scripts" and os.path.isfile(os.path.join(up, "SKILL.md")):
        return in_place_text(up, skill, tool, argv)
    if os.path.basename(folder) == "tools":
        if not listed(folder, skill, tool):
            shown = os.path.relpath(folder) if not os.path.relpath(folder).startswith("..") else folder
            if tool in REMOVED:   # an earlier version's tool: what replaces it, not the installer (which no longer ships it)
                return removed_text(shown, tool)
            return hand_copy_text(shown, skill, tool, argv)
    return ""


def require(skill, script, argv=None):
    """Exit 2 with the refusal when this tool may not run here; return otherwise."""
    text = problem(skill, script, argv)
    if text:
        print(text, flush=True)
        sys.exit(2)


if __name__ == "__main__":   # for the installers: --builds-on <skill folder> <skill>, --leftovers <tools/> <skill>
    if sys.argv[1:2] == ["--builds-on"] and len(sys.argv) == 4:
        for d in builds_on(sys.argv[2], sys.argv[3]):
            print(d)
    elif sys.argv[1:2] == ["--leftovers"] and len(sys.argv) == 4:   # python3 install_check.py --leftovers <tools/> <skill>
        for line in leftovers(sys.argv[2], sys.argv[3]):
            print(line)
    else:
        sys.exit(__doc__)
