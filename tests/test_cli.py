import json
import threading
import time

import pytest

from teachme import store
from teachme.cli import main


def add_attempt(unit, aid, kind="free", item="i3", claim="H2"):
    store.append_event(unit, {"type": "attempt", "id": aid, "run": "r", "session": "S1", "step": 4,
                              "item": item, "claim": claim, "level": "explain", "kind": kind,
                              "response": "Each half-life halves it.", "confidence": 2, "elapsed_s": 30})


def test_validate_and_status(unit, capsys):
    assert main(["validate", str(unit)]) == 0
    assert main(["status", str(unit)]) == 0
    assert "H1" in capsys.readouterr().out


def test_grade_appends_teacher_grade(unit):
    add_attempt(unit, "a1")
    assert main(["grade", str(unit), "a1", "--result", "partial", "--feedback", "Half there",
                 "--misconception", "linear"]) == 0
    g = store.read_events(unit)[-1]
    assert g["type"] == "grade" and g["grader"] == "teacher" and g["attempt"] == "a1"
    assert g["result"] == "partial" and g["feedback"] == "Half there" and g["misconception"] == "linear"


def test_grade_refuses_unknown_attempt(unit, capsys):
    add_attempt(unit, "a1")
    before = store.read_events(unit)
    assert main(["grade", str(unit), "nope", "--result", "pass", "--feedback", "x"]) == 1
    assert store.read_events(unit) == before
    assert "nope" in capsys.readouterr().err


def test_grade_missed(unit, capsys):
    add_attempt(unit, "a1")
    assert main(["grade", str(unit), "a1", "--result", "partial", "--feedback", "x", "--missed", "multiply"]) == 0
    assert store.read_events(unit)[-1]["missed"] == ["multiply"]
    assert main(["grade", str(unit), "a1", "--result", "partial", "--feedback", "x", "--missed", " halves, multiply"]) == 0
    assert store.read_events(unit)[-1]["missed"] == ["halves", "multiply"]
    assert main(["grade", str(unit), "a1", "--result", "partial", "--feedback", "x", "--missed", ""]) == 0
    assert store.read_events(unit)[-1]["missed"] == []
    assert main(["grade", str(unit), "a1", "--result", "fail", "--feedback", "x"]) == 0
    assert "missed" not in store.read_events(unit)[-1]
    assert main(["grade", str(unit), "a1", "--result", "pass", "--feedback", "x"]) == 0
    assert store.read_events(unit)[-1]["missed"] == []


def test_grade_refuses_unknown_point(unit, capsys):
    add_attempt(unit, "a1")
    before = store.read_events(unit)
    assert main(["grade", str(unit), "a1", "--result", "fail", "--feedback", "x", "--missed", "halves,divide"]) == 1
    assert store.read_events(unit) == before
    assert "divide" in capsys.readouterr().err  # a point of i2, not of this attempt's item i3


def test_pending_only_ungraded_free(unit, capsys):
    add_attempt(unit, "f1")
    add_attempt(unit, "f2")
    add_attempt(unit, "m1", kind="mcq", item="i1", claim="P1")  # ungraded but not free
    main(["grade", str(unit), "f2", "--result", "pass", "--feedback", "ok"])
    capsys.readouterr()
    assert main(["pending", str(unit)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [p["attempt"] for p in out] == ["f1"]
    assert out[0]["rubric"] and out[0]["watch_for"] and out[0]["prompt"].startswith("In your own words")
    assert out[0]["response"] == "Each half-life halves it." and out[0]["confidence"] == 2
    assert [p["id"] for p in out[0]["points"]] == ["halves", "multiply"] and out[0]["points"][0]["must"]


def test_review_working(unit, capsys):
    store.append_event(unit, {"type": "attempt", "id": "m1", "run": "r", "session": "S1", "step": 0, "item": "i1",
                              "claim": "P1", "level": "recall", "kind": "mcq", "response": 2, "confidence": 3,
                              "elapsed_s": 5, "working": "ln of the exponent"})
    store.append_event(unit, {"type": "grade", "attempt": "m1", "result": "fail", "grader": "app",
                              "feedback": "Not this one.", "missed": ["undo", "whole"]})
    assert main(["review", str(unit)]) == 0
    w = json.loads(capsys.readouterr().out)["working"]
    assert [x["attempt"] for x in w] == ["m1"] and w[0]["working"] == "ln of the exponent"
    assert w[0]["response_text"] == "$\\ln 3$" and w[0]["answer_text"] == "$3$" and w[0]["result"] == "fail"
    assert [p["id"] for p in w[0]["points"]] == ["undo", "whole"]
    main(["grade", str(unit), "m1", "--result", "fail", "--feedback", "Read it.", "--missed", "whole"])
    capsys.readouterr()
    main(["review", str(unit)])
    assert json.loads(capsys.readouterr().out)["working"] == []


def test_idea_writes_ideas_md(unit):
    assert main(["idea", str(unit), "--text", "Try it with carbon-14", "--origin", "agent"]) == 0
    ev = store.read_events(unit)[-1]
    assert ev["type"] == "idea" and ev["origin"] == "agent" and ev["id"]
    text = (store.teacher_root(unit) / "ideas.md").read_text(encoding="utf-8")
    assert "Try it with carbon-14" in text and "demo.H1" in text


def test_note(unit):
    assert main(["note", str(unit), "--text", "hello"]) == 0
    assert store.read_events(unit)[-1] == {**store.read_events(unit)[-1], "type": "note", "author": "teacher"}


def wait_while(unit, later):
    """Run `wait` on the unit while `later` runs beside it. `wait` has no time limit of its own,
    so the test gives up after 10 seconds instead of hanging. Returns wait's exit code."""
    codes = []
    waiting = threading.Thread(target=lambda: codes.append(main(["wait", str(unit)])), daemon=True)
    waiting.start()
    later()
    waiting.join(10)
    assert not waiting.is_alive(), "wait did not return"
    return codes[0]


def test_wait_has_no_time_limit(unit, capsys):
    with pytest.raises(SystemExit):   # the old option is refused
        main(["wait", str(unit), "--timeout", "5"])
    assert "--timeout" in capsys.readouterr().err
    waiting = threading.Thread(target=lambda: main(["wait", str(unit)]), daemon=True)
    waiting.start()
    waiting.join(2.5)
    assert waiting.is_alive()   # still waiting: nothing has ended
    store.append_event(unit, {"type": "session_end", "run": "r", "session": "S1", "elapsed_s": 1, "completed": True})
    waiting.join(10)
    assert not waiting.is_alive()


def test_wait_sees_new_session_end(unit, capsys):
    add_attempt(unit, "f1")
    store.append_event(unit, {"type": "session_end", "run": "old", "session": "S1", "elapsed_s": 1,
                              "completed": True})  # older than the command: ignored

    def later():
        time.sleep(1.5)
        store.append_event(unit, {"type": "session_end", "run": "r", "session": "S1", "elapsed_s": 60,
                                  "completed": True})

    assert wait_while(unit, later) == 0
    out = capsys.readouterr().out
    assert '"session_end"' in out and '"old"' not in out and "pending attempts: 1" in out


def test_wait_sees_a_module_skip_and_status_reports_it(unit, capsys):
    def later():
        time.sleep(0.5)  # the app's order: the skip, then the end of the open run
        store.append_event(unit, {"type": "module_skip", "id": "k", "reason": "I know this already"})
        store.append_event(unit, {"type": "session_end", "run": "r", "session": "S1", "elapsed_s": 60,
                                  "completed": False})

    assert wait_while(unit, later) == 0
    out = capsys.readouterr().out
    assert '"module_skip"' in out and '"session_end"' not in out and "pending attempts: 0" in out

    assert main(["status", str(unit)]) == 0
    assert "module skipped by the learner on 20" in capsys.readouterr().out
    assert "I know this already" in store.read_events(unit)[-2]["reason"]
    store.append_event(unit, {"type": "session_start", "session": "S1", "run": "r2"})  # taken up again
    assert main(["status", str(unit)]) == 0
    assert "module skipped" not in capsys.readouterr().out


def test_review_and_reply(unit, capsys):
    store.append_event(unit, {"type": "teaching_comment", "id": "c1", "text": "Asked for 2 places, showed 3",
                              "session": "S1", "step": 2, "ref": "item:i2"})
    assert main(["review", str(unit)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [c["id"] for c in out["comments"]] == ["c1"] and out["numeric_fails"] == [] and out["disputes"] == []

    assert main(["reply", str(unit), "nope", "--text", "x"]) == 1
    assert "nope" in capsys.readouterr().err
    assert main(["reply", str(unit), "c1", "--text", "Fixed: the key now shows 2 places."]) == 0
    ev = store.read_events(unit)[-1]
    assert ev["type"] == "reply" and ev["to"] == "c1" and ev["author"] == "teacher"
    capsys.readouterr()
    main(["review", str(unit)])
    assert json.loads(capsys.readouterr().out)["comments"] == []
