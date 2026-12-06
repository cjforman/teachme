"""Validation (SPEC section 3). validate(content) -> (errors, warnings)."""
from teachme import store
from teachme.grading import band

LEVELS = {"recall", "explain", "apply", "defend"}
DEFAULT_MAX_NEW_CLAIMS = 5


def _dupes(name, records):
    seen, errs = set(), []
    for r in records:
        rid = r.get("id")
        if rid in seen:
            errs.append(f"duplicate {name} id {rid!r}")
        seen.add(rid)
    return errs


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


CROWDED = ("a display equation shares a line with its $$ fences; put each $$ on a line of its own, "
           "or the app draws the equation small and in-line")


def crowded_display(text):
    """True if some line holds $$ together with anything else. Streamlit draws '$$x$$' written on
    one line as in-line maths: small, and at the left."""
    return any("$$" in line and line.strip() != "$$" for line in str(text).split("\n"))


def validate(content):
    errors, warnings = [], []
    claims = {c.get("id"): c for c in content["claims"]}
    cards = {c.get("id"): c for c in content["cards"]}
    items = {i.get("id"): i for i in content["items"]}

    for name, key in (("claim", "claims"), ("card", "cards"), ("item", "items"), ("session", "sessions")):
        errors += _dupes(name, content[key])

    for c in content["claims"]:
        for p in c.get("prereqs", []):
            if p not in claims:
                errors.append(f"claim {c['id']}: prereq {p!r} is missing")
        for lv in c.get("levels", []):
            if lv not in LEVELS:
                errors.append(f"claim {c['id']}: level {lv!r} is not one of {sorted(LEVELS)}")

    for c in content["cards"]:
        for cid in c.get("claims", []):
            if cid not in claims:
                errors.append(f"card {c['id']}: claim {cid!r} is missing")
        words = len(c.get("body", "").split())
        if words > 170:
            warnings.append(f"card {c['id']}: body is {words} words (over 170)")
        if crowded_display(c.get("body", "")):
            warnings.append(f"card {c['id']}: {CROWDED}")

    for i in content["items"]:
        if any(crowded_display(i.get(k, "")) for k in ("prompt", "explanation", "intuition")):
            warnings.append(f"item {i.get('id')}: {CROWDED}")
        iid, kind = i.get("id"), i.get("kind")
        if i.get("claim") not in claims:
            errors.append(f"item {iid}: claim {i.get('claim')!r} is missing")
        points = i.get("point", [])
        for n, p in enumerate(points):
            if not all(isinstance(p.get(k), str) and p[k].strip() for k in ("id", "must", "why")):
                errors.append(f"item {iid}: point[{n}] needs a non-empty id, must and why")
        errors += [f"item {iid}: {e}" for e in _dupes("point", points)]
        point_ids = {p.get("id") for p in points}

        def unknown(where, ids):
            errors.extend(f"item {iid}: {where} missed names unknown point {pid!r}"
                          for pid in ids if pid not in point_ids)

        if not points:
            warnings.append(f"item {iid}: no rubric points")
        if not str(i.get("intuition", "")).strip():
            warnings.append(f"item {iid}: no intuition")
        if kind == "mcq":
            opts = i.get("options", [])
            if len(opts) < 3:
                errors.append(f"item {iid}: mcq has {len(opts)} options (needs at least 3)")
            ans = i.get("answer")
            if not (_is_int(ans) and 0 <= ans < len(opts)):
                errors.append(f"item {iid}: mcq answer {ans!r} is not a valid option index")
            for key, ids in i.get("missed", {}).items():
                if not (key.isdigit() and int(key) < len(opts)):
                    errors.append(f"item {iid}: missed key {key!r} is not a valid option index")
                unknown(f"option {key}", ids)
        elif kind == "numeric":
            answer, widths = i.get("answer"), [i.get(k) for k in ("tolerance", "rel_tolerance")]
            checkable = _is_num(answer) and all(w is None or (_is_num(w) and w >= 0) for w in widths)
            if not _is_num(answer):
                errors.append(f"item {iid}: numeric item needs a numeric answer")
            elif not checkable:
                errors.append(f"item {iid}: tolerance and rel_tolerance must be numbers, zero or more")
            elif answer == 0 and not widths[0]:
                errors.append(f"item {iid}: an answer of 0 needs an absolute `tolerance` above zero, "
                              "because a percentage of 0 is 0")
            places = i.get("decimals")
            if places is not None and not (_is_int(places) and places >= 0):
                errors.append(f"item {iid}: decimals {places!r} is not a whole number of places")
            for n, near in enumerate(i.get("near", [])):
                if not (_is_num(near.get("value")) and str(near.get("feedback", "")).strip()):
                    errors.append(f"item {iid}: near[{n}] needs a numeric value and a feedback text")
                if near.get("result", "partial") not in ("partial", "fail"):
                    errors.append(f"item {iid}: near[{n}] result {near.get('result')!r} is not partial or fail")
                if checkable and _is_num(near.get("value")) and abs(near["value"] - answer) <= band(i, answer):
                    errors.append(f"item {iid}: near[{n}] value {near['value']!r} is inside the range the app "
                                  f"passes as right ({answer!r} ± {band(i, answer):g}), so its feedback would "
                                  "never be shown; set a smaller `rel_tolerance` or remove the entry")
                unknown(f"near[{n}]", near.get("missed", []))
            if "decimal place" in i.get("prompt", "") and places is None:
                warnings.append(f"item {iid}: the prompt asks for decimal places but `decimals` is not set")
        elif kind == "free":
            rubric = i.get("rubric")
            if not (isinstance(rubric, list) and any(str(r).strip() for r in rubric)) and not points:
                errors.append(f"item {iid}: free item needs a non-empty rubric or at least one point")
        else:
            errors.append(f"item {iid}: kind {kind!r} is not mcq, numeric or free")

    max_new = content["unit"].get("max_new_claims", DEFAULT_MAX_NEW_CLAIMS)
    for s in content["sessions"]:
        sid, ready = s.get("id"), s.get("status") == "ready"
        named, new = [], set()
        for step in s.get("steps", []):
            kind, _, ref = step.partition(":")
            if kind == "card" and ref in cards:
                named += cards[ref].get("claims", [])
                new |= {c for c in cards[ref].get("claims", [])
                        if c in claims and not claims[c].get("prerequisite", False)}
            elif kind == "item" and ref in items:
                named.append(items[ref].get("claim"))
            else:
                errors.append(f"session {sid}: step {step!r} names something missing")
        if ready:
            for cid in dict.fromkeys(named):
                status = claims.get(cid, {}).get("agent", {}).get("status")
                if cid in claims and status != "verified":
                    errors.append(f"session {sid}: ready but claim {cid} is {status or 'unverified'}, not verified")
            if len(new) > max_new:
                errors.append(f"session {sid}: introduces {len(new)} new claims (max_new_claims = {max_new})")

    if content.get("dir"):
        for s in store.sources(content):
            if s.get("missing"):
                warnings.append(f"source {s['label']!r}: the file {s['missing']!r} was not found, "
                                "so the app cannot link to it")

    for c in content["claims"]:
        for lv in c.get("levels", []):
            if not any(i.get("claim") == c["id"] and i.get("level") == lv for i in content["items"]):
                warnings.append(f"claim {c['id']}: no item covers level {lv!r}")

    return errors, warnings
