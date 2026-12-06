# teachme

Too much information and no way of knowing whether you understand it? Type
`teachme`.

teachme is a skill for Claude Code (or any coding agent that can read a
file and run a command) together with a small app. The agent is the
teacher. It breaks a paper, a topic or any body of information into small
claims, teaches them one screen at a time, and tests you on each one. Only
your recorded answers count as evidence that you understand. Being shown
something counts for nothing.

It was written for one job: a researcher should not publish a paper they
cannot defend. It works for anything else you have to stand behind.

Status: early, and in daily use by its author. Expect it to change.

## What happens

1. You type `teachme: <a topic, a paper or a file>` in any project.
2. The teacher proposes a scope and a list of modules. Nothing is taught
   until you agree.
3. The teacher checks each claim against its source, then writes a short
   session: a card, then a question, on separate screens.
4. You take the session in a local web app. Multiple-choice and numeric
   answers are marked at once, with what you got right, where the slip is,
   and why the point matters. Written answers are marked by a separate
   grader that sees only the rubric and your answer.
5. The teacher reads your answers, your working and your complaints about
   the teaching, and writes the next session from what they show.
6. A claim counts as held only after you pass it again on a later day.

Each question page links the source materials, so you can open the paper
or a reference in a new browser tab while you answer. A closed-book session
leaves the links off.

You can skip a module from the app. A skipped module counts for nothing:
the teacher moves on, and still reports the module as not demonstrated.

Ideas that come up on the way are logged and not followed. Errors found in
the source go into an errata file.

Everything about your project stays in your project, in a `teacher/`
folder: the claims, the cards, the questions and an append-only log of
every answer. Nothing is sent anywhere by teachme itself.

## Install

teachme needs Python 3.11 or later, with a recent Streamlit (one that has
`st.App`; teachme is tested with Streamlit 1.67):

```bash
python -m pip install streamlit
```

### As a Claude Code plugin

In Claude Code:

```
/plugin marketplace add cjforman/teachme
/plugin install teachme@teachme
```

Then, in any project, type `teachme` or `teachme: <topic, paper or file>`.

### With another agent, or without the plugin system

Clone this repository, then tell your agent:

```
Read <path to this repository>/skills/teachme/SKILL.md and docs/SPEC.md, and act as the teacher they describe.
teachme: <topic, paper or file>
```

## Someone to talk to during a session

While you take a session, the teacher stays silent. If you want to talk
about the card or question in front of you, start a second agent session
in the same project folder. It is called the teacher in the room.

1. When the teacher gives you the app's address, it also gives you a short
   brief with your paths filled in. (The template is in
   `skills/teachme/SKILL.md`, under "The teacher in the room".)
2. Open a second session in the same project folder and paste the brief as
   your first message.
3. Talk to it as you work.

What it does: each time you speak, it reads the session log, so it knows
which step you have reached and what you answered. It will clarify a
question, define a term or explain a principle with a different example.
After you have answered, it discusses your answer in full. It passes your
complaints about the teaching to the teacher, who reads them when grading.

What it does not do: it does not watch your screen or interrupt you, it
does not tell you an answer before you have attempted the question, it
does not mark anything, and nothing you say to it counts as evidence that
you understand.

## Choosing the Python that teachme uses

The teacher runs teachme through a wrapper script, `scripts/teachme.ps1`
(PowerShell) or `scripts/teachme.sh` (macOS, Linux, Git Bash). The wrapper
changes nothing on your machine outside its own process.

- Set `TEACHME_PYTHON` to the full path of a python executable to choose
  one.
- On Windows, a conda env named `teacher` under `<user folder>\.conda\envs`
  is used if it exists (`TEACHME_CONDA_ENV` names a different env).
- Otherwise `python3` or `python` on PATH is used.

## What is in this repository

- `skills/teachme/SKILL.md`: the teacher's protocol. This is the skill.
- `docs/SPEC.md`: the contract for the files in a teaching unit, the CLI
  and the app.
- `PLAN.md`: the design, and what is not built yet.
- `teachme/store.py`: loads a unit's TOML files, appends to and reads
  `events.jsonl`, writes `ideas.md`.
- `teachme/state.py`: derived state (what you have demonstrated, what is
  waiting, the next session).
- `teachme/validate.py`: content checks.
- `teachme/grading.py`: marks a numeric answer and names the slip where it
  can.
- `teachme/cli.py`: `python -m teachme validate|status|pending|review|grade|reply|idea|note|wait|app <unit_dir>`.
- `teachme/app.py`: the Streamlit app.
- `teachme/serve.py`: the app's launcher. It runs the app and sends a
  unit's source files to the browser when you click their links.
- `teachme/.streamlit/config.toml`: the app's look (a black page, so the
  colours of a mark stand out).
- `tests/`: the tests, and a small demonstration unit on radioactive
  half-life.

## Try the app without an agent

```powershell
.\scripts\run_app.ps1 -Unit tests\fixtures\demo_unit -Port 8765
```

or

```bash
./scripts/teachme.sh app tests/fixtures/demo_unit --port 8765
```

then open http://localhost:8765. The app is bound to localhost. Running a
session writes `events.jsonl` into the unit; copy the demonstration unit
somewhere else first if you want to keep it clean.

## Tests

```bash
python -m pip install pytest
python -m pytest -q
```

On Windows with a conda env, under Git Bash, the env's DLL directories may
have to be on PATH first (a bare `python` otherwise exits with code 127 and
no output):

```bash
_ENV="$HOME/.conda/envs/teacher"
export PATH="$_ENV:$_ENV/Library/bin:$_ENV/Library/usr/bin:$_ENV/Scripts:$PATH"
python -m pytest -q
```

## What it cannot do

- It produces evidence of understanding, not proof. The grader is a model
  and can be wrong. You can dispute any mark.
- Closed-book questions are on trust.
- Agreement between you, the agent and the source does not make the source
  right.

## Licence

MIT. See `LICENSE`.
