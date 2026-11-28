# teachme — plan

A teaching agent that any project can invoke. It brings the human, the
agent and a paper into agreement on one paper-sized unit of knowledge, and
keeps every new idea that turns up on the way.

    teachme: Bayes' theorem
    teachme: general relativity
    teachme: paper docs/draft_v3.md

Output per unit: (A) a paper under 2500 words that both sides demonstrably
understand, (B) a list of new ideas, each scoped for later.

## 1. The core idea: a claim ledger

A paper is broken into atomic claims (roughly 20 to 40 for 2500 words).
Each claim is one row. The row carries three independent states:

| Column | Question it answers | How it gets filled |
|---|---|---|
| Agent | Has the agent checked this against a source, a calculation or project data? | Verified citation, executed code, or pointer to a result file |
| Human | Has the human demonstrated understanding? | Recorded test attempts only. Being shown the claim counts for nothing |
| Paper | Does the text say exactly this? | Each sentence of the draft maps to claim ids |

A fourth field records how well the claim is grounded in the world:
agreed only, literature, model, experiment, or falsified. Agreement between
human and agent is not truth, so the two are tracked separately. A claim can
be "false, and both understand why", which is a legitimate thing to teach
and to publish.

Claims have prerequisites, so the ledger is a graph. When a claim is
retracted or falsified, everything that depends on it is flagged for
re-teaching. That is the unlearning mechanism.

**Publication gate.** Computed by code, never asserted by the agent:
every claim in the paper is agent-verified, human-demonstrated at the
required level, present in the text, with no open dispute; the novelty
claims have passed a literature check; the human has passed a closed-book
defence.

## 2. The teaching loop

1. **Scope contract.** The agent proposes: thesis in one paragraph, what is
   in and out, assumed prerequisites, sources, claim skeleton, estimated
   sessions. A topic that is too big ("general relativity") is cut to one
   paper-sized unit and the rest goes to the scope queue. The human signs.
2. **Prerequisites.** Taught like everything else: a card, then a
   question. (The first version opened with a bare diagnostic test. It was
   dropped on 2026-11-28: questions with no content before them do not
   teach.)
3. **Sessions.** Fixed budget (default 25 minutes, at most 5 new claims,
   reviews first). One idea per screen, about 150 words. Then a test.
4. **Triage of every answer** into four bins:
   - correct, in scope: evidence for the Human column
   - wrong, in scope: misconception, diagnosed (which wrong model produces
     this answer?) and re-taught a different way
   - new thought, out of scope: logged to the idea list, restated back in
     one line for confirmation, then straight back to the lesson
   - challenge to the agent: opens a dispute, agent re-checks the source,
     and either the human or the ledger is corrected (errata log)
5. **Review.** Claims decay. Each has a next-review date that stretches
   with each pass and resets on a fail. Old units resurface.
6. **Paper.** In topic mode the paper is drafted as claims are mastered,
   with the human writing or rewriting key passages in their own words.
7. **Defence.** Closed-book: write the abstract from memory, explain each
   figure, answer hostile reviewer questions, say what would falsify it.

## 3. No shortcuts: what counts as evidence

- Only responses the human generates count. Reading time counts for nothing.
- Four levels: recall, explain in own words, apply or predict on a new
  case, defend or find the planted error. Background claims need "explain";
  results and novelty claims need "apply" and "defend".
- Questions use new surface forms, not paraphrases of what was shown.
- Confidence is rated before feedback. Confident and wrong marks a
  misconception worth the most attention.
- A claim is held only after a pass in a later session, at least a day on.
- Rubrics and answer keys are written before the answer is seen. Numeric
  keys come from executed code, citations from retrieved sources. This is
  where the agent finds its own mistakes.
- Free-text answers are graded by a separate grader that sees only the
  rubric and the answer, so the teacher cannot be lenient with its own
  lesson. The human can dispute any grade.

No shortcuts for the agent either: it cannot mark a claim understood, and
it cannot put a claim in the ledger as verified without a pointer.

## 4. Pace

The app measures time per card and first-attempt pass rate. Below about
60 percent it cuts the step size and drops back to prerequisites; above 90
it speeds up. It also records which presentation forms work for this
learner (worked example, figure, derivation, analogy, code) and leads with
those. This learner profile is shared across projects.

## 5. Architecture

Three parts, joined by plain files on disk.

- **Store.** A `teacher/` folder in the project repo: one subfolder per unit
  holding `scope.md`, `claims.yaml`, `items.yaml` (questions with rubrics),
  `paper.md`, plus an append-only `events.jsonl` of every attempt. State is
  derived from the event log, so the evidence trail cannot be edited after
  the fact. Project-wide `ideas.md` and `errata.md` sit alongside and are
  readable by the other research agents.
- **Python package + CLI.** Schema validation, gate computation, review
  scheduling, `teachme status | due | gate | app`. Deterministic, tested,
  no model calls.
- **Streamlit app.** Pages: Today (session queue), Ledger (the three
  columns as a map), Paper (each sentence coloured by claim state), Ideas,
  Library (all units and what is decaying). A "park a thought" box is on
  every page so capturing an idea costs seconds.
- **Claude Code plugin.** The `/teachme` skill is the teacher: scoping,
  literature search, claim decomposition, item writing, grading, triage.
  Installed once, usable from any project.

Multiple-choice and numeric items are graded instantly by the app from the
stored key. Free-text answers are graded by the Claude Code session in the
first version: the app writes the submission, the session picks it up and
writes feedback back, with a delay of some seconds per batch.

## 6. Phases

Each phase ends with a summary and waits for "proceed".

| # | Deliverable | Done when |
|---|---|---|
| 0 | Spec: file schemas, teacher protocol, 6 hand-written claims for one real unit | You have read it and agree it describes what you want |
| 1 | Walking skeleton: store, minimal app, skill, on one existing paper | You complete two real sessions on 6 to 8 claims and say whether it taught you anything |
| 2 | Full ledger, triage, disputes, errata, gate computation | The gate correctly blocks a paper with a planted unverified claim |
| 3 | Review scheduling, pace adaptation, learner profile, library | A unit left for a week resurfaces with the right claims |
| 4 | Topic mode: literature search, scope cutting, co-drafting, defence | One paper passes the gate from a bare topic prompt |
| 5 | Packaging as a plugin, hooks for other project agents | `/teachme` works from a second project |

Phase 1 comes early on purpose. The risk in this project is not the
software, it is whether the tests measure understanding and whether the
pace feels right, and that can only be found by you using it.

## 7. What this cannot do

- It produces evidence of understanding, not proof. The grader is a model
  and can be wrong; the dispute route and the defence are the checks.
- Closed-book is on trust.
- Passing the gate means human, agent and paper agree and the sources
  check out. It does not mean the paper is right. Only experiment does that.

## 8. Where things live

| What | Where |
|---|---|
| The teacher's code, spec and protocol | this repository |
| A project's teaching units | `<project repo>/teacher/<paper>/<module>/` |
| A project's idea log | `<project repo>/teacher/ideas.md` |
| Errata found while teaching a paper | `<project repo>/teacher/<paper>/errata.md` |

Nothing about any project or paper is kept in this repository. Teaching
units, answers and logs stay in the project they belong to.

## 9. Decisions

Made 2026-11-27:

1. **First unit:** one module of a real paper, in a private project.
2. **Unit folders** live in each project's `teacher/` directory.
3. **Session budget:** 25 minutes, 5 new claims.
   (2026-11-28: the clock is off while the teacher is being debugged. A
   unit shows a time budget only if it sets `budget_minutes`.)

4. **Order of work:** build the first version on one module of one paper,
   then invoke the teacher from a second project. That is the first
   cross-project test.
5. **Environment:** a dedicated conda env `teacher` (Python 3.13,
   Streamlit, pytest, numpy). Content files are TOML, read with the
   standard library, so nothing else is needed.

Made 2026-11-28, from the user's comments on the first session:

8. **Rubric points.** Every question lists what must be right for full
   marks, and each point carries a teaching point saying where it leads in
   the unit. Feedback says what was right before what was wrong. Format
   (decimal places) is not marked.
9. **Card, then question,** on separate screens, for prerequisites too.
   A card gives the principle, its reason or derivation, an example and a
   plain-words picture.
10. **Working box** on multiple-choice and numeric questions. The teacher
    reads the working and answers it.
11. **Teacher in the room.** A chat session the user can talk to about
    the question in front of them, which reads the session log. It runs in
    the project the teaching was launched from, so it has that project's
    context. For now it is a separate Claude session started by hand; it
    is not yet part of the app or of the `teachme:` command.

Open:

6. **Free-text grading.** For now the Claude Code session grades (built
   that way in v0.1). The alternative is the app calling the API directly
   with a key, which gives instant feedback at separate cost.
7. **Learner profile and library index** (what you hold across all
   projects, and what is decaying). Recommended: in this repo.
