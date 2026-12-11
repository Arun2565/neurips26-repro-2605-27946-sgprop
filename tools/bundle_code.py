#!/usr/bin/env python3
"""bundle_code.py: a script of the experiment-jobs skill. It runs on this machine; it reads your code folder and calls no service.
It packs a small code folder into a job spec's env, for code the job cannot clone (a private repository).

Usage (any working directory):
  python3 bundle_code.py <code-dir> <spec.json> <spec.bundled.json> [--include <path in code-dir>] ...

It packs <code-dir> as tar.gz, base64-encodes it, splits it into
BUNDLE_0, BUNDLE_1, ... (100,000 characters each), and adds BUNDLE_SHA256 and BUNDLE_UNPACK_PY to the env
of <spec.json>, writing <spec.bundled.json>. In the job command, unpack and check it with:
  python3 -c "$BUNDLE_UNPACK_PY" /work/code
which prints BUNDLE OK <sha> <files>, or exits 1 on a checksum mismatch. The checksum depends only on the
file names and contents: unchanged code gives the same BUNDLE_SHA256, which launch_job.py records as the
digest of what was launched.

If <code-dir> holds a manifest.json (the results and stages the job must produce; see collect_results.py) and
no collect_results.py, the bundle also gets this folder's collect_results.py, so that the job templates can
check the manifest inside the job.

A project begun with older tools, whose smoke script still runs preflight.sh: the leftover tools/preflight.sh is
added to the bundle as before, with one line about the shorter smoke template; with no preflight.sh anywhere, nothing
is written.

What is left out: .git, __pycache__ and *.pyc; hidden files and folders (a name starting with a dot, such as .env);
key and credential files (*.pem, *.key, id_rsa and other ssh keys, .netrc, credentials, token files); and files that
git ignores, when <code-dir> is in a git repository (a failing git there holds the bundle; outside a repository git's
rules are not applied, only the plain patterns of <code-dir>/.gitignore, roughly, and the output says so). It
prints every file it packs, with its size, and every file it left out. --include <path> (repeatable, relative to
<code-dir>) packs a file that would be left out, for example a hidden config; it is named in the output.

Limits: Linux refuses a single environment variable longer than 128 KiB, so chunks stay at 100,000
characters. The tool refuses bundles over 1 MB of base64. Bundle code and configs only; get data and
weights from the Hub inside the job. The env of a job is visible to everyone in your organisation
(Lor's job listing shows it): never bundle tokens or private data. Tokens go in secretRefs.
Tested in a job with a 4-chunk (about 330 KB) bundle.
Exit codes: 0 written; 1 the bundle is too large; 2 bad usage, or the code folder or the spec is missing (one line
says what to do first).
"""
import base64
import gzip
import hashlib
import io
import json
import os
import re
import fnmatch
import subprocess
import sys
import tarfile

CHUNK, LIMIT = 100_000, 1_000_000
UNPACK = r'''
import base64, hashlib, io, os, sys, tarfile
dest = sys.argv[1] if len(sys.argv) > 1 else "/work/code"
parts, i = [], 0
while "BUNDLE_%d" % i in os.environ:
    parts.append(os.environ["BUNDLE_%d" % i]); i += 1
data = base64.b64decode("".join(parts))
sha = hashlib.sha256(data).hexdigest()
if sha != os.environ.get("BUNDLE_SHA256"):
    print("BUNDLE FAIL checksum %s != %s (%d chunks)" % (sha, os.environ.get("BUNDLE_SHA256"), i)); sys.exit(1)
os.makedirs(dest, exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(data)) as t:
    kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
    t.extractall(dest, **kw)
    print("BUNDLE OK %s %d files in %s" % (sha[:12], len(t.getnames()), dest), flush=True)
'''.strip()


SECRET_NAMES = ("*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "id_rsa*", "id_dsa*", "id_ecdsa*", "id_ed25519*",
                "credentials", "credentials.*", "*.token", "token", "token.txt", "*_token", "*-token", "secrets.json",
                "secrets.yaml", "secrets.yml", "*.kdbx")


def ignored_by_git(src, rels):
    """(the paths git ignores, or None when src is not in a git repository; the repository's folder, or None). The real
    path of src decides (a code folder that is a link into another checkout gets that checkout's rules). Exits 2 when git
    cannot say."""
    real = os.path.realpath(src)
    root = in_repository(real)
    if not root:
        return None, None
    try:
        p = subprocess.run(["git", "-C", real, "check-ignore", "-z", "--stdin"], input="\0".join(rels) + "\0",
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        p = None
        why = str(e)
    if p is None or p.returncode not in (0, 1):
        print("NOT WRITTEN: NEXT: run this again when git works here; nothing was packed. %s is in a git repository, but git\n"
              "  check-ignore failed (%s), so the files git ignores cannot be told apart." % (src, (p.stderr.strip()[:200] if p else why)))
        sys.exit(2)
    return set(x for x in p.stdout.split("\0") if x), root


def in_repository(src):
    """The folder above (or at) the real path of src that holds .git (a folder, or a file of a worktree), or None:
    decided without git, so that a failing git is never taken for 'not a repository'."""
    d = os.path.realpath(src)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def gitignore_patterns(src):
    """The patterns of <src>/.gitignore (best effort, used only outside a git repository)."""
    try:
        lines = open(os.path.join(src, ".gitignore"), errors="replace").read().splitlines()
    except OSError:
        return []
    return [x.strip().rstrip("/") for x in lines if x.strip() and not x.strip().startswith(("#", "!"))]


def left_out(rel, patterns):
    """Why this file is not packed by default, or ''."""
    parts = rel.split("/")
    if any(x.startswith(".") for x in parts):
        return "hidden"
    if any(fnmatch.fnmatch(parts[-1], pat) for pat in SECRET_NAMES):
        return "a key or credential file"
    if any(fnmatch.fnmatch(rel, pat.lstrip("/")) or any(fnmatch.fnmatch(x, pat) for x in parts) for pat in patterns):
        return "matches .gitignore"
    return ""


RUNS_PREFLIGHT = re.compile(r"""^(?:exec\s+)?(?:(?:bash|sh|source|\.)\s+(?:-\S+\s+)*)?["']?[^\s"'#]*preflight\.sh(?:["'\s]|$)""")


def runs_preflight(text):
    """True when a line of this text RUNS preflight.sh: bash, sh, source or . with it, or its path called directly,
    at the start of a command (also after &&, ||, ; or |). A comment, a string in a program or an echo only names it."""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#"):
            continue
        for part in re.split(r"&&|\|\||;|\|", line):
            if RUNS_PREFLIGHT.match(part.strip()):
                return True
    return False


def names_preflight(src, spec):
    """(where preflight.sh is named, whether it is run there): an older smoke script (templates/job_smoke.sh of 0.7.16
    and before) runs it. Where: 'the spec's command', 'code/<file>', or None. A file that runs it wins over a mention."""
    command = spec.get("command", [])
    found = None
    if "preflight.sh" in json.dumps(command):
        if runs_preflight("\n".join(str(x) for x in command)) if isinstance(command, list) else False:
            return "the spec's command", True
        found = ("the spec's command", False)
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in (".git", "__pycache__")]
        for f in sorted(files):
            path = os.path.join(d, f)
            try:
                if f.endswith(".pyc") or os.path.getsize(path) > LIMIT:
                    continue
                with open(path, "rb") as fh:
                    data = fh.read()
            except OSError:   # a broken link: tar reports it
                continue
            if b"preflight.sh" in data:
                if runs_preflight(data.decode("utf-8", "replace")):
                    return os.path.relpath(path), True
                found = found or (os.path.relpath(path), False)
    return found or (None, False)


NEW_SMOKE = ("A shorter smoke template without the pre-flight now exists: cp tools/templates/job_smoke.sh code/ to switch "
             "(it shows the GPU, installs, prints the devices and runs two steps itself).")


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
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    args, include = [], []
    it = iter(sys.argv[1:])
    for x in it:
        if x == "--include":
            include.append(next(it, ""))
        elif x.startswith("--include="):
            include.append(x.split("=", 1)[1])
        else:
            args.append(x)
    if len(args) != 3 or not all(include):
        sys.exit(__doc__)
    src, spec_in, spec_out = args
    example = "the experiment-jobs skill's job-example.md, section 1"
    if not os.path.isdir(src):
        print("NOT WRITTEN: no folder %s here. It holds your job script (%s/job.sh) and your code: make it first\n"
              "  (mkdir -p %s, then %s), then run this command again." % (src, src, src, example))
        sys.exit(2)
    try:
        spec = json.load(open(spec_in))
        if not isinstance(spec, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as e:
        print("NOT WRITTEN: %s. Make it first:\n"
              "  cp tools/templates/spec.json %s\n  then edit its image and resources (%s), and run this command again."
              % ("no file %s here" % spec_in if not os.path.exists(spec_in) else "%s cannot be read as a JSON object (%s)" % (spec_in, e),
                 spec_in, example))
        sys.exit(2)

    def skip(ti):
        if any(p in (".git", "__pycache__") for p in ti.name.split("/")) or ti.name.endswith(".pyc"):
            return None
        ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = 0, 0, 0, "", ""   # the same code gives the same checksum
        return ti
    rels = []
    for d, dirs, files in os.walk(src):
        dirs[:] = sorted(x for x in dirs if x not in (".git", "__pycache__"))
        rels += [os.path.relpath(os.path.join(d, f), src).replace(os.sep, "/") for f in sorted(files) if not f.endswith(".pyc")]
    named = set()
    for x in include:
        rel = os.path.normpath(x).replace(os.sep, "/")
        if rel.startswith("../") or rel == ".." or os.path.isabs(x) or rel not in rels:
            print("NOT WRITTEN: --include %s: no such file in %s (give its path inside the code folder). NEXT: fix the path;"
                  " nothing was packed." % (x, src))
            sys.exit(2)
        named.add(rel)
    git, repo = ignored_by_git(src, rels)
    patterns = gitignore_patterns(src) if git is None else []
    packed, dropped = [], []
    for rel in rels:
        why = "" if rel in named else ("ignored by git" if git and rel in git else left_out(rel, patterns))
        (dropped if why else packed).append((rel, why))
    print("Packing %d file(s) from %s (the job's env is visible to your organisation):" % (len(packed), src))
    if repo:
        print("  The ignore rules applied are git's, of the repository at %s%s." % (
            repo, " (%s is a link to %s)" % (src, os.path.realpath(src)) if os.path.realpath(src) != os.path.abspath(src) else ""))
    if git is None:
        print("  %s is not in a git repository: git's ignore rules are not applied here (only the plain names and patterns of\n"
              "  its own .gitignore, roughly); hidden and key files are still left out. Read the list below." % src)
    for rel, _ in packed:
        print("  %8d  %s%s" % (os.path.getsize(os.path.join(src, rel)) if os.path.isfile(os.path.join(src, rel)) else 0, rel,
                                "   (--include)" if rel in named else ""))
    if dropped:
        print("Left out, not sent (%d): %s" % (len(dropped), "; ".join("%s (%s)" % d for d in dropped)))
        print("  To send one of them on purpose: --include <path>. Never send tokens or keys: they go in secretRefs.")
    if not packed:
        print("NOT WRITTEN: NEXT: name the files to send with --include <path>, or take %s out of .gitignore: no file of it\n"
              "  would be packed (every one is left out, above), and a job with an empty bundle has no code." % src)
        sys.exit(2)
    # A project begun with the older tools: its smoke script runs preflight.sh, which this version no longer ships. The
    # leftover tools/preflight.sh is added as before, so that such a project keeps working; with none anywhere, nothing
    # is written, before any job is paid for.
    named, runs = names_preflight(src, spec)
    preflight = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preflight.sh")
    add_preflight = bool(named) and not os.path.exists(os.path.join(src, "preflight.sh"))
    if add_preflight and not os.path.isfile(preflight) and not runs:   # only named (a comment, a string): advice
        print("%s names preflight.sh, which this version no longer has (nothing runs it there, so nothing is held). %s" % (named, NEW_SMOKE))
        add_preflight = False
    if add_preflight and not os.path.isfile(preflight):
        print("NOT WRITTEN: %s runs preflight.sh, and there is none in %s or next to this tool: the smoke job would fail at\n"
              "  once. NEXT: %s" % (named, src, NEW_SMOKE))
        sys.exit(2)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as t:
        for rel, _ in packed:
            t.add(os.path.join(src, rel), arcname="./" + rel, filter=skip, recursive=False)
        checker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "collect_results.py")
        if os.path.exists(os.path.join(src, "manifest.json")) and not os.path.exists(os.path.join(src, "collect_results.py")) \
                and os.path.exists(checker):
            t.add(checker, arcname="./collect_results.py", filter=skip)
            print("manifest.json found: added collect_results.py to the bundle (the job checks its own output against it)")
        if add_preflight:
            t.add(preflight, arcname="./preflight.sh", filter=skip)
            print("%s names preflight.sh: added %s to the bundle (the job runs it as $WORK/code/preflight.sh)"
                  % (named, os.path.relpath(preflight)))
            print(NEW_SMOKE)
    raw = buf.getvalue()
    b64 = base64.b64encode(raw).decode()
    if len(b64) > LIMIT:
        sys.exit("NOT WRITTEN: the bundle is %d characters of base64 (limit %d). Leave out data, weights and logs." % (len(b64), LIMIT))
    env = [e for e in spec.get("env", []) if not e["name"].startswith("BUNDLE_")]
    env += [{"name": "BUNDLE_%d" % i, "value": b64[o:o + CHUNK]} for i, o in enumerate(range(0, len(b64), CHUNK))]
    env += [{"name": "BUNDLE_SHA256", "value": hashlib.sha256(raw).hexdigest()},
            {"name": "BUNDLE_UNPACK_PY", "value": UNPACK}]
    spec["env"] = env
    json.dump(spec, open(spec_out, "w"), indent=1)
    print("Wrote %s: %d bytes tar.gz, %d chunk(s), sha256 %s" % (
        spec_out, len(raw), (len(b64) + CHUNK - 1) // CHUNK, hashlib.sha256(raw).hexdigest()[:12]))


if __name__ == "__main__":
    main()
