#!/usr/bin/env python3
"""export_trace.py: a script of the hf-repro-helper skill. It runs on this machine; it reads this session's record through the lor command.
It writes the agent trace for the hand-in: this session's messages and tool calls, with private parts removed.

Usage (from the project root, in Lor):
  python3 tools/export_trace.py                       # this session and its subagents -> trace/*.jsonl
  python3 tools/export_trace.py --redact "Jane Roe"   # also remove a name, an organisation or a host (repeatable)
  python3 tools/export_trace.py --with-notes          # also the agent's notes between tool calls: your user's choice
  python3 tools/export_trace.py --session-id <id> --add   # another session of yours, beside the one exported before
  python3 tools/export_trace.py --from /tmp/raw.jsonl.gz --name session   # clean an export you already have

This tool reads the session's events and writes only:
  - the messages between the user and the agent, tool calls with their arguments, tool results, and token usage
    (with --with-notes also the agent's recorded notes between tool calls);
  - by default it leaves out the session's set-up records: the system prompt, tool definitions, the memory and
    skill lists that extensions add, and provider metadata. It never writes them;
  - not the output of listing commands (lor ... list, ls, search, get, clusters, approval, mcp and the like; a
    listing of secret names by any command), of commands that print the environment, or of files read outside
    the project;
  - not a call of `lor compute secret ...` (any verb; piped, in a script line, behind sh -c), nor its output: the
    trace keeps a note with the verb only. And not any output, argument or text that holds a listing of secret
    names (a saved listing printed by cat or python, say), whatever command printed it;
  - with e-mail addresses, account and session IDs, tokens, personal folders and your --redact words replaced.
    IDs listed in ./jobs.tsv (your own job receipts) are kept;
  - with the names that the session read only in such a dropped output or listing (another person's job,
    account or secret name) replaced by <name-from-listing> wherever the trace repeats them later. The names of
    your own jobs (in ./jobs.tsv, or used before the listing) stay. A name it cannot tell from an ordinary word
    stays too: give it with --redact.
Each export replaces the one before it: the files that trace/MANIFEST.json lists are removed and the manifest is
written anew, so that a stricter export (without --with-notes, --no-subagents, a smaller --max-chars, more
--redact words, a shorter --from) leaves nothing of the earlier one in the folder. --add keeps the earlier files.
A file in trace/ that no manifest lists is yours: it is never deleted, and it is named in a line that starts with
KEPT. Git history still holds an earlier export that was committed: the tool says so when this one is stricter,
and tools/final_checks.py then refuses the hand-in until it is published from a branch without that history.
The agent's notes between tool calls (its recorded reasoning) are left out unless your user chooses --with-notes;
--no-reasoning is still accepted and means the same as leaving --with-notes out.
Do not save an unfiltered `lor session inspect` export in the project: it holds every ID and the output of every
command, including listings that show other people's names and e-mail addresses.
It redacts the decoded text and writes the JSON again, so every line still parses. Before it writes into the
project it checks its own output with tools/check_trace.py; if anything is left it writes no trace file and exits 1.
The last line it prints is "EXPORT OK: ..." or "EXPORT FAILED: <why>", also through a pipe (an exit code is lost
behind `| tail`), and trace/EXPORT-STATUS.json records which it was: tools/final_checks.py reads it.
It prints what it removed, as counts. Run it again just before your final commit: a trace that ends before your
last run is incomplete. Then read the files, and show your user what will be published.
A session dedicated to the study is exported whole: your user's requests and the agent's work, not a few chosen tool
calls; --from is for leaving out unrelated work that came before the study. Without --add, a WARNING line (the
export is still written) says when it holds fewer than 20 events, or no message typed by your user; the EXPORT OK
line then ends with their count, so that  | tail -n 1  shows them.
Ask your user before you read or export any other Lor session (--session-id ... --add, lor session inspect).
Exit codes: 0 written and clean; 1 the check found something (nothing written); 2 refused or bad input.
"""
import argparse
import bz2
import contextlib
import datetime
import gzip
import json
import lzma
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no __pycache__ in the project: it would be an uncommitted change
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_trace as ct  # noqa: E402  (the patterns and the check, from the same tools folder)

VERSION = "0.8.6"
FEW_EVENTS = 20  # an export that writes fewer events than this is said to be very short (a warning, not a refusal)
SESSION_NEAR = re.compile(r"session[-_]id\\*[\"']?\s*[:= ]\s*\\*[\"']?(%s)" % ct.UUID.pattern.replace(r"\b", ""), re.I)  # a UUID named as a session's
STATUS_FILE = "EXPORT-STATUS.json"
LISTING = re.compile(  # anywhere in a command: also behind a pipe, in bash -c "...", or after other words
    r"\blor\s+(?:compute\s+(?:list|clusters|approval|get|instance|secrets?)|session\s+(?:list|search|inspect|watch|get)"
    r"|task|sandbox|vm|mcp|forum|connection|automation|user|model|artifact|extension|appearance)\b"
    r"|\blor\b[^|;&\n]*\s(?:list|ls|search)\b"
    r"|\bsecrets?\s+(?:list|ls|get|show|describe)\b|\b(?:get|list|describe)\s+secrets?\b")  # secret names, by any command
NAMES_FROM = re.compile(  # the listings whose output names other people's jobs, accounts and secrets
    r"\blor\s+compute\s+(?:list|get|approval|instance|usage|secrets?)\b"
    r"|\bsecrets?\s+(?:list|ls|get|show|describe)\b|\b(?:get|list|describe)\s+secrets?\b")
NAME_PAIR = re.compile(r"""(?<!\\)\\*["']((?:[a-z]+_)*(?:name|label|title|owner|creator|user|username|created_by|secret|secret_id)s?)\\*["']\s*:\s*\\*["']([^"'\\]{3,80})\\*["']""", re.I)
SECRET_CALL = re.compile(r"(?:\b|(?<=\\[nrt]))lor\s+(?:-\S+\s+)*compute\s+(?:-\S+\s+)*secrets?\b(?:\s+([a-z]+)\b)?")  # anywhere in a command or a script
SECRET_VERBS = {"list", "ls", "get", "show", "describe", "create", "set", "update", "delete", "rm", "remove"}
HOLDS_LISTING = "it holds a listing of secret names"
WORD = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9_.-]*[A-Za-z0-9])?")
LISTED = "<name-from-listing>"
ENV_DUMP = re.compile(r"(?:^|[\s;&|(])(?:(?:env|export\s+-p|declare\s+-x)\s*(?:$|[|;&>)])|printenv\b"
                      r"|echo\s+[\"']?\$\{?\w*(?:TOKEN|KEY|SECRET|PASSWORD))")
PRIVATE_PATH = re.compile(r"\.lor/|\.ssh/|\.netrc|\.aws/|\.config/|\.git-credentials|huggingface/token|/memory/|\.env\b")
KEY_IS_ID = re.compile(ct.IDENT_KEYS)
FILE_TOOLS = {"read", "grep", "glob", "edit", "write"}
GENERIC_USERS = ct.HOME_OK | {"root", "admin", "agent", "lor", "dev", "test"}


def open_any(path):
    """Open a plain or compressed (.gz, .bz2, .xz) text file."""
    head = open(path, "rb").read(6)
    if head[:2] == b"\x1f\x8b":
        return gzip.open(path, "rt", errors="replace")
    if head[:3] == b"BZh":
        return bz2.open(path, "rt", errors="replace")
    if head == b"\xfd7zXZ\x00":
        return lzma.open(path, "rt", errors="replace")
    return open(path, errors="replace")


def private_part(dst):
    """A new file next to dst, under a name no one can foresee, created exclusively (O_EXCL) and readable by its
    owner only: (file descriptor, its path)."""
    return tempfile.mkstemp(prefix=".%s." % os.path.basename(dst), suffix=".part", dir=os.path.dirname(dst) or ".")


def write_whole(dst, text):
    """Write text to dst whole or not at all: a private temporary file beside it, then a rename."""
    fd, part = private_part(dst)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(part, dst)
    finally:
        if os.path.exists(part):
            os.remove(part)


def move_into(src, dst):
    """Move a checked file into the project. The temporary folder may be on another filesystem, where a rename
    fails (Invalid cross-device link): copy it next to its destination, rename it there, then delete the source."""
    fd, part = private_part(dst)
    os.close(fd)
    try:
        shutil.copyfile(src, part)
        os.replace(part, dst)
    finally:
        if os.path.exists(part):
            os.remove(part)                      # a copy that was cut off must not stay next to the traces
    os.remove(src)


NAME_OK = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")  # a trace file's name: no path, no dot, no space


def git_top(folder):
    p = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else ""


class Redactor:
    """Replaces personal data in decoded strings and counts what it replaced."""

    def __init__(self, words, keep_ids, keep_names=()):
        self.counts = {}
        self.ids = {}
        self.keep = {k.lower() for k in keep_ids}
        self.own = {n.lower() for n in keep_names}   # the names of the user's own jobs
        self.seen = set()                            # every word of what was kept so far, lower case
        self.listed, self.listed_rx = set(), None    # names read only in a dropped listing
        self.sessions = set()                        # identifiers that the input shows to be a session's
        words = sorted({w for w in words if w and len(w) >= 3}, key=len, reverse=True)
        self.words = re.compile("|".join(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(w) for w in words)) if words else None

    def hit(self, kind, n=1):
        self.counts[kind] = self.counts.get(kind, 0) + n

    def sub(self, rx, kind, repl, text):
        def f(m):
            r = repl(m)
            if r != m.group(0):
                self.hit(kind)
            return r
        return rx.sub(f, text)

    def uuid(self, m):
        u = m.group(0).lower()
        if u in self.keep:
            return m.group(0)
        return "<id-%d>" % self.ids.setdefault(u, len(self.ids) + 1)

    @staticmethod
    def identity(m):
        key, sep, v = m.groups()
        code = key not in ct.NAME_KEYS and not re.search(r"[0-9]", v)  # user_id=batch.user is code, not an ID
        return m.group(0) if code or v.lower() in ct.SKIP_IDENT or v.startswith("$") else key + sep + "<removed>"

    def saw(self, obj):
        """Remember the words of a record that is kept: a name used before a listing is not the listing's."""
        for s in strings(obj):
            self.seen.update(w.lower() for w in WORD.findall(s))

    def from_listing(self, text):
        """Take the names in a dropped listing's output that the trace has not used so far: values of name-like JSON
        keys; without any, the words of a table that hold a letter and a digit, hyphen or underscore."""
        names = {m.group(2).strip() for m in NAME_PAIR.finditer(text)}
        if not names:
            names = {w for line in text.splitlines() if not re.fullmatch(r"\[[a-z_ ]+: .*\]", line.strip()) for w in WORD.findall(line)
                     if len(w) >= 5 and re.search(r"[a-z]", w) and re.search(r"[-_0-9]", w) and not re.match(r"\d{4}-\d\d-\d\d", w)}
        new = {n for n in names if len(n) >= 3 and n.lower() not in self.own and not ct.UUID.fullmatch(n)
               and not all(w.lower() in self.seen for w in WORD.findall(n))}
        if new - self.listed:
            self.listed |= new
            self.listed_rx = re.compile("|".join(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(n)
                                                 for n in sorted(self.listed, key=len, reverse=True)))

    def text(self, s):
        if self.listed_rx:
            s = self.sub(self.listed_rx, "name-from-listing", lambda m: LISTED, s)
        s = self.sub(ct.KEY_BLOCK, "secret", lambda m: "<private key removed>", s)
        s = self.sub(ct.TOKEN, "secret", lambda m: "<secret>", s)
        s = self.sub(ct.SECRET_KV, "secret", lambda m: m.group(1) + "<secret>", s)
        s = self.sub(ct.EMAIL, "email", lambda m: m.group(0) if ct.email_ok(m.group(0)) else "<email>", s)
        s = self.sub(ct.USER_ID, "user-id", lambda m: "<user-id>", s)
        s = self.sub(ct.UUID, "id", self.uuid, s)
        s = self.sub(ct.IDENTITY, "identity", self.identity, s)
        s = self.sub(ct.SESSION_FLAG, "identity", lambda m: m.group(1) + "<removed>", s)
        s = self.sub(ct.HOME, "home-path", lambda m: m.group(0) if m.group(2) in ct.HOME_OK else "~", s)
        if self.words:
            s = self.sub(self.words, "word", lambda m: "<removed>", s)
        return s

    def walk(self, obj):
        if isinstance(obj, str):
            return self.text(obj)
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                if isinstance(v, str) and v and KEY_IS_ID.fullmatch(str(k)) and not v.startswith("<"):
                    self.hit("identity")  # an argument such as {"session_id": "..."}: key and value are separate strings
                    out[k] = "<id-%d>" % self.ids.setdefault(v.lower(), len(self.ids) + 1)
                else:
                    out[self.text(str(k))] = self.walk(v)
            return out
        if isinstance(obj, list):
            return [self.walk(v) for v in obj]
        return obj


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def content_text(parts, dropped):
    """The text of a message or tool result; other parts (images, files) are counted and left out."""
    texts, other = [], 0
    for c in parts or []:
        if isinstance(c, dict) and isinstance(c.get("text"), str):
            texts.append(c["text"])
        else:
            other += 1
    if other:
        dropped["non-text part"] = dropped.get("non-text part", 0) + other
        texts.append("[%d non-text part(s) removed]" % other)
    return "\n".join(texts)


# A path in a command: absolute, home-relative or parent-relative, at the start of a word (after a space, a quote,
# = or a shell operator), so that a URL (https://...) is not one.
CMD_PATH = re.compile(r"""(?:^|(?<=[\s"'=(<>|;&`]))((?:~[A-Za-z0-9_.-]*|\.\.|)/[^\s"'`;|&<>()]*|\.\.(?=[\s"'`;|&<>()]|$))""")
CMD_WORD = re.compile(r"""(?:^|(?<=[\s"'=(<>|;&`]))([A-Za-z0-9_.][^\s"'`;|&<>()]*)""")
# Paths outside the project that hold no private file: programs and devices.
SYSTEM_PATHS = ("/usr/", "/bin/", "/sbin/", "/lib/", "/lib64/", "/sys/", "/dev/null", "/dev/stdout", "/dev/stderr", "/dev/stdin", "/proc/cpuinfo")


def inside(path, project):
    """Whether a path, with every link resolved, is in the project."""
    real = os.path.realpath(path)
    return real == project or real.startswith(project + os.sep)


def words(seg):
    """The shell words of one part of a command (quotes taken off, so a quoted path with spaces is one word); where the
    part does not parse as shell words (a here-document, an open quote), the words that the path pattern finds."""
    try:
        got = shlex.split(seg, comments=False, posix=True)
    except ValueError:
        return [m.group(1) for m in CMD_PATH.finditer(seg)] + [m.group(1) for m in CMD_WORD.finditer(seg)]
    out = []
    for w in got:
        w = w.lstrip("<>&|0123456789") if re.match(r"[0-9]*[<>]", w) else w   # a redirection written against its file
        out.append(w.split("=", 1)[1] if re.match(r"-*[A-Za-z_][A-Za-z0-9_-]*=", w) else w)   # NAME=/path, --out=/path
    # and every path the pattern finds inside a word (in code: open('/tmp/x')), unless it is the start of a shell word
    return out + [p for p in (m.group(1) for m in CMD_PATH.finditer(seg)) if not any(w.startswith(p) and w != p for w in out)]


def outside_paths(cmd, cwd, project):
    """The paths that a command names and that lie outside the project once resolved (also through a link inside
    the project). Programs and devices (SYSTEM_PATHS) are not counted.
    The command is read as shell words, part by part; a 'cd <folder>' moves the folder that the paths after it are
    read from."""
    out = []
    for seg in re.split(r"&&|\|\||[;|\n]", cmd):
        ws = words(seg)
        if len(ws) == 2 and ws[0] == "cd":
            cwd = os.path.join(cwd, os.path.expanduser(ws[1]))
        for p in ws:
            p = p.rstrip(",:")
            if not p or p in ("/", ".") or p.startswith(("http://", "https://")):
                continue
            pathlike = p.startswith(("/", "~", "../")) or p == ".."
            full = os.path.join(cwd, os.path.expanduser(p))
            if pathlike:
                if p.startswith("/") and ((p + "/").startswith(SYSTEM_PATHS) or p in SYSTEM_PATHS):
                    continue
                if p.startswith("/") and not os.path.lexists("/" + p.split("/")[1]):
                    continue  # no such folder on this machine (a regular expression, a division, a tag in code): nothing was read there
            elif not os.path.lexists(full):  # a plain word counts only as a name in the folder that is a link out of the project
                continue
            if not inside(full, project):
                out.append(p)
    return out


OUTSIDE_WHY = {"file outside the project", "a command run outside the project", "a command that names a path outside the project"}


def why_drop_output(name, args, project):
    """A reason to leave a tool call's output out of the trace, or ''."""
    cmd = " ".join(strings(args))
    if LISTING.search(cmd):
        return "listing command"
    if name not in FILE_TOOLS and ENV_DUMP.search(cmd):
        return "prints the environment"
    if PRIVATE_PATH.search(cmd):
        return "private folder"
    if not project:
        return ""
    project = os.path.realpath(project)
    path = args.get("path") if isinstance(args, dict) else None
    if name in FILE_TOOLS:
        full = os.path.join(project, os.path.expanduser(path)) if isinstance(path, str) else ""
        if full and not inside(full, project):
            return "file outside the project"
        return ""
    cwd = args.get("cwd") if isinstance(args, dict) and isinstance(args.get("cwd"), str) else ""
    cwd = os.path.join(project, os.path.expanduser(cwd)) if cwd else project
    if not inside(cwd, project):
        return "a command run outside the project"
    if outside_paths(cmd, cwd, project):
        return "a command that names a path outside the project"
    return ""


def convert(lines, red, project, max_chars, stats, reasoning=False):
    """Turn raw event lines into allowlisted, redacted records. Yields dicts."""
    calls, drop_output, names_from = {}, {}, set()
    dropped = stats["dropped"]

    def drop(kind):
        dropped[kind] = dropped.get(kind, 0) + 1

    for line in lines:
        if not line.strip():
            continue
        stats["events_read"] += 1
        try:
            raw = json.loads(line)
            red.sessions.update(u.lower() for u in SESSION_NEAR.findall(line))
            ev = raw.get("event") or {}
        except (ValueError, AttributeError):
            drop("unparsable input line")
            continue
        rec = {"time": ev.get("created_at") or raw.get("recorded_at") or ""}
        msg = ev.get("message") or (ev.get("notification") or {}).get("message")
        if msg:
            source = next(iter(msg.get("source") or {}), "")
            if source == "extension":
                drop("extension message")
                continue
            role = (msg.get("role") or "").replace("MESSAGE_ROLE_", "").lower()
            if role not in ("user", "assistant"):  # only the documented roles: anything else stays out, counted
                drop("message with a role this tool does not know (%s)" % (role or "none"))
                continue
            rec.update(kind="message", role=role, text=content_text(msg.get("content"), dropped))
            if role == "user":
                rec["from"] = {"": "user", "user": "user", "notification": "notification"}.get(source, "another agent")
                stats["typed_by_user"] += rec["from"] == "user"
                if not stats["brief_seen"]:
                    stats["brief_seen"] = True               # the first message is the brief, whoever sent it
                elif rec["from"] == "user":
                    stats["user_messages_after_brief"] += 1  # typed by the user: what decisions.md must account for
                else:
                    other = stats["other_messages_after_brief"]
                    other[rec["from"]] = other.get(rec["from"], 0) + 1
        elif "thinking" in ev and not reasoning:
            drop("the agent's notes between tool calls (kept only with --with-notes, your user's choice)")
            continue
        elif "thinking" in ev:
            t = ev["thinking"]
            rec.update(kind="thinking", text=t if isinstance(t, str) else json.dumps(t))
        elif "tool_call" in ev:
            c = ev["tool_call"]
            try:
                args = json.loads(c.get("arguments_json") or "{}")
            except ValueError:
                args = c.get("arguments_json")
            n = calls.setdefault(c.get("tool_call_id"), len(calls) + 1)
            why, said = why_drop_output(c.get("name") or "", args, project), " ".join(strings(args))
            secret = SECRET_CALL.search(said)
            if secret:  # the call goes too: its arguments can name a secret
                verb = secret.group(1) if secret.group(1) in SECRET_VERBS else "(another verb)"
                why, args = "a call of lor compute secret", {"removed": "a call of lor compute secret %s; its arguments and output are left out" % verb}
                names_from.add(n)
                drop("tool call: lor compute secret (its arguments and its output)")
            elif ct.inventory_hits(said):
                red.from_listing(said)
                args = {"removed": "arguments left out: they hold a listing of secret names"}
                drop("arguments of a tool call: a listing of secret names")
            if why:
                drop_output[n] = why
                if why == "listing command" and NAMES_FROM.search(said):
                    names_from.add(n)
            if why and (c.get("name") or "") in FILE_TOOLS and isinstance(args, dict) and set(args) - {"path"}:
                # one condition: whatever the reason the output is withheld, a file tool's content-bearing arguments go too
                args = {"path": args.get("path"), "removed": "the other arguments: %s" % why}
                drop("arguments of a file tool call whose output is withheld")
            rec.update(kind="tool_call", call=n, name=c.get("name"), arguments=args)
        elif "tool_result" in ev:
            r = ev["tool_result"]
            if r.get("tool_call_id") not in calls:  # an output with no call before it: nothing says what it is
                drop("tool output that matches no tool call")
                continue
            n = calls[r.get("tool_call_id")]
            text = content_text(r.get("content"), dropped)
            if n in drop_output and drop_output[n] not in OUTSIDE_WHY:
                if n in names_from:
                    red.from_listing(text)
                drop("tool output: " + drop_output[n])
                text = "[output removed: %s]" % drop_output[n]
            elif ct.inventory_hits(text):  # a saved listing printed by another command: its names are learned, wherever it was read
                red.from_listing(text)
                drop("tool output: a listing of secret names")
                text = "[output removed: %s]" % HOLDS_LISTING
            elif n in drop_output:
                drop("tool output: " + drop_output[n])
                text = "[output removed: %s]" % drop_output[n]
            elif len(text) > max_chars:
                cut = len(text) - max_chars
                text = "%s\n[%d characters removed from the middle]\n%s" % (text[:max_chars // 2], cut, text[len(text) - (max_chars - max_chars // 2):])
                dropped["characters of long tool output"] = dropped.get("characters of long tool output", 0) + cut
            rec.update(kind="tool_result", call=n, status=(r.get("status") or "").replace("TOOL_STATUS_", "").lower(), text=text)
        elif "metrics" in ev:
            m = ev["metrics"]
            try:
                model = json.loads(ev.get("provider_metadata_json") or "{}").get("providerModelId", "")
            except ValueError:
                model = ""
            rec.update(kind="usage", model=model, usage=m.get("usage"), cost=m.get("cost"))
        else:
            kinds = [k for k in ev if k not in ("index", "created_at", "provider_metadata_json", "model_response_id")]
            drop("event: " + (kinds[0] if kinds else "empty"))
            continue
        if rec.get("kind") in ("message", "thinking") and ct.inventory_hits(rec["text"]):
            red.from_listing(rec["text"])
            drop("text of a message or note: a listing of secret names")
            rec["text"] = "[text removed: %s]" % HOLDS_LISTING
        stats["first_event"] = stats["first_event"] or rec["time"]
        stats["last_event"] = rec["time"] or stats["last_event"]
        stats["events_written"] += 1
        red.saw(rec)
        yield red.walk(rec)


MAX_PAGES = 1000  # pages of one session's list of subagents (200 each): beyond them the listing is taken as not ending


def sessions_under(root, with_subagents):
    """The session and, recursively, its subagents: [(name, session ID)]."""
    out, todo, seen = [], [root], {root}
    while todo:
        sid = todo.pop(0)
        out.append(("session" if sid == root else "subagent-%d" % len(out), sid))
        if not with_subagents:
            break
        token, tokens = None, set()
        while True:
            if len(tokens) >= MAX_PAGES:
                raise Failed("the list of the subagents of %s did not end after %d pages: an export without the rest would be "
                             "incomplete. Run it again, or give --no-subagents if your user chooses to leave them out" % (sid, MAX_PAGES), 2)
            cmd = ["lor", "session", "list", "--parent-session-id", sid, "--page-size", "200"]
            p = subprocess.run(cmd + (["--page-token", token] if token else []), capture_output=True, text=True, errors="replace")
            try:  # a listing that failed is not an empty one: the trace would leave out every subagent
                d = json.loads(p.stdout) if p.returncode == 0 else None
            except ValueError:
                d = None
            if not isinstance(d, dict) or not isinstance(d.get("sessions"), list):  # the list itself, even when empty
                raise Failed("the list of the subagents of %s could not be read (lor session list: %s): an export without them "
                             "would be incomplete. Run it again, or give --no-subagents if your user chooses to leave them out"
                             % (sid, (p.stderr.strip() or "exit %d, not a listing" % p.returncode)[:200]), 2)
            for s in d.get("sessions", []):
                kid = s.get("session_id") or s.get("id")
                if kid and kid not in seen:
                    seen.add(kid)
                    todo.append(kid)
            token = d.get("next_page_token")
            if not token:
                break
            if token in tokens:  # the same page again: the listing would never end
                raise Failed("the list of the subagents of %s gave the same page token twice: it would never end, and an export "
                             "without the rest would be incomplete. Run it again, or give --no-subagents if your user chooses to "
                             "leave them out" % sid, 2)
            tokens.add(token)
    return out


def export(a):
    """Does the export. Returns the text after EXPORT OK; raises Failed with the reason and the exit code."""
    project = git_top(".") or os.path.abspath(".")
    if a.source:
        src = os.path.abspath(a.source)
        if not os.path.exists(src):
            raise Failed("no such file: %s" % a.source, 2)
        top = git_top(os.path.dirname(src))
        if top and (src + os.sep).startswith(top + os.sep):
            tracked = subprocess.run(["git", "-C", top, "log", "--oneline", "-1", "--", src], capture_output=True, text=True).stdout
            sys.stderr.write(
                "REFUSED: %s is an unfiltered session export inside a git project. It holds every ID and other people's\n"
                "data, and one `git add` publishes it. Move it out first:  mv %s /tmp/\n%s"
                % (a.source, a.source, "It was committed before: it is still in git history. See submission-details.md, "
                   "\"If personal data was committed\".\n" if tracked.strip() else ""))
            raise Failed("the input is a raw export inside the project: move it out first (REFUSED, above)", 2)
        if not NAME_OK.fullmatch(a.name):
            raise Failed("--name %r is not a plain name (letters, digits, - and _, at most 64, no path): the trace file is "
                         "named <name>.jsonl inside %s/" % (a.name, a.out), 2)
        jobs = [(a.name, None)]
    else:
        if not a.session_id:
            raise Failed("give --session-id or --from, or run inside Lor (LOR_SESSION_ID)", 2)
        jobs = sessions_under(a.session_id, not a.no_subagents)

    words = list(a.redact) + [socket.gethostname(), socket.gethostname().split(".")[0]]
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    words += [user] if user not in GENERIC_USERS else []
    for key in ("user.name", "user.email"):
        words.append(subprocess.run(["git", "config", key], capture_output=True, text=True).stdout.strip())
    receipts = open("jobs.tsv", errors="replace").read() if os.path.exists("jobs.tsv") else ""
    red = Redactor(words, ct.UUID.findall(receipts), [x.split("\t")[1] for x in receipts.splitlines() if x.count("\t")])

    tmp = tempfile.mkdtemp(prefix="trace-export-")  # outside the project until the check has passed
    files, typed = [], 0
    for name, sid in jobs:
        stats = {"file": name + (".jsonl.gz" if a.gzip else ".jsonl"), "events_read": 0, "events_written": 0,
                 "first_event": "", "last_event": "", "user_messages_after_brief": 0, "other_messages_after_brief": {},
                 "brief_seen": False, "typed_by_user": 0, "dropped": {}}
        if sid:
            proc = subprocess.Popen(["lor", "session", "inspect", "--session-id", sid], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, errors="replace")
            lines = proc.stdout
        else:
            proc, lines = None, open_any(src)
        path = os.path.join(tmp, stats["file"])
        with (gzip.open(path, "wt") if a.gzip else open(path, "w")) as f:
            for rec in convert(lines, red, project, a.max_chars, stats, reasoning=a.with_notes):
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if proc and proc.wait() != 0:
            sys.stderr.write("export_trace: lor session inspect said: %s\n" % proc.stderr.read().strip()[:300])
            raise Failed("lor session inspect failed for %s (its message is above)" % name, 2)
        if stats["dropped"].get("unparsable input line"):  # a cut-off export is not a complete trace
            raise Failed("%d line(s) of the input for %s are not JSON (a cut-off export?): the trace would be incomplete. Export "
                         "the session again" % (stats["dropped"]["unparsable input line"], name), 1)
        del stats["brief_seen"]
        typed += stats.pop("typed_by_user")  # for the warning below; not a field of the manifest
        if not stats["events_written"]:
            raise Failed("no events to write for %s (was the input a session export?)" % name, 2)
        with (gzip.open(path, "rt") if a.gzip else open(path)) as f:
            for n, line in enumerate(f, 1):
                json.loads(line)  # every line must parse; this raises if one does not
        files.append(stats)

    want = sorted(s["file"] for s in files)
    if sorted(os.listdir(tmp)) != want:  # exactly the files converted, nothing more, nothing less, before the scan
        raise Failed("the converted files are not the expected ones (%s, expected %s): nothing was written"
                     % (", ".join(sorted(os.listdir(tmp))) or "none", ", ".join(want)), 1)
    checked, problems = ct.check([tmp])
    if problems:
        sys.stderr.write("export_trace: the check still finds the PROBLEM lines above in the filtered trace, so nothing was\n"
                         "written to %s/. Add --redact \"<word>\" for names it cannot know, or tell your user.\n" % a.out)
        raise Failed("the check found %d PROBLEM line(s) in the filtered trace (above); no trace file was written" % problems, 1)
    os.makedirs(a.out, exist_ok=True)
    manifest_path = os.path.join(a.out, "MANIFEST.json")
    try:
        old = json.load(open(manifest_path))
        earlier = [f for f in old.get("files", []) if isinstance(f, dict) and isinstance(f.get("file"), str)]
    except (OSError, ValueError, AttributeError):
        old, earlier = None, []
    known = {f["file"] for f in earlier}
    settings = {"reasoning": a.with_notes, "subagents": not a.no_subagents, "max_chars": a.max_chars,
                "redact_words": len(a.redact)}
    if a.add and earlier:  # one trace, one set of privacy settings: the files kept must have been made under these
        before = [ct.export_settings({"settings": f.get("settings") or ct.export_settings(old)}) for f in earlier]
        differ = sorted({w for b in before for w in ct.holds_more(b, settings) + ct.holds_more(settings, b)})
        if differ:
            raise Failed("--add keeps files exported with other privacy settings (they differ in: %s): one trace would mix "
                         "them. Export every session again under the same settings, without --add for the first one" % ", ".join(differ), 2)
        kept_paths = [os.path.join(a.out, f["file"]) for f in earlier if os.path.isfile(os.path.join(a.out, f["file"]))]
        _n, again = ct.check(kept_paths) if kept_paths else (0, 0)
        if again:  # everything that ships is scanned, the files kept included
            raise Failed("the check finds %d PROBLEM line(s) in the files that --add keeps (above): export them again" % again, 1)
    for stats in files:
        stats["settings"] = settings
    if a.add:  # --add never replaces a file of the trace, nor one of yours: a name that is taken gets a number
        taken = set(known) | (set(os.listdir(a.out)) if os.path.isdir(a.out) else set())
        for stats in files:
            stem, ext = stats["file"].split(".", 1)
            new, n = stats["file"], 2
            while new in taken:
                new, n = "%s-%d.%s" % (stem, n, ext), n + 1
            if new != stats["file"]:
                os.rename(os.path.join(tmp, stats["file"]), os.path.join(tmp, new))
                sys.stderr.write("--add: %s is the name of a file already in the trace; this export is added as %s (--add never "
                                 "replaces a file; to export this session again in place, run without --add)\n" % (stats["file"], new))
                stats["file"] = new
            taken.add(new)
    if not a.add:  # a file in the trace folder that no earlier export wrote is the user's: never replaced
        theirs = [s["file"] for s in files if s["file"] not in known and os.path.lexists(os.path.join(a.out, s["file"]))]
        if theirs:
            raise Failed("%s in %s/ is not a file of an earlier export (MANIFEST.json does not list it), and this export would replace "
                         "it. Move it out of %s/ first, or export with --add (which takes another name); nothing was written"
                         % (", ".join(theirs), a.out, a.out), 2)
    names = {s["file"] for s in files}
    try:
        for stats in files:
            move_into(os.path.join(tmp, stats["file"]), os.path.join(a.out, stats["file"]))
    except BaseException:  # a move that failed part-way: no file that no manifest lists may stay
        for stats in files:
            if stats["file"] not in known and os.path.exists(os.path.join(a.out, stats["file"])):
                os.remove(os.path.join(a.out, stats["file"]))
        raise
    os.rmdir(tmp)
    kept = (old.get("session_hashes") or {}) if isinstance(old, dict) else {}   # what an earlier export knew stays known: the same salt, both sets
    salt = str(kept.get("salt") or os.urandom(8).hex())
    known = red.sessions | {sid.lower() for _name, sid in jobs if sid}
    manifest = {"tool": "export_trace.py " + VERSION,
                "exported_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                "settings": settings, "redacted": dict(sorted(red.counts.items())),
                # what the scan compares identifiers with: salted hashes of the sessions seen here, never an identifier
                "session_hashes": {"salt": salt, "hashes": sorted(set(kept.get("hashes") or []) | {ct.session_hash(salt, u) for u in known})},
                # the session's own file: named by an export made without --add, and kept by one made with it
                "files": ([f for f in earlier if f["file"] not in names] if a.add else []) + files}
    write_whole(manifest_path, json.dumps(manifest, indent=1) + "\n")
    removed = []
    for f in earlier:  # the earlier export goes, once the new one and its manifest are in place
        path = os.path.join(a.out, f["file"])
        if not a.add and f["file"] not in names and os.path.basename(f["file"]) == f["file"] and os.path.isfile(path):
            os.remove(path)
            removed.append(path)
    listed = {f["file"] for f in manifest["files"]} | {"MANIFEST.json", STATUS_FILE, ".export.lock"}
    yours = sorted(os.path.relpath(os.path.join(root, f), a.out) for root, _dirs, fs in os.walk(a.out) for f in fs)
    yours = [x for x in yours if x not in listed]

    for stats in files:
        print("WROTE %s/%s: %d of %d events, %s to %s" % (a.out, stats["file"], stats["events_written"], stats["events_read"],
                                                         stats["first_event"][:19], stats["last_event"][:19]))
        if stats is files[0]:  # what the trace holds of the conversation after the brief
            print("  included: %d message(s) typed by your user after the brief%s" % (
                stats["user_messages_after_brief"], ": each one that changed the work needs its line in decisions.md"
                if stats["user_messages_after_brief"] else ""))
        for who, count in sorted(stats["other_messages_after_brief"].items()):
            print("  included too: %d message(s) from %s, which your user did not type" % (count, who))
        for kind, n in sorted(stats["dropped"].items()):
            print("  left out: %d x %s" % (n, kind))
    written, warned = sum(f["events_written"] for f in files), 0
    if not a.add and written < FEW_EVENTS:  # --add adds a resumed session to an earlier export: a short one is normal
        warned += 1
        print("WARNING: this export holds only %d event(s)%s. Export a session dedicated to the study whole: your user's requests, "
              "the agent's messages and its work, failed attempts included. Do not cut it down to a few tool calls. Use --from only "
              "to leave out unrelated work that came before the study. If these events are the whole study, nothing to do."
              % (written, " (from the file given with --from)" if a.source else ""))
    if not a.add and not typed:
        warned += 1
        print("WARNING: no message typed by your user is in this export, so the trace does not show what they asked for. If their "
              "request is in the session, export it whole%s. If another agent's message started the work, say so in the README."
              % (", or start the --from copy at their request" if a.source else ""))
    print("Replaced: " + (", ".join("%d %s" % (n, k) for k, n in sorted(red.counts.items())) or "nothing"))
    if removed:
        print("REPLACED the earlier export: removed %s" % ", ".join(removed))
    if a.add and len(manifest["files"]) > len(files):
        print("KEPT from the earlier export (--add): %s" % ", ".join(os.path.join(a.out, f["file"]) for f in manifest["files"][:-len(files)]))
    for x in yours:
        print("KEPT %s: not written by this tool (no manifest lists it), so it was not deleted. It is published with the trace: "
              "read it, or remove it yourself." % os.path.join(a.out, x))
    stricter = ct.holds_more(ct.export_settings(old), settings) if old is not None else []
    held = len(ct.history_objects([a.out], "HEAD")) if stricter and git_top(".") else 0
    if held:
        print("NOTE: this export leaves out more than the earlier one (%s), and git history still holds %d earlier version(s) of "
              "files under %s/: a push publishes them. tools/final_checks.py refuses the hand-in until you publish from a "
              "branch without that history; it prints the commands." % (", ".join(stricter), held, a.out))
    print("Every line parses, and tools/check_trace.py finds no problem in the output.\n"
          "Next: read the file yourself, show your user what it contains (their messages are in it), and export\n"
          "again just before your final commit so the trace reaches your last run.")
    hooks = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], capture_output=True, text=True).stdout.strip()
    if hooks and not os.path.exists(os.path.join(hooks, "pre-commit")):
        print("No pre-commit check is installed in this repository. Install it with the set-up command, from the project root:  "
              "bash <the hf-repro-helper skill's folder>/scripts/install_tools.sh  (a second run adds only what is missing)")
    return "%d file(s) in %s/, %d events, to %s%s" % (len(files), a.out, sum(f["events_written"] for f in files),
                                                      max(f["last_event"] for f in files)[:19],
                                                      " (%d WARNING line(s) above)" % warned if warned else "")


class Failed(Exception):
    """An export that did not happen: the reason (one line) and the exit code."""

    def __init__(self, why, code):
        super().__init__(why)
        self.why, self.code = why, code


def write_status(out, status, why=""):
    """trace/EXPORT-STATUS.json: whether the last export worked, written whole or not at all (a temporary file, then a
    rename). An "ok" names the sha256 of the MANIFEST.json it belongs to; final_checks.py reads both. Raises OSError
    when it cannot be written: the caller must not report an export whose status could not be recorded."""
    os.makedirs(out, exist_ok=True)
    rec = {"status": status, "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "why": why, "tool": "export_trace.py " + VERSION}
    if status == "ok":
        rec["manifest_sha256"] = ct.file_sha256(os.path.join(out, "MANIFEST.json"))
    write_whole(os.path.join(out, STATUS_FILE), json.dumps(rec, indent=1) + "\n")


def take_lock(out):
    """One export at a time into out: a lock file made exclusively, holding this process's id. A lock whose process
    is gone is taken over. Returns its path; exits 2 when another export is running."""
    try:
        os.makedirs(out, exist_ok=True)
    except OSError as e:
        print("EXPORT FAILED: %s/ cannot be made (%s): nothing was exported." % (out, e), flush=True)
        sys.exit(2)
    lock = os.path.join(out, ".export.lock")
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            try:
                pid = int(open(lock).read().strip() or 0)
            except (ValueError, OSError):
                pid = 0
            alive = False
            if pid > 0:
                try:
                    os.kill(pid, 0)
                    alive = True
                except PermissionError:  # a process of another user: it exists
                    alive = True
                except OSError:
                    pass
            if not alive:  # an empty lock, or one whose process is gone: an export that died; its lock goes
                print("TOOK OVER the lock %s: %s." % (lock, "process %d is not running" % pid if pid > 0 else "it names no process"), flush=True)
                with contextlib.suppress(OSError):
                    os.remove(lock)
                continue
            print("EXPORT FAILED: another export into %s/ is running (process %d): wait for it, then run this again." % (out, pid), flush=True)
            sys.exit(2)
        except OSError as e:
            print("EXPORT FAILED: %s cannot be written (%s): nothing was exported." % (lock, e), flush=True)
            sys.exit(2)
        with os.fdopen(fd, "w") as f:
            f.write(str(os.getpid()))
        return lock
    print("EXPORT FAILED: the lock %s could not be taken: nothing was exported." % lock, flush=True)
    sys.exit(2)


def main():
    ct.require_installed(__file__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session-id", default=os.environ.get("LOR_SESSION_ID", ""))
    ap.add_argument("--from", dest="source", help="a raw export file (plain, .gz, .bz2 or .xz), kept OUTSIDE the project")
    ap.add_argument("--name", default="session", help="output name with --from (default: session)")
    ap.add_argument("--out", default="trace", help="output folder (default: trace)")
    ap.add_argument("--redact", action="append", default=[], help="a word or phrase to remove; repeatable")
    ap.add_argument("--max-chars", type=int, default=20000, help="longest tool output kept whole (default 20000)")
    ap.add_argument("--no-subagents", action="store_true")
    ap.add_argument("--gzip", action="store_true", help="write .jsonl.gz")
    ap.add_argument("--add", action="store_true", help="keep the files of the earlier export (another session of the same work); "
                    "without it each export replaces the earlier one")
    ap.add_argument("--with-notes", action="store_true",
                    help="include the agent's recorded notes between tool calls (left out by default): your user's explicit choice")
    ap.add_argument("--no-reasoning", action="store_true", help="the default now: the notes are left out")
    a = ap.parse_args()
    short = [w for w in a.redact if len(w.strip()) < 3]
    if short:  # a word it would not remove must not look removed
        ap.error("--redact %s: a word to remove needs at least 3 characters (shorter ones match inside ordinary words)" % ", ".join(repr(w) for w in short))
    if a.max_chars < 1:
        ap.error("--max-chars %d: give a positive number (the longest tool output kept whole; longer ones keep their start and end)" % a.max_chars)
    if a.with_notes and a.no_reasoning:
        ap.error("--with-notes and --no-reasoning contradict each other: give one")
    lock = take_lock(a.out)
    try:
        try:  # an earlier "ok" goes first: an export that stops part-way must not leave it standing
            write_status(a.out, "running", "an export started and did not finish")
        except OSError as e:
            print("EXPORT FAILED: %s/%s cannot be written (%s): nothing was exported." % (a.out, STATUS_FILE, e), flush=True)
            sys.exit(2)
        try:
            done = export(a)
            write_status(a.out, "ok")
        except Failed as e:
            why, code = e.why, e.code
        except Exception as e:  # anything else is a failed export too, and must say so in the last line
            why, code = "%s: %s" % (type(e).__name__, str(e)[:200]), 1
        else:
            print("EXPORT OK: " + done, flush=True)
            return
        try:
            write_status(a.out, "failed", why)
        except OSError as e:
            why += "; and %s/%s could not record it (%s): it says the export did not finish" % (a.out, STATUS_FILE, e)
        sys.stdout.flush()
        sys.stderr.flush()
        print("EXPORT FAILED: %s. The files in %s/ are not a complete trace of this session (%s/%s says so)."
              % (why.rstrip("."), a.out, a.out, STATUS_FILE), flush=True)
        sys.exit(code)
    finally:
        if lock:
            os.remove(lock)


if __name__ == "__main__":
    main()
