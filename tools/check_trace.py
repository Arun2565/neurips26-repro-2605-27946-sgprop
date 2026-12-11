#!/usr/bin/env python3
"""check_trace.py: a script of the hf-repro-helper skill. It runs on this machine; it reads your files and calls no service.
It checks what you are about to publish for personal data, secrets, private text and broken trace files.

Usage (from the project root):
  python3 tools/check_trace.py                  # checks trace/ logs/ .jobs/ jobs.tsv results/ README.md
  python3 tools/check_trace.py trace/ notes/session.jsonl.gz
  python3 tools/check_trace.py --history        # advice only: also every earlier version of those paths in git history
  python3 tools/check_trace.py --staged         # what `git commit` would add: used by the pre-commit hook
  python3 tools/check_trace.py --me <your user's own address: ask them> --allow author@example.org --allow @example.net
  python3 tools/check_trace.py --history --private private/   # also: no line of a private file in what you publish

When nothing is found in a check that covers trace/ it ends with one NEXT: line, the hand-in's remaining commands in order (commit, make_handin.py,
final_checks.py); none of them publishes.
To check a whole hand-in, run tools/make_handin.py and tools/final_checks.py: they run this scan over every file of
the hand-in commit. That commit has no history, so --history is a look at your working repository, not a gate:
publishing from the branch handin makes it unnecessary.
It opens compressed files (.gz, .bz2, .xz, .zip, .tar, .tgz) and looks inside JSON that is nested in strings.
For each kind of defect in a file it prints one line that starts with PROBLEM:
  raw-export    an unfiltered `lor session inspect` export (set-up records, tool definitions, all IDs)
  unparsable    a line of a .jsonl file that is not valid JSON (a redaction that edited the text broke it)
  email         an e-mail address that is not yours and not allowed (see below)
  identity      a value after owner_label, owner_user_id, creator_user_id, user_id, org_id, session_id or task_id
  user-id       an account ID such as user_... or org_...
  secret        a token or key shape, or a long value after token=, secret=, password= or api_key=
  home-path     a personal folder such as /home/<name>/ or /Users/<name>/
  stale-trace   the trace ends before the last job in jobs.tsv: export it again
  undisclosed   decisions.md says "none" or is empty, but the trace holds messages from your user after the brief
  unrecognised trace format   a file under trace/ that is not a filtered trace as tools/export_trace.py writes it
                (JSON lines with the fields kind and time), not MANIFEST.json and not a plain .md or .txt note; or
                one that cannot be read as text. No file under trace/ passes because its format is unknown: every
                one is also scanned as text for the kinds above.
  unchecked     a file under trace/ that could not be opened, or is larger than 50 MB
  private-text  a line of a private file (--private, below) appears in the file
  session-id    the identifier of a session, written bare in a file (a README, a log): this session's own
                ($LOR_SESSION_ID when the check runs) or one that the exported trace showed to be a session's (this
                one, a sub-session, a parent, another person's; trace/MANIFEST.json holds salted hashes of them,
                never the identifiers; every version of that file in the history reachable from HEAD is used). Other identifiers of the same shape (a job, a dataset revision) are not
                findings. Without the variable and without an export, nothing is looked for. Fix: remove it.
  secret-inventory   a listing of secret names, in any file and in the model's own text: an array named secrets of
                objects with a secret_id or a name key (raw, pretty-printed, as a Python value, or escaped inside a
                string); an object with a secret_id key; a table whose header row holds the column SECRET_ID (in
                capitals, or between | marks). Not found: a bare list of names, or a table without that column.
                Fix: a trace, by exporting it again; another file, by deleting it or those lines. Nothing allows it.
It also opens code bundles inside saved job specs (the BUNDLE_<n> values that tools/bundle_code.py writes).
It never prints what it found, only a masked form, so its own output is safe to keep in a trace.
Fix a trace by exporting it again with tools/export_trace.py, not by editing the file.

E-mail addresses that are not a problem:
  - your own: --me <address> (repeatable); without --me, the address in `git config user.email`;
  - addresses that belong in the hand-in (the paper's authors in a citation, a licence header in copied code),
    one by one: --allow <address or @domain>, or a line in the file .final-checks-allow:
        <address or @domain>  # reason
    Every allowed entry is listed in the output with its reason, so each exception is a recorded decision;
  - addresses on reserved test domains (example.com, example.org, example.net, and names ending .test, .invalid
    or .example) and noreply addresses: ignored, with one line that gives the count;
  - but an address at users.noreply.github.com carries an account name, so it is reported like any other
    address unless it is yours: given with --me, or its account name equals `git config user.name` or the part
    before the @ of your own address.
No line of .final-checks-allow for a path or a folder allows a finding. These lines each name one thing, with a reason:
    <address>  # reason                     one address that belongs in the hand-in (a cited author's). @<domain>
                                            (a real domain, with a dot) allows every address of that institution
                                            and of its sub-domains: for one citation, name the address.
    home-path: <one whole path>  # reason   a path under /home/<account>/ or /Users/<account>/ that is not a
                                            person's: that path, letter for letter and whole, and no other (not what
                                            lies below it, not a longer name).
    home-tree: /home/<account>/<directory>  # what it is and where it comes from
                                            a directory tree that is not a person's (the build tree of a public
                                            software image): every path below that directory, and nothing else; not
                                            the directory of another account. This line is a scope, not one value:
                                            the output prints how many distinct paths it allowed.
                                            Neither line may name an account's own folder (/home/<account>), whether
                                            or not it exists on this machine, a path under your own home folder
                                            here, a path with a . or .. component, or a pattern; and no path that
                                            holds a . or .. component is ever allowed by a line. A quoted path is
                                            read whole, spaces included.
    identity-field: <file or folder/>: <field>  # reason
                                            a field of a public dataset that is named like a user identifier
                                            (user_id, say) and holds the dataset's own values, in that file or
                                            under that folder only. The field is the whole key as it is written
                                            (roster.user_id is not user_id). It clears identity findings that are
                                            the value of that field there (as "field": "value", field=value or
                                            field: value), nothing else and no other kind.
    trace/<file>  # what it is              one file under trace/ that the export did not write and that is meant
                                            to be published, named letter for letter; it settles "unrecognised trace
                                            format" for that file, and the file is scanned.
Every line in force is printed with its reason and how often it was used; a line that nothing needed is printed as
not used.
Outside trace/, binary files and files above 50 MB are skipped, with a line that says so.

--private FOLDER (repeatable; also every line of the file .final-checks-private, one folder per line, # starts a
comment) names a folder of files that must not be published: test items you were given in confidence, held-out
answers, a private fixture. Every line of 40 characters or more of every text file under it is compared with every
checked file (the trace, logs, README, results, and with --history their earlier versions), also inside JSON
strings and compressed files. A checked file that holds such a line is a PROBLEM of the kind private-text; the
line is shown masked. Lines of fewer than 8 different characters (rulers, blank padding) are not compared. Removing
the folder is not enough: a command that printed a private file put its text into your trace. Fix: export the
trace again with  python3 tools/export_trace.py --redact '<the text>'  or leave out the event, and for a log or a
result file remove the lines; for git history see submission-details.md, "If personal data was committed".
A folder that does not exist is exit 2: a check must not pass empty.

In a partial or shallow clone, --history reads what a push carries only if git may download the file versions that
are not in this copy: it does so by default. With --no-fetch nothing is downloaded, and what was not read is a
PROBLEM (history not read), with the command that gets it; a shallow clone is that PROBLEM in either case.

--staged checks the staged version of every file a commit would add or change, for everything above, with the
same allowances (--me, --allow, .final-checks-allow, --private): what is committed stays in git history. It exits
10 if the commit must be refused, else 0.
Exit codes: 0 no problem; 1 at least one PROBLEM; 2 nothing to check; 10 (--staged only) refuse the commit.
"""
import argparse
import base64
import binascii
import bz2
import gzip
import hashlib
import io
import json
import lzma
import os
import re
import shlex
import subprocess
import sys
import tarfile
import zipfile

# git never stops to ask for a password in these tools. With --no-fetch (no_fetch(), below) their git calls also
# never download: in a partial clone a file version that is not in this copy is then reported as not read.
# GIT_ENV_BEFORE keeps the caller's values, for the one place that runs the user's own command.
GIT_ENV_BEFORE = {k: os.environ.get(k) for k in ("GIT_NO_LAZY_FETCH", "GIT_TERMINAL_PROMPT")}
os.environ.update(GIT_TERMINAL_PROMPT="0")


def no_fetch():
    """From here on no git call of these tools downloads anything (the option --no-fetch)."""
    os.environ["GIT_NO_LAZY_FETCH"] = "1"


DEFAULT_PATHS = ["trace", "logs", ".jobs", "jobs.tsv", "results", "README.md"]
Q = r'\\*"?'  # an optional quote, however many times it was escaped
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
# The address starts where its run of characters starts (the look-behind): without it a long run of one character
# is tried from every position, and a line of some megabytes takes hours. The matches are the same.
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
EMAIL_OK = re.compile(r"noreply|no-reply|^git@", re.I)
ACCOUNT_NOREPLY = re.compile(r"^(?:\d+\+)?([^@+]+)@users\.noreply\.github\.com$", re.I)  # it names an account
RESERVED = re.compile(r"@(?:[a-z0-9-]+\.)*(?:example\.(?:com|org|net)|test|invalid|example)$", re.I)  # RFC 2606 and RFC 6761
ALLOW_FILE = ".final-checks-allow"
MAX_BYTES = 50 * 1024 * 1024
REFUSE = 10  # exit code of --staged when the commit must be refused
HOME_HINT = ("  A folder under /home/<account>/ that is not a person's (the build tree of a public software image, say): open the file at "
             "the line given, copy the path, and write a line in %s:  home-path: <that one whole path>  # reason   or, for a whole "
             "directory tree of such paths:  home-tree: /home/<account>/<directory>  # what it is and where it comes from   (never "
             "an account's own folder). Otherwise fix the file, or take it out of the hand-in." % ALLOW_FILE)
USER_ID = re.compile(r"\b(?:user|usr|org|acct|account)_[0-9A-Za-z]{16,}\b")
IDENT_KEYS = ("owner_label|owner_user_id|owner_email|creator_user_id|created_by|user_id|user_email|org_id|"
              "organization_id|from_session_id|session_id|task_id|sandbox_id")
IDENTITY = re.compile(r"\b(%s)(%s\s*[:=]\s*%s)([^\"'\\,\s}<>()\[\]]{3,})" % (IDENT_KEYS, Q, Q))
NAME_KEYS = {"owner_label", "owner_email", "created_by", "user_email"}  # any value counts; other keys need a digit
SESSION_FLAG = re.compile(r"(--(?:[a-z]+-)*(?:session|task|sandbox|user)-id[= ]+%s)([^\"\\\s<>]{8,})" % Q)
TOKEN = re.compile(r"\bhf_[A-Za-z0-9]{30,}|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}"
                   r"|\bsk-[A-Za-z0-9_-]{32,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abposr]-[A-Za-z0-9-]{10,}"
                   r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bBearer\s+[A-Za-z0-9._~+/-]{24,}")
# A private key's whole block, to its END line (or to the end of the text when it is cut off): what the exporter removes.
KEY_BLOCK = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----|.*\Z)", re.S)
SECRET_KV = re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd)%s\s*[:=]\s*%s)([A-Za-z0-9_+/.-]{20,})" % (Q, Q))
HOME = re.compile(r"(/home/|/Users/)([A-Za-z_][A-Za-z0-9_.-]*)(?=/|\b)")
HOME_OK = {"user", "ubuntu", "runner", "jovyan", "app", "work", "shared", "linuxbrew"}
RAW_NAMES = ("agent_spec", "tool_definitions", "provider_metadata_json", "system_prompt")  # keys of an unfiltered export
RAW_KEY = re.compile(r'(?<!\\)\\*"(%s)\\*"\s*:' % "|".join(RAW_NAMES))  # as a JSON key, not as a word in code or prose
SKIP_IDENT = {"null", "none", "true", "false"}




_Q, _GAP = r"""\\*["']""", r"(?:\s|\\+[nrt])*"   # a quote, escaped any number of times; white space, also as an escaped \n
_Q0 = r"(?<!\\)" + _Q   # at the start of a pattern: the run of backslashes is taken from its first one, not tried from each
SECRETS_ARRAY = re.compile(_Q0 + "secrets" + _Q + _GAP + ":" + _GAP + r"\[")  # an array named secrets: read whole, below
SECRET_KEY = re.compile(_Q + "(?:secret_id|name)" + _Q + _GAP + ":")
INVENTORY = re.compile(
    _Q0 + "secret_id" + _Q + _GAP + ":" + _GAP + _Q                                                                     # one entry
    + r"|(?m:^[ \t|]*(?:[A-Z_]+[ \t|]+)*SECRET[_ ]ID(?:[ \t|]+[A-Z_]+)*[ \t|]*$)"                                      # a table's header
    + r"|(?im:^[ \t]*\|.*\bsecret_id\b.*\|[ \t]*$)")
INVENTORY_SHOWN = ("a listing of secret names, not shown. In a trace: export it again with this version of tools/export_trace.py. "
                   "In another file: delete the file or those lines. No line in decisions.md or .final-checks-allow clears it")


def inventory_hits(text):
    """Where a listing of secret names starts in text: the offsets of an array named secrets whose objects have a
    secret_id or name key, of an object with a secret_id key, and of a table header with the column SECRET_ID."""
    if "ecret" not in text and "ECRET" not in text:
        return []
    hits = [m.start() for m in INVENTORY.finditer(text)]
    hits += [m.start() for m in SECRETS_ARRAY.finditer(text) if names_secrets(text, m.end() - 1)]
    return sorted(set(hits))


def names_secrets(text, at):
    """Whether the array that starts at text[at] ("[") holds an object with a secret_id or name key. Parsed as JSON
    when it is JSON; otherwise (escaped inside a string, or cut off) its text up to the matching bracket, or to the
    end, is searched for such a key inside an object: however long the objects before it are."""
    try:
        value = json.JSONDecoder().raw_decode(text, at)[0]
        return any(isinstance(x, dict) and ("secret_id" in x or "name" in x) for x in value)
    except ValueError:
        pass
    depth, end = 0, len(text)
    for i in range(at, len(text)):
        depth += {"[": 1, "]": -1}.get(text[i], 0)
        if depth == 0:
            end = i + 1
            break
    part = text[at:end]
    return "{" in part and bool(SECRET_KEY.search(part))


class Sessions:
    """The session identifiers that must not be published: this session's own, from the environment, and those an
    export saw, as salted hashes in trace/MANIFEST.json: the present file and every version of it in the commits
    reachable from HEAD (an export that replaced an earlier one does not make what the earlier one knew safe)."""

    def __init__(self, manifest="trace/MANIFEST.json"):
        own = os.environ.get("LOR_SESSION_ID", "").strip().lower()
        self.own, self.sets, self.memo = ({own} if UUID.fullmatch(own) else set()), [], {}
        try:
            self.add(open(manifest, "rb").read())
        except OSError:
            pass
        self.failed = ""  # why the earlier versions of the manifest could not be read: a PROBLEM of the scan
        repo = subprocess.run(["git", "rev-parse", "--git-dir"], capture_output=True).returncode == 0
        born = repo and subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], capture_output=True).returncode == 0
        if not born:  # no repository, or one with no commit yet: there is no history to read
            return
        try:
            p = subprocess.run(["git", "rev-list", "HEAD", "--objects", "--missing=allow-promisor", "--full-history", "--", manifest], capture_output=True, text=True)
            if p.returncode != 0:
                raise OSError("git rev-list failed (exit %d): %s" % (p.returncode, p.stderr.strip()[:200]))
            for sha in dict.fromkeys(x.split(" ")[0] for x in p.stdout.splitlines() if x.endswith(" " + manifest)):
                b = subprocess.run(["git", "cat-file", "blob", sha], capture_output=True)
                if b.returncode != 0:
                    raise OSError("git cat-file failed for an earlier %s (exit %d)" % (manifest, b.returncode))
                self.add(b.stdout)
        except OSError as e:
            self.failed = str(e)

    def add(self, raw):
        """Take the (salt, hashes) of one version of the manifest."""
        try:
            got = json.loads(raw).get("session_hashes") or {}
            pair = (str(got.get("salt", "")), frozenset(got.get("hashes") or []))
        except (ValueError, AttributeError, TypeError):
            return
        if pair[1] and pair not in self.sets:
            self.sets.append(pair)

    def __bool__(self):
        return bool(self.own or self.sets)

    def has(self, uuid):
        u = uuid.lower()
        if u not in self.memo:
            self.memo[u] = u in self.own or any(session_hash(salt, u) in hashes for salt, hashes in self.sets)
        return self.memo[u]


def file_sha256(path):
    """The sha256 of a file's bytes, or '' when it cannot be read."""
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def session_hash(salt, uuid):
    return hashlib.sha256((salt + uuid.lower()).encode()).hexdigest()[:20]


def mask(s):
    """A form that shows the shape of a match without the match."""
    if "@" in s:
        return "%s...@...%s" % (s[:1], s[s.rfind("."):])
    return "%s...(%d characters)" % (s[:max(1, min(4, len(s) // 4))], len(s))


PRIVATE_FILE = ".final-checks-private"
PRIVATE_MIN = 40      # a private line shorter than this is not compared
COPY_MIN = 64         # a private file smaller than this (bytes) is not compared as a whole
NUMBERED = re.compile(r"^\s*\d+\s*[|:\t]\s?")  # the line number that a file viewer puts before a line


class Private:
    """The lines of the files under the private folders, for the kind private-text."""

    def __init__(self, folders=(), list_file=None):
        self.lines, self.heads, self.files, self.folders = {}, {}, 0, []
        self.unread, self.binary = [], 0  # private files that could not be read (a PROBLEM: the set was not all compared); binary files
        self.digests, self.roots = {}, []  # sha256 of every private file -> its path; the private folders inside the project, as project paths
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.getcwd()
        folders = list(folders)
        if list_file and os.path.isfile(list_file):
            folders += [x.split("#")[0].strip() for x in open(list_file, errors="replace") if x.split("#")[0].strip()]
        for folder in dict.fromkeys(folders):
            if not os.path.isdir(folder):
                sys.stderr.write("check_trace: --private %s: no such folder. Give the folder that holds the private files "
                                 "(nothing was checked)\n" % folder)
                sys.exit(2)
            self.folders.append(folder)
            rel = os.path.relpath(os.path.realpath(folder), os.path.realpath(top)).replace(os.sep, "/")
            if rel != ".." and not rel.startswith("../"):
                self.roots.append("" if rel == "." else rel)
            for root, dirs, names in os.walk(folder):
                dirs[:] = [d for d in dirs if d != ".git"]
                for f in sorted(names):
                    path = os.path.join(root, f)
                    try:  # line by line, whatever the size: a large private file is compared too
                        with open(path, "rb") as fh:
                            digest = hashlib.sha256()
                            for chunk in iter(lambda: fh.read(1 << 20), b""):
                                digest.update(chunk)
                            if fh.tell() >= COPY_MIN:  # an empty or tiny file (an empty __init__.py) is not evidence of a copy
                                self.digests.setdefault(digest.hexdigest(), path)
                            fh.seek(0)
                            if b"\0" in fh.read(8192):
                                self.binary += 1  # not text: no line of it can be compared
                                continue
                            fh.seek(0)
                            for n, raw in enumerate(fh, 1):
                                line = raw.decode("utf-8", "replace").strip()
                                if len(line) >= PRIVATE_MIN and len(set(line)) >= 8:
                                    self.lines.setdefault(line, "%s line %d" % (path, n))
                    except OSError as e:
                        self.unread.append("%s (%s)" % (path, e.strerror or type(e).__name__))
                        continue
                    self.files += 1
        for line in self.lines:
            self.heads.setdefault(line[:PRIVATE_MIN], []).append(line)

    def file_problem(self, path, raw):
        """Why a file of the hand-in is private as a whole, or '': its path is under a private folder, or its bytes are
        a copy of a private file. Independent of its lines."""
        for root in self.roots:
            if root == "" or path == root or path.startswith(root + "/"):
                return ("it is under the private folder %s/: take it out of the hand-in (git rm --cached %s keeps your file), or, if it "
                    "is public, take the folder out of the private list" % (root or ".", path))
        if raw is not None and hashlib.sha256(raw).hexdigest() in self.digests:
            return ("it is a copy of a file in the private folders: if it must stay private, take it out of the hand-in (git rm "
                    "--cached %s keeps your file); if it is public, the copy in the private folder is the one to move out of it" % path)
        return ""

    def find(self, text):
        """The private lines that appear in text (a decoded string, possibly of several lines): [(line, source)]."""
        out = []
        for part in text.splitlines():
            if len(part) < PRIVATE_MIN:
                continue
            whole = part.strip()
            for cand in (whole, NUMBERED.sub("", whole)):
                if cand in self.lines:
                    out.append((cand, self.lines[cand]))
                    break
            else:
                for m in re.finditer(r"[^\s\"']+", part):   # a private line inside a longer line starts at a word
                    for line in self.heads.get(part[m.start():m.start() + PRIVATE_MIN], ()):
                        if part.startswith(line, m.start()):
                            out.append((line, self.lines[line]))
        return out

    def note(self):
        return "private: %d line(s) of %d file(s) under %s compared with every checked file%s%s" % (
            len(self.lines), self.files, ", ".join(self.folders),
            "" if self.lines else " (no line of %d characters or more: nothing to compare)" % PRIVATE_MIN,
            "; %d binary file(s) not compared (no text lines)" % self.binary if self.binary else "")

    def problem(self):
        """The PROBLEM text when some private files could not be read, or ''."""
        if not self.unread:
            return ""
        return ("private: %d file(s) under the private folders could not be read, so the private set was not fully compared: %s. "
                "Make them readable, or take them out of the private folders, and run this again"
                % (len(self.unread), "; ".join(self.unread[:5]) + (" ..." if len(self.unread) > 5 else "")))


# Exact placeholder forms only: your_password_here, YOUR_API_KEY, <your-token>, changeme, xxxxxxxx, ***, example ...
PLACEHOLDER = re.compile(r"(?i)(?:your[a-z_-]*|<[^<>]*>|x{4,}|\*{3,}|changeme|change[_-]me|placeholder|redacted|example|dummy)")


def mixed_secret(v):
    """The rule of the earlier releases, unchanged: a value of letters and digits mixed that is not a path."""
    return bool(re.search(r"[0-9]", v) and re.search(r"[A-Za-z]", v) and not v.startswith(("/", ".")))


def letters_secret(v):
    """A possible secret, for a person to read (an open check, never a PROBLEM): letters alone after a key named like a
    secret (a passphrase), when it is not code or a name ('.', '_', '/', all capitals) and not a placeholder form."""
    return bool(re.fullmatch(r"[A-Za-z-]+", v)) and not v.isupper() and not PLACEHOLDER.fullmatch(v)


def findings(text):
    """All defects in one piece of text, as (kind, masked form) and, for an e-mail address, the address."""
    out = []
    for m in TOKEN.finditer(text):
        out.append(("secret", mask(m.group(0))))
    for m in SECRET_KV.finditer(text):
        if mixed_secret(m.group(2)):
            out.append(("secret", mask(m.group(2))))
        elif letters_secret(m.group(2)):
            out.append(("possible-secret", "letters only"))
    for m in EMAIL.finditer(text):
        if m.start() and text[m.start() - 1] == "\\" and re.match(r"[nrt]@", m.group(0)):
            continue  # an escaped line break before "@name.attr" (a decorator in quoted code), not an address
        if not EMAIL_OK.search(m.group(0)) or ACCOUNT_NOREPLY.match(m.group(0)):
            out.append(("email", mask(m.group(0)), m.group(0)))
    for m in USER_ID.finditer(text):
        out.append(("user-id", mask(m.group(0))))
    for rx in (IDENTITY, SESSION_FLAG):
        for m in rx.finditer(text):
            v = m.group(m.lastindex)
            if m.group(1) not in NAME_KEYS and not re.search(r"[0-9]", v):
                continue  # code such as user_id=batch.user, not an ID
            if v.lower() not in SKIP_IDENT and v[:1] not in "$[{(*" and "redact" not in v.lower():
                key = re.search(r"[A-Za-z0-9_.-]*$", text[:m.start(1)]).group(0) + m.group(1) if rx is IDENTITY else ""
                if rx is IDENTITY and getattr(text, "key", None) is not None and m.start(m.lastindex) == text.at:
                    key = text.key  # hf-repro-helper 0.7.5: a decoded JSON pair is named by its whole key, as written
                out.append(("identity", mask(v), key))  # with the whole key that names the value, as it is written
    for m in HOME.finditer(text):
        if m.group(2) not in HOME_OK:
            quote = text[m.start() - 1] if m.start() and text[m.start() - 1] in "\"'`" else ""  # a quoted path ends at its closing quote
            if getattr(text, "at", None) == m.start():  # hf-repro-helper 0.7.5: a decoded JSON value that is a path is the whole path
                out.append(("home-path", m.group(1) + mask(m.group(2)), '"%s"' % text[m.start():].replace('"', "'")))
                continue
            out.append(("home-path", m.group(1) + mask(m.group(2)), quote + text[m.start():m.start() + 600]))
    return out


def json_keys(obj, depth=0):
    """Every key of a JSON value, also inside strings that are JSON themselves (not inside other text)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from json_keys(v, depth)
    elif isinstance(obj, list):
        for v in obj:
            yield from json_keys(v, depth)
    elif isinstance(obj, str) and depth < 4:
        t = obj.strip()
        if t[:1] in "{[" and t[-1:] in "}]":
            try:
                yield from json_keys(json.loads(t), depth + 1)
            except ValueError:
                pass


class Leaf(str):
    """A decoded JSON text with where it came from (hf-repro-helper 0.7.5): key, the whole key of a "key=value" pair
    (else None); at, where the decoded value starts in the text (a whole string value: 0)."""
    def __new__(cls, text, key=None, at=None):
        leaf = str.__new__(cls, text)
        leaf.key, leaf.at = key, at
        return leaf


def leaves(obj, depth=0):
    """The decoded text of a JSON value: every string, every key, and "key=value" for each key with a plain value
    (so that a value is still seen next to its key). A string that holds JSON itself is decoded too, and then only
    its decoded content is given: in the encoded form, a line break before a decorator (backslash, n, then
    an at-sign and name.attr) reads like an e-mail address."""
    if isinstance(obj, str):
        s = obj.strip()
        if depth < 4 and s[:1] in "{[" and s[-1:] in "}]":
            try:
                yield from leaves(json.loads(s), depth + 1)
                return
            except ValueError:
                pass
        yield Leaf(obj, at=0)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            if isinstance(v, (str, int, float)) and not isinstance(v, bool) and len(str(v)) < 4096:
                yield Leaf("%s=%s" % (k, v), key=str(k), at=len(str(k)) + 1)
            yield from leaves(v, depth)
    elif isinstance(obj, list):
        for v in obj:
            yield from leaves(v, depth)


def bundles(obj):
    """Code bundles inside a parsed JSON value: the joined BUNDLE_0, BUNDLE_1, ... values of an env list, decoded."""
    if isinstance(obj, list):
        parts = {}
        for e in obj:
            m = re.fullmatch(r"BUNDLE_(\d+)", str(e.get("name"))) if isinstance(e, dict) else None
            if m and isinstance(e.get("value"), str):
                parts[int(m.group(1))] = e["value"]
        if parts:
            try:
                yield base64.b64decode("".join(parts[i] for i in sorted(parts)))
            except (binascii.Error, ValueError):
                pass
        for e in obj:
            yield from bundles(e)
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from bundles(v)


def unpack(name, raw, depth=0):
    """Yield (name, text, problem) for a file and, if it is compressed or an archive, for what it holds. problem is
    None, "binary" (no text), "undecodable" (text with replacement characters) or "cannot open (...)"."""
    if depth > 3:
        yield name, "", "cannot open (nested too deep)"
        return
    try:
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        elif raw[:3] == b"BZh":
            raw = bz2.decompress(raw)
        elif raw[:6] == b"\xfd7zXZ\x00":
            raw = lzma.decompress(raw)
        if raw[:4] == b"PK\x03\x04":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                for m in z.namelist():
                    if not m.endswith("/"):
                        yield from unpack(name + "!" + m, z.read(m), depth + 1)
            return
        if raw[257:262] == b"ustar":
            with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                for m in t.getmembers():
                    if m.isfile():
                        yield from unpack(name + "!" + m.name, t.extractfile(m).read(), depth + 1)
            return
    except (OSError, EOFError, ValueError, zipfile.BadZipFile, tarfile.TarError, lzma.LZMAError) as e:
        yield name, "", "cannot open (%s)" % type(e).__name__
        return
    if b"\x00" in raw[:4096]:
        yield name, "", "binary"
        return
    try:
        yield name, raw.decode("utf-8"), None
    except UnicodeDecodeError:
        yield name, raw.decode("utf-8", errors="replace"), "undecodable"


def reserved(address):
    """True for an address on a reserved test domain: example.com/.org/.net, or a name ending .test, .invalid, .example."""
    return bool(RESERVED.search(address))


def email_ok(address):
    """True for an address that is not personal data: noreply (unless it names an account), git@, or a reserved test domain."""
    return bool(EMAIL_OK.search(address)) and not ACCOUNT_NOREPLY.match(address) or reserved(address)


NOT_KNOWN = ("not known", "not-known", "unknown")
RESERVED_MAIL = re.compile(r"@(?:[\w-]+\.)*(?:example\.(?:com|org|net)|[\w-]+\.(?:test|invalid|example|localhost))$|@(?:test|invalid|example|localhost)$", re.I)
PLACEHOLDER_LOCAL = {"user", "participant", "me", "you", "name", "someone", "somebody", "test", "anonymous", "author", "agent",
                     "your.name", "yourname", "your_name", "firstname.lastname", "first.last", "email", "address", "placeholder"}


def me_not_known(x, source="--me"):
    """Why a value given as your user's own address cannot be taken as one ('' when it can): the explicit not known,
    or a value that looks made up for the occasion (a reserved test domain, a placeholder name)."""
    v = x.strip()
    if v.lower() in NOT_KNOWN:
        return ("%s not known: your user's own address was not given, so the scan cannot tell it from other people's. Ask your user "
                "for it" % source)
    local = v.split("@")[0].lower()
    why = "a domain reserved for examples and tests" if RESERVED_MAIL.search(v) else \
        "a placeholder name, not a person's" if local in PLACEHOLDER_LOCAL else ""
    return ("the value of %s looks made up (%s): read as not known. Ask your user for their own address or handle; never make "
            "one up" % (source, why)) if why else ""


class Allow:
    """The e-mail addresses, domains and paths that are not a problem, each with where it was allowed and why."""

    def __init__(self, me=(), allow=(), allow_file=None, git_email=False):
        self.entries = {}  # entry, lower case -> [where it came from, reason, times used]
        self.accounts = set()  # your own account names, lower case: an account's noreply address with one of them is yours
        self.files, self.refused = {}, []  # trace/<file> lines, as written: path -> [source, reason, times used]; lines that are not used, as printed
        self.me_open = []  # why your user's own address is not known: the identity check stays open
        for x in me:
            why = me_not_known(x)
            if why:
                self.me_open.append(why)
                continue
            self.add(x, "--me", "your own address")
            self.account(x)
        if git_email and not me:
            p = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True)
            why = me_not_known(p.stdout, "git config user.email") if p.stdout.strip() else ""
            if why:
                self.me_open.append(why)
            elif p.stdout.strip():
                self.add(p.stdout.strip(), "git config user.email", "your own address")
                self.account(p.stdout.strip())
        if git_email:
            p = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True)
            self.accounts |= {p.stdout.strip().lower(), "".join(p.stdout.split()).lower()} - {""}
        for x in allow:
            self.add(x, "--allow", "")
        self.own_noreply = 0
        self.homes, self.trees = {}, {}  # home-path: and home-tree: lines: path -> [source, reason, places, the distinct paths allowed]
        self.fields = {}       # exact field names of a public dataset whose values are not people's identifiers: name -> [source, reason, times used]
        self.not_secrets = {}  # not-a-secret: <file>  # reason : the possible secrets (letters only) of that file were read: path -> [source, reason, uses]
        self.includes = []     # the data rule's lines (tools/make_handin.py), listed so that every allowance is seen: (path, source, reason)
        self.show_includes = True
        self.file = allow_file
        if allow_file and os.path.exists(allow_file):
            for line in open(allow_file, errors="replace"):
                entry, _, reason = line.partition("#")
                if entry.strip().startswith(("home-path:", "home-tree:")):
                    self.add_home(entry.split(":", 1)[1].strip(), allow_file, reason.strip(), tree=entry.strip().startswith("home-tree:"))
                elif entry.strip().startswith("identity-field:"):
                    self.add_field(entry.split(":", 1)[1].strip(), allow_file, reason.strip())
                elif entry.strip().startswith("not-a-secret:"):
                    self.not_secrets[entry.split(":", 1)[1].strip()] = [allow_file, reason.strip(), 0] if reason.strip() else None
                    if not reason.strip():
                        self.refused.append("not used: %s in %s: it has no reason after #" % (entry.strip(), allow_file))
                elif entry.strip().startswith("handin-include:"):
                    self.includes.append((entry.split(":", 1)[1].strip(), allow_file, reason.strip()))
                elif entry.strip() and not entry.strip().startswith(("handin-include:", "data-folder:")):  # a line of the hand-in's data rule: not for this scan
                    self.add(entry.strip(), allow_file, reason.strip() or "NO REASON GIVEN")

    def add_home(self, value, source, reason, tree=False):
        """home-path: <one whole path, as it appears in the files>  # reason : that path and no other.
        home-tree: /home/<account>/<at least one further directory>  # what it is and where it comes from : the paths
        below that directory (a public image's build tree, say). Neither may be an account's own folder, here or anywhere."""
        kind, value = ("home-tree" if tree else "home-path"), value.strip().strip("\"'").rstrip("/")
        m = HOME.match(value)
        own = os.path.expanduser("~").rstrip("/")
        why = ("it has no reason after #" if not reason else
               "a pattern is not a path: name the path as it appears in the files" if re.search(r"[*?\[\]{}]", value) else
               "a path with a . or .. component is not allowed: write the path without them" if any(c in (".", "..") for c in value.split("/")) else
               "too broad: it must name a path below /home/<account>/ or /Users/<account>/ with at least one further directory; an "
               "account's own folder is never allowed, whether or not it exists on this machine"
               if not m or m.group(2) in HOME_OK or len(value) <= len(m.group(0)) + 1 or value[len(m.group(0))] != "/" else
               "it lies under your own home folder on this machine: a path of your own account is not allowed"
               if HOME.match(own) and (value + "/").startswith(own + "/") else "")
        if why:
            self.refused.append("not used: %s: %s (%s): %s" % (kind, value, source, why))
        else:
            (self.trees if tree else self.homes)[value] = [source, reason, 0, set()]

    def add_field(self, entry, source, reason):
        """identity-field: <file or folder/>: <field>  # reason : in that file, or under that folder, the values of that
        field (the whole key as it is written) are a public dataset's own, not people's identifiers."""
        scope, sep, name = entry.rpartition(": ")
        scope, name, known = scope.strip(), name.strip(), IDENT_KEYS.split("|")
        why = ("the line is now scoped to a file or a folder:  identity-field: <file or folder/>: <field>  # reason" if not sep or not scope else
               "it has no reason after #" if not reason else
               "a pattern is not a path: name the file, or a folder with a / at its end" if re.search(r"[*?\[\]{}]", scope) or scope.startswith(("/", "..")) or scope in (".", "./") else
               "too broad: name one exact field (a whole name such as user_id; not id, a single letter or a pattern)"
               if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{3,}", name) else
               "%s is not a field that the scan flags (it flags fields that are, or end in: %s)" % (name, ", ".join(known))
               if re.split(r"[.-]", name)[-1] not in known else "")
        if why:
            self.refused.append("not used: identity-field: %s (%s): %s" % (entry, source, why))
        else:
            self.fields[(scope, name)] = [source, reason, 0]

    def field(self, key, path):
        """True if an identity finding is the value of a field that the allow file names for this file: the whole key
        as written, in the file named or under the folder named."""
        for (scope, name), rec in self.fields.items():
            if key == name and (path == scope or (scope.endswith("/") and path.startswith(scope))):
                rec[2] += 1
                return True
        return False

    def home(self, text, count=True):
        """True if a home-path finding is allowed: text is what follows from the start of the path. The whole path (up
        to white space, a quote or a separator) must be exactly a home-path: line's path, or lie below a home-tree:
        line's directory."""
        if text[:1] in ("\"", "'", "`"):  # a quoted path: all of it, spaces included, up to the closing quote
            path = text[1:].split(text[0])[0].rstrip("/")
        else:
            path = re.match(r"[^\s\"'`<>|,;:)\]}]*", text).group(0).rstrip("/.")
        if not count and any(text.lstrip("\"'`").startswith(v) for v in list(self.homes) + list(self.trees)):
            return True  # the line's own text in the allow file
        parts = path.split("/")
        if any(c in (".", "..") for c in parts):
            return False  # a path that climbs or stands still is never allowed: it may lead anywhere
        for value, rec in self.homes.items():
            if path == value:
                rec[2] += count
                rec[3].add(path)
                return True
        for value, rec in self.trees.items():
            if parts[:len(value.split("/"))] == value.split("/") and len(parts) > len(value.split("/")):  # component by component
                rec[2] += count
                rec[3].add(path)
                return True
        return False

    def add(self, entry, source, reason):
        """An address, or @domain (a real domain: it has a dot), in lower case; anything else is a path, kept as written."""
        e = entry.strip()
        if "@" not in e:
            self.files.setdefault(e, [source, reason, 0])  # exact and case-sensitive: trace/<file>
            return
        if e.startswith("@") and not re.fullmatch(r"@[a-z0-9-]+(?:\.[a-z0-9-]+)+", e.lower()):
            self.refused.append("not used: %s (%s): not a domain (a domain has a dot in it, as in @example.org). For one cited address, "
                                "name the address itself" % (e, source))
            return
        self.entries.setdefault(e.lower(), [source, reason, 0])

    def account(self, address):
        m = ACCOUNT_NOREPLY.match(address)
        self.accounts.add((m.group(1) if m else address.split("@", 1)[0]).lower())

    def email(self, address, count=True):
        a = address.lower()
        domain = a.rsplit("@", 1)[-1]
        m = ACCOUNT_NOREPLY.match(a)
        if m and m.group(1) in self.accounts:
            self.own_noreply += 1
            return True
        for e, rec in self.entries.items():
            if e == a or (e.startswith("@") and (domain == e[1:] or domain.endswith("." + e[1:]))):
                rec[2] += count
                return True
        return False

    def not_secret(self, path):
        """True if a line  not-a-secret: <file>  # reason  names this file, letter for letter."""
        rec = self.not_secrets.get(path)
        if rec:
            rec[2] += 1
        return bool(rec)

    def path(self, path):
        """True if the allow file names this file itself, letter for letter (a line for a folder covers nothing)."""
        if path in self.files:
            self.files[path][2] += 1
            return True
        return False

    def lines(self):
        """One line per allowance in force: masked, with its source, its reason and how often it was used; a line of
        the allow file that nothing needed is printed as not used."""
        out = []
        for e, rec in sorted(self.entries.items()):
            shown, why = (mask(e) if not e.startswith("@") else e), ": " + rec[1] if rec[1] else ""
            if rec[2] == 0 and rec[0] == self.file:
                out.append("not used: %s (%s%s): nothing in what was scanned needed this line" % (shown, rec[0], why))
            else:
                out.append("allowed: %s (%s%s), used %d time(s)" % (shown, rec[0], why, rec[2]))
        for e, rec in sorted(self.files.items()):
            why = ": " + rec[1] if rec[1] else ""
            if not e.startswith("trace/") or e.endswith("/"):
                out.append("not used: %s (%s): a line for a path or a folder allows no finding of the scan. Name the one address "
                           "(<address>  # reason), or fix the file, or take it out of the hand-in" % (e, rec[0]))
            elif rec[2] == 0:
                out.append("not used: %s (%s%s): nothing in what was scanned needed this line" % (e, rec[0], why))
            else:
                out.append("allowed: %s (%s%s), used %d time(s)" % (e, rec[0], why, rec[2]))
        for kind, table in (("home-path", self.homes), ("home-tree", self.trees)):
            for v, rec in sorted(table.items()):
                out.append("allowed: %s: %s (%s: %s): %d distinct path(s) in %d place(s)%s" % (
                    kind, v, rec[0], rec[1], len(rec[3]), rec[2], " below that directory" if kind == "home-tree" else "") if rec[2] else
                           "not used: %s: %s (%s: %s): nothing in what was scanned needed this line" % (kind, v, rec[0], rec[1]))
        for f, rec in sorted((k, v) for k, v in self.not_secrets.items() if v):
            out.append("allowed: not-a-secret: %s (%s: %s), used %d time(s)" % (f, rec[0], rec[1], rec[2]) if rec[2] else
                       "not used: not-a-secret: %s (%s: %s): nothing in what was scanned needed this line" % (f, rec[0], rec[1]))
        for (scope, name), rec in sorted(self.fields.items()):
            out.append("allowed: identity-field: %s: %s (%s: %s), used %d time(s)" % (scope, name, rec[0], rec[1], rec[2]) if rec[2] else
                       "not used: identity-field: %s: %s (%s: %s): nothing in what was scanned needed this line" % (scope, name, rec[0], rec[1]))
        out += self.refused
        if self.show_includes:  # tools/make_handin.py and tools/final_checks.py list these themselves, with their use
            out += ["listed: handin-include: %s (%s: %s): a line of the data rule, which tools/make_handin.py applies; this scan does not use it"
                    % (path, source, reason or "NO REASON GIVEN") for path, source, reason in self.includes]
        return out + (["allowed: your own account's noreply address, used %d time(s)" % self.own_noreply] if self.own_noreply else [])


TOP = {}


def project_path(name):
    """A file name as a path from the project root (the git top level, else the working directory)."""
    if "top" not in TOP:
        TOP["top"] = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    return os.path.relpath(os.path.abspath(name), TOP["top"] or os.getcwd()).replace(os.sep, "/")


def bare(name):
    """A shown name without the mark that says which version it is: 'a.jsonl [staged]!x' -> 'a.jsonl!x'."""
    return re.sub(r" \[(?:staged|git history [0-9a-f]+)\]", "", name)


def in_trace(path):
    return path.startswith("trace/")


def trace_format(name, text):
    """'' if a file under trace/ is something this check knows, else the reason it is not."""
    base = re.sub(r"\.(gz|bz2|xz)$", "", bare(name).split("!")[-1].rsplit("/", 1)[-1])
    ext = os.path.splitext(base)[1].lower()
    lines = [x for x in text.splitlines() if x.strip()]
    if base == "EXPORT-STATUS.json":
        try:
            return "" if "status" in json.loads(text) else "EXPORT-STATUS.json is not the file that export_trace.py writes"
        except (ValueError, TypeError):
            return "EXPORT-STATUS.json is not the file that export_trace.py writes"
    if base == "MANIFEST.json":
        try:
            ok = isinstance(json.loads(text).get("files"), list)
        except (ValueError, AttributeError):
            ok = False
        return "" if ok else "MANIFEST.json is not the manifest that export_trace.py writes"
    jsonish = sum(1 for x in lines if x.lstrip()[:1] in "{[")
    if ext not in (".json", ".jsonl", ".ndjson") and 2 * jsonish <= len(lines):
        return "" if ext in (".md", ".txt", "") else "a %s file is not a trace and not a .md or .txt note" % ext
    bad = 0
    for x in lines:
        try:
            rec = json.loads(x)
            bad += not (isinstance(rec, dict) and "kind" in rec and "time" in rec)
        except ValueError:
            bad += 1
    return "%d of %d line(s) are not filtered trace records (JSON with the fields kind and time)" % (bad, len(lines)) if bad else ""


UNKNOWN = "unrecognised trace format"
UNKNOWN_FIX = ": export it again with tools/export_trace.py, or say what it is (a line in %s: <path>  # what it is)" % ALLOW_FILE


class Scan:
    """Collects the findings of a scan. add() takes one file's bytes; lines() gives the PROBLEM lines."""

    def __init__(self, allow=None, private=None, sessions=None):
        self.allow = allow or Allow()
        self.private = private if private is not None and private.folders else None
        self.sessions = sessions if sessions is not None else Sessions()
        self.found = {}           # (file, kind) -> [count, lines, first line, first masked form]
        self.checked = 0
        self.reserved = 0
        self.skipped = []         # files and archive members that were not inspected (binary, unreadable, too large), never counted as checked
        self.skipped_bytes = 0
        self.possible = []        # "<file>:<line>" of possible secrets (letters only): open checks, counted as not checked, never PROBLEMs
        self.unread = 0           # file versions that are not in this copy of the repository (a partial clone) and were not scanned
        self.shallow = False      # the history was asked for, and this is a shallow clone

    def report(self, name, kind, n, shown, path=""):
        rec = self.found.setdefault((name, kind), [0, set(), n, shown])
        rec[2] = min(rec[2], n) if rec[2] and n else rec[2]  # the first line, in whatever order the findings came
        rec[0] += 1
        rec[1].add(n)

    def add(self, name, raw, path=None, size=None):
        """Scan one file. name is how it is shown; path is its path in the project (for the rules about trace/).
        raw may be None for a file that was too large to read; then size is its size."""
        path = project_path(name) if path is None else path
        why = self.private.file_problem(path, raw) if self.private else ""
        if why and "!" not in bare(name):
            self.report(name, "private-file", 0, why, path)
        if raw is None or len(raw) > MAX_BYTES:
            why = "larger than 50 MB (%d MB)" % ((size or len(raw or b"")) // (1024 * 1024)) if raw is not None or size else "its content is not in this copy of the repository"
            if in_trace(path):
                self.report(name, "unchecked", 0, why + ": not scanned; check it by hand", path)
            else:
                self.skipped.append("%s: %s" % (name, why))
                self.skipped_bytes += size or len(raw or b"")
            return
        for inner, text, problem in unpack(name, raw):
            if problem == "binary":  # not inspected: never counted as checked
                if in_trace(path) and not self.allow.path(path):
                    self.report(inner, UNKNOWN, 0, "a binary file, which cannot be read as text" + UNKNOWN_FIX, path)
                elif not in_trace(path):
                    self.skipped.append("%s: binary" % inner)
                    self.skipped_bytes += len(text or "") if isinstance(text, str) else len(raw)
                continue
            if problem and problem != "undecodable":
                if in_trace(path):
                    self.report(inner, "unchecked", 0, problem, path)
                else:
                    self.skipped.append("%s: %s" % (inner, problem))
                continue
            self.checked += 1
            if in_trace(path):
                why = "it cannot be decoded as UTF-8 text" if problem else trace_format(inner, text)
                if why and not self.allow.path(path):
                    self.report(inner, UNKNOWN, 0, why + UNKNOWN_FIX, path)
            self.text(inner, text, path)

    def text(self, name, data, path):
        """Scan one decoded file, whatever its format."""
        if bare(name).split("!")[-1].endswith(".json") and "BUNDLE_0" in data:
            try:
                for raw in bundles(json.loads(data)):
                    for inner, text, problem in unpack(name + "!bundle", raw, 1):
                        if problem in (None, "undecodable"):
                            self.text(inner, text, path)
                        elif problem != "binary":
                            self.report(inner, "unchecked", 0, problem, path)
            except ValueError:
                pass
        is_jsonl = re.sub(r"\.(gz|bz2|xz)$", "", bare(name).split("!")[-1]).endswith(".jsonl")
        listed = {data.count("\n", 0, at) + 1 for at in inventory_hits(data)}  # the lines where a listing of secret names starts
        for n in sorted(listed):
            self.report(name, "secret-inventory", n, INVENTORY_SHOWN, path)
        for n, line in enumerate(data.splitlines(), 1):
            if not line.strip():
                continue
            texts, raw_names = [line], None
            if is_jsonl or line.lstrip()[:1] in "{[":
                try:
                    obj = json.loads(line)
                    if isinstance(obj, dict) and "event_id" in obj and "event" in obj:
                        self.report(name, "raw-export", n, "an unfiltered session event", path)
                    texts = list(leaves(obj))  # a line that is JSON is matched on its decoded strings, not as written
                    raw_names = set(json_keys(obj)) & set(RAW_NAMES)  # real keys only: code that names them is not an export
                except ValueError:
                    if is_jsonl:
                        self.report(name, "unparsable", n, "not valid JSON", path)
            if raw_names is None:  # not JSON: look for the names written as JSON keys
                raw_names = {m.group(1) for m in RAW_KEY.finditer(line)}
            if raw_names - (set() if in_trace(path) else {"system_prompt"}):  # outside trace/, system_prompt is a common key
                self.report(name, "raw-export", n, "a field of an unfiltered export", path)
            if self.sessions and "-" in line:
                for u in {u for t in texts for u in UUID.findall(t)}:
                    if self.sessions.has(u):
                        self.report(name, "session-id", n, mask(u) + ", a session's identifier: remove it from the file", path)
            seen = set()
            if n not in listed and any(inventory_hits(t) for t in texts if t is not line):  # a table inside a JSON string
                self.report(name, "secret-inventory", n, INVENTORY_SHOWN, path)
            for t in texts:
                for kind, shown, *value in findings(t):
                    if (kind, shown, *value) in seen:
                        continue
                    seen.add((kind, shown, *value))
                    if kind == "possible-secret":  # free text: an open check for a person, settled by a line of the allow file
                        if not self.allow.not_secret(path):
                            self.possible.append("%s:%d" % (name, n))
                        continue
                    if kind == "email" and reserved(value[0]):
                        self.reserved += 1
                    elif kind == "home-path" and self.allow.home(value[0], count=path != ALLOW_FILE):  # the line's own text is not a use
                        continue  # one exact path, named with its reason in the allow file
                    elif kind == "identity" and self.allow.field(value[0], path):
                        continue  # one exact field of a public dataset, named with its reason in the allow file
                    elif kind != "email" or not self.allow.email(value[0], count=path != ALLOW_FILE):  # the line's own text is not a use
                        self.report(name, kind, n, shown, path)
                for hit, source in self.private.find(t) if self.private else ():
                    self.found.setdefault((name, "private-text"), [0, set(), n, "a line of a private file; not shown"])
                    self.found[(name, "private-text")][0] += 1
                    self.found[(name, "private-text")][1].add(n)

    def manifest(self, name, raw):
        """The checks on the current trace/MANIFEST.json: a trace that ends before the last job, undisclosed help."""
        try:
            files = json.loads(raw).get("files", [])
            ends = [f.get("last_event", "") for f in files]
            said = sum(f.get("user_messages_after_brief", 0) for f in files[:1])
        except (ValueError, TypeError, AttributeError):
            return
        job, end = last_job_time(), max([to_utc(e) for e in ends] or [""])
        if job and end and to_utc(job) > end:
            self.report(name, "stale-trace", 0, "trace ends %s, last job receipt %s" % (end[:16], to_utc(job)[:16]))
        if said and os.path.exists("decisions.md"):  # said: messages typed by the user, not other agents or notifications
            lines = [x for x in open("decisions.md", errors="replace").read().splitlines() if x.strip() and not x.startswith("#")]
            if not lines or (len(lines) == 1 and lines[0].strip().strip(".").lower() == "none"):
                self.report("decisions.md", "undisclosed", 0, "the trace holds %d message(s) typed by your user after the brief: "
                            "write what each one changed, or 'no change' next to it" % said)

    def lines(self):
        out = ["PROBLEM " + self.private.problem()] if self.private and self.private.problem() else []
        if getattr(self.sessions, "failed", ""):
            out.append("PROBLEM history not read: the earlier versions of trace/MANIFEST.json could not be read (%s), so the "
                       "session identifiers they hold were not compared. Fix the repository (git fsck), then run this again" % self.sessions.failed)
        for (name, kind), (count, lines, first, shown) in sorted(self.found.items()):
            where = "%d in %d line(s), first at line %d" % (count, len(lines), first) if first else "whole file"
            out.append("PROBLEM %s: %s: %s (%s)" % (name, kind, where, shown))
        if self.unread or self.shallow:
            out.append("PROBLEM history not read: %s, so the scan did not read all that a push of this branch carries. Get it with  %s  "
                       "and run this again%s." % (
                           " and ".join(x for x in ("%d file version(s) are not in this copy of the repository (a partial clone)" % self.unread if self.unread else "",
                                                    "this is a shallow clone, which holds only the last commits" if self.shallow else "") if x),
                           " ; ".join(x for x in ("git fetch --refetch --no-filter origin" if self.unread else "", "git fetch --unshallow origin" if self.shallow else "") if x),
                           "" if fetching() else " without --no-fetch"))
        return out

    @property
    def not_inspected(self):
        """Every file or archive member outside trace/ that no scan read, as [(path, reason)]: binary, cannot be opened,
        above 50 MB, or not in this copy of the repository. None of them is counted in checked."""
        return [tuple(x.rsplit(": ", 1)) if ": " in x else (x, "not read") for x in self.skipped]

    def notes(self):
        """What was let through, so that nothing passes silently: allowed entries, reserved domains, skipped files."""
        out = self.allow.lines() + ([self.private.note()] if self.private else [])
        for x in self.possible[:20]:
            out.append("OPEN CHECK possible secret (letters only): %s: read it. If it is not a secret, a line in %s:  not-a-secret: "
                       "<that file>  # reason" % (x, ALLOW_FILE))
        if len(self.possible) > 20:
            out.append("  ... and %d more possible secret(s)" % (len(self.possible) - 20))
        if self.reserved:
            out.append("ignored %d address(es) on reserved test domains (example.com/.org/.net, .test, .invalid, .example)" % self.reserved)
        if self.skipped:
            out.append("NOT INSPECTED: %d file(s) or archive member(s) outside trace/ (about %.1f MB) are binary, cannot be opened, are above "
                       "50 MB or are not in this copy of the repository: no scan read them, and they are not counted as checked. Look "
                       "at each one yourself before it is published:" % (len(self.skipped), self.skipped_bytes / 1048576))
            out += ["  " + x for x in self.skipped[:20]] + (["  ... and %d more" % (len(self.skipped) - 20)] if len(self.skipped) > 20 else [])
        return out


def absent_objects(rev="--all"):
    """The objects that the commits (all, or those reachable from rev) name and this copy of the repository does not
    hold (a partial clone). With --no-fetch they are never asked for, so that no git call fails on them."""
    if ("absent", rev) not in TOP:
        out = subprocess.run(["git", "rev-list", "--objects", "--missing=print", rev], capture_output=True, text=True).stdout
        TOP["absent", rev] = {x[1:].split()[0] for x in out.splitlines() if x.startswith("?")}
    return TOP["absent", rev]


def fetching():
    """False with --no-fetch: git must not download what this copy of the repository does not hold."""
    return os.environ.get("GIT_NO_LAZY_FETCH") != "1"


class Blobs:
    """Reads git objects through one `git cat-file --batch` process. An object that this copy does not hold is
    answered as missing, without asking git; if git stops on one all the same, the process is started again."""

    def __init__(self):
        self.absent = set() if fetching() else absent_objects()  # without --no-fetch git may download them
        self.unread = 0
        self.start()

    def start(self):
        self.p = subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def read(self, name, limit=MAX_BYTES):
        """(bytes or None if larger than limit or missing, size)."""
        if name in self.absent:
            self.unread += 1
            return None, 0
        try:
            self.p.stdin.write(name.encode() + b"\n")
            self.p.stdin.flush()
            head = self.p.stdout.readline().split()
        except OSError:
            head = []
        if not head:  # git stopped (an object it could not read or download): go on with a new process
            self.p.wait()
            self.start()
            self.unread += 1
            return None, 0
        if head[-1:] == [b"missing"] and re.fullmatch(r"[0-9a-f]{40,64}", name):
            self.unread += 1
        if len(head) < 3 or head[1] != b"blob":
            if len(head) >= 3:
                self.p.stdout.read(int(head[2]) + 1)
            return None, 0
        size = int(head[2])
        if size <= limit:
            return self.p.stdout.read(size + 1)[:-1], size
        left = size + 1
        while left > 0:                      # too large: read past it without keeping it
            left -= len(self.p.stdout.read(min(left, 1 << 20)))
        return None, size

    def close(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
        self.p.wait()


def git_out(*args):
    return subprocess.run(["git", *args], capture_output=True).stdout


def git_checked(*args):
    """git's output; a call that fails raises: what it should have listed was not read, so nothing can be judged."""
    p = subprocess.run(["git", *args], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError("git %s failed (exit %d): %s" % (args[0], p.returncode, p.stderr.decode(errors="replace").strip()[:200]))
    return p.stdout


def history_objects(paths=(), rev="--all"):
    """Every blob that git holds for the paths (all paths if none), in any commit of any branch, or in the commits
    reachable from rev: [(sha, path)]."""
    out, done = [], set()
    quiet = [] if fetching() else ["--missing=allow-promisor"]  # with --no-fetch: what is not here is left out, and counted by the caller
    for line in git_out("rev-list", rev, "--objects", *quiet, *(["--full-history"] if paths else []), "--", *paths).decode(errors="replace").splitlines():
        sha, _, path = line.partition(" ")
        if path and sha not in done:
            done.add(sha)
            out.append((sha, path))
    return out


NOTES_WERE_DEFAULT = {"reasoning": True, "subagents": True, "max_chars": 20000, "redact_words": 0}  # a manifest without settings


def export_settings(manifest):
    """The settings of a trace manifest; one written before settings were recorded held the notes by default."""
    got = manifest.get("settings") if isinstance(manifest, dict) else None
    return got if isinstance(got, dict) else dict(NOTES_WERE_DEFAULT)


def holds_more(before, now):
    """What an export with the settings before holds that one with the settings now leaves out, as words."""
    return [what for what, yes in (("the agent's notes", before.get("reasoning") and not now.get("reasoning")),
                                   ("the subagents", before.get("subagents") and not now.get("subagents")),
                                   ("more of long outputs", now.get("max_chars", 0) < before.get("max_chars", 0)),
                                   ("words that are now redacted", now.get("redact_words", 0) > before.get("redact_words", 0))) if yes]


def staged_paths():
    """The files a commit would add or change."""
    return [p for p in git_checked("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode(errors="replace").split("\0") if p]


def files_under(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, names in os.walk(p):
                dirs[:] = [d for d in dirs if d != ".git"]
                for f in sorted(names):
                    yield os.path.join(root, f)
        elif os.path.exists(p):
            yield p


def last_job_time():
    """The time of the last line of jobs.tsv (the launcher's and the waiter's receipts), or ''."""
    if not os.path.exists("jobs.tsv"):
        return ""
    times = [line.split("\t")[0] for line in open("jobs.tsv", errors="replace") if re.match(r"\d{4}-\d\d-\d\d", line)]
    return max(times, key=to_utc) if times else ""


def to_utc(stamp):
    import datetime
    try:
        d = datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if d.tzinfo is None:
        d = d.astimezone()
    return d.astimezone(datetime.timezone.utc).isoformat()


def scan_paths(scan, paths, history=False):
    """Scan files on disk and, with history, every committed version of them."""
    for name in files_under(paths):
        size = os.path.getsize(name)
        raw = open(name, "rb").read() if size <= MAX_BYTES else None
        path = project_path(name)
        scan.add(name, raw, path, size)
        if path == "trace/MANIFEST.json" and raw:
            scan.manifest(name, raw)
    if history:
        blobs = Blobs()
        for sha, path in history_objects(paths):
            raw, size = blobs.read(sha)
            if raw is not None or size:
                scan.add("%s [git history %s]" % (path, sha[:8]), raw, path, size)
        blobs.close()
        scan.unread += blobs.unread if fetching() else len(absent_objects())
        scan.shallow = git_out("rev-parse", "--is-shallow-repository").strip() == b"true"


def scan_staged(scan):
    blobs = Blobs()
    for path in staged_paths():
        raw, size = blobs.read(":" + path)
        if raw is None and not size:  # a staged file that git could not give: it was not scanned, so the commit cannot pass
            raise RuntimeError("the staged version of %s could not be read from git" % path)
        scan.add("%s [staged]" % path, raw, path, size)
    blobs.close()


def check(paths, history=False, out=sys.stdout, allow=None, notes=False, private=None):
    """Check the paths. Prints PROBLEM lines to out and returns (files checked, number of PROBLEM lines)."""
    scan = Scan(allow, private=private)
    scan_paths(scan, paths, history)
    lines = scan.lines()
    for line in lines + (scan.notes() if notes else []):
        out.write(line + "\n")
    return scan.checked, len(lines)


def add_allow_arguments(ap):
    ap.add_argument("--me", action="append", default=[], metavar="ADDRESS",
                    help="your user's own e-mail address or handle, as they gave it: ask them, never make one up (repeatable); "
                    "'not known' if they have not said (the identity check then stays open); default: git config user.email")
    ap.add_argument("--allow", action="append", default=[], metavar="ADDRESS-OR-@DOMAIN",
                    help="another address or domain that belongs in the hand-in (repeatable); or a line in " + ALLOW_FILE)
    ap.add_argument("--private", action="append", default=[], metavar="FOLDER",
                    help="a folder of files that must not be published (repeatable); or a line in " + PRIVATE_FILE)


NEXT_HANDIN = ("NEXT: the hand-in, in this order: git add <your files> trace decisions.md && git commit -m \"<what>\"; "
               "python3 tools/make_handin.py; python3 tools/final_checks.py. None of them publishes (submission.md).")


INSTALL_RECORD = ".installed-hf-repro-helper"


def require_installed(script, argv=None):
    """A tool of this skill in a project's tools/ runs only when the installer's record lists it, as the other skills'
    tools do: a copy made by hand is refused, with the one installer command to run (exit 2). --help still answers.
    A tool anywhere else (the skill's own folder, a test) is not checked."""
    argv = sys.argv[1:] if argv is None else argv
    folder, tool = os.path.dirname(os.path.abspath(script)), os.path.basename(script)
    if "-h" in argv or "--help" in argv or os.path.basename(folder) != "tools":
        return
    try:
        listed = any(line.split()[-1:] == [tool] for line in open(os.path.join(folder, INSTALL_RECORD), errors="replace"))
    except OSError:
        listed = False
    if listed:
        return
    again = "python3 tools/%s %s" % (tool, " ".join(shlex.quote(x) for x in argv))
    print("ERROR: REFUSED, nothing was read or written: tools/%s was copied by hand, not installed (no line for it in tools/%s). "
          "NEXT: from your project's root:  bash <the hf-repro-helper skill's folder>/scripts/install_tools.sh  then:  %s"
          % (tool, INSTALL_RECORD, again.rstrip()), flush=True)
    sys.exit(2)


def main():
    require_installed(__file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", help="files or folders; default: " + " ".join(DEFAULT_PATHS))
    ap.add_argument("--history", action="store_true", help="also check earlier versions of the paths in git history")
    ap.add_argument("--staged", action="store_true", help="check every file a commit would add or change (for the pre-commit hook)")
    ap.add_argument("--no-fetch", action="store_true", help="never let git download a file version that is not in this copy (a partial clone); "
                    "with --history, what could not be read is then a PROBLEM")
    add_allow_arguments(ap)
    a = ap.parse_args()
    if a.no_fetch:
        no_fetch()
    allow = Allow(a.me, a.allow, ALLOW_FILE, git_email=True)
    for x in allow.me_open:
        print("not checked: " + x)
    private = Private(a.private, PRIVATE_FILE)
    if a.staged:
        try:
            scan = Scan(allow, private=private)
            scan_staged(scan)
            lines = scan.lines()
        except Exception as e:  # a check that cannot run has checked nothing: the commit is refused, with a way on
            print("PROBLEM the privacy check of the staged files could not run (%s: %s), so nothing was checked and the commit is "
                  "refused. Run  python3 tools/check_trace.py --staged  to see it again; fix the file it stops on (a damaged archive, "
                  "say) or unstage it (git restore --staged <path>). Committing without the check (git commit --no-verify) is "
                  "your user's decision." % (type(e).__name__, str(e)[:200]))
            sys.exit(REFUSE)
        print("\n".join(lines + scan.notes()), end="\n" if lines or scan.notes() else "")
        sys.exit(REFUSE if lines else 0)
    absent = [p for p in a.paths if not os.path.exists(p)]
    if absent:  # a path asked for by name and not there: it was not checked, so the check does not pass
        sys.stderr.write("check_trace: no such file or folder: %s: nothing was checked. Give paths that exist\n" % ", ".join(absent))
        sys.exit(2)
    paths = a.paths or [p for p in DEFAULT_PATHS if os.path.exists(p)]
    checked, problems = check(paths, a.history, allow=allow, notes=True, private=private)
    if a.history:
        sys.stderr.write("check_trace: --history is advice about this working repository. The hand-in is the branch handin "
                         "(tools/make_handin.py): one commit with no history, and only it is published.\n")
    if not checked and not problems:
        sys.stderr.write("check_trace: nothing to check in: %s\n" % " ".join(a.paths or DEFAULT_PATHS))
        sys.exit(2)
    sys.stderr.write("check_trace: %d file(s) checked%s, %s\n" % (
        checked, " (with git history)" if a.history else "", "%d PROBLEM line(s)" % problems if problems else "no problem found"))
    closing = any(os.path.normpath(p).split(os.sep)[0] == "trace" for p in paths)  # the check of the exported trace
    if not problems and closing and os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_handin.py")):
        print(NEXT_HANDIN)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
