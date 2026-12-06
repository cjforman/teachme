"""Command line (SPEC section 4): python -m teachme <command> <unit_dir> [options]."""

import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from teachme import state, store
from teachme.validate import validate


def cmd_validate(args, content):
    errors, warnings = validate(content)
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error: {e}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def cmd_status(args, content):
    rows = state.ledger(content, store.read_events(args.unit))
    head = ("claim", "Agent", "Human", "pending", "last attempt")
    table = [head] + [(r["id"] + (" (prereq)" if r["prerequisite"] else ""), r["agent"], r["human"],
                       str(r["pending"]), r["last_attempt"] or "-") for r in rows]
    widths = [max(len(row[i]) for row in table) for i in range(len(head))]
    for row in table:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip())
    skip = state.module_skip(store.read_events(args.unit))
    if skip:
        print(f"module skipped by the learner on {skip['ts'][:10]}"
              + (f": {skip['reason']}" if skip.get("reason") else ""))
    return 0


def cmd_pending(args, content):
    print(json.dumps(state.pending_free(content, store.read_events(args.unit)), ensure_ascii=False, indent=2))
    return 0


def cmd_grade(args, content):
    events = store.read_events(args.unit)
    attempt = next((a for a in state.attempts(events) if a["id"] == args.attempt_id), None)
    if attempt is None:
        print(f"error: no attempt with id {args.attempt_id!r}", file=sys.stderr)
        return 1
    ev = {"type": "grade", "attempt": args.attempt_id, "result": args.result,
          "grader": "teacher", "feedback": args.feedback}
    if args.misconception:
        ev["misconception"] = args.misconception
    if args.missed is not None:
        missed = [m.strip() for m in args.missed.split(",") if m.strip()]
        item = next((i for i in content["items"] if i.get("id") == attempt.get("item")), {})
        bad = [m for m in missed if m not in {p["id"] for p in state.points_of(item)}]
        if bad:
            print(f"error: item {attempt.get('item')} has no point {', '.join(bad)}", file=sys.stderr)
            return 1
        ev["missed"] = missed
    elif args.result == "pass":
        ev["missed"] = []
    print(json.dumps(store.append_event(args.unit, ev), ensure_ascii=False))
    return 0


def cmd_review(args, content):
    print(json.dumps(state.review(content, store.read_events(args.unit)), ensure_ascii=False, indent=2))
    return 0


def cmd_reply(args, content):
    events = store.read_events(args.unit)
    if not any(e.get("type") in ("teaching_comment", "dispute") and e.get("id") == args.to_id for e in events):
        print(f"error: no comment or dispute with id {args.to_id!r}", file=sys.stderr)
        return 1
    print(json.dumps(store.append_event(args.unit, {"type": "reply", "to": args.to_id, "text": args.text,
                                                    "author": "teacher"}), ensure_ascii=False))
    return 0


def cmd_idea(args, content):
    ev = store.append_event(args.unit, {"type": "idea", "id": str(uuid.uuid4()),
                                        "text": args.text, "origin": args.origin})
    path = store.write_ideas(args.unit)
    print(json.dumps(ev, ensure_ascii=False))
    print(f"wrote {path}")
    return 0


def cmd_note(args, content):
    print(json.dumps(store.append_event(args.unit, {"type": "note", "text": args.text, "author": "teacher"}),
                     ensure_ascii=False))
    return 0


def cmd_wait(args, content, poll_s=1.0):
    """Block until a session_end or a module_skip appended after this command started appears.
    The app logs a skip before it closes the open run, so a skip is always the event printed."""
    seen = len(store.read_events(args.unit))
    deadline = None if args.timeout is None else time.monotonic() + args.timeout
    while True:
        events = store.read_events(args.unit)
        for ev in events[seen:]:
            if ev.get("type") in ("session_end", "module_skip"):
                print(json.dumps(ev, ensure_ascii=False))
                print(f"pending attempts: {len(state.pending_attempts(events))}")
                return 0
        seen = len(events)
        if deadline is not None and time.monotonic() >= deadline:
            print("timeout: no session_end or module_skip", file=sys.stderr)
            return 2
        time.sleep(poll_s if deadline is None else max(0.0, min(poll_s, deadline - time.monotonic())))


def cmd_app(args, content):
    app = Path(__file__).with_name("serve.py")  # the launcher: the page, and the unit's source files
    cmd = [sys.executable, "-m", "streamlit", "run", str(app), "--server.port", str(args.port),
           "--server.address", "localhost", "--browser.gatherUsageStats", "false",
           "--", "--unit", str(Path(args.unit).resolve())]
    return subprocess.call(cmd)


def build_parser():
    p = argparse.ArgumentParser(prog="teachme")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, func, help_):
        sp = sub.add_parser(name, help=help_)
        sp.add_argument("unit", help="unit directory")
        sp.set_defaults(func=func)
        return sp

    add("validate", cmd_validate, "check the content files")
    add("status", cmd_status, "print the ledger")
    add("pending", cmd_pending, "print ungraded free attempts as JSON")
    g = add("grade", cmd_grade, "append a teacher grade")
    g.add_argument("attempt_id")
    g.add_argument("--result", required=True, choices=["pass", "partial", "fail"])
    g.add_argument("--feedback", required=True)
    g.add_argument("--misconception")
    g.add_argument("--missed", help='comma-separated point ids that were missed; "" for none')
    add("review", cmd_review, "print undiagnosed numeric fails, working to read, unanswered comments and "
                              "open disputes as JSON")
    r = add("reply", cmd_reply, "answer a comment on the teaching, or a dispute")
    r.add_argument("to_id")
    r.add_argument("--text", required=True)
    i = add("idea", cmd_idea, "log an idea and rewrite ideas.md")
    i.add_argument("--text", required=True)
    i.add_argument("--origin", default="human", choices=["human", "agent"])
    n = add("note", cmd_note, "append a teacher note")
    n.add_argument("--text", required=True)
    w = add("wait", cmd_wait, "block until the next session_end or module_skip")
    w.add_argument("--timeout", type=float, default=None)
    a = add("app", cmd_app, "launch the Streamlit app")
    a.add_argument("--port", type=int, default=8765)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        content = store.load_unit(args.unit)
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return args.func(args, content)
