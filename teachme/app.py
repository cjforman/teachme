"""The Streamlit app (SPEC section 5).

streamlit run teachme/serve.py -- --unit <unit_dir>     (fallback: env TEACHME_UNIT)

serve.py is the launcher: it runs this page and also serves the unit's source files. This
page run on its own works, but names the source files without linking them.
"""

import os
import random
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from teachme import state, store  # noqa: E402
from teachme.grading import grade_numeric, parse_number  # noqa: E402
from teachme.validate import validate  # noqa: E402

PAGES = ["Session", "Feedback", "Ledger", "Ideas", "Comments"]
ALERT = {"pass": st.success, "partial": st.warning, "fail": st.error}
CONFIDENCE = {1: "1 guess", 2: "2 unsure", 3: "3 fairly sure", 4: "4 certain"}
RESULT_WORD = {"pass": "right", "partial": "partly right", "fail": "wrong", "pending": "waiting for the teacher"}
RUN_KEYS = ("run", "session_id", "step", "step_start", "fb", "view", "away", "draft")
SOURCE_LINKS = bool(os.environ.get("TEACHME_SOURCE_LINKS"))  # set by serve.py, which answers source/<n>
ss = st.session_state


def seconds_since(ts):
    return (datetime.now().astimezone() - datetime.fromisoformat(ts)).total_seconds()


def log(event):
    return store.append_event(UNIT, event)


# ---------- callbacks (run before the script body on the next rerun) ----------

def on_park():
    text = ss.get("park_text", "").strip()
    if not text:
        ss.park_msg = "Nothing to park."
        return
    ev = {"type": "idea", "id": str(uuid.uuid4()), "text": text, "origin": "human"}
    if "run" in ss:
        ev.update(session=ss.session_id, step=ss.get("view", ss.step))
    log(ev)
    store.write_ideas(UNIT)
    ss.park_text = ""
    ss.park_msg = "Parked: " + (text if len(text) <= 60 else text[:57] + "...")


def on_comment():
    """A remark about the teaching itself: a card, a question, a mark or the app."""
    text = ss.get("comment_text", "").strip()
    if not text:
        ss.comment_msg = "Nothing to send."
        return
    ev = {"type": "teaching_comment", "id": str(uuid.uuid4()), "text": text}
    if "run" in ss:
        at = ss.get("view", ss.step)
        ev.update(session=ss.session_id, step=at)
        steps = next((s.get("steps", []) for s in CONTENT["sessions"] if s["id"] == ss.session_id), [])
        if at < len(steps):
            ev["ref"] = steps[at]
    log(ev)
    ss.comment_text = ""
    ss.comment_msg = "Sent to the teacher: " + (text if len(text) <= 60 else text[:57] + "...")


def on_start(session_id):
    run = str(uuid.uuid4())
    log({"type": "session_start", "session": session_id, "run": run})
    ss.run, ss.session_id, ss.step, ss.step_start, ss.fb = run, session_id, 0, time.time(), None
    ss.pop("finished", None)
    ss.pop("stopped", None)


def advance():
    ss.step += 1
    ss.step_start = time.time()
    ss.fb = None


def on_view(j):
    """Look at step j. An earlier step is shown read-only and nothing is logged.

    Leaving the current step keeps what is typed there (Streamlit drops the state of a
    widget that is not drawn) and stops that step's clock; coming back restores both.
    """
    if j < ss.step:
        if "view" not in ss:
            ss.away = time.time()
            ss.draft = {key: ss[key] for key in (f"{n}_{ss.run}_{ss.step}" for n in ("ans", "conf", "work"))
                        if key in ss}
        ss.view = max(j, 0)
    elif "view" in ss:
        del ss["view"]
        ss.step_start += time.time() - ss.pop("away", time.time())
        for key, value in ss.pop("draft", {}).items():
            ss[key] = value


def on_goto(key):
    """The Go to step list changed. Its value is a step index, or, when Streamlit cannot match
    the chosen label to the labels it last drew, the label text itself ("10. Question: wrong"),
    or None when the box was emptied."""
    j = state.step_from_choice(ss.get(key), ss.step) if "run" in ss else None
    if j is not None:
        on_view(j)
    else:  # nothing usable was chosen: the step on screen stays, and goes back in the box
        ss[key] = ss.get("view", ss.get("step", 0))


def on_card_continue(card_id):
    log({"type": "card_shown", "run": ss.run, "session": ss.session_id, "step": ss.step,
         "card": card_id, "dwell_s": round(time.time() - ss.step_start, 1)})
    advance()


def on_submit(item, akey, ckey, wkey):
    ss.submit_msg = None
    raw, conf, kind = ss.get(akey), ss.get(ckey), item["kind"]
    working = (ss.get(wkey) or "").strip()
    if conf is None:
        return
    if kind == "mcq":
        if raw is None:
            ss.submit_msg = "Choose an option first."
            return
        response = int(raw)
    elif kind == "numeric":
        response = parse_number(raw)
        if response is None:
            ss.submit_msg = ("That was not read as one number, so nothing was submitted. "
                             "Write it like 0.25, 2.5e-3 or 2.5x10^-3.")
            return
    else:
        response = (raw or "").strip()
        if not response:
            ss.submit_msg = "Write an answer first."
            return

    attempt = {"type": "attempt", "id": str(uuid.uuid4()), "run": ss.run, "session": ss.session_id,
               "step": ss.step, "item": item["id"], "claim": item["claim"], "level": item["level"],
               "kind": kind, "response": response, "confidence": conf,
               "elapsed_s": round(time.time() - ss.step_start, 1)}
    if working and kind != "free":
        attempt["working"] = working
    attempt = log(attempt)
    fb = {"step": ss.step, "attempt": attempt["id"], "result": "pending"}
    if kind in ("mcq", "numeric"):
        misconception = None
        if kind == "mcq":
            ok = response == item["answer"]
            misconception = item.get("misconceptions", {}).get(str(response))
            marked = {"result": "pass" if ok else "fail", "diagnosed": ok or bool(misconception),
                      "feedback": "Right." if ok else f"Not this one. The answer is: {item['options'][item['answer']]}"}
            missed = [] if ok else item.get("missed", {}).get(str(response))
            if missed is not None:
                marked["missed"] = list(missed)
        else:
            marked = grade_numeric(item, response)
        grade = {"type": "grade", "attempt": attempt["id"], "grader": "app", **marked}
        if misconception:
            grade["misconception"] = misconception
        log(grade)
        fb.update(grade=grade, result=grade["result"], feedback=grade["feedback"], misconception=misconception)
    ss.fb = fb


def end_run(completed):
    start = next(e for e in store.read_events(UNIT)
                 if e.get("type") == "session_start" and e.get("run") == ss.run)
    log({"type": "session_end", "run": ss.run, "session": ss.session_id,
         "elapsed_s": round(seconds_since(start["ts"])), "completed": completed})
    if completed:
        ss.finished = ss.run
    else:
        ss.stopped = True
    for k in RUN_KEYS:
        ss.pop(k, None)


def on_skip():
    """The learner skips the rest of this module. The skip is logged before the open run is
    closed, so whoever is woken by the `session_end` finds the skip already in the log."""
    events = store.read_events(UNIT)
    ev = {"type": "module_skip", "id": str(uuid.uuid4())}
    reason = ss.get("skip_reason", "").strip()
    if reason:
        ev["reason"] = reason
    open_run = state.unfinished_run(events)  # from the log: the page may not hold the run
    if open_run:
        ev.update(session=open_run[0], run=open_run[1])
        if ss.get("run") == open_run[1]:
            ev["step"] = ss.step
    log(ev)
    if open_run:
        start = next(e for e in events if e.get("type") == "session_start" and e.get("run") == open_run[1])
        log({"type": "session_end", "run": open_run[1], "session": open_run[0],
             "elapsed_s": round(seconds_since(start["ts"])), "completed": False})
    for k in RUN_KEYS + ("finished", "stopped"):
        ss.pop(k, None)
    ss.skip_reason = ""


def on_dispute(attempt_id, key):
    text = ss.get(key, "").strip()
    if text:
        log({"type": "dispute", "id": str(uuid.uuid4()), "attempt": attempt_id, "text": text})
        ss[key] = ""
        ss.dispute_msg = "Dispute logged for the teacher."


# ---------- pages ----------

def show_answer(item, response):
    if item.get("kind") == "mcq" and isinstance(response, int) and 0 <= response < len(item.get("options", [])):
        return item["options"][response]
    return str(response)


def show_sources(content, session):
    """On a question page: links to the unit's source materials. A closed-book session has none."""
    if session.get("closed_book"):
        st.caption("Closed book: answer from memory. This session has no links to the source materials.")
        return
    found = store.sources(content)
    if not found:
        return
    with st.expander(f"Source materials ({len(found)})"):
        for n, s in enumerate(found):
            label = s["label"].replace("[", "\\[").replace("]", "\\]")
            if s.get("file") and SOURCE_LINKS:
                line = f"[{label}](source/{n})" + (f" · [on the web]({s['url']})" if s.get("url") else "")
            elif s.get("url"):
                line = f"[{label}]({s['url']})"
            elif s.get("file"):
                line = f"{label} (file: `{s['file']}`)"
            elif s.get("missing"):
                line = f"{label} (file not found: `{s['missing']}`)"
            else:
                line = f"{label} (no file or web address is recorded for this source)"
            st.markdown("- " + line)
        st.caption("Each link opens in a new browser tab. Your answer on this page is kept.")


def show_rubric(item, grade):
    """After grading: the rubric points with what was missed, the explanation, the picture."""
    missed = grade.get("missed")
    if item.get("point"):
        # Choosing an option shows no working, so for multiple choice these are not marks to earn.
        st.markdown("**What the right answer rests on**" if item.get("kind") == "mcq" else "**What full marks needed**")
        for p in item["point"]:
            mark = "•" if missed is None else ("✗" if p.get("id") in missed else "✓")
            st.markdown(f"{mark} **{p.get('must', '').strip()}**\n\nWhy it matters: {p.get('why', '')}")
    if item.get("explanation"):
        st.markdown("**Explanation**")
        st.markdown(item["explanation"])
    if item.get("intuition"):
        st.markdown("**The picture**")
        st.markdown(item["intuition"])


def page_session(content, events):
    sessions = {s["id"]: s for s in content["sessions"]}
    skip = state.module_skip(events)
    if skip:
        return show_skipped(skip, content, events)
    if "finished" in ss:
        return show_summary(ss.finished, events)
    if ss.pop("stopped", False):
        st.info("Stopped. The run is logged as not completed.")
    if "run" in ss and any(e.get("type") == "session_end" and e.get("run") == ss.run for e in events):
        for k in RUN_KEYS:  # ended elsewhere (another tab, or the CLI): do not log into it
            ss.pop(k, None)
    if "run" not in ss:
        found = state.unfinished_run(events)
        if found and found[0] in sessions:
            ss.session_id, ss.run = found
            ss.step = state.resume_step(ss.run, len(sessions[found[0]].get("steps", [])), events)
            ss.step_start, ss.fb = time.time(), None
    if "run" not in ss or ss.session_id not in sessions:
        return pre_start(content, events)

    s = sessions[ss.session_id]
    steps, run, k = s.get("steps", []), ss.run, ss.step
    if k >= len(steps):
        end_run(True)
        st.rerun()
    if not 0 <= ss.get("view", 0) < max(k, 1):
        on_view(k)  # a stale look-back position
    shown = ss.get("view", k)  # the step on screen: the current step, or an earlier one being looked at
    start = next(e for e in events if e.get("type") == "session_start" and e.get("run") == run)
    budget = content["unit"].get("budget_minutes")  # absent or 0: no clock is shown at all
    minutes = seconds_since(start["ts"]) / 60
    st.caption(f"{s.get('title', s['id'])}  |  step {shown + 1} of {len(steps)}"
               + (f"  |  {minutes:.0f} of {budget} minutes" if budget else ""))
    if budget and minutes > budget:
        st.warning("Past the time budget. Finish this step, then stop.")

    grades = state.latest_grades(events)
    past = {a.get("step"): a for a in state.attempts(events) if a.get("run") == run}  # step -> its attempt
    if k > 0:
        def label(j):
            kind, _, ref = steps[j].partition(":")
            if kind == "card":
                return f"{j + 1}. " + next((c.get("title", ref) for c in content["cards"] if c["id"] == ref), ref)
            if j not in past:
                return f"{j + 1}. Question"
            return f"{j + 1}. Question: {RESULT_WORD[state.result_of(past[j]['id'], grades)]}"

        back, goto, forward = st.columns([1, 3, 1])
        back.button("← Back", key=f"back_{run}_{k}_{shown}", on_click=on_view, args=(shown - 1,),
                    disabled=shown == 0)
        gkey = f"goto_{run}_{k}_{shown}"
        goto.selectbox("Go to step", list(range(k + 1)), index=shown, format_func=label, key=gkey,
                       on_change=on_goto, args=(gkey,), label_visibility="collapsed")
        forward.button("Forward →", key=f"fwd_{run}_{k}_{shown}", on_click=on_view, args=(shown + 1,),
                       disabled=shown >= k)
    if shown < k:
        st.info(f"Looking back at step {shown + 1}. You are on step {k + 1}. Nothing on this screen is marked again.")

    kind, _, ref = steps[shown].partition(":")
    if kind == "card":
        card = next(c for c in content["cards"] if c["id"] == ref)
        st.subheader(card.get("title", ""))
        st.markdown(card.get("body", ""))
        if card.get("image"):
            st.image(str(Path(UNIT) / card["image"]))
        if shown == k:
            st.button("Continue", key=f"cont_{run}_{k}", on_click=on_card_continue, args=(ref,), type="primary")
    else:
        item = next(i for i in content["items"] if i["id"] == ref)
        show_sources(content, s)
        if shown == k:
            show_item(item, run, k)
        else:
            show_past_item(item, run, shown, past.get(shown), grades)
    if shown < k:
        st.button(f"Return to step {k + 1}", key=f"return_{run}_{k}", on_click=on_view, args=(k,), type="primary")

    st.divider()
    st.button("Stop here", key=f"stop_{run}", on_click=end_run, args=(False,))


def option_order(item, run, k):
    """The order the options of a multiple-choice question are shown in: per run and step, and
    seeded, so a resumed run and a look back both get the order the learner first saw."""
    shuffles = ss.setdefault("shuffle", {})
    if f"{run}:{k}" not in shuffles:
        shuffles[f"{run}:{k}"] = random.Random(f"{run}:{k}").sample(range(len(item["options"])),
                                                                     len(item["options"]))
    return shuffles[f"{run}:{k}"]


def show_past_item(item, run, j, attempt, grades):
    """Looking back at a question: the answer as it was given, and its latest mark. Read-only."""
    st.markdown(item.get("prompt", ""))
    if attempt is None:
        st.info("No answer was logged for this step.")
        return
    response, conf = attempt.get("response"), attempt.get("confidence")
    if item["kind"] == "mcq":
        order = option_order(item, run, j)
        st.radio("Your answer", order, format_func=lambda i: item["options"][i],
                 index=order.index(response) if response in order else None,
                 key=f"past_ans_{run}_{j}", disabled=True)
    elif item["kind"] == "numeric":
        label = "Your answer" + (f" ({item['unit']})" if item.get("unit") else "")
        st.text_input(label, value=f"{response:g}" if isinstance(response, (int, float)) else str(response),
                      key=f"past_ans_{run}_{j}", disabled=True)
    else:
        st.text_area("Your answer", value=str(response), key=f"past_ans_{run}_{j}", disabled=True)
    if attempt.get("working"):
        st.text_area("Your working or reasoning", value=attempt["working"], key=f"past_work_{run}_{j}",
                     disabled=True)
    st.radio("How sure are you?", list(CONFIDENCE), format_func=CONFIDENCE.get, horizontal=True,
             index=list(CONFIDENCE).index(conf) if conf in CONFIDENCE else None,
             key=f"past_conf_{run}_{j}", disabled=True)
    grade = grades.get(attempt["id"])
    if grade is None:
        st.info("Saved for the teacher. Not marked yet.")
        return
    ALERT[grade["result"]](grade.get("feedback") or RESULT_WORD[grade["result"]].capitalize() + ".")
    if grade.get("grader") == "teacher":
        st.caption("Marked by the teacher.")
    if grade.get("misconception"):
        st.info(grade["misconception"])
    show_rubric(item, grade)


def show_item(item, run, k):
    akey, ckey, wkey = f"ans_{run}_{k}", f"conf_{run}_{k}", f"work_{run}_{k}"
    fb = ss.get("fb")
    answered = bool(fb) and fb["step"] == k
    st.markdown(item.get("prompt", ""))
    if item["kind"] == "mcq":
        order = option_order(item, run, k)
        st.radio("Your answer", order, format_func=lambda i: item["options"][i], index=None,
                 key=akey, disabled=answered)
    elif item["kind"] == "numeric":
        label = "Your answer" + (f" ({item['unit']})" if item.get("unit") else "")
        st.text_input(label, key=akey, disabled=answered,
                      placeholder="A number. Powers of ten: 2e-3 or 2x10^-3")
    else:
        st.text_area("Your answer", key=akey, disabled=answered)
    if item["kind"] != "free":
        st.text_area("Your working or reasoning (optional)", key=wkey, disabled=answered)
    conf = st.radio("How sure are you?", list(CONFIDENCE), format_func=CONFIDENCE.get, index=None,
                    horizontal=True, key=ckey, disabled=answered)

    if not answered:
        st.button("Submit", key=f"submit_{run}_{k}", disabled=conf is None, type="primary",
                  on_click=on_submit, args=(item, akey, ckey, wkey))
        if ss.get("submit_msg"):
            st.warning(ss.submit_msg)
        return
    if item["kind"] == "free":
        st.success("Saved for the teacher.")
    else:
        ALERT[fb["result"]](fb["feedback"])
        if fb.get("misconception"):
            st.info(fb["misconception"])
        show_rubric(item, fb.get("grade", {}))  # {} for an answer marked before this field existed
    st.button("Continue", key=f"cont_{run}_{k}", on_click=advance, type="primary")


def pre_start(content, events):
    s = state.next_session(content, events)
    if s is None:
        st.info("No session is ready. The teacher writes the next one after grading. "
                "In Claude Code, tell the teacher: **next session**. "
                "When the teacher says the session is ready, reload this page.")
        return
    st.header(s.get("title", s["id"]))
    budget = content["unit"].get("budget_minutes")
    st.write(f"{len(s.get('steps', []))} steps." + (f" Budget: {budget} minutes." if budget else " No time limit."))
    st.button("Start", key="start", on_click=on_start, args=(s["id"],), type="primary")


def show_skipped(skip, content, events):
    st.header("Module skipped")
    st.write(f"You skipped this module on {skip['ts'][:10]}"
             + (f", and gave this reason: {skip['reason']}" if skip.get("reason") else "."))
    st.markdown("Skipping is not evidence. Nothing in this module counts as understood, and the "
                "**Ledger** page shows its claims as they were.")
    st.markdown("**What comes next.** The teacher starts the next module and gives you its address. "
                "If the teacher has not said so in Claude Code, tell the teacher: **next module**.")
    s = state.next_session(content, events)
    if s is None:
        st.caption("To take this module after all, tell the teacher.")
    else:
        st.button("Take this module after all", key="unskip", on_click=on_start, args=(s["id"],))


def show_summary(run, events):
    grades = state.latest_grades(events)
    results = [state.result_of(a["id"], grades) for a in state.attempts(events) if a.get("run") == run]
    right, partly, waiting = results.count("pass"), results.count("partial"), results.count("pending")
    wrong = len(results) - right - partly - waiting
    st.header("Session complete")
    st.write(f"Right: {right}. Partly right: {partly}. Wrong: {wrong}. Waiting for the teacher: {waiting}.")
    if waiting:
        st.markdown("Tell the teacher in Claude Code: **grade**")
    st.markdown("The **Feedback** page, in the sidebar, shows every answer with its mark and its explanation.")
    st.markdown("**What comes next.** The teacher grades this session and then writes the next one. "
                "If the teacher has not said so in Claude Code, tell the teacher: **next session**. "
                "When the teacher says the session is ready, reload this page.")
    if st.button("Done", key="done"):
        ss.pop("finished", None)
        st.rerun()


def page_feedback(content, events):
    items = {i["id"]: i for i in content["items"]}
    titles = {s["id"]: s.get("title", s["id"]) for s in content["sessions"]}
    grades = state.latest_grades(events)
    all_attempts = state.attempts(events)
    if ss.get("dispute_msg"):
        st.success(ss.pop("dispute_msg"))
    if not all_attempts:
        st.info("No attempts yet.")
    for start in reversed([e for e in events if e.get("type") == "session_start"]):
        mine = [a for a in all_attempts if a.get("run") == start["run"]]
        if not mine:
            continue
        st.subheader(f"{titles.get(start['session'], start['session'])}  ({start['ts'][:16].replace('T', ' ')})")
        for a in mine:
            item = items.get(a.get("item"), {})
            g = grades.get(a["id"])
            with st.container(border=True):
                st.markdown(item.get("prompt", f"(item {a.get('item')})"))
                st.markdown(f"**Your answer:** {show_answer(item, a.get('response'))}")
                if a.get("working"):
                    st.markdown(f"**Your working:** {a['working']}")
                st.caption(f"Confidence: {CONFIDENCE.get(a.get('confidence'), a.get('confidence'))}")
                if g is None:
                    st.info("Pending: waiting for the teacher.")
                    continue
                st.markdown(f"**Result:** {g['result']} ({g.get('grader')})")
                if g.get("feedback"):
                    st.markdown(f"**Feedback:** {g['feedback']}")
                if g.get("misconception"):
                    st.markdown(f"**Misconception:** {g['misconception']}")
                show_rubric(item, g)
                key = f"dispute_{a['id']}"
                st.text_area("Dispute this grade", key=key)
                st.button("Send dispute", key=f"send_{key}", on_click=on_dispute, args=(a["id"], key))


def page_ledger(content, events):
    rows = state.ledger(content, events)

    def table(rs):
        # A markdown table, not st.table: st.table imports pandas, which takes
        # many seconds on first use and stalls the page.
        def cell(v):
            return " ".join(str(v).split()).replace("|", "\\|")

        lines = ["| id | statement | Agent | Human | Paper | pending |", "|---|---|---|---|---|---|"]
        lines += [f"| {cell(r['id'])} | {cell(r['statement'])} | {cell(r['agent'])} | **{cell(r['human'])}** "
                  f"| {cell(r['paper'])} | {cell(r['pending'])} |" for r in rs]
        st.markdown("\n".join(lines))

    main = [r for r in rows if not r["prerequisite"]]
    prereq = [r for r in rows if r["prerequisite"]]
    st.subheader("Claims")
    table(main) if main else st.write("None.")
    st.subheader("Prerequisites")
    table(prereq) if prereq else st.write("None.")


def page_ideas(content, events):
    ideas = [e for e in events if e.get("type") == "idea"]
    if not ideas:
        st.info("No ideas yet.")
    for e in reversed(ideas):
        where = f"session {e['session']}, step {e['step'] + 1}" if e.get("session") else "outside a session"
        st.caption(f"{e['ts'][:16].replace('T', ' ')}  |  {e.get('origin', 'human')}  |  {where}")
        st.markdown(e.get("text", ""))
        st.divider()


def page_comments(content, events):
    replies = {e["to"]: e for e in events if e.get("type") == "reply"}
    comments = [e for e in events if e.get("type") == "teaching_comment"]
    if not comments:
        st.info("No comments on the teaching yet. Use the box in the sidebar.")
    for e in reversed(comments):
        where = f"session {e['session']}, step {e['step'] + 1}" if e.get("session") else "outside a session"
        st.caption(f"{e['ts'][:16].replace('T', ' ')}  |  {where}")
        st.markdown(e.get("text", ""))
        reply = replies.get(e["id"])
        if reply:
            st.info(f"**Teacher:** {reply.get('text', '')}")
        else:
            st.caption("No reply yet. The teacher reads these when grading.")
        st.divider()


# ---------- main ----------

st.set_page_config(page_title="teachme", layout="centered")
UNIT = store.unit_arg()
if not UNIT:
    st.error("No unit given. Launch with `streamlit run teachme/app.py -- --unit <unit_dir>` "
             "or set TEACHME_UNIT.")
    st.stop()
if not store.is_unit(UNIT):
    st.error(f"`{UNIT}` is not a unit directory (no unit.toml).")
    st.stop()

CONTENT = store.load_unit(UNIT)
EVENTS = store.read_events(UNIT)

st.sidebar.title(CONTENT["unit"].get("title", CONTENT["unit"].get("id", "teachme")))
page = st.sidebar.radio("Page", PAGES, key="page")
st.sidebar.text_area("Park a thought", key="park_text",
                     help="A new idea that is off the point of this session. It goes to the idea list.")
st.sidebar.button("Park", key="park", on_click=on_park)
if ss.get("park_msg"):
    st.sidebar.caption(ss.park_msg)
st.sidebar.text_area("Comment on the teaching", key="comment_text",
                     help="Something unclear, wrong or unfair in a card, a question, a mark or the app.")
st.sidebar.button("Send", key="comment", on_click=on_comment)
if ss.get("comment_msg"):
    st.sidebar.caption(ss.comment_msg)
if not state.module_skip(EVENTS):
    with st.sidebar.popover("Skip this module"):
        st.markdown("Leave this module and go on to the next one. Skipping is not evidence: nothing "
                    "in this module will count as understood. A session that is open is closed.")
        st.text_area("Why? (optional)", key="skip_reason",
                     help="For example: I know this already. The teacher reads it.")
        st.button("Skip the module", key="skip", on_click=on_skip)
errors, _ = validate(CONTENT)
if errors:
    st.sidebar.warning(f"{len(errors)} validation error(s). Run `python -m teachme validate`.")

{"Session": page_session, "Feedback": page_feedback, "Ledger": page_ledger, "Ideas": page_ideas,
 "Comments": page_comments}[page](CONTENT, EVENTS)
