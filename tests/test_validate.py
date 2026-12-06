import copy

import pytest

from conftest import FIXTURE
from teachme import store
from teachme.validate import validate

BASE = store.load_unit(FIXTURE)


def mutate(fn):
    c = copy.deepcopy(BASE)
    fn(c)
    return validate(c)


def by_id(records, rid):
    return next(r for r in records if r["id"] == rid)


def test_fixture_is_clean():
    assert validate(BASE) == ([], [])


@pytest.mark.parametrize("key", ["claims", "cards", "items", "sessions"])
def test_duplicate_ids(key):
    errors, _ = mutate(lambda c: c[key].append(copy.deepcopy(c[key][0])))
    assert any("duplicate" in e for e in errors)


def test_card_names_missing_claim():
    errors, _ = mutate(lambda c: by_id(c["cards"], "c1")["claims"].append("NOPE"))
    assert any("card c1" in e and "NOPE" in e for e in errors)


def test_item_names_missing_claim():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(claim="NOPE"))
    assert any("item i2" in e and "NOPE" in e for e in errors)


def test_prereq_missing():
    errors, _ = mutate(lambda c: by_id(c["claims"], "H1")["prereqs"].append("M0.9"))
    assert any("prereq" in e and "M0.9" in e for e in errors)


def test_session_step_missing():
    errors, _ = mutate(lambda c: c["sessions"][0]["steps"].append("item:zzz"))
    assert any("item:zzz" in e for e in errors)


def test_bad_level():
    errors, _ = mutate(lambda c: by_id(c["claims"], "H1")["levels"].append("memorise"))
    assert any("memorise" in e for e in errors)


@pytest.mark.parametrize("answer", [4, -1, "1", True])
def test_mcq_bad_answer(answer):
    errors, _ = mutate(lambda c: by_id(c["items"], "i1").update(answer=answer))
    assert any("not a valid option index" in e for e in errors)


def test_mcq_too_few_options():
    errors, _ = mutate(lambda c: by_id(c["items"], "i1").update(options=["a", "b"], answer=1))
    assert any("at least 3" in e for e in errors)


def test_numeric_needs_an_answer_and_not_a_tolerance():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").pop("answer"))
    assert any("numeric answer" in e for e in errors)
    assert mutate(lambda c: by_id(c["items"], "i2").pop("tolerance")) == ([], [])


@pytest.mark.parametrize("key", ["tolerance", "rel_tolerance"])
@pytest.mark.parametrize("bad", [-0.1, "0.1", True])
def test_numeric_tolerances_are_numbers_zero_or_more(key, bad):
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update({key: bad}))
    assert any("i2" in e and "zero or more" in e for e in errors)


def test_zero_answer_needs_an_absolute_tolerance():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(answer=0.0, tolerance=0, near=[]))
    assert any("i2" in e and "answer of 0" in e for e in errors)
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(answer=0.0, tolerance=0.01, near=[]))
    assert errors == []


def test_near_value_inside_the_passing_range_is_refused():
    slip = {"value": 7.2, "feedback": "x"}   # 6.931 passes up to 7.28 at the default 5 percent
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(near=[slip]))
    assert any("near[0]" in e and "inside the range" in e for e in errors)
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(near=[slip], rel_tolerance=0.01))
    assert errors == []


@pytest.mark.parametrize("rubric", [None, [], [""]])
def test_free_without_rubric(rubric):
    def f(c):
        item = by_id(c["items"], "i3")
        item.pop("rubric") if rubric is None else item.update(rubric=rubric)
        item.pop("point")
    errors, _ = mutate(f)
    assert any("rubric" in e for e in errors)


def test_free_item_with_points_needs_no_rubric():
    errors, _ = mutate(lambda c: by_id(c["items"], "i3").pop("rubric"))
    assert errors == []


@pytest.mark.parametrize("drop", ["id", "must", "why"])
def test_point_needs_id_must_why(drop):
    errors, _ = mutate(lambda c: by_id(c["items"], "i2")["point"][0].pop(drop))
    assert any("item i2" in e and "point[0]" in e for e in errors)


def test_duplicate_point_id():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2")["point"][1].update(id="divide"))
    assert any("item i2" in e and "duplicate point id 'divide'" in e for e in errors)


def test_missed_names_unknown_point():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2")["near"][0].update(missed=["nope"]))
    assert any("item i2" in e and "near[0]" in e and "'nope'" in e for e in errors)
    errors, _ = mutate(lambda c: by_id(c["items"], "i1")["missed"].update({"3": ["nope"]}))
    assert any("item i1" in e and "option 3" in e and "'nope'" in e for e in errors)


@pytest.mark.parametrize("key", ["4", "x", "-1"])
def test_mcq_missed_key_not_an_option(key):
    errors, _ = mutate(lambda c: by_id(c["items"], "i1")["missed"].update({key: ["undo"]}))
    assert any("item i1" in e and f"missed key {key!r}" in e for e in errors)


def test_warn_no_points_and_no_intuition():
    def f(c):
        by_id(c["items"], "i2").pop("point")
        by_id(c["items"], "i2")["near"][0].pop("missed")
        by_id(c["items"], "i1").pop("intuition")
    errors, warnings = mutate(f)
    assert errors == []
    assert any("item i2" in w and "points" in w for w in warnings)
    assert any("item i1" in w and "intuition" in w for w in warnings)


@pytest.mark.parametrize("cid", ["H1", "P1"])  # H1 via a card and an item, P1 via an item only
def test_ready_session_with_unverified_claim(cid):
    errors, _ = mutate(lambda c: by_id(c["claims"], cid)["agent"].update(status="unverified"))
    assert any("ready" in e and cid in e for e in errors)


def test_draft_session_may_hold_unverified_claim():
    def f(c):
        by_id(c["claims"], "H1")["agent"].update(status="unverified")
        c["sessions"][0]["status"] = "draft"
    assert mutate(f) == ([], [])


def test_too_many_new_claims():
    errors, _ = mutate(lambda c: c["unit"].update(max_new_claims=1))
    assert any("new claims" in e for e in errors)


def test_prerequisite_claims_do_not_count_as_new():
    def f(c):
        c["unit"]["max_new_claims"] = 2
        c["cards"].append({"id": "c3", "claims": ["P1"], "title": "t", "body": "b"})
        c["sessions"][0]["steps"].append("card:c3")
    assert mutate(f)[0] == []


def test_warn_long_card():
    errors, warnings = mutate(lambda c: by_id(c["cards"], "c1").update(body="word " * 171))
    assert errors == [] and any("171 words" in w for w in warnings)


def test_warn_display_equation_on_one_line():
    _, warnings = mutate(lambda c: by_id(c["cards"], "c1").update(body="So\n\n$$N = N_0 e^{-kt}$$\n\nholds."))
    assert any("c1" in w and "$$" in w for w in warnings)
    _, warnings = mutate(lambda c: by_id(c["cards"], "c1").update(body="So\n\n$$\nN = N_0 e^{-kt}\n$$\n\nholds."))
    assert not any("$$" in w for w in warnings)
    _, warnings = mutate(lambda c: by_id(c["items"], "i2").update(explanation="$$t = \\ln 2 / k$$"))
    assert any("i2" in w and "$$" in w for w in warnings)


def test_warn_uncovered_level():
    errors, warnings = mutate(lambda c: by_id(c["claims"], "H1")["levels"].append("defend"))
    assert errors == [] and any("H1" in w and "defend" in w for w in warnings)


def test_numeric_decimals_and_near_are_checked():
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(decimals=-1))
    assert any("decimals" in e for e in errors)
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(near=[{"value": 1.0}]))
    assert any("near[0]" in e and "feedback" in e for e in errors)
    errors, _ = mutate(lambda c: by_id(c["items"], "i2").update(near=[{"value": 1.0, "feedback": "x", "result": "pass"}]))
    assert any("near[0]" in e and "partial or fail" in e for e in errors)
    _, warnings = mutate(lambda c: by_id(c["items"], "i2").update(prompt="Give two decimal places.", decimals=None))
    assert any("decimals" in w for w in warnings)


def test_source_file_not_found_is_a_warning():
    errors, warnings = mutate(lambda c: c["unit"]["source"].append({"key": "k", "cite": "Gone", "path": "no/such.pdf"}))
    assert errors == [] and any("'Gone'" in w and "no/such.pdf" in w for w in warnings)
