# teachme — spec for the walking skeleton (v0.1)

The store on disk is the contract. Three parties read and write it: the
Streamlit app (the human), the teacher (a Claude Code session using the
CLI), and other project agents (read only).

Dependencies: Python 3.11+ standard library and Streamlit. Nothing else.
Content files are TOML (read with `tomllib`). The event log is JSON lines.

## 1. A unit directory

One directory per learning module, e.g.
`<project repo>\teacher\<paper>\<module>\`.

| File | Written by | Holds |
|---|---|---|
| `unit.toml` | teacher | id, title, scope, budget, sources |
| `claims.toml` | teacher | the claims and the Agent column |
| `cards.toml` | teacher | presentations |
| `items.toml` | teacher | questions, keys, rubrics |
| `sessions.toml` | teacher | ordered steps of each session |
| `events.jsonl` | app and CLI, append only | everything that happened |

The "teacher root" of a unit is its nearest ancestor directory named
`teacher`; if there is none, the unit directory itself. `ideas.md` is
written there.

### unit.toml

```toml
id = "decay.M1"
title = "Half-life from the decay law"
paper = "docs/draft.md"   # optional; if it names a file, the app lists it first among the source materials
budget_minutes = 25      # optional; leave it out (or 0) and the app shows no clock and no time warning
max_new_claims = 5
scope_in = ["..."]
scope_out = ["..."]

[[source]]
key = "author2020"
cite = "A. Author & B. Author, Journal Name 12, 345 (2020)"
path = "references/pdf/..."     # optional: a file on this machine
url = "https://doi.org/..."     # optional: a web address
```

A relative `path` (and a relative `paper`) is looked for in the project
directory, which is the parent of the teacher root, and then in the unit
directory. The app links each source from the question pages (section 5),
so give every source a `path` or a `url` where one exists.

### claims.toml

```toml
[[claim]]
id = "M1.1"
statement = '''One or two sentences.'''
levels = ["explain", "apply"]     # required levels; subset of recall, explain, apply, defend
prereqs = ["M0.2"]                # claim ids, may be empty
prerequisite = false              # true for toolkit claims tested by the diagnostic
grounding = "literature"          # agreed | literature | model | experiment | falsified

[claim.agent]
status = "verified"               # unverified | verified | retracted
evidence = "Where it was checked: source and locator, or script and output."
checked = "2026-11-27"
```

### cards.toml

```toml
[[card]]
id = "c1"
claims = ["M1.1"]
form = "text"            # text | worked_example | figure | analogy | derivation
title = "A flow table is a probability table"
body = '''Markdown. LaTeX in $...$ and $$...$$. Aim for 150 words or fewer.'''
image = "fig/x.png"      # optional, relative to the unit directory
```

### items.toml

```toml
[[item]]
id = "i1"
claim = "M1.1"
level = "apply"
kind = "mcq"             # mcq | numeric | free
diagnostic = false
prompt = '''Markdown.'''
explanation = '''Shown only after the attempt is graded.'''
intuition = '''Optional. Markdown. A plain-words picture, shown after grading.'''

# kind = "mcq"
options = ["A ...", "B ...", "C ...", "D ..."]
answer = 2                                   # zero-based index into options
misconceptions = { "0" = "Why someone picks A", "1" = "..." }   # optional, keyed by option index
missed = { "0" = ["sign"], "1" = ["sign", "base"] }             # optional: point ids missed by each wrong option

# kind = "numeric"
answer = 0.693
rel_tolerance = 0.05                         # optional, default 0.05: a number within this fraction of the answer passes
tolerance = 0.005                            # optional, default 0: an absolute width; the wider of the two is used
decimals = 2                                 # optional: places the key is shown to (see section 5)
unit = "nats"                                # optional label

# kind = "free"
rubric = ["Point the answer must contain", "Another required point"]   # optional if the item has points
watch_for = ["A known wrong idea to look for"]                   # optional

[[item.point]]                               # optional, repeatable, any kind: what full marks need
id = "sign"                                  # short id, unique within the item
must = "Entropy comes out positive."         # markdown, may contain $LaTeX$
why = '''Why the point matters: the teaching point.'''

[[item.near]]                                # numeric only; optional, repeatable: a wrong number whose slip can be named
value = -0.693
tolerance = 0.005                            # optional, defaults to the item's; widened by rel_tolerance as the answer is
result = "partial"                           # partial (default) | fail
feedback = '''What was right, then where the slip is.'''
missed = ["sign"]                            # optional: point ids this slip misses
```

In TOML the `[[item.point]]` and `[[item.near]]` sub-tables come after the
item's own keys, so `intuition`, `missed` (mcq) and `rubric` go before them.
The `missed` keys of an mcq are authored option indexes as strings, as in
`misconceptions`.

### sessions.toml

```toml
[[session]]
id = "S1"
title = "The decay law, then half-life"
status = "ready"         # draft | ready
closed_book = true       # optional: the question pages of this session show no links to the source materials
steps = ["item:d1", "item:d2", "card:c1", "item:i1"]
```

### events.jsonl

One JSON object per line. Never rewritten; only appended. Every event has
`ts` (ISO 8601, local time with offset) and `type`.

| type | Other fields |
|---|---|
| `session_start` | `session`, `run` (uuid) |
| `card_shown` | `run`, `session`, `step` (index), `card`, `dwell_s` |
| `attempt` | `id` (uuid), `run`, `session`, `step`, `item`, `claim`, `level`, `kind`, `response`, `confidence` (1 to 4), `elapsed_s`, `working` (optional: mcq and numeric only, the learner's working when not empty) |
| `grade` | `attempt` (attempt id), `result` (pass, partial, fail), `grader` (app, teacher), `feedback`, `misconception` (optional), `diagnosed` (app grades: false when the answer is wrong and the app could not say where), `missed` (optional: list of point ids) |
| `idea` | `id`, `text`, `origin` (human, agent), `session` and `step` if raised inside a session |
| `teaching_comment` | `id`, `text`; `session`, `step` and `ref` (the step, e.g. `item:d1`) if made inside a session |
| `reply` | `to` (id of a teaching_comment or dispute), `text`, `author` |
| `dispute` | `id`, `attempt` or `claim`, `text` |
| `session_end` | `run`, `session`, `elapsed_s`, `completed` (bool) |
| `module_skip` | `id`; `reason` if the learner gave one; `session` and `run` if a run was open, and `step` if the page held that run |
| `note` | `text`, `author` |

For `mcq`, `response` is the zero-based index of the option as authored
(not as displayed). For `numeric`, the number entered. For `free`, the text.

`missed` on a grade: if the key is present, the marker knows which points
were missed, and an empty list means none. If the key is absent, it is not
known. The app writes `missed: []` on a pass; on a numeric near miss whose
`near` entry has `missed`, that list; on a wrong mcq option that has an entry
in the item's `missed` table, that list. Otherwise the app leaves the key
out, including the generic flipped-sign partial and the undiagnosed fail.

## 2. Derived state

Nothing derived is stored. `teachme.state` computes it from the content
files and the event log.

An attempt's result is its most recent `grade` event; with none it is
`pending`. Only `pass` counts as a pass (`partial` does not).

Human state of a claim, first match wins:

| State | Condition |
|---|---|
| `failing` | at some required level, the latest graded attempt is fail or partial |
| `held` | at every required level the latest graded attempt is a pass, and the claim has passes on at least two calendar dates |
| `demonstrated` | at every required level the latest graded attempt is a pass |
| `in_progress` | at least one attempt, graded or pending |
| `shown` | a card naming the claim has been shown |
| `unseen` | otherwise |

Also reported per claim: number of pending attempts, date of last attempt.

The Agent column is `claim.agent.status`. The Paper column is not built in
this version; show it as "not mapped".

A session is complete when a `session_end` with `completed: true` exists
for it. The next session is the first `ready` session, in file order, that
is not complete.

A module is skipped when the log holds a `module_skip` with no
`session_start` after it (`state.module_skip`). Starting a session takes
the module up again. A skip changes no claim's Human state.

## 3. Validation (`teachme validate`)

Errors (exit code 1):

- duplicate ids within claims, cards, items or sessions
- a card, item, prereq or session step that names something missing
- a required level outside the four allowed
- an mcq whose `answer` is not a valid index, or with fewer than 3 options
- a numeric item without a numeric `answer`; with a `tolerance` or
  `rel_tolerance` that is not a number, zero or more; with an `answer` of 0
  and no `tolerance` above zero; with a `decimals` that is not a whole
  number of places; or with a `near` entry lacking a numeric `value` or a
  `feedback` text, or whose `result` is not partial or fail, or whose
  `value` lies inside the range that passes as the answer
- a free item with neither a non-empty `rubric` nor at least one point
- a point without a non-empty `id`, `must` or `why`; two points with the
  same id in one item
- a `missed` id (in a `near` entry or in the mcq `missed` table) that is not
  one of the item's point ids; an mcq `missed` key that is not a valid
  option index
- a `ready` session containing a card or item whose claim is not `verified`
- a `ready` session that introduces more non-prerequisite claims (by card)
  than `max_new_claims`

Warnings (exit code 0): a card body over 170 words; a card body, or an
item's prompt, explanation or intuition, in which a display equation shares
a line with its `$$` fences (Streamlit draws `$$x$$` written on one line as
small in-line maths; each `$$` goes on a line of its own); a claim with a
required level that no item covers; a numeric prompt that asks for decimal
places with no `decimals` set; an item with no points; an item with no
`intuition`; a source whose `path` names a file that was not found.

## 4. CLI

`python -m teachme <command> <unit_dir> [options]`

| Command | Does |
|---|---|
| `validate` | section 3 |
| `status` | prints the ledger: claim, Agent, Human, pending, last attempt; then, if the module is skipped, a line "module skipped by the learner on DATE" with the reason if there is one |
| `pending` | prints JSON: every ungraded free attempt with item prompt, rubric (the item's `rubric`, or else the `must` texts of its points), points (`id`, `must`), watch_for, response, confidence |
| `grade <attempt_id> --result R --feedback TEXT [--misconception TEXT] [--missed IDS]` | appends a teacher `grade` event; refuses an unknown attempt id. `--missed` is a comma-separated list of point ids (an empty string means none missed); an id that is not a point of the attempt's item is refused (stderr, exit 1, nothing appended). Without `--missed`, a pass stores `missed: []` and other results store no key |
| `review` | prints JSON with four lists: `numeric_fails` (wrong numeric answers the app could not diagnose and the teacher has not regraded; with `working`, may be null, and `points`), `working` (mcq and numeric attempts with non-empty working whose latest grade is by the app), `comments` (comments on the teaching with no reply), `disputes` (no reply and no later teacher grade) |
| `reply <id> --text TEXT` | appends a `reply` event to a teaching comment or dispute; refuses an unknown id |
| `idea --text TEXT [--origin agent]` | appends an `idea` event and rewrites `ideas.md` |
| `note --text TEXT` | appends a `note` event by the teacher |
| `wait [--timeout SECONDS]` | blocks, polling the log once a second, until a `session_end` or a `module_skip` newer than the command's start appears; prints the first such event and the count of pending attempts; exit 0. A skip made during a run is logged before that run's `session_end`, so the event printed is then the `module_skip`. On timeout exit 2. |
| `app [--port N]` | launches the Streamlit app on the unit (through `teachme/serve.py`, section 5) |

Each `working` entry has attempt, ts, item, claim, kind, prompt, response,
working, result, feedback (of the app grade) and points (`id`, `must`); an
mcq entry also has `response_text` and `answer_text`, the option texts
chosen and correct. A teacher grade removes the attempt from the list.

`ideas.md` in the teacher root is regenerated from the idea events of every
unit under that root: one entry per idea with date, unit id, origin, where
it was raised, and the text verbatim.

## 5. The app

Launched as `streamlit run teachme/serve.py -- --unit <unit_dir>`; the
`TEACHME_UNIT` environment variable is the fallback. `serve.py` is the
launcher. It runs the page, `teachme/app.py`, and answers one more address,
`/source/<n>`, with source file number n of the unit, counted from 0 in the
order of `store.sources`: the paper, if `paper` names a file, then every
`[[source]]`. Only those files can be fetched. A PDF or an image is shown
by the browser; a text file (`.md`, `.txt`, `.tex`, `.bib`, `.py` and the
like) is shown as plain text; anything else is downloaded. The launcher
needs a Streamlit that has `st.App`. `app.py` run on its own still works,
and then names each source file without linking it.

**Sidebar, on every page:** unit title; page selector; a "Park a thought"
text area and button that appends an `idea` event (with session and step if
inside a session; the step is the one on screen, so an earlier step while
looking back) and confirms in one line. Parking a thought must not move
the session forward or lose the current answer. Below it, a "Comment on the
teaching" text area and Send button that appends a `teaching_comment` event
under the same rules. Park is for new ideas; Comment is for anything
unclear, wrong or unfair in a card, a question, a mark or the app. Below
that, unless the module is already skipped, a "Skip this module" popover:
a line saying that skipping is not evidence and closes an open session, a
"Why? (optional)" text area, and a "Skip the module" button. The button
appends a `module_skip` event and then, if the log holds an unfinished run,
a `session_end` for that run with `completed: false`.

**Session page.**
- While the module is skipped, the page shows only this: the heading
  "Module skipped", the date and the reason, a line saying that nothing in
  the module counts as understood, and what comes next (the teacher starts
  the next module; if the teacher has not said so, tell the teacher "next
  module"). If a session is ready, a button "Take this module after all"
  starts it as a new run.
- Before start: session title, number of steps, the budget if the unit has one, a Start
  button. If no session is ready, say that the teacher writes the next one
  after grading.
- An unfinished run (a `session_start` with no `session_end`) is resumed at
  the first step that has no event in that run.
- If the app holds a run but the log already has a `session_end` for it
  (the run was closed elsewhere), the app drops the run and shows the page
  as if no run were held. It does not log into an ended run.
- Looking back. From the second step on, a row above the step holds a
  Back button, a "Go to step" list and a Forward button. The list has one
  entry for each step up to the current one: "n. " and the card title, or
  "n. Question" followed, once answered, by ": right", ": partly right",
  ": wrong" or ": waiting for the teacher" (from the latest grade). Steps
  after the current one cannot be opened. The list's value is read with
  `state.step_from_choice`: a step index, or a label whose leading number
  names the step (Streamlit hands back the label text when the label
  changed after the page was drawn); anything else, or an emptied box,
  leaves the step on screen unchanged. An earlier step is shown
  read-only under a notice "Looking back at step j. You are on step k.
  Nothing on this screen is marked again." A card shows its title and body
  with no Continue button. A question shows its prompt, the logged answer,
  working and confidence in disabled controls (multiple-choice options in
  the order first shown), then the latest grade: its feedback, "Marked by
  the teacher." if a teacher gave it, the misconception text and the rubric
  block; or "Saved for the teacher. Not marked yet." if there is no grade.
  A "Return to step k" button goes back to the current step. Looking back
  writes nothing to the log. Whatever is typed or chosen on the current
  step is kept while looking back and restored on return, and the time
  spent looking back is not counted in that step's `dwell_s` or
  `elapsed_s`.
- A card step shows title and body, and a Continue button. Log
  `card_shown` with the dwell time.
- Above the prompt of every item step, also when looking back, a collapsed
  list "Source materials (n)" with one line per source: the `cite` (or the
  `key`), linked to `source/<n>` if the source has a file, else to its
  `url`. A source with both gets a second link, "on the web". A source with
  neither is named without a link, and a `path` that was not found is
  shown as not found. Links open in a new browser tab, so the answer being
  typed is kept. A unit with no sources has no list. In a session with
  `closed_book = true` the list is replaced by one line saying that the
  session is closed book. Card steps have no list.
- An item step shows the prompt, the answer control, and a confidence
  choice (1 guess, 2 unsure, 3 fairly sure, 4 certain) that must be set
  before Submit is enabled. For mcq and numeric, a text area "Your working
  or reasoning (optional)" sits below the answer control and above the
  confidence choice. Like the answer, it is disabled once answered and
  survives Park and Send. Non-empty text is stored on the attempt as
  `working`.
  - mcq: options displayed in an order shuffled once per run and kept
    stable across reruns. On submit, log the attempt and an app grade, then
    show right or wrong, the misconception text for the chosen option if
    there is one, and the rubric block (below). Then Continue.
  - numeric: text input read as one number. These all read as the same
    number: `0.000306`, `3.06e-4`, `3.06 E-4`, `3.06x10^-4`,
    `3.06 × 10^-4`, `3.06*10**-4`, `3.06 \times 10^{-4}`, `3.06·10⁻⁴`.
    Spaces are ignored. Nothing is worked out (`1/4` is not read). An
    entry that is not read is not submitted, and the app says which forms
    it reads. A pass is `abs(x - answer) <= band`, where `band` is the
    larger of `tolerance` (default 0) and `rel_tolerance` (default 0.05)
    times `abs(answer)`: by default a number within 5 percent of the key
    passes, so a rounded answer is the same answer. Otherwise the app
    looks for a slip it can name: first the item's `near` entries, in
    order, each with a band worked out the same way round its own `value`,
    then a flipped sign (partial). The feedback says what was right
    and where the slip is, then gives the key to `decimals` places and
    never shows the tolerance. A key smaller than 0.001, or a million or
    more, is shown in powers of ten (`3.06 × 10^-19`), and `decimals` then
    counts the places of the leading number. A wrong answer with no named slip is a fail
    with `diagnosed: false`, and says the teacher will look at it. A
    partial is shown as a warning, not an error. Then as mcq.
  - free: text area; an empty answer is not submitted. On submit, log the
    attempt and show "Saved for the teacher". The rubric points, the
    explanation and the intuition are not shown.
- The rubric block, for a graded attempt. If the item has points, a heading
  "**What full marks needed**" (for an mcq, "**What the right answer rests
  on**", since choosing an option shows no working) and one entry per point: a mark, then the
  `must` text in bold, and under it "Why it matters: " and the `why` text.
  The mark is ✓ if the grade has `missed` and the point is not in it, ✗ if
  the point is in `missed`, and • if the grade has no `missed` key. Then the
  explanation. Then, if the item has `intuition`, "**The picture**" and the
  intuition text.
- A header line shows step k of n (the step on screen) and, if the unit has a `budget_minutes`,
  minutes elapsed against it. Past the budget, show a notice to finish this
  step and stop; do not block. With no budget, no time is shown.
- A "Stop here" button ends the run with `completed: false`.
- After the last step: log `session_end` with `completed: true`, show
  counts (right, partly right, wrong, waiting for the teacher) and, if any free answers
  are waiting, the line: "Tell the teacher in Claude Code: grade". The
  screen ends with what comes next: the teacher grades and then writes the
  next session; if the teacher has not said so, tell the teacher "next
  session"; reload the page when the teacher says the session is ready.
  The page shown when no session is ready says the same. Then a
  line saying that the Feedback page shows every answer with its mark and
  its explanation.

**Feedback page.** Every attempt, newest session first: prompt, your
answer, "**Your working:**" if the attempt has it, confidence, result,
feedback, misconception, and (once graded) the rubric block. Pending ones
are marked. Each graded attempt has a "Dispute
this grade" text box that appends a `dispute` event.

**Ledger page.** One row per claim: id, statement, Agent, Human, Paper,
pending. Prerequisite claims in a separate table below.

**Ideas page.** Every idea event, newest first.

**Comments page.** Every comment on the teaching, newest first, with the
teacher's reply or a line saying there is none yet.

The app re-reads the files on each rerun; no caching of the event log.

## 6. Rules the code enforces

- Only attempts change the Human column. Showing a card never does more
  than `shown`.
- The app never writes a `teacher` grade and the CLI never writes an `app`
  grade.
- A `ready` session cannot contain a claim the agent has not verified.
- The event log is append only.
