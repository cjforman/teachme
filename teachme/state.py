"""Derived state (SPEC section 2). Pure functions of content + event list."""

from datetime import datetime


def _date(ts):
    return datetime.fromisoformat(ts).date()


def attempts(events):
    return [e for e in events if e.get("type") == "attempt"]


def latest_grades(events):
    """attempt id -> its most recent grade event."""
    out = {}
    for e in events:
        if e.get("type") == "grade":
            out[e["attempt"]] = e
    return out


def result_of(attempt_id, grades):
    g = grades.get(attempt_id)
    return g["result"] if g else "pending"


def claim_state(claim, content, events):
    """Human state of one claim, first match wins."""
    grades = latest_grades(events)
    mine = [a for a in attempts(events) if a.get("claim") == claim["id"]]
    levels = claim.get("levels", [])

    latest = {}  # level -> result of the latest graded attempt at that level
    for a in mine:
        r = result_of(a["id"], grades)
        if r != "pending":
            latest[a.get("level")] = r

    if any(latest.get(lv) in ("fail", "partial") for lv in levels):
        return "failing"
    if levels and all(latest.get(lv) == "pass" for lv in levels):
        pass_dates = {_date(a["ts"]) for a in mine if result_of(a["id"], grades) == "pass"}
        return "held" if len(pass_dates) >= 2 else "demonstrated"
    if mine:
        return "in_progress"
    card_ids = {c["id"] for c in content["cards"] if claim["id"] in c.get("claims", [])}
    if any(e.get("type") == "card_shown" and e.get("card") in card_ids for e in events):
        return "shown"
    return "unseen"


def ledger(content, events):
    """One row per claim: id, statement, agent, human, paper, pending, last_attempt, prerequisite."""
    grades = latest_grades(events)
    rows = []
    for c in content["claims"]:
        mine = [a for a in attempts(events) if a.get("claim") == c["id"]]
        rows.append({
            "id": c["id"],
            "statement": c.get("statement", "").strip(),
            "agent": c.get("agent", {}).get("status", "unverified"),
            "human": claim_state(c, content, events),
            "paper": "not mapped",
            "pending": sum(result_of(a["id"], grades) == "pending" for a in mine),
            "last_attempt": str(_date(mine[-1]["ts"])) if mine else "",
            "prerequisite": bool(c.get("prerequisite", False)),
        })
    return rows


def pending_attempts(events):
    grades = latest_grades(events)
    return [a for a in attempts(events) if result_of(a["id"], grades) == "pending"]


def points_of(item):
    """The item's rubric points as [{id, must}]."""
    return [{"id": p.get("id"), "must": p.get("must")} for p in item.get("point", [])]


def _option(item, i):
    opts = item.get("options", [])
    return opts[i] if isinstance(i, int) and 0 <= i < len(opts) else None


def pending_free(content, events):
    """Every ungraded free attempt, with what the teacher needs to grade it."""
    items = {i["id"]: i for i in content["items"]}
    out = []
    for a in pending_attempts(events):
        if a.get("kind") != "free":
            continue
        item = items.get(a.get("item"), {})
        points = points_of(item)
        out.append({
            "attempt": a["id"], "ts": a["ts"], "session": a.get("session"), "item": a.get("item"),
            "claim": a.get("claim"), "level": a.get("level"),
            "prompt": item.get("prompt", ""), "rubric": item.get("rubric") or [p["must"] for p in points],
            "points": points, "watch_for": item.get("watch_for", []),
            "response": a.get("response"), "confidence": a.get("confidence"),
        })
    return out


def review(content, events):
    """What the teacher must look at by hand, besides ungraded free answers.

    - numeric_fails: wrong numeric answers the app could not diagnose
    - working: mcq and numeric attempts with written working that only the app has graded
    - comments: comments on the teaching with no reply
    - disputes: disputes with no reply and no later teacher grade
    """
    items = {i["id"]: i for i in content["items"]}
    grades = latest_grades(events)
    replied = {e.get("to") for e in events if e.get("type") == "reply"}

    numeric_fails, working = [], []
    for a in attempts(events):
        g = grades.get(a["id"])
        item = items.get(a.get("item"), {})
        if (a.get("kind") == "numeric" and g and g.get("grader") == "app"
                and g.get("result") == "fail" and not g.get("diagnosed")):
            numeric_fails.append({
                "attempt": a["id"], "ts": a["ts"], "item": a.get("item"), "claim": a.get("claim"),
                "prompt": item.get("prompt", ""), "answer": item.get("answer"), "unit": item.get("unit"),
                "explanation": item.get("explanation", ""),
                "response": a.get("response"), "confidence": a.get("confidence"),
                "working": a.get("working"), "points": points_of(item),
            })
        if (a.get("kind") in ("mcq", "numeric") and str(a.get("working") or "").strip()
                and g and g.get("grader") == "app"):
            w = {"attempt": a["id"], "ts": a["ts"], "item": a.get("item"), "claim": a.get("claim"),
                 "kind": a["kind"], "prompt": item.get("prompt", ""), "response": a.get("response"),
                 "working": a["working"], "result": g.get("result"), "feedback": g.get("feedback"),
                 "points": points_of(item)}
            if a["kind"] == "mcq":
                w.update(response_text=_option(item, a.get("response")), answer_text=_option(item, item.get("answer")))
            working.append(w)

    comments = [e for e in events if e.get("type") == "teaching_comment" and e.get("id") not in replied]

    disputes = []
    for k, e in enumerate(events):
        if e.get("type") != "dispute" or e.get("id") in replied:
            continue
        regraded = any(x.get("type") == "grade" and x.get("grader") == "teacher"
                       and x.get("attempt") == e.get("attempt") for x in events[k + 1:])
        if not regraded:
            disputes.append(e)
    return {"numeric_fails": numeric_fails, "working": working, "comments": comments, "disputes": disputes}


def session_complete(session_id, events):
    return any(e.get("type") == "session_end" and e.get("session") == session_id and e.get("completed")
               for e in events)


def next_session(content, events):
    """First ready session, in file order, that is not complete; else None."""
    for s in content["sessions"]:
        if s.get("status") == "ready" and not session_complete(s["id"], events):
            return s
    return None


def unfinished_run(events):
    """(session id, run id) of the latest session_start with no session_end; else None."""
    ended = {e.get("run") for e in events if e.get("type") == "session_end"}
    for e in reversed(events):
        if e.get("type") == "session_start" and e["run"] not in ended:
            return e["session"], e["run"]
    return None


def module_skip(events):
    """The learner's latest `module_skip` event, or None if there is none or a session was
    started after it. Starting a session takes the module up again."""
    for e in reversed(events):
        if e.get("type") == "session_start":
            return None
        if e.get("type") == "module_skip":
            return e
    return None


def step_from_choice(value, current):
    """The step index that a "Go to step" choice names, or None if it names no step up to `current`.

    The list's value is normally a step index. Streamlit sends the chosen label as text and looks
    it up among the labels the server last drew; if the label is not there (it changed after the
    page was drawn, as when an answer is regraded from "wrong" to "partly right") Streamlit hands
    back the label text itself, such as "10. Question: wrong". An emptied box hands back None.
    """
    if isinstance(value, str):
        head = value.split(".", 1)[0].strip()
        value = int(head) - 1 if head.isdigit() else None
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= current else None


def resume_step(run, n_steps, events):
    """First step index with no card_shown or attempt event in this run."""
    done = {e.get("step") for e in events
            if e.get("run") == run and e.get("type") in ("card_shown", "attempt")}
    return next((k for k in range(n_steps) if k not in done), n_steps)
