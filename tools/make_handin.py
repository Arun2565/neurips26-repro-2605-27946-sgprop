#!/usr/bin/env python3
"""make_handin.py: a script of the hf-repro-helper skill. It runs on this machine; it reads your git repository, and calls no service.
It builds the hand-in: the branch handin, one commit with no parent, made from the files that git tracks at HEAD.
That commit is what tools/final_checks.py reads and what you publish; the working folder and the history are neither.

Usage (from the project root, after you exported the trace and committed everything that belongs in the hand-in):
  python3 tools/make_handin.py
  python3 tools/make_handin.py --check          # what the hand-in would hold and every PROBLEM, and nothing is written
  python3 tools/make_handin.py --me <your user's own address> --allow author@example.org --private private/    # as in final_checks.py
Then:  python3 tools/final_checks.py      and, only when it says NO PROBLEM FOUND and your user says so, the one command
that it prints, with the commit's id in it:
  python3 tools/make_handin.py --publish <user>/<space> <id>
Never upload the working folder, a clone or an older export. (Tested once against a private static Space, 28 Nov
2026; other kinds of Space are untested.)

--publish <user>/<space> <id> is the whole route, each step only if the one before it worked; it prints each command
before it runs it:
  1 the full check again for <id> (python3 tools/final_checks.py, with the options its receipt records: --me, --allow,
    --private, --no-dry-run, --dry-run-timeout; and whatever .final-checks-private names now, and any --private given
    to --publish; --me and --allow are refused there: they are the check's), which can take as long
    as the dry run; then the export of <id> into a new folder (as --export below). If the check no longer passes,
    nothing is uploaded.
  2 hf spaces info <user>/<space>: the Space must exist. Creating it, and making it public, are your user's own acts.
    Its visibility (true or false, nothing else) is printed; if it is PUBLIC the upload is publication at once, and the
    command stops unless --space-is-public is given: pass that only when your user has said to publish publicly.
    Then hf spaces info <user>/<space> --expand sdk,cardData (or the huggingface_hub library): the Space's SDK
    (static, gradio, docker, ...), printed beside the sdk: that the hand-in's README.md declares in its front matter
    (the --- block at its top). The upload replaces the README, and the README sets the Space's SDK. If the Space
    has an SDK and the README declares another one, or none, the command stops, also with --replace: a Gradio or
    Docker Space would become a static one. Confirm with your user first; publish to a Space of the README's SDK
    (hf repos create <name> --repo-type space --sdk static --private), or pass --allow-sdk-change only when your
    user has agreed to change this Space's SDK. An SDK that cannot be read stops it, on either side (an answer of hf
    without the Space's id; front matter that cannot be read without doubt), and so does an answer that names no
    SDK for the Space (a Space on the Hub has one), unless --allow-sdk-change. Each hf spaces info is run with -q, and
    once more with --format json when that prints no JSON object.
    Then hf spaces list <user>/<space> -R --format json (or the huggingface_hub library): every file the Space holds,
    with its size and last commit. If it holds any file but README.md and .gitattributes (what the Hub writes when it
    creates a Space), the command stops unless --replace is given: the upload deletes every file that is not in the
    hand-in. Pass --replace only when your user has seen that list and agreed. A list that cannot be read stops it.
    A static Space that hf repos create made also holds index.html and style.css: the first run stops on them.
  3 hf upload <user>/<space> <the folder> . --repo-type space --private --delete "*" --commit-message "hand-in <id>"
    (it replaces what the Space held; --private matters only if the Space did not exist, and step 2 stops then). The
    visibility is read again just before and just after the upload; if it changed, the command stops and says so. A
    change between those reads cannot be seen.
  4 the Space's revision after the upload (the commit that the upload printed, else hf spaces info --expand sha)
  5 hf download <user>/<space> --repo-type space --revision <revision> --local-dir <a new folder>
  6 the comparison of that folder with the manifest, every file by size and sha256 (as --compare-folder below)
It needs the hf command (pip install -U huggingface_hub) and your user's own login (hf auth login, done by them,
privately); it handles no token, and it neither records nor checks your user's word. Its last line:
  PUBLISHED AND READ BACK: FOLDER MATCHES: ... (the Space <user>/<space> at revision <revision>)     (exit 0)
  NOT PUBLISHED AS CHECKED: step <n> (<what>) failed. <what state the Space is in> ...                  (exit 1)
The state is one of: nothing was uploaded; the upload did not finish; the Space holds an upload that was not
verified (tell your user). --export, --compare-folder and --compare-list are the separate steps, for a user who
uploads by other means.

What goes in: every file tracked at HEAD, and HANDIN-MANIFEST.json (the source commit; the path, size and sha256 of
every file), which this tool writes. The files are read from git's own listing of the tree, each by its object id:
no attribute or filter stands between. A file that git does not track is never in the hand-in, wherever it lies; the
number of such files is printed. A file that git tracks is in it even if it now matches .gitignore: to take one out,
  git rm --cached <path> && git commit
A project's agent configuration is never in it: .agents/ (project skills) is left out, tracked or not, and a line
says so (LEFT OUT: .agents/ ...); a change there does not stop the build. It changes no file of the working folder and not the current branch;
running it again replaces the branch handin.

It leaves nothing out silently, and builds nothing while a PROBLEM stands:
  tracked files changed   a tracked file differs from HEAD: commit it (or restore it) first; the hand-in is HEAD.
  the privacy scan        tools/check_trace.py's scan of every file (addresses, identifiers, tokens, personal folders,
                          raw exports, private text): fix the file. Nothing allows a finding except the lines for
                          addresses and copied code that tools/final_checks.py --help describes.
  trace/                  a file under trace/ that trace/MANIFEST.json does not list (a note, a copy): take it out, or
                          name it in .final-checks-allow with what it is.
  the data rule           in every folder, results/, logs/, trace/ and figures included: one file above 5 MB
                          (a text log under logs/, .log .txt .out .err and their .gz forms, is wanted whole and
                          may have 9.5 MB, just under the 10 MiB up to which the Hub keeps a file as a plain
                          file; above that: gzip it and commit the compressed file, never split or truncate); more
                          than 20 files of a data type (images, arrays, weights, archives, audio, video) in one
                          top-level folder or at the top level; more than 10 MB of data files and records (.jsonl,
                          .csv, .tsv) in one. Inputs are loaded at run time, with their source in the README; large
                          files belong in a dataset, with a link and a checksum. Two ways out, both printed:
                              git rm -r -q --cached <path> && git commit -q -m "out of the hand-in"
                          or, for your run's own outputs, a line in .final-checks-allow (commit that file):
                              handin-include: <path or folder/>  # what it is and why it is here
                          The reason is required; the line is for the data rule only, never for the privacy scan.
                          A line for a file covers that file only; a line for a folder ends with /. In logs/,
                          results/ and the figure folders, which hold the run's own outputs, the line is the first
                          way out, and the organisers want the full logs. The rule goes by size and file name,
                          not by where a file came from: it is a prompt to look, not proof either way.

--export <id> writes exactly the files of the hand-in commit, its manifest among them, into a new folder that this
tool makes (handin-export-<12 characters of the id>-<random>, in the system's temporary folder, or inside the existing
folder that --into names), with no .git. <id> must be the full id of a commit; the full check must have found no PROBLEM in it
(final_checks.py writes a receipt for it: <the repository's git folder>/handin-receipts/<id>); it must be the present
commit of the branch handin; and it is read again from git's own listing and checked (no parent, regular files only,
every file against the manifest). A branch name, a shortened id or a commit with a PROBLEM is refused. The
last line printed is the folder's path alone, so that a shell can take it:  F=$(... --export <id> | tail -n 1)
On a refusal the last line starts with NOT EXPORTED: and names no folder.

--compare-folder <folder> <id> [<revision>] compares a folder with the hand-in commit <id>: every file of the manifest,
and the manifest itself, must be there with its size and sha256, and nothing else; .gitattributes (which the Hub adds)
and the downloader's own .cache/huggingface folder are not counted. <folder> is a fresh download of the Space:
  hf download <user>/<space> --repo-type space --revision <revision> --local-dir <a new folder>
Last line:  FOLDER MATCHES: ...  (exit 0)  or  FOLDER DIFFERS: ...  (exit 1). Only this shows that the hand-in arrived.

--compare-list <file or -> reads a list of paths, one per line (the files that the Space holds), and compares the
names with the manifest of the present hand-in commit; a line that ends with / (a folder) is skipped, .gitattributes is
named apart. It compares names only: its last line says "path list only; contents and revision not verified". The
list comes from  hf spaces list <user>/<space> -R -q  or, with an older hf, from the library:
  python3 -c "from huggingface_hub import list_repo_files; print('\\n'.join(list_repo_files('<user>/<space>', repo_type='space')))"

--check runs every refusal and prints the same PROBLEM lines, and the count, the total size and the largest files
that the hand-in would have. It writes nothing: no object, no branch, no file in the repository or its .git folder,
and it lets git download nothing. In a partial clone the files of HEAD that are not in this copy are counted, with
their size unknown, and are not scanned: each is a PROBLEM (one line names them). Its last line:
  HANDIN CHECK ONLY: nothing was built. <n> PROBLEM line(s).                                                 (exit 0 or 1)

It prints the PROBLEM lines, or the count, the total size and the largest files, and a last line:
  HANDIN BUILT: commit <id> on branch handin, <n> file(s), <size> MB. Next: python3 tools/final_checks.py    (exit 0)
     (before it, where the two branches are and the push that saves them to your user's private repository:
      NOT PUSHED: ... and, for each remote whose every push and fetch URL (after git's own rewrites) is off the Hugging
      Face Hub, "If <remote> is the private repository your user named, save both branches:  git push origin <your
      branch> +handin" (its own name in place of origin); none for a remote with a URL on the Hub, in any form, or whose
      push URL cannot be read, and a line says why. Whether a repository elsewhere is private cannot be seen from here.
      With no remote, nothing about one)
  HANDIN NOT BUILT: <n> PROBLEM line(s).                                                                     (exit 1)
Exit codes: 0 built; 1 not built; 2 wrong usage (two of --check, --export, --publish, --compare-folder and --compare-list
together, say: nothing is done).
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_trace as ct  # noqa: E402  (sibling tools, from the same folder)
import final_checks as fc  # noqa: E402

VERSION = "0.8.6"


COUNT = re.compile(r"(\d+)\s+(?:check(?:\(s\)|s)?\s+)?(passed|not checked)")


def counts_said(readme, summary):
    """A PROBLEM text when the README states counts of passed or not-checked checks that the committed FINAL-CHECKS.md
    does not hold; '' otherwise (and when there is no such file: the final checks ask for it)."""
    code, text = summary
    if code != 0:
        return ""
    if "Result:" not in text or not text.split("Result:", 1)[1].strip():  # emptied or cut by hand: no result to compare with
        return ("%s in HEAD is empty or has no Result line: it is written by the final checks, never by hand. Take it out, build the "
                "hand-in again and run the final checks, which write it again:  git rm -q %s && git commit -q -m 'the emptied summary out' "
                "&& python3 tools/make_handin.py && python3 tools/final_checks.py   (then commit it as they say)" % (fc.SUMMARY_FILE, fc.SUMMARY_FILE))
    want = {k: n for n, k in COUNT.findall(text.split("Result:", 1)[1].splitlines()[0])}
    said = [(n, k) for n, k in COUNT.findall("\n".join(fc.labelled_lines(readme))) if k in want and n != want[k]]
    if not said:
        return ""
    return ("README.md states %s, and %s says %s: quote that file, or point to it, and state no other count"
            % ("; ".join("%s %s" % x for x in said[:3]), fc.SUMMARY_FILE, ", ".join("%s %s" % (want[k], k) for k in ("passed", "not checked") if k in want)))


def stop(problems):
    for x in problems:
        print("PROBLEM " + x)
    print(("HANDIN CHECK ONLY: nothing was built. %d PROBLEM line(s)." if "--check" in sys.argv[1:] else "HANDIN NOT BUILT: %d PROBLEM line(s).") % len(problems))
    sys.exit(1)


def build(source, top, manifest):
    """One commit with no parent: the tree of source plus the manifest, through a temporary index. Returns its id."""
    index = tempfile.NamedTemporaryFile(prefix="handin-index-", delete=False)
    index.close()
    os.unlink(index.name)
    env = dict(os.environ, GIT_INDEX_FILE=index.name)

    def run(*args, data=None):
        p = subprocess.run(["git", *args], input=data, capture_output=True, env=env, cwd=top)
        if p.returncode != 0:
            stop(["git %s failed, so no hand-in was built: %s" % (" ".join(args[:2]), p.stderr.decode(errors="replace").strip()[:300])])
        return p.stdout.decode().strip()
    try:
        run("read-tree", source)
        run("rm", "-r", "-q", "-f", "--cached", "--ignore-unmatch", "--", *[d.rstrip("/") for d in fc.AGENT_CONFIG])  # not part of a hand-in
        blob = run("hash-object", "-w", "--stdin", data=manifest)
        run("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, fc.HANDIN_MANIFEST))
        commit = run("commit-tree", run("write-tree"), "-m", "hand-in")
        run("update-ref", "refs/heads/" + fc.HANDIN, commit)
    finally:
        if os.path.exists(index.name):
            os.unlink(index.name)
    return commit


def save_lines():
    """What this tool did with the branches (pushed nothing), and, for each remote that is not a Space, the push to use
    if that is the private repository your user named. With no remote, nothing about one."""
    branch = fc.git("symbolic-ref", "-q", "--short", "HEAD")[1] or "HEAD"
    remotes = [r for r in fc.git("remote")[1].split() if r]
    lines = ["NOT PUSHED: this tool built branch %s in this repository and pushed nothing." % fc.HANDIN]
    hub, unread, shown = [], [], 0
    for name in remotes:
        push = fc.git("remote", "get-url", "--push", "--all", name)  # where a push goes: every push URL, after git's own rewrites
        fetch = fc.git("remote", "get-url", "--all", name)
        urls = [u for u in (push[1] + "\n" + fetch[1]).splitlines() if u.strip()]
        if push[0] != 0 or fetch[0] != 0 or not push[1].strip():
            unread.append(name)
        elif any(on_hub(u) for u in urls):
            hub.append(name)
        elif shown < 3:
            shown += 1
            lines.append("  If %s is the private repository your user named, save both branches:  git push %s %s +%s"
                         % (name, name, branch, fc.HANDIN))
    if hub:
        lines.append("  No push to %s: a URL of it is on the Hugging Face Hub (a Space or another repository there); pushing there "
                     "can publish your whole working history." % ", ".join(hub))
    if unread:
        lines.append("  No push line for %s: where it pushes could not be read (git remote get-url --push --all)." % ", ".join(unread))
    return lines


HUB_HOSTS = re.compile(r"(?i)^(?:[a-z0-9-]+\.)*(?:huggingface\.co|hf\.co|hf\.space)$")


def on_hub(url):
    """True when a git URL points at the Hugging Face Hub, in any of git's forms (https, ssh://, user@host:path); a URL
    whose host cannot be read is taken as on the Hub (no push line is printed for it)."""
    url = url.strip()
    m = re.match(r"(?i)^[a-z][a-z0-9+.-]*://(?:[^@/]*@)?(\[[^\]]*\]|[^/:?#]*)", url)
    if m:
        if url.lower().startswith("file://"):
            return False
        host = m.group(1)
    elif re.match(r"^[^/:]+:", url) and not re.match(r"^[A-Za-z]:[\\/]", url):  # scp-like: [user@]host:path
        host = url.split(":", 1)[0].rsplit("@", 1)[-1]
    else:
        return False  # a local path
    return not host or bool(HUB_HOSTS.match(host.strip("[]").rstrip(".")))


def refuse(word, problems, more=""):
    for x in problems:
        print("PROBLEM " + x)
    print("%s: %d PROBLEM line(s).%s" % (word, len(problems), more))
    sys.exit(1)


class Refused(Exception):
    """A step that cannot go on: its PROBLEM texts."""


def exported(sha, parent):
    """Writes exactly the files of a hand-in commit in which the full check found no PROBLEM, and its manifest, into a new folder
    that this tool makes. Returns (the folder, the number of files); raises Refused with the PROBLEM texts."""
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise Refused(["%s is not the full id of a commit: give the id that tools/final_checks.py printed in its last line, whole "
                       "(a branch name or a shortened id can come to mean another commit)" % sha])
    gitdir = os.path.abspath(fc.git("rev-parse", "--git-dir")[1])
    now = fc.git("rev-parse", "--verify", "-q", "refs/heads/" + fc.HANDIN)[1]
    got, why = fc.read_receipt(gitdir, sha)
    if got is None:
        raise Refused(["the full check has not found commit %s free of PROBLEMs (%s): run  python3 tools/final_checks.py  and export "
                       "the commit that its result names with NO PROBLEM FOUND. A commit with a PROBLEM is not exported" % (sha, why)])
    if sha != now:
        raise Refused(["%s is not the present commit of the branch %s (%s): the hand-in was built again since. Run  python3 "
                       "tools/final_checks.py  again" % (sha, fc.HANDIN, now[:12] or "there is none")])
    weaker = fc.private_weakened(got, fc.git("rev-parse", "--show-toplevel")[1])
    if weaker:
        raise Refused(["commit %s is not exported: %s" % (sha, weaker)])
    if parent is not None and not os.path.isdir(parent):
        raise Refused(["%s is not a folder: --into names an existing folder in which the new folder is made" % parent])
    tmp = tempfile.mkdtemp(prefix="handin-check-")
    try:
        got, bad = fc.handin_state(tmp, sha)
        if bad or not got:
            raise Refused(bad + ["build and check the hand-in again:  python3 tools/make_handin.py && python3 tools/final_checks.py"])
        folder = tempfile.mkdtemp(prefix="handin-export-%s-" % sha[:12], dir=parent)  # new and unique: never a folder that was there
        count = 0
        for root, _dirs, names in os.walk(tmp):
            for f in names:
                rel = os.path.relpath(os.path.join(root, f), tmp)
                os.makedirs(os.path.dirname(os.path.join(folder, rel)) or folder, exist_ok=True)
                shutil.copy2(os.path.join(root, f), os.path.join(folder, rel))
                count += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return folder, count


def export(sha, parent):
    """--export: the folder's path is the last line printed."""
    try:
        folder, count = exported(sha, parent)
    except Refused as e:
        refuse("NOT EXPORTED", e.args[0])
    print("EXPORTED: %d file(s) of commit %s (each checked against its manifest, which is among them), with no .git, in the new folder "
          "named in the next line. Upload that folder and nothing else." % (count, sha))
    print(folder)


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def compare_folder(folder, sha, revision=""):
    """--compare-folder: exit 0 only on a match."""
    same, line = compared(folder, sha, revision)
    print(line)
    sys.exit(0 if same else 1)


def compared(folder, sha, revision=""):
    """Compares a folder (the Space, downloaded) with a hand-in commit, file by file: size and sha256 against the
    commit's manifest, and the manifest itself against the commit's. Prints what differs; returns (same, the last line)."""
    code, raw = fc.git("show", "%s:%s" % (sha, fc.HANDIN_MANIFEST), text=False)
    try:
        want = {str(f["path"]): (int(f["size"]), str(f["sha256"])) for f in json.loads(raw)["files"]}
    except (ValueError, LookupError, TypeError):
        return False, ("FOLDER DIFFERS: %s is not a hand-in commit of this repository with a manifest (give the id that tools/final_checks.py "
                       "printed). Nothing was compared." % sha)
    want[fc.HANDIN_MANIFEST] = (len(raw), hashlib.sha256(raw).hexdigest())
    if not os.path.isdir(folder):
        return False, "FOLDER DIFFERS: %s is not a folder: the download did not happen. Nothing was compared." % folder
    have, hub = {}, []
    for root, dirs, names in os.walk(folder):
        if os.path.relpath(root, folder) == ".":
            dirs[:] = [d for d in dirs if d != ".git"]
        for f in names:
            rel = os.path.relpath(os.path.join(root, f), folder).replace(os.sep, "/")
            if rel.startswith(".cache/huggingface/") and rel not in want:
                continue  # the downloader's own cache folder (hf download --local-dir) is not a file of the Space
            if rel == ".gitattributes" and rel not in want:
                hub.append(rel)  # the Hub adds it by itself
            else:
                have[rel] = (os.path.getsize(os.path.join(root, f)), digest(os.path.join(root, f)))
    missing, extra = sorted(set(want) - set(have)), sorted(set(have) - set(want))
    changed = sorted(k for k in set(want) & set(have) if want[k] != have[k])
    for label, names in (("missing in the folder", missing), ("in the folder and not in the hand-in", extra),
                         ("there with another size or sha256", changed), ("added by the Hub itself, not counted", hub)):
        if names:
            print("%s (%d): %s%s" % (label, len(names), ", ".join(names[:20]), " and %d more" % (len(names) - 20) if len(names) > 20 else ""))
    at = " (the Space at revision %s)" % revision if revision else ""
    if missing or extra or changed:
        return False, ("FOLDER DIFFERS: %d file(s) missing, %d extra, %d changed, against the %d file(s) of commit %s%s. The hand-in has NOT "
                       "arrived as checked: report this; do not upload anything else in its place."
                       % (len(missing), len(extra), len(changed), len(want), sha, at))
    return True, ("FOLDER MATCHES: every one of the %d file(s) of commit %s is there with its size and sha256, and nothing else%s%s."
                  % (len(want), sha, " but .gitattributes, which the Hub adds" if hub else "", at))


NEVER = "Stop and report it: never upload the working folder, a clone or an older export instead."


def space_files(run, hf, space):
    """The files that the Space holds now: ([(path, size or None, its last commit as words)], '') or (None, why not).
    From  hf spaces list <space> -R --format json  (hf 1.x and 2.x), else from the huggingface_hub library if this Python
    has it. A listing that cannot be read is None: the caller stops."""
    code, out, err = run(2, "what the Space holds", hf, "spaces", "list", space, "-R", "--format", "json")
    try:
        got = json.loads(out) if code == 0 else None
        if not (isinstance(got, list) and all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in got)):
            raise ValueError
        rows = []
        for e in got:
            if "tree_id" in e and "size" not in e:  # a folder: its files are listed apart (-R)
                continue
            if not (isinstance(e.get("size"), int) and not isinstance(e.get("size"), bool) and ("blob_id" in e or "lfs" in e or "last_commit" in e)):
                return None, "hf listed an entry of a form this tool does not know (%s), so the list may not be complete" % e["path"][:80]
            last = e.get("last_commit") if isinstance(e.get("last_commit"), dict) else {}
            rows.append((e["path"], e["size"], " ".join(str(last.get(k)) for k in ("date", "title") if last.get(k))))
        return sorted(rows), ""
    except ValueError:
        pass
    try:
        from huggingface_hub import HfApi  # optional: only where this Python has it
        rows = []
        for f in HfApi().list_repo_tree(space, repo_type="space", recursive=True):
            if type(f).__name__ == "RepoFolder":
                continue
            if type(f).__name__ != "RepoFile" or not isinstance(getattr(f, "path", None), str):  # an unknown kind: the list may be incomplete
                return None, "the huggingface_hub library listed an entry of a form this tool does not know (%s)" % type(f).__name__
            rows.append((f.path, getattr(f, "size", None), ""))
        print("  (read with the huggingface_hub library: hf printed no list it could read)")
        return sorted(rows), ""
    except ImportError:
        return None, err if code != 0 else "hf printed no list in JSON (an old hf?)"
    except Exception as e:  # noqa: BLE001  (any failure of the listing: the caller stops)
        return None, "%s; and the huggingface_hub library: %s" % (err, type(e).__name__)


def readme_sdk(path):
    """The sdk that a README.md declares in its front matter (the --- block at its top, which sets a Space's SDK), in
    lower case: (sdk, '') ('' when the file, the block or the key is not there), or (None, why) when the block cannot
    be read without doubt (tools/final_checks.py's reading: YAML with PyYAML, else plain lines). The caller stops on None."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return "", ""
    config, why = fc.space_config(text)
    return (None, why) if config is None else (config.get("sdk", ""), "")


def as_object(text):
    """The JSON object in a command's output (hf may print a note around it), or None."""
    try:
        got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def spaces_info(run, n, what, hf, space, expand):
    """hf spaces info <space> --expand <expand>, as a JSON object: (the object or None, exit code, hf's error line).
    -q first (as tested with hf 2.5.0); when that exits 0 with no JSON object, --format json once."""
    code, out, err = run(n, what, hf, "spaces", "info", space, "--expand", expand, "-q")
    got = as_object(out) if code == 0 else None
    if code == 0 and got is None:
        code, out, err = run(n, what, hf, "spaces", "info", space, "--expand", expand, "--format", "json")
        got = as_object(out) if code == 0 else None
    return got, code, err


def space_sdk(run, hf, space):
    """The Space's SDK as the Hub reports it (its sdk, else its card's sdk), in lower case: (sdk, '') when it was read;
    ('', why) when the answer names the Space but no SDK, a doubt, since a Space on the Hub has one (the caller stops
    unless --allow-sdk-change); (None, why) when it could not be read (the caller stops). From  hf spaces info <space>
    --expand sdk,cardData , else from the huggingface_hub library if this Python has it, asked for the same fields. An
    answer without the Space's id, or with an SDK that is not a name, could not be read."""
    def found(sdk, card):
        csdk = card.get("sdk") if isinstance(card, dict) else getattr(card, "sdk", None)
        if not all(x is None or isinstance(x, str) for x in (sdk, csdk)):
            return None
        sdk = sdk or csdk
        return (sdk.strip().lower() if sdk else ""), ""
    info, code, err = spaces_info(run, 2, "the Space's SDK", hf, space, "sdk,cardData")
    if isinstance(info, dict) and isinstance(info.get("id"), str):
        got = found(info.get("sdk"), info.get("card_data") if info.get("card_data") is not None else info.get("cardData"))
        if got is not None:
            return got if got[0] else ("", "hf's answer names no SDK for the Space")
        err = "hf printed an SDK that is not a name"
    elif isinstance(info, dict):
        err = "hf's answer does not name the Space (no id)"
    elif code == 0:
        err = "hf printed no information on the Space in JSON (an old hf?)"
    try:
        from huggingface_hub import HfApi  # optional: only where this Python has it
        try:
            got = HfApi().repo_info(space, repo_type="space", expand=["sdk", "cardData"])
        except TypeError:  # a library without expand: its default answer
            got = HfApi().repo_info(space, repo_type="space")
        card = getattr(got, "card_data", None)
        sdk = found(getattr(got, "sdk", None), card.to_dict() if hasattr(card, "to_dict") else card)
        if not isinstance(getattr(got, "id", None), str) or sdk is None:
            return None, "%s; and the huggingface_hub library gave no SDK it could read" % err
        print("  (read with the huggingface_hub library: hf printed no information it could read)")
        return sdk if sdk[0] else ("", "%s; and the huggingface_hub library's answer names no SDK for the Space" % err)
    except ImportError:
        return None, err
    except Exception as e:  # noqa: BLE001  (any failure of the read: the caller stops)
        return None, "%s; and the huggingface_hub library: %s" % (err, type(e).__name__)


def publish(space, sha, public_ok, replace=False, more_private=(), sdk_change=False):
    """--publish: the whole route as one command, each step only if the one before it worked."""
    print("This uploads to the Hub. Run it only when your user has said to publish: publishing is your user's decision, and this tool "
          "neither records nor checks it. The login (hf auth login) and the Space's creation are your user's own acts; this tool handles "
          "no token. (Tested once against a private static Space (28 Nov 2026); other kinds of Space are untested.)")

    def stop(n, what, why, state):
        print("PROBLEM step %d (%s): %s" % (n, what, why))
        print("NOT PUBLISHED AS CHECKED: step %d (%s) failed. %s %s" % (n, what, state, NEVER))
        sys.exit(1)

    def run(n, what, *cmd):
        print("step %d (%s):  %s" % (n, what, " ".join(shlex.quote(x) for x in cmd)), flush=True)
        p = subprocess.run(list(cmd), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        said = p.stderr.strip().splitlines() or p.stdout.strip().splitlines() or ["no output"]
        return p.returncode, p.stdout, ([x for x in said if x.startswith("Error")] or said)[-1][:300]  # hf's own error line, not its hint

    nothing = "Nothing was uploaded."
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*", space):
        stop(0, "the Space's name", "%s is not a Space's name: <user>/<space>" % space, nothing)
    hf = shutil.which("hf")
    if hf is None:
        stop(0, "the hf command", "hf is not on PATH. Get it with  pip install -U huggingface_hub  ; the login (hf auth login) is your "
             "user's, done by them, privately", nothing)
    gitdir = os.path.abspath(fc.git("rev-parse", "--git-dir")[1])
    got, why = fc.read_receipt(gitdir, sha) if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha) else (None, "it is not the full id of a commit")
    if got is None or sha != fc.git("rev-parse", "--verify", "-q", "refs/heads/" + fc.HANDIN)[1]:
        stop(1, "the export of the checked commit", "the full check has not found commit %s free of PROBLEMs, or it is no longer the "
             "hand-in (%s): run  python3 tools/final_checks.py  and publish the commit that its last line names, by its full id"
             % (sha, why or "the branch handin is at another commit"), nothing)
    weaker = fc.private_weakened(got, fc.git("rev-parse", "--show-toplevel")[1])
    if weaker:
        stop(1, "the private comparison set", weaker, nothing)
    inputs = got["inputs"]  # the full check again, with what it was run with then and what is declared now, before any call to the Hub
    again = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "final_checks.py"), "--dry-run-timeout", str(inputs["dry_run_timeout"])]
    again += [x for k in ("me", "allow", "private") for v in inputs[k] for x in ("--" + k, v)]
    again += [x for v in more_private if os.path.abspath(v) not in inputs["private"] for x in ("--private", os.path.abspath(v))]  # given now: added
    again += ["--no-dry-run", inputs["no_dry_run"]] if inputs["no_dry_run"] else []
    print("step 1 (checking the commit again: the full check, with the options it was run with; this can take as long as the dry run):  "
          "%s" % " ".join(shlex.quote(x) for x in ["python3", "tools/final_checks.py"] + again[2:]), flush=True)
    p = subprocess.run(again, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    last = ([x for x in p.stdout.splitlines() if x.startswith("FINAL CHECKS: ")] or ["no result line"])[-1]  # the result line
    if p.returncode != 0 or ("Commit %s " % sha) not in last or not last.startswith("FINAL CHECKS: NO PROBLEM FOUND"):
        for x in p.stdout.splitlines():
            if x.startswith("PROBLEM "):
                print("  " + x[:400])
        stop(1, "checking the commit again", "the full check no longer passes for this commit (its last line: %s). Its receipt is "
             "removed. Fix what it names, build and check again" % last[:300], nothing)
    print("  " + last)
    print("step 1 (the export of the checked commit):  python3 tools/make_handin.py --export %s" % sha)
    try:
        folder, count = exported(sha, None)
    except Refused as e:
        stop(1, "the export of the checked commit", "; ".join(e.args[0]), nothing)
    print("  %d file(s) of commit %s in %s" % (count, sha, folder))
    summary = os.path.join(folder, fc.SUMMARY_FILE)
    if os.path.isfile(summary):
        print("The checks' summary that this hand-in carries (%s). Show it to your user before the upload:" % fc.SUMMARY_FILE)
        for x in open(summary, errors="replace").read().splitlines():
            print("    " + x)
    def visibility(n, what):
        info, _code, err = spaces_info(run, n, what, hf, space, "private")
        private = info.get("private") if info else None
        return (private if isinstance(private, bool) else None), err  # true or false, nothing else
    private, err = visibility(2, "the Space must exist")
    if private is None:
        stop(2, "the Space must exist", "%s is not a Space that hf can read (%s). Ask your user to create it, or to give its exact name: "
             "creating it, and making it public, are their own acts. If it exists and is private, hf needs your user's login (hf auth login), done by "
             "them, privately" % (space, err), nothing)
    print("  the Space %s exists and is %s" % (space, "PRIVATE" if private else "PUBLIC: an upload to it is public at once"))
    if not private and not public_ok:
        stop(2, "the Space's visibility", "the Space %s is public, so the upload would publish the hand-in at once. Pass --space-is-public "
             "only when your user has said to publish publicly" % space, nothing)
    sdk, err = space_sdk(run, hf, space)
    if sdk is None:
        stop(2, "the Space's SDK", "the Space's SDK could not be read (%s), so whether the upload would change it is not known. Get a "
             "recent hf (pip install -U huggingface_hub) and run this again" % err, nothing)
    want, why = readme_sdk(os.path.join(folder, "README.md"))
    if want is None:
        stop(2, "the Space's SDK", "the front matter of the hand-in's README.md (--- to ---) cannot be read without doubt (%s), so the SDK "
             "it would give the Space is not known. Write sdk: and app_file: as plain lines (sdk: static, app_file: index.html), "
             "commit, build and check again" % why, nothing)
    print("  the Space's SDK: %s; the hand-in's README.md declares: %s" % (sdk or "none", "sdk: " + want if want else "no sdk"))
    if not sdk:  # a Space on the Hub has an SDK: an answer that names none is a doubt, not "no SDK to change"
        if not sdk_change:
            stop(2, "the Space's SDK", "%s, so whether the upload would change the kind of Space is not known (a Space on the Hub "
                 "has an SDK, and the upload sets the one that the hand-in's README.md declares: %s). --replace does not cover "
                 "this. Look at the Space with your user; only if they agree that the upload sets its SDK, run this again with "
                 "--allow-sdk-change" % (err, "sdk: " + want if want else "no sdk"), nothing)
        print("  --allow-sdk-change: the Hub names no SDK for the Space; the upload sets %s" % ("sdk: " + want if want else "no sdk"))
    elif want != sdk:
        if not sdk_change and want:
            stop(2, "the Space's SDK", "the Space %s is a %s Space, and the hand-in's README.md, which the upload puts in its place, "
                 "declares sdk: %s: the upload would turn it into a %s Space. --replace does not cover this. Confirm with your user "
                 "first. Publish to a Space whose SDK is %s (a new private one:  hf repos create <name> --repo-type space --sdk %s "
                 "--private ); or, only if your user agrees to change this Space's SDK, run this again with --allow-sdk-change"
                 % (space, sdk, want, want, want, want), nothing)
        if not sdk_change:
            stop(2, "the Space's SDK", "the Space %s is a %s Space, and the hand-in's README.md, which the upload puts in its place, "
                 "declares no sdk (it has no front matter with sdk:): the Space would be left with no SDK set. --replace does not cover "
                 "this. Start README.md with the front matter of the Space you mean (for a static page of the saved results: sdk: static "
                 "and app_file: index.html, with an index.html in the hand-in; submission-details.md, \"The published report\"), commit, build and "
                 "check again; or, only if your user agrees, run this again with --allow-sdk-change" % (space, sdk), nothing)
        print("  --allow-sdk-change: the upload changes the Space's SDK from %s to %s" % (sdk, want or "none"))
    held, err = space_files(run, hf, space)
    if held is None:
        stop(2, "what the Space holds", "the list of the Space's files could not be read (%s), so what the upload would delete is not known. "
             "Get a recent hf (pip install -U huggingface_hub) and run this again" % err, nothing)
    names = sorted(p for p, _s, _c in held if p != ".gitattributes")
    for p, size, last in held[:40]:
        print("    %s  %s  %s" % (p, "%d bytes" % size if isinstance(size, int) else "size unknown", last or "last commit unknown"))
    if len(held) > 40:
        print("    and %d more file(s)" % (len(held) - 40))
    if not names or set(names) <= {"README.md"}:
        print("  the Space holds %s: the upload replaces it" % ("no file" if not held else "only what the Hub writes when it creates a Space (%s)"
                                                                % ", ".join(p for p, _s, _c in held)))
    elif not replace:
        lasts = {last for _p, _s, last in held}
        starter = (set(names) == {"README.md", "index.html", "style.css"}
                   or (len(lasts) == 1 and next(iter(lasts)).endswith(" initial commit")))  # one commit, the Hub's own
        stop(2, "what the Space holds", "the Space %s already holds %d file(s) besides .gitattributes (listed above), and the upload deletes "
             "every file of the Space that is not in the hand-in. Show the list to your user; only if they agree, run this again with "
             "--replace%s" % (space, len(names), ". These look like the starter files the Hub puts in a new Space: tell your user, and run "
                                                 "again with --replace" if starter else ""), nothing)
    else:
        print("  --replace: the upload deletes every file listed above that is not in the hand-in")
    again, err = visibility(3, "the Space's visibility, just before the upload")
    if again is not private:
        stop(3, "the Space's visibility, just before the upload", "it was %s at step 2 and is now %s" % (
            "private" if private else "public", "unreadable (%s)" % err if again is None else "private" if again else "public"), nothing)
    code, out, err = run(3, "the upload", hf, "upload", space, folder, ".", "--repo-type", "space", "--private", "--delete", "*",
                         "--commit-message", "hand-in %s" % sha)
    if code != 0:
        stop(3, "the upload", "hf upload failed (%s)" % err, "The upload did not finish: the Space may hold a part of it, which was not "
             "verified: tell your user.")
    unverified = "The Space %s now holds an upload that was NOT verified: tell your user." % space
    after, err = visibility(3, "the Space's visibility, just after the upload")
    if after is not private:
        stop(3, "the Space's visibility, just after the upload", "it was %s just before the upload and is now %s" % (
            "private" if private else "public", "unreadable (%s)" % err if after is None else "private" if after else "PUBLIC"), unverified)
    print("  the Space is still %s (read just before and just after the upload; this tool cannot see a change between those reads)"
          % ("private" if private else "public"))
    m = re.search(r"/commit/([0-9a-f]{40})\b", out)
    if m:
        revision, how = m.group(1), "the commit that the upload printed"
        print("step 4 (the revision): %s, %s" % (revision, how))
    else:
        info, code, err = spaces_info(run, 4, "the revision", hf, space, "sha")
        revision, how = (info or {}).get("sha"), "the Space's commit just after the upload (the upload's output named none)"
        if code != 0 or not re.fullmatch(r"[0-9a-f]{40}", str(revision)):
            stop(4, "the revision", "the Space's revision after the upload could not be read (%s)" % err, unverified)
        print("  %s, %s" % (revision, how))
    back = tempfile.mkdtemp(prefix="handin-readback-%s-" % sha[:12])
    code, out, err = run(5, "the download of the Space at that revision", hf, "download", space, "--repo-type", "space", "--revision", revision,
                         "--local-dir", back)
    if code != 0:
        stop(5, "the download of the Space at that revision", "hf download failed (%s)" % err, unverified)
    print("step 6 (every file's size and sha256 against the manifest):  python3 tools/make_handin.py --compare-folder %s %s %s" % (back, sha, revision))
    same, line = compared(back, sha)
    if not same:
        print(line)
        stop(6, "the comparison with the manifest", "what the Space holds is not the checked commit", unverified)
    for made in (folder, back):  # after a failure they stay, to be looked at: their paths are printed above
        shutil.rmtree(made, ignore_errors=True)
    if private:
        print("  Next: read the Space on the Hub while it is private (the cleaned trace, the file list); making it public is your user's own act.")
    print("PUBLISHED AND READ BACK: %s (the Space %s at revision %s)" % (line.rstrip("."), space, revision))


def compare_list(source):
    """Compares a list of paths (what the Space holds) with the manifest of the present hand-in commit: names only."""
    only = "path list only; contents and revision not verified"
    code, raw = fc.git("show", "refs/heads/%s:%s" % (fc.HANDIN, fc.HANDIN_MANIFEST))
    try:
        want = {str(f["path"]) for f in json.loads(raw)["files"]} | {fc.HANDIN_MANIFEST}
    except (ValueError, LookupError, TypeError):
        print("PROBLEM there is no hand-in commit with a manifest to compare with (the branch %s): python3 tools/make_handin.py" % fc.HANDIN)
        print("LIST DIFFERS: nothing was compared (%s)." % only)
        sys.exit(1)
    text = sys.stdin.read() if source == "-" else open(source, errors="replace").read()
    got = {x.strip() for x in text.splitlines() if x.strip() and not x.strip().endswith("/")}  # a line for a folder is not a file
    commit = fc.git("rev-parse", "refs/heads/" + fc.HANDIN)[1]
    if not got:
        print("LIST DIFFERS: the list is empty: the listing command failed (the login, or the Space's name), so nothing was compared "
              "(%s). Fix the listing; do not upload again because of this line." % only)
        sys.exit(1)
    missing, extra = sorted(want - got), sorted(got - want)
    hub = [x for x in extra if x == ".gitattributes"]
    extra = [x for x in extra if x not in hub]
    for label, names in (("missing on the Space", missing), ("on the Space and not in the hand-in", extra), ("added by the Hub itself, not counted", hub)):
        if names:
            print("%s (%d): %s%s" % (label, len(names), ", ".join(names[:20]), " and %d more" % (len(names) - 20) if len(names) > 20 else ""))
    if missing or extra:
        print("LIST DIFFERS: %d file(s) missing, %d extra, against the %d file(s) of commit %s (%s)." % (len(missing), len(extra), len(want), commit, only))
        sys.exit(1)
    print("LIST MATCHES: the names are those of the %d file(s) of commit %s%s (%s: a file with the same name and other content is not "
          "seen; use --compare-folder on a download of the Space)." % (len(want), commit, ", and .gitattributes, which the Hub adds" if hub else "", only))


def main():
    ct.require_installed(__file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ct.add_allow_arguments(ap)
    ap.add_argument("--check", action="store_true", help="run every refusal and print what the hand-in would hold; write nothing")
    ap.add_argument("--export", metavar="COMMIT", help="write exactly the files of the hand-in commit COMMIT (the full id that "
                    "final_checks.py printed for a commit with NO PROBLEM FOUND) into a new folder that this tool makes; its path is the last line")
    ap.add_argument("--publish", nargs=2, metavar=("SPACE", "COMMIT"), help="<user>/<space> and the full id that final_checks.py printed: "
                    "export, check that the Space exists, upload, download and compare, stopping at the first step that fails")
    ap.add_argument("--space-is-public", action="store_true", help="with --publish: go on although the Space is public (the upload is "
                    "then public at once); only when your user has said to publish publicly")
    ap.add_argument("--replace", action="store_true", help="with --publish: go on although the Space already holds files; the upload "
                    "deletes every file of the Space that is not in the hand-in. Only when your user has seen that list and agreed")
    ap.add_argument("--allow-sdk-change", action="store_true", help="with --publish: go on although the hand-in's README.md declares "
                    "another SDK than the Space's (or none), or the Hub names no SDK for the Space, so the upload changes or sets the "
                    "kind of Space (a Gradio or Docker Space becomes static). Only when your user has agreed to that change; --replace "
                    "does not cover it")
    ap.add_argument("--into", metavar="FOLDER", help="with --export: make the new folder inside this existing folder (default: the system's temporary folder)")
    ap.add_argument("--compare-folder", nargs="+", metavar="ARG", help="FOLDER COMMIT [REVISION]: compare a folder (the Space, downloaded) "
                    "with the hand-in commit, every file by size and sha256")
    ap.add_argument("--compare-list", metavar="FILE", help="compare a list of paths, one per line (- for standard input), with the manifest "
                    "of the hand-in commit: names only")
    a = ap.parse_args()
    modes = [m for m, v in (("--check", a.check), ("--export", a.export), ("--publish", a.publish), ("--compare-folder", a.compare_folder),
                            ("--compare-list", a.compare_list)) if v]
    if len(modes) > 1:  # before anything is read, written or called: one mode per run
        ap.error("%s cannot be given together: run one of them at a time (nothing was done)" % " and ".join(modes))
    for flag, given, needs in (("--space-is-public", a.space_is_public, a.publish), ("--replace", a.replace, a.publish),
                               ("--allow-sdk-change", a.allow_sdk_change, a.publish), ("--into", a.into, a.export)):
        if given and not needs:
            ap.error("%s goes only with %s (nothing was done)" % (flag, "--export" if flag == "--into" else "--publish"))
    if (a.publish or a.export or a.compare_folder or a.compare_list) and (a.me or a.allow or (a.private and not a.publish)):
        ap.error("--me, --allow and --private (but --private with --publish, which checks again) are options of the check, not of "
                 "this step: run  python3 tools/final_checks.py  with them, then this again (nothing was done)")
    os.environ["GIT_NO_LAZY_FETCH"] = "1"  # git downloads no object behind the tool's back (a partial clone's promisor), in any mode
    if a.publish or a.export or a.compare_list or a.compare_folder:
        if fc.git("rev-parse", "--show-toplevel")[0] != 0:
            refuse("NOT DONE", ["not a git repository: run this from the project root"])
        if a.compare_folder and len(a.compare_folder) not in (2, 3):
            ap.error("--compare-folder takes: FOLDER COMMIT [REVISION]")
        if a.publish:
            publish(a.publish[0], a.publish[1], a.space_is_public, a.replace, a.private, a.allow_sdk_change)
        elif a.export:
            export(a.export, a.into)
        elif a.compare_folder:
            compare_folder(*a.compare_folder)
        else:
            compare_list(a.compare_list)
        return
    if a.check:  # nothing is written: git refreshes no index
        os.environ.update(GIT_OPTIONAL_LOCKS="0")
    code, top = fc.git("rev-parse", "--show-toplevel")
    if code != 0 or fc.git("rev-parse", "--verify", "-q", "HEAD")[0] != 0:
        stop(["not a git repository with a commit: commit what belongs in the hand-in, then run this again"])
    if os.path.realpath(top) != os.path.realpath(os.getcwd()):
        stop(["run this from the project root (%s), not from a folder inside it" % top])
    first = []
    if fc.git("symbolic-ref", "-q", "--short", "HEAD")[1] == fc.HANDIN:
        first.append("the branch %s is checked out: it is what this tool builds. Go back to your working branch (git checkout <branch>) and "
                     "run this again" % fc.HANDIN)
    old = fc.git("rev-parse", "--verify", "-q", "refs/heads/" + fc.HANDIN)[1]
    if old and (any(x.startswith("parent ") for x in fc.git("cat-file", "-p", old)[1].split("\n\n")[0].splitlines())
                or fc.git("cat-file", "-e", "%s:%s" % (old, fc.HANDIN_MANIFEST))[0] != 0):  # a branch of the user's: never replaced
        first.append("there is a branch %s that this tool did not build (it has history, or no %s): this tool would replace it. Keep "
                     "your work under another name (git branch -m %s <other name>), then run this again" % (fc.HANDIN, fc.HANDIN_MANIFEST, fc.HANDIN))
    changed = fc.changed_files()
    if changed:
        first.append("tracked files differ from the last commit (%s%s): the hand-in is built from HEAD, so commit them first (git add <those "
                     "paths> && git commit), or restore them" % (", ".join(changed[:6]), " and %d more" % (len(changed) - 6) if len(changed) > 6 else ""))
    readme_head, summary_head = fc.git("show", "HEAD:README.md")[1], fc.git("show", "HEAD:" + fc.SUMMARY_FILE)
    said = counts_said(readme_head, summary_head)
    if said:
        first.append(said)
    for x in fc.summary_readme_problems(readme_head, summary_head[1]) if summary_head[0] == 0 else []:
        print(fc.ADVICE + x)  # sentences about the checks are free text: advice in this release
    entries, links = fc.inventory("HEAD")
    agent = lambda path: path.startswith(fc.AGENT_CONFIG)  # noqa: E731
    left_out = sorted({d for d in fc.AGENT_CONFIG for x in [e[0] for e in entries or []] + [y.split(" is ")[0] for y in links] if x.startswith(d)})
    entries = [e for e in entries if not agent(e[0])] if entries is not None else None
    links = [y for y in links if not agent(y.split(" is ")[0])]
    if left_out:
        print("LEFT OUT: %s (agent skills and settings are not part of the hand-in)" % ", ".join(left_out))
    if links:
        first.append("HEAD holds what a hand-in cannot hold (%s%s): a link's or a submodule's content is not in this repository, so it cannot "
                     "be checked. Take them out of the hand-in:%s"
                     % ("; ".join(links[:4]), " and %d more" % (len(links) - 4) if len(links) > 4 else "", fc.OUT % " ".join(shlex.quote(x.split(" is ")[0]) for x in links)))
    if first and not a.check:
        stop(first)
    source = fc.git("rev-parse", "HEAD")[1]
    loose = [x for x in fc.git("ls-files", "--others", "--exclude-standard")[1].splitlines() if x]
    ignored = [x for x in fc.git("ls-files", "--others", "--ignored", "--exclude-standard", "--directory")[1].splitlines() if x]
    private, sessions = ct.Private(a.private, ct.PRIVATE_FILE), ct.Sessions()
    gitdir = os.path.abspath(fc.git("rev-parse", "--git-dir")[1])
    tmp, missing = tempfile.mkdtemp(prefix="handin-tree-"), []
    try:
        missing = fc.materialise(entries or [], tmp)  # each file by its object id, from git's own listing of the tree
        if entries is None or (missing and not a.check):
            stop(["%s of HEAD cannot be read from this repository (a partial clone without its files?): nothing was built, and nothing was "
                  "downloaded. To get them:  git fetch --refetch --no-filter origin  ; to see what is there:  python3 tools/make_handin.py --check" % ("%d file(s)" % len(missing) if missing else "the tree")])
        os.chdir(tmp)
        ck = fc.Checks()
        scanned = fc.publish_checks(ck, a, private, sessions, gitdir)
        files = []
        for path, size in fc.tree_files():
            files.append({"path": path, "size": size, "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.isfile(path) else ""})
    finally:
        os.chdir(top)
        shutil.rmtree(tmp, ignore_errors=True)
    for x in ck.said:
        print(x)
    print("scan: %d file(s) of HEAD and archive members read" % scanned.checked)
    for x in scanned.notes():
        print("scan: " + x)
    if missing:  # --check goes on with what is there; every file it could not read is a PROBLEM
        first.append("%d file(s) of HEAD are not in this copy of the repository (a partial clone), so they were not scanned "
                     "(%s%s): get them with  git fetch --refetch --no-filter origin  and run this again"
                     % (len(missing), ", ".join(missing[:4]), " and %d more" % (len(missing) - 4) if len(missing) > 4 else ""))
    problems = ["PROBLEM " + x for x in first] + ck.lines()
    for x in problems:
        print(x)
    if any(": raw-export:" in x or ": %s:" % ct.UNKNOWN in x for x in problems):
        print("  A trace is fixed by exporting it again:  python3 tools/export_trace.py   (never by editing the file)")
    if any(": email:" in x for x in problems):
        print("  An address that belongs in the hand-in (a cited author's public address): a line in %s:  <that address>  # reason" % ct.ALLOW_FILE)
    if any(": home-path:" in x for x in problems):
        print(ct.HOME_HINT)
    if any(": identity:" in x for x in problems):
        print("  A field of a public dataset that is named like a user identifier and holds the dataset's own values: a line in %s:  "
              "identity-field: <that file, or its folder/>: <the field as it is written>  # reason   Otherwise fix the file, or take it "
              "out of the hand-in." % ct.ALLOW_FILE)
    if problems and not a.check:
        print("  After a fix: commit it, then run this again. Nothing was built%s."
              % (" (the branch %s is an earlier build)" % fc.HANDIN if fc.git("rev-parse", "--verify", "-q", "refs/heads/" + fc.HANDIN)[0] == 0 else ""))
        print("HANDIN NOT BUILT: %d PROBLEM line(s)." % len(problems))
        sys.exit(1)
    total, count = sum(f["size"] for f in files), len(files)
    print("hand-in: %d file(s), %.1f MB%s, from the files tracked at commit %s; %s lists each with its size and sha256"
          % (count, total / 1048576, " and the unknown size of %d file(s)" % len(missing) if missing else "", source[:12], fc.HANDIN_MANIFEST))
    print("largest: " + "; ".join("%s %.1f MB" % (f["path"], f["size"] / 1048576) for f in sorted(files, key=lambda f: -f["size"])[:5]))
    big = sorted((f for f in files if f["size"] > 50 * 1048576), key=lambda f: -f["size"])
    if big:
        print("LARGE FILES: %s: above 50 MB each. The Space and every reader download them: keep only what a reader needs to "
              "check the numbers, and say in the README where the rest is" % "; ".join("%s %.1f MB" % (f["path"], f["size"] / 1048576) for f in big[:6]))
    others = sorted(f["path"] for f in files if f["path"].lower().endswith(".pdf"))
    others += sorted({m.group(1) + "/" for f in files for m in [re.match(r"(.+)/(?:LICEN[CS]E|COPYING)(?:\.\w+)?$", f["path"], re.I)] if m})
    if others:
        print("LICENCE CHECK: the hand-in holds %s, which look like other people's work (a paper's PDF; a folder with its own licence, "
              "a copy of another repository). Republishing needs a licence that allows it: link to them instead  (git rm -r --cached "
              "<path> && git commit)  unless their licence allows it and your user agrees" % ", ".join(others[:6]))
    if loose or ignored:
        both = loose + ignored
        print("not in the hand-in: %d file(s) that git does not track and %d ignored path(s) (%s%s). If one belongs in the hand-in: "
              "git add <that path>, commit, and run this again"
              % (len(loose), len(ignored), ", ".join(both[:4]), " and %d more" % (len(both) - 4) if len(both) > 4 else ""))
    if a.check:
        print("HANDIN CHECK ONLY: nothing was built. %d PROBLEM line(s)." % len(problems))
        sys.exit(1 if problems else 0)
    manifest = json.dumps({"tool": "make_handin.py " + VERSION, "source_commit": source, "count": len(files), "bytes": total, "files": files}, indent=1) + "\n"
    commit = build(source, top, manifest.encode())
    for x in save_lines():
        print(x)
    print("HANDIN BUILT: commit %s on branch %s, %d file(s), %.1f MB. Next: python3 tools/final_checks.py" % (commit, fc.HANDIN, len(files), total / 1048576))


if __name__ == "__main__":
    main()
