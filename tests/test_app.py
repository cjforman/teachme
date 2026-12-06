from collections import Counter

from streamlit.testing.v1 import AppTest

from conftest import ROOT
from teachme import state, store

APP = str(ROOT / "teachme" / "app.py")


def test_walk_a_whole_session(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.button(key="start").click().run()
    run = at.session_state["run"]

    # step 0: mcq (authored answer index 1); park a thought mid-answer first
    at.radio(key=f"ans_{run}_0").set_value(1).run()
    at.sidebar.text_area(key="park_text").set_value("What about decay chains?")
    at.sidebar.button(key="park").click().run()
    assert at.session_state["step"] == 0 and at.radio(key=f"ans_{run}_0").value == 1
    assert at.button(key=f"submit_{run}_0").disabled  # no confidence yet
    at.radio(key=f"conf_{run}_0").set_value(3).run()
    assert not any("is the inverse of" in m.value for m in at.markdown)  # no explanation before grading
    at.button(key=f"submit_{run}_0").click().run()
    assert any("is the inverse of" in m.value for m in at.markdown)
    assert any(s.value == "Right." for s in at.success)
    at.button(key=f"cont_{run}_0").click().run()

    # step 1: card
    at.button(key=f"cont_{run}_1").click().run()

    # step 2: numeric
    at.text_input(key=f"ans_{run}_2").input("6.93")
    at.radio(key=f"conf_{run}_2").set_value(4).run()
    at.button(key=f"submit_{run}_2").click().run()
    at.button(key=f"cont_{run}_2").click().run()

    # step 3: card
    at.button(key=f"cont_{run}_3").click().run()

    # step 4: free; the explanation must not appear
    at.text_area(key=f"ans_{run}_4").input("Each half-life halves what is left, so they multiply.")
    at.radio(key=f"conf_{run}_4").set_value(2).run()
    at.button(key=f"submit_{run}_4").click().run()
    assert any("Saved for the teacher" in s.value for s in at.success)
    assert not any("independent of the amount" in m.value for m in at.markdown)
    at.button(key=f"cont_{run}_4").click().run()
    assert not at.exception
    assert any("Tell the teacher" in m.value for m in at.markdown)

    events = store.read_events(unit)
    types = Counter(e["type"] for e in events)
    assert types["session_start"] == 1 and types["card_shown"] == 2 and types["attempt"] == 3
    grades = [e for e in events if e["type"] == "grade"]
    assert len(grades) == 2 and all(g["grader"] == "app" and g["result"] == "pass" for g in grades)
    mcq = next(e for e in events if e["type"] == "attempt" and e["kind"] == "mcq")
    assert mcq["response"] == 1 and mcq["confidence"] == 3
    idea = next(e for e in events if e["type"] == "idea")
    assert idea["session"] == "S1" and idea["step"] == 0
    end = [e for e in events if e["type"] == "session_end"]
    assert len(end) == 1 and end[0]["completed"] is True and end[0]["run"] == run


def test_resume_unfinished_run(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    store.append_event(unit, {"type": "session_start", "session": "S1", "run": "R"})
    store.append_event(unit, {"type": "attempt", "id": "a", "run": "R", "session": "S1", "step": 0,
                              "item": "i1", "claim": "P1", "level": "recall", "kind": "mcq",
                              "response": 1, "confidence": 3, "elapsed_s": 3})
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.session_state["run"] == "R" and at.session_state["step"] == 1
    at.button(key="stop_R").click().run()
    end = store.read_events(unit)[-1]
    assert end["type"] == "session_end" and end["completed"] is False


def test_no_unit_shows_error(monkeypatch):
    monkeypatch.delenv("TEACHME_UNIT", raising=False)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.error and "No unit" in at.error[0].value


def test_comment_on_the_teaching_keeps_the_answer(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button(key="start").click().run()
    run = at.session_state["run"]
    at.radio(key=f"ans_{run}_0").set_value(1).run()
    at.sidebar.text_area(key="comment_text").set_value("The question is ambiguous.")
    at.sidebar.button(key="comment").click().run()
    assert at.session_state["step"] == 0 and at.radio(key=f"ans_{run}_0").value == 1
    assert any("Sent to the teacher" in c.value for c in at.sidebar.caption)
    ev = store.read_events(unit)[-1]
    assert ev["type"] == "teaching_comment" and ev["text"] == "The question is ambiguous."
    assert ev["session"] == "S1" and ev["step"] == 0 and ev["ref"] == "item:i1" and ev["id"]
    assert not any(e["type"] == "idea" for e in store.read_events(unit))

    store.append_event(unit, {"type": "reply", "to": ev["id"], "text": "Reworded.", "author": "teacher"})
    at.sidebar.radio(key="page").set_value("Comments").run()
    assert not at.exception
    assert any("The question is ambiguous." in m.value for m in at.markdown)
    assert any("Reworded." in i.value for i in at.info)


def test_numeric_near_miss_says_what_was_right(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    store.append_event(unit, {"type": "session_start", "session": "S1", "run": "R"})
    store.append_event(unit, {"type": "attempt", "id": "a", "run": "R", "session": "S1", "step": 0,
                              "item": "i1", "claim": "P1", "level": "recall", "kind": "mcq",
                              "response": 1, "confidence": 3, "elapsed_s": 3})
    store.append_event(unit, {"type": "card_shown", "run": "R", "session": "S1", "step": 1, "card": "c1",
                              "dwell_s": 1})
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.session_state["step"] == 2
    at.text_input(key="ans_R_2").input("-6.93")
    at.radio(key="conf_R_2").set_value(3).run()
    at.button(key="submit_R_2").click().run()
    assert not at.exception and not at.error
    assert any("size is right" in w.value and "6.93 min" in w.value for w in at.warning)
    g = store.read_events(unit)[-1]
    assert g["type"] == "grade" and g["result"] == "partial" and g["diagnosed"] is True
    assert "6.931" not in g["feedback"] and "±" not in g["feedback"]


def test_numeric_answer_in_powers_of_ten(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 2)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input(key="ans_R_2").input("7 times ten")
    at.radio(key="conf_R_2").set_value(3).run()
    at.button(key="submit_R_2").click().run()
    assert any("not read as one number" in w.value for w in at.warning)
    assert store.read_events(unit)[-1]["type"] != "attempt"       # nothing was submitted
    at.text_input(key="ans_R_2").input("0.7 x 10^1").run()         # the key is 6.93: 7 is that, rounded
    at.button(key="submit_R_2").click().run()
    assert not at.exception and any(s.value == "Right." for s in at.success)
    attempt, grade = store.read_events(unit)[-2:]
    assert attempt["response"] == 7.0 and grade["result"] == "pass"


def start_at_step(unit, step):
    """A run R of S1 with steps before `step` done (step 0 mcq, 1 card, 2 numeric, 3 card, 4 free)."""
    store.append_event(unit, {"type": "session_start", "session": "S1", "run": "R"})
    done = [{"type": "attempt", "id": "a", "run": "R", "session": "S1", "step": 0, "item": "i1", "claim": "P1",
             "level": "recall", "kind": "mcq", "response": 1, "confidence": 3, "elapsed_s": 3},
            {"type": "card_shown", "run": "R", "session": "S1", "step": 1, "card": "c1", "dwell_s": 1},
            {"type": "attempt", "id": "b", "run": "R", "session": "S1", "step": 2, "item": "i2", "claim": "H1",
             "level": "apply", "kind": "numeric", "response": 6.93, "confidence": 3, "elapsed_s": 3},
            {"type": "card_shown", "run": "R", "session": "S1", "step": 3, "card": "c2", "dwell_s": 1}]
    for ev in done[:step]:
        store.append_event(unit, ev)


def test_look_back_shows_cards_and_results_and_logs_nothing(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 3)  # now on step 3, a card
    store.append_event(unit, {"type": "grade", "attempt": "b", "grader": "app", "result": "pass",
                              "feedback": "Right.", "diagnosed": True, "missed": []})
    n_events = len(store.read_events(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.session_state["step"] == 3 and at.button(key="cont_R_3")
    assert at.button(key="fwd_R_3_3").disabled  # nothing ahead of the current step can be opened

    at.button(key="back_R_3_3").click().run()  # step 2: the numeric question, answered and marked
    assert not at.exception and at.session_state["view"] == 2 and at.session_state["step"] == 3
    assert at.text_input(key="past_ans_R_2").value == "6.93" and at.text_input(key="past_ans_R_2").disabled
    assert any(s.value == "Right." for s in at.success)
    assert any("What full marks needed" in m.value for m in at.markdown)
    assert not any(b.key in ("cont_R_2", "cont_R_3", "submit_R_2") for b in at.button)
    assert any("Looking back at step 3. You are on step 4." in i.value for i in at.info)

    at.button(key="back_R_3_2").click().run()  # step 1: a card
    assert any(h.value == "Halving time does not depend on where you start" for h in at.subheader)
    assert not any(b.key == "cont_R_1" for b in at.button)

    at.selectbox(key="goto_R_3_1").set_value(0).run()  # step 0: answered, not marked in this log
    assert at.session_state["view"] == 0 and at.radio(key="past_ans_R_0").value == 1
    assert any("Not marked yet" in i.value for i in at.info)
    assert at.button(key="back_R_3_0").disabled
    labels = [at.selectbox(key="goto_R_3_0").format_func(j) for j in range(4)]
    assert labels[0] == "1. Question: waiting for the teacher" and labels[2] == "3. Question: right"

    at.button(key="fwd_R_3_0").click().run()
    assert at.session_state["view"] == 1
    at.button(key="return_R_3").click().run()
    assert "view" not in at.session_state and at.button(key="cont_R_3")
    assert len(store.read_events(unit)) == n_events  # looking back wrote nothing

    at.button(key="cont_R_3").click().run()  # and the session carries on
    assert at.session_state["step"] == 4 and store.read_events(unit)[-1]["type"] == "card_shown"


def test_go_to_step_takes_a_label_and_ignores_an_empty_box(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 3)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.selectbox(key="goto_R_3_3").set_value(None).run()  # emptied on the current step: stay there
    assert not at.exception and "view" not in at.session_state and at.button(key="cont_R_3")
    at.button(key="back_R_3_3").click().run()
    at.selectbox(key="goto_R_3_2").set_value(None).run()  # emptied while looking back: stay there too
    assert not at.exception and at.session_state["view"] == 2
    at.selectbox(key="goto_R_3_2").set_value(0).run()
    assert not at.exception and at.session_state["view"] == 0


def test_typed_answer_survives_looking_back(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 2)  # now on step 2, the numeric question, not answered
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input(key="ans_R_2").input("6.93")
    at.text_area(key="work_R_2").input("ln 2 over the rate")
    at.radio(key="conf_R_2").set_value(4).run()
    at.button(key="back_R_2_2").click().run()  # look at the card before the question
    assert at.session_state["view"] == 1 and not any(t.key == "ans_R_2" for t in at.text_input)
    at.sidebar.text_area(key="comment_text").set_value("This card needs the table.")
    at.sidebar.button(key="comment").click().run()
    comment = store.read_events(unit)[-1]
    assert comment["type"] == "teaching_comment" and comment["step"] == 1 and comment["ref"] == "card:c1"
    at.button(key="return_R_2").click().run()
    assert at.text_input(key="ans_R_2").value == "6.93" and at.radio(key="conf_R_2").value == 4
    assert at.text_area(key="work_R_2").value == "ln 2 over the rate"
    at.button(key="submit_R_2").click().run()
    attempt = next(e for e in store.read_events(unit) if e["type"] == "attempt" and e["step"] == 2)
    assert attempt["response"] == 6.93 and attempt["working"] == "ln 2 over the rate"


def test_working_is_saved_and_survives_park(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button(key="start").click().run()
    run = at.session_state["run"]
    at.radio(key=f"ans_{run}_0").set_value(1).run()
    at.text_area(key=f"work_{run}_0").input("ln undoes exp, so the exponent comes down.").run()
    at.sidebar.text_area(key="park_text").set_value("Logs in other bases?")
    at.sidebar.button(key="park").click().run()
    assert at.text_area(key=f"work_{run}_0").value == "ln undoes exp, so the exponent comes down."
    at.radio(key=f"conf_{run}_0").set_value(3).run()
    at.button(key=f"submit_{run}_0").click().run()
    assert at.text_area(key=f"work_{run}_0").disabled
    events = store.read_events(unit)
    a = next(e for e in events if e["type"] == "attempt")
    assert a["working"] == "ln undoes exp, so the exponent comes down."
    g = events[-1]
    assert g["type"] == "grade" and g["missed"] == []
    # multiple choice: the points are what the answer rests on, not marks to earn
    assert any("What the right answer rests on" in m.value for m in at.markdown)
    assert not any("What full marks needed" in m.value for m in at.markdown)
    assert any(m.value.startswith("✓") for m in at.markdown) and not any(m.value.startswith("✗") for m in at.markdown)
    at.sidebar.radio(key="page").set_value("Feedback").run()
    assert any(m.value == "**Your working:** ln undoes exp, so the exponent comes down." for m in at.markdown)


def test_rubric_after_numeric_near_miss(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 2)
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_input(key="ans_R_2").input("0.0693")
    at.radio(key="conf_R_2").set_value(3).run()
    assert not any("What full marks needed" in m.value for m in at.markdown)
    at.button(key="submit_R_2").click().run()
    assert not at.exception
    g = store.read_events(unit)[-1]
    assert g["type"] == "grade" and g["missed"] == ["divide"]
    a = [e for e in store.read_events(unit) if e["type"] == "attempt"][-1]
    assert a["item"] == "i2" and "working" not in a  # empty box: no key
    marks = [m.value for m in at.markdown]
    assert any(m.startswith("✗") and "divided by" in m and "Why it matters:" in m for m in marks)
    assert any(m.startswith("✓") and "0.693" in m for m in marks)
    assert any("The picture" in m for m in marks) and any("bit under ten minutes" in m for m in marks)

    at.button(key="cont_R_2").click().run()
    store.append_event(unit, {"type": "grade", "attempt": "a", "result": "fail", "grader": "teacher",
                              "feedback": "Look again."})  # no missed key: marks unknown
    at.sidebar.radio(key="page").set_value("Feedback").run()
    assert not at.exception
    marks = [m.value for m in at.markdown]
    assert any(m.startswith("✗") and "divided by" in m for m in marks)
    assert any(m.startswith("•") and "cancel" in m for m in marks)


def test_free_item_shows_no_rubric_at_submit(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 4)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not any(t.key == "work_R_4" for t in at.text_area)
    at.text_area(key="ans_R_4").input("Each one halves it.")
    at.radio(key="conf_R_4").set_value(2).run()
    at.button(key="submit_R_4").click().run()
    assert any("Saved for the teacher" in s.value for s in at.success)
    marks = [m.value for m in at.markdown]
    assert not any("What full marks needed" in m or "The picture" in m or "Fold a sheet" in m for m in marks)


def test_run_ended_elsewhere_is_dropped(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button(key="start").click().run()
    run = at.session_state["run"]
    store.append_event(unit, {"type": "session_end", "run": run, "session": "S1", "elapsed_s": 5,
                              "completed": False})
    at.run()
    assert not at.exception and "run" not in at.session_state
    assert at.button(key="start")
    assert [e["type"] for e in store.read_events(unit)] == ["session_start", "session_end"]


def test_mcq_wrong_answer_missed_from_the_table(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    for choice, missed in ((2, ["undo", "whole"]), (3, None)):
        at = AppTest.from_file(APP, default_timeout=30).run()
        at.button(key="start").click().run()
        run = at.session_state["run"]
        at.radio(key=f"ans_{run}_0").set_value(choice)
        at.radio(key=f"conf_{run}_0").set_value(1).run()
        at.button(key=f"submit_{run}_0").click().run()
        at.button(key=f"stop_{run}").click().run()
        g = [e for e in store.read_events(unit) if e["type"] == "grade"][-1]
        assert g["result"] == "fail" and g.get("missed") == missed


def test_no_budget_means_no_clock(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    p = unit / "unit.toml"
    p.write_text(p.read_text(encoding="utf-8").replace("budget_minutes = 25", ""), encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert any("No time limit" in m.value for m in at.markdown) and not any("Budget" in m.value for m in at.markdown)
    at.button(key="start").click().run()
    assert not at.exception and at.caption and not any("minutes" in c.value for c in at.caption)


def test_skip_module_mid_session(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    start_at_step(unit, 2)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.session_state["step"] == 2
    at.sidebar.text_area(key="skip_reason").set_value("I know this already.")
    at.sidebar.button(key="skip").click().run()
    assert not at.exception
    skip, end = store.read_events(unit)[-2:]   # the skip is logged before the run is closed
    assert skip["type"] == "module_skip" and skip["reason"] == "I know this already." and skip["id"]
    assert skip["run"] == "R" and skip["session"] == "S1" and skip["step"] == 2
    assert end["type"] == "session_end" and end["run"] == "R" and end["completed"] is False
    assert "run" not in at.session_state
    assert any(h.value == "Module skipped" for h in at.header)
    assert any("I know this already." in m.value for m in at.markdown)
    assert any("next module" in m.value for m in at.markdown)
    assert not [b for b in at.sidebar.button if b.key == "skip"]   # nothing left to skip
    ledger = {r["id"]: r["human"] for r in state.ledger(store.load_unit(unit), store.read_events(unit))}
    assert not {"demonstrated", "held"} & set(ledger.values())   # a skip is not evidence

    at.button(key="unskip").click().run()   # take the module after all: a new run from the first step
    assert not at.exception and at.session_state["step"] == 0 and at.session_state["run"] != "R"
    assert store.read_events(unit)[-1]["type"] == "session_start"
    assert [b for b in at.sidebar.button if b.key == "skip"]


def test_skip_module_before_starting(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.sidebar.button(key="skip").click().run()
    events = store.read_events(unit)
    assert [e["type"] for e in events] == ["module_skip"] and "reason" not in events[0] and "run" not in events[0]
    assert any(h.value == "Module skipped" for h in at.header) and at.button(key="unskip")
    at = AppTest.from_file(APP, default_timeout=30).run()   # the page is reloaded: still skipped
    assert any(h.value == "Module skipped" for h in at.header)


def test_question_pages_link_the_source_materials(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    monkeypatch.setenv("TEACHME_SOURCE_LINKS", "1")   # as when serve.py launched the page
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.expander   # nothing before the session starts
    at.button(key="start").click().run()   # step 0 is a question
    assert [e.label for e in at.expander] == ["Source materials (3)"]
    lines = [m.value for m in at.expander[0].markdown]
    assert lines[0].startswith("- Any introductory physics textbook") and "no file or web address" in lines[0]
    assert lines[1] == "- [The decay law and the half-life: a one-page summary](source/1)"
    assert lines[2] == "- [Wikipedia, Half-life](https://en.wikipedia.org/wiki/Half-life)"
    start_at_step(unit, 1)   # a card
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert at.session_state["step"] == 1 and not at.expander

    monkeypatch.delenv("TEACHME_SOURCE_LINKS")   # the page run on its own: the file is named, not linked
    start_at_step(unit, 2)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert "(source/" not in at.expander[0].markdown[1].value and "decay_law.md" in at.expander[0].markdown[1].value


def test_closed_book_session_has_no_source_links(unit, monkeypatch):
    monkeypatch.setenv("TEACHME_UNIT", str(unit))
    monkeypatch.setenv("TEACHME_SOURCE_LINKS", "1")
    p = unit / "sessions.toml"
    p.write_text(p.read_text(encoding="utf-8").replace('status = "ready"', 'status = "ready"\nclosed_book = true'),
                 encoding="utf-8")
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.button(key="start").click().run()
    assert not at.exception and not at.expander and any("Closed book" in c.value for c in at.caption)
