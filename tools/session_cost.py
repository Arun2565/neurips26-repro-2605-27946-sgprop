#!/usr/bin/env python3
"""session_cost.py: a script of the experiment-jobs skill. It runs on this machine; it reads your own session through the lor command.
It adds up the model spend of a Lor session and its subagents, for study budgets.

Usage: python3 tools/session_cost.py [SESSION_ID ...] [--no-subagents] [--budget USD] [--json]

Sums the cost Lor records for each model response (`metrics.cost.amount`, USD) and its
token usage, over each given session (default: $LOR_SESSION_ID) and, recursively, its
subagents. Prints one line per session, totals by model, and, with --budget, what is
left. It reads only the metrics events (`lor session inspect --kind metrics`), never
message content, so it is cheap to run at every budget check.

If a session or its list of subagents cannot be read (a failed command, an empty or malformed reply, a subagent
without an ID, a cost that is NaN, infinite or negative), it prints ERROR on stderr and exits 1, with no total:
an unread cost is unknown, not zero. A metrics line that cannot be read is counted (NOT COUNTED: N lines) and
makes the total a lower bound, exit 3.

Lor compute is not included: add each job's spend from `lor compute get --job-id <id>`
(or the study's compute ledger) to get the total against a tokens-plus-compute budget.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from collections import defaultdict


class Unreadable(Exception):
    """A session (or its subagent list) could not be read: its cost is unknown, never zero."""


def lor_json(*args):
    try:
        p = subprocess.run(["lor", *args], capture_output=True, text=True, errors="replace")
    except OSError as e:
        raise Unreadable("lor %s: %s" % (" ".join(args[:2]), e))
    if p.returncode != 0:
        raise Unreadable("lor %s exited %d: %s" % (" ".join(args[:2]), p.returncode, p.stderr.strip()[:200]))
    try:
        return json.loads(p.stdout)   # an empty reply is not an empty list: it is unread
    except ValueError as e:
        raise Unreadable("lor %s printed no JSON (%s)" % (" ".join(args[:2]), e))


MAX_PAGES = 1000   # pages of one session's subagents (200 each): beyond them the listing is taken as not ending


class PagingError(Exception):
    """A paged lor listing that cannot be trusted to be whole: a reply without its list, or a page token seen twice."""


def lor_pages(read, args, key, max_pages):
    """(the lists of each page, more): pages through a lor listing; the same code in each tool that pages. read(args)
    gives the reply as JSON (or None, or raises). A reply must hold its list under key; a page token seen twice raises
    PagingError (the listing would never end); more is True when max_pages pages were read and another is announced."""
    lists, tokens, token = [], set(), None
    while len(lists) < max_pages:
        d = read(args + (["--page-token", token] if token else []))
        if not isinstance(d, dict) or not isinstance(d.get(key), list):
            raise PagingError("lor %s printed no list of %s (page %d)" % (" ".join(args[:2]), key, len(lists) + 1))
        lists.append(d[key])
        token = d.get("next_page_token")
        if not token:
            return lists, False
        if token in tokens:
            raise PagingError("lor %s gave the same page token twice (page %d): the listing would never end"
                              % (" ".join(args[:2]), len(lists)))
        tokens.add(token)
    return lists, True


def children(sid):
    """Direct subagents of a session, following pagination (lor_pages: a list in each reply, no token twice, a cap)."""
    kids = []
    try:
        pages, more = lor_pages(lambda args: lor_json(*args), ["session", "list", "--parent-session-id", sid, "--page-size", "200"],
                                "sessions", MAX_PAGES)
    except PagingError as e:
        raise Unreadable(str(e))
    if more:
        raise Unreadable("the list of the subagents of %s did not end after %d pages" % (sid, MAX_PAGES))
    for page in pages:
        for s in page:
            kid = (s.get("session_id") or s.get("id")) if isinstance(s, dict) else None
            if not isinstance(kid, str) or not kid:
                raise Unreadable("lor session list printed a subagent without a session ID")
            kids.append((kid, str(s.get("title") or "")))
    return kids


def spend(sid):
    """Totals for one session from its metrics events."""
    err = tempfile.TemporaryFile(mode="w+")
    try:
        p = subprocess.Popen(["lor", "session", "inspect", "--session-id", sid, "--kind", "metrics"],
                             stdout=subprocess.PIPE, stderr=err, text=True, errors="replace")
    except OSError as e:
        raise Unreadable("lor session inspect: %s" % e)
    tot = defaultdict(float)
    by_model = defaultdict(float)
    first = last = ""
    for line in p.stdout:
        if not line.strip():
            continue
        try:
            ev = json.loads(line).get("event") or {}
            m = ev.get("metrics")
            if not m:
                continue
            u = m.get("usage") or {}
            usd = float((m.get("cost") or {}).get("amount") or 0)
            counts = [float(u.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens")]
        except (ValueError, TypeError, AttributeError):
            tot["unread_lines"] += 1   # not dropped silently: counted, and the total becomes a lower bound
            continue
        if not all(math.isfinite(x) and x >= 0 for x in [usd] + counts):   # NaN or a negative cost: no total is right
            p.kill()
            raise Unreadable("a metrics event of session %s has a cost or token count that is not a finite amount of 0 or more "
                             "(%s)" % (sid, ", ".join("%r" % x for x in [usd] + counts if not (math.isfinite(x) and x >= 0))))
        try:
            model = json.loads(ev.get("provider_metadata_json") or "{}").get("providerModelId", "?")
        except ValueError:
            model = "?"
        tot["calls"] += 1
        tot["usd"] += usd
        if not usd and any(float(u.get(k) or 0) for k in ("input_tokens", "output_tokens")):
            tot["unpriced_calls"] += 1  # tokens were used but Lor recorded no price for this model
        for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens"):
            tot[k] += float(u.get(k) or 0)
        by_model[model] += usd
        t = ev.get("created_at") or ""
        first = first or t
        last = t or last
    if p.wait() != 0:
        err.seek(0)
        raise Unreadable("lor session inspect --session-id %s exited %d: %s" % (sid, p.returncode, err.read().strip()[:200]))
    return dict(tot), dict(by_model), first, last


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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sessions", nargs="*", help="session IDs (default: $LOR_SESSION_ID)")
    ap.add_argument("--no-subagents", action="store_true", help="do not include subagents")
    ap.add_argument("--budget", type=float, help="token budget in USD; prints what is left")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    a = ap.parse_args()
    if a.budget is not None and not (math.isfinite(a.budget) and a.budget > 0):   # before anything is read
        print("ERROR: REFUSED, nothing was read: --budget %s is not an amount above 0. NEXT: give your token budget in USD, "
              "e.g. --budget 25, or leave --budget out." % a.budget, flush=True)
        sys.exit(2)
    roots = a.sessions or [os.environ.get("LOR_SESSION_ID", "")]
    if not roots[0]:
        sys.exit("give a session ID or set LOR_SESSION_ID")

    todo, seen, rows = [(r, "", 0) for r in roots], set(), []
    while todo:
        sid, title, depth = todo.pop(0)
        if sid in seen:
            continue
        seen.add(sid)
        try:
            tot, by_model, first, last = spend(sid)
            rows.append({"session_id": sid, "title": title, "depth": depth, "first": first, "last": last,
                         "by_model_usd": by_model, **tot})
            if not a.no_subagents:
                todo += [(k, t, depth + 1) for k, t in children(sid)]
        except Unreadable as e:
            sys.stderr.write("ERROR: session %s cannot be read (%s). Its cost is unknown, not zero: no total is given. NEXT: run this "
                             "again; if it repeats, tell your user that Lor's session listing is failing.\n" % (sid, e))
            sys.exit(1)

    total = sum(r.get("usd", 0) for r in rows)
    models = defaultdict(float)
    for r in rows:
        for k, v in r["by_model_usd"].items():
            models[k] += v
    own = os.environ.get("LOR_SESSION_ID", "")
    others = [r for r in a.sessions if own and r != own]
    unread = int(sum(r.get("unread_lines", 0) for r in rows))
    if a.json:
        print(json.dumps({"total_usd": total, "by_model_usd": models, "budget_usd": a.budget, "sessions": rows,
                          "other_sessions": others, "not_counted_lines": unread, "total_is_lower_bound": bool(unread)},
                         indent=1))
        sys.exit(3 if unread else 0)
    if others:
        print("NOTE: %s %s another session's cost, not your own (you are %s). Run this without a session ID for your own cost."
              % (", ".join(x[:8] for x in others), "is" if len(others) == 1 else "are", own[:8]))
    for r in rows:
        print(f"{'  ' * r['depth']}{r['session_id'][:8]}  ${r.get('usd', 0):8.2f}  {int(r.get('calls', 0)):5d} calls"
              f"  {r.get('input_tokens', 0) / 1e6:7.1f}M in ({r.get('cache_read_tokens', 0) / 1e6:.1f}M cached)"
              f"  {r.get('output_tokens', 0) / 1e3:7.0f}k out  {r['title'][:50]}")
    print("by model: " + ", ".join(f"{k} ${v:.2f}" for k, v in sorted(models.items(), key=lambda x: -x[1])))
    print(f"total: ${total:.2f} over {len(rows)} session(s)")
    unpriced = int(sum(r.get("unpriced_calls", 0) for r in rows))
    if unpriced:
        print(f"UNPRICED: {unpriced} model call(s) used tokens but have no recorded price. The total above is a lower "
              "bound, not the cost: report the token counts, and ask your user for the model's price.")
    if unread:
        print(f"NOT COUNTED: {unread} line(s) of the session's metrics could not be read. The total above is a lower "
              "bound, not the cost.")
    if a.budget is not None:
        note = ("; the unpriced calls are not counted, so less than this is left" if unpriced else "") + (
            "; lines that could not be read are not counted, so less than this is left" if unread else "")
        print(f"budget ${a.budget:.2f}: ${a.budget - total:.2f} left ({100 * total / a.budget:.0f}% used){note}")
    sys.exit(3 if unread else 0)


if __name__ == "__main__":
    main()
