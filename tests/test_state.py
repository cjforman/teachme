from teachme import state

CLAIM = {"id": "X", "levels": ["explain", "apply"], "agent": {"status": "verified"}}
CONTENT = {
    "unit": {}, "claims": [CLAIM, {"id": "Y", "levels": ["recall"], "prerequisite": True}],
    "cards": [{"id": "c1", "claims": ["X"]}], "items": [], "sessions": [],
}
_n = 0


def att(level, day="2026-11-01", claim="X", kind="mcq"):
    global _n
    _n += 1
    return {"ts": f"{day}T10:00:{_n % 60:02d}+00:00", "type": "attempt", "id": f"a{_n}", "run": "r",
            "session": "S1", "step": _n, "item": "i", "claim": claim, "level": level, "kind": kind,
            "response": 0, "confidence": 3, "elapsed_s": 5}


def grade(a, result, grader="app"):
    return {"ts": a["ts"], "type": "grade", "attempt": a["id"], "result": result, "grader": grader, "feedback": ""}


def human(events):
    return state.claim_state(CLAIM, CONTENT, events)


def test_unseen():
    assert human([]) == "unseen"


def test_shown():
    assert human([{"ts": "2026-11-01T10:00:00+00:00", "type": "card_shown", "card": "c1"}]) == "shown"


def test_in_progress_pending_only():
    assert human([att("explain")]) == "in_progress"


def test_in_progress_some_levels_passed():
    a = att("explain")
    assert human([a, grade(a, "pass")]) == "in_progress"


def test_failing_on_fail_and_on_partial():
    a, b = att("explain"), att("apply")
    assert human([a, grade(a, "pass"), b, grade(b, "fail")]) == "failing"
    assert human([a, grade(a, "pass"), b, grade(b, "partial")]) == "failing"


def test_failing_wins_over_later_pending():
    a, b = att("apply"), att("apply")
    assert human([a, grade(a, "fail"), b]) == "failing"


def test_demonstrated_same_day():
    a, b = att("explain"), att("apply")
    assert human([a, grade(a, "pass"), b, grade(b, "pass")]) == "demonstrated"


def test_held_two_dates():
    a, b = att("explain", "2026-11-01"), att("apply", "2026-11-03")
    assert human([a, grade(a, "pass"), b, grade(b, "pass")]) == "held"


def test_latest_graded_attempt_decides():
    a, b = att("apply"), att("apply")
    e = att("explain")
    assert human([e, grade(e, "pass"), a, grade(a, "fail"), b, grade(b, "pass")]) == "demonstrated"


def test_regrade_latest_grade_wins():
    a, e = att("apply"), att("explain")
    evs = [e, grade(e, "pass"), a, grade(a, "fail"), grade(a, "pass", "teacher")]
    assert human(evs) == "demonstrated"


def test_card_shown_never_more_than_shown():
    evs = [{"ts": "2026-11-01T10:00:00+00:00", "type": "card_shown", "card": "c1"}] * 5
    assert human(evs) == "shown"


def test_ledger_pending_and_last_attempt():
    a, b, c = att("explain", "2026-11-01"), att("apply", "2026-11-04"), att("recall", "2026-11-02", claim="Y")
    rows = {r["id"]: r for r in state.ledger(CONTENT, [a, grade(a, "pass"), b, c])}
    assert rows["X"]["pending"] == 1 and rows["X"]["last_attempt"] == "2026-11-04"
    assert rows["Y"]["pending"] == 1 and rows["Y"]["prerequisite"] is True
    assert rows["X"]["agent"] == "verified" and rows["Y"]["agent"] == "unverified"
    assert rows["X"]["paper"] == "not mapped"


def test_pending_free_only_ungraded_free():
    content = dict(CONTENT, items=[{"id": "i", "prompt": "P", "rubric": ["r"], "watch_for": ["w"]}])
    f1, f2, m = att("explain", kind="free"), att("explain", kind="free"), att("apply")
    out = state.pending_free(content, [f1, f2, grade(f2, "pass", "teacher"), m])
    assert [p["attempt"] for p in out] == [f1["id"]]
    assert out[0]["rubric"] == ["r"] and out[0]["prompt"] == "P" and out[0]["confidence"] == 3
    assert out[0]["points"] == []


def test_pending_free_rubric_from_points():
    pts = [{"id": "a", "must": "Say A", "why": "w"}, {"id": "b", "must": "Say B", "why": "w"}]
    content = dict(CONTENT, items=[{"id": "i", "prompt": "P", "point": pts}])
    out = state.pending_free(content, [att("explain", kind="free")])
    assert out[0]["rubric"] == ["Say A", "Say B"]
    assert out[0]["points"] == [{"id": "a", "must": "Say A"}, {"id": "b", "must": "Say B"}]


def test_next_session():
    content = dict(CONTENT, sessions=[{"id": "S0", "status": "draft"}, {"id": "S1", "status": "ready"},
                                      {"id": "S2", "status": "ready"}])
    assert state.next_session(content, [])["id"] == "S1"
    not_done = {"ts": "x", "type": "session_end", "session": "S1", "run": "r", "completed": False}
    assert state.next_session(content, [not_done])["id"] == "S1"
    done = dict(not_done, completed=True)
    assert state.next_session(content, [done])["id"] == "S2"
    done2 = dict(done, session="S2", run="r2")
    assert state.next_session(content, [done, done2]) is None


def test_unfinished_run_and_resume_step():
    start = {"ts": "t", "type": "session_start", "session": "S1", "run": "r1"}
    shown = {"ts": "t", "type": "card_shown", "run": "r1", "step": 0, "card": "c1"}
    a = dict(att("apply"), run="r1", step=1)
    assert state.unfinished_run([start, shown, a]) == ("S1", "r1")
    assert state.resume_step("r1", 4, [start, shown, a]) == 2
    end = {"ts": "t", "type": "session_end", "session": "S1", "run": "r1", "completed": False}
    assert state.unfinished_run([start, end]) is None


def test_review_lists_what_needs_the_teacher():
    content = {**CONTENT, "items": [{"id": "i", "prompt": "P?", "answer": 2.0, "unit": "m", "explanation": "E"}]}
    undiag, sign, regraded = att("apply", kind="numeric"), att("apply", kind="numeric"), att("apply", kind="numeric")
    events = [
        undiag, {**grade(undiag, "fail"), "diagnosed": False},
        sign, {**grade(sign, "partial"), "diagnosed": True},
        regraded, {**grade(regraded, "fail"), "diagnosed": False}, grade(regraded, "partial", grader="teacher"),
        {"ts": "t", "type": "teaching_comment", "id": "c1", "text": "Card 2 is unclear"},
        {"ts": "t", "type": "teaching_comment", "id": "c2", "text": "Answered one"},
        {"ts": "t", "type": "reply", "to": "c2", "text": "Fixed", "author": "teacher"},
        {"ts": "t", "type": "dispute", "id": "d1", "attempt": undiag["id"], "text": "I was right"},
        {"ts": "t", "type": "dispute", "id": "d2", "attempt": sign["id"], "text": "Unfair"},
        grade(sign, "pass", grader="teacher"),
    ]
    r = state.review(content, events)
    assert [n["attempt"] for n in r["numeric_fails"]] == [undiag["id"]]
    assert r["numeric_fails"][0]["answer"] == 2.0 and r["numeric_fails"][0]["prompt"] == "P?"
    assert r["numeric_fails"][0]["working"] is None and r["numeric_fails"][0]["points"] == []
    assert r["working"] == []
    assert [c["id"] for c in r["comments"]] == ["c1"]
    assert [d["id"] for d in r["disputes"]] == ["d1"]


def test_review_working_needs_text_and_an_app_grade():
    content = {**CONTENT, "items": [{"id": "i", "prompt": "P?", "answer": 2.0,
                                     "point": [{"id": "p", "must": "M", "why": "W"}]}]}
    shown, blank, free = (dict(att("apply", kind="numeric"), working="2 = 1 + 1"),
                          dict(att("apply", kind="numeric"), working="  "), dict(att("explain", kind="free"), working="x"))
    regraded = dict(att("apply", kind="numeric"), working="guess")
    events = [shown, grade(shown, "partial"), blank, grade(blank, "pass"), free, grade(free, "pass"),
              regraded, grade(regraded, "fail"), grade(regraded, "fail", grader="teacher")]
    w = state.review(content, events)["working"]
    assert [x["attempt"] for x in w] == [shown["id"]]
    assert w[0]["working"] == "2 = 1 + 1" and w[0]["result"] == "partial" and w[0]["kind"] == "numeric"
    assert w[0]["points"] == [{"id": "p", "must": "M"}] and "response_text" not in w[0]


def test_step_from_choice():
    f = state.step_from_choice
    assert f(0, 13) == 0 and f(13, 13) == 13
    assert f(14, 13) is None and f(-1, 13) is None  # no step ahead of the current one
    # Streamlit hands back the label text when the label is not among those it last drew
    assert f("10. Question: wrong", 13) == 9
    assert f("1. Where this session is going", 13) == 0
    assert f("99. No such step", 13) is None
    assert f("Question", 13) is None and f("", 13) is None
    assert f(None, 13) is None and f(True, 13) is None and f(2.0, 13) is None


def test_module_skip_lasts_until_a_session_is_started():
    skip = {"type": "module_skip", "id": "k", "ts": "2026-12-02T10:00:00+00:00"}
    start = {"type": "session_start", "session": "S1", "run": "R"}
    end = {"type": "session_end", "session": "S1", "run": "R", "completed": False}
    assert state.module_skip([]) is None and state.module_skip([start, end]) is None
    assert state.module_skip([start, skip, end]) == skip   # the open run is closed after the skip
    assert state.module_skip([skip, start]) is None        # the module was taken up again
    later = {**skip, "id": "k2"}
    assert state.module_skip([skip, start, end, later]) == later
