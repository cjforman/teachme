import pytest

from teachme.grading import grade_numeric, key_text, parse_number

SMALL = {"answer": 3.06e-19, "decimals": 2, "unit": "J"}


@pytest.mark.parametrize("text", [
    "3.06e-19", "3.06E-19", " 3.06 e-19 ", "3.06x10^-19", "3.06 X 10^-19", "3.06 × 10^-19", "3.06*10^-19",
    "3.06*10**-19", "3.06·10^(-19)", r"3.06 \times 10^{-19}", "3.06×10⁻¹⁹", "3.06x10^−19", "30.6e-20",
    "0.000000000000000000306",
])
def test_one_number_in_many_notations(text):
    assert parse_number(text) == 3.06e-19


def test_other_numbers_that_are_read():
    assert parse_number("0.5") == parse_number(".5") == parse_number("5.e-1") == 0.5
    assert parse_number("-2") == -2 and parse_number("+2") == 2
    assert parse_number("3.0 e019") == 3e19          # no minus sign typed: a positive exponent
    assert parse_number("10^3") == 1000 and parse_number("-10^3") == -1000 and parse_number("2x10^3") == 2000


@pytest.mark.parametrize("text", ["", "  ", None, "abc", "1/4", "2+2", "3.06e", "3.06x10", "105x", "1e999",
                                  "nan", "inf", "1_000", "3.06x10^-19 J", "0.5 0.6"])
def test_what_is_not_one_number(text):
    assert parse_number(text) is None


def test_a_rounded_answer_is_the_same_answer():
    for x in (3.06e-19, 3.1e-19, 3.0e-19, 3e-19):
        assert grade_numeric(SMALL, x)["result"] == "pass"
    assert grade_numeric(SMALL, 3.3e-19)["result"] == "fail"       # 8 percent out
    assert grade_numeric(SMALL, 3.06e-18)["result"] == "fail"      # a power of ten out
    assert grade_numeric({"answer": 0.693}, 0.7)["result"] == "pass"


def test_exact_answers_can_be_asked_for():
    exact = {"answer": 0.2, "rel_tolerance": 0, "tolerance": 0.001}
    assert grade_numeric(exact, 0.2)["result"] == "pass" and grade_numeric(exact, 0.21)["result"] == "fail"
    assert grade_numeric({"answer": 0.2}, 0.21)["result"] == "pass"
    zero = {"answer": 0.0, "tolerance": 0.005}
    assert grade_numeric(zero, 0.004)["result"] == "pass" and grade_numeric(zero, 0.01)["result"] == "fail"


def test_a_wider_absolute_tolerance_still_counts():
    assert grade_numeric({"answer": 1.0, "tolerance": 0.2}, 1.15)["result"] == "pass"


def test_key_in_powers_of_ten():
    assert key_text(SMALL) == "3.06 × 10^-19 J"
    assert key_text({"answer": 3.06e-19}) == "3.06 × 10^-19"
    assert key_text({"answer": 6.022e23, "decimals": 1}) == "6.0 × 10^23"
    assert key_text({"answer": 0.004, "decimals": 3}) == "0.004"
    assert grade_numeric(SMALL, -3e-19)["feedback"].endswith("The answer is 3.06 × 10^-19 J.")


ITEM = {"answer": 1.386, "tolerance": 0.01, "rel_tolerance": 0, "decimals": 2, "unit": "nats",
        "near": [{"value": 2.0, "feedback": "2 is the entropy in bits."},
                 {"value": 0.0, "result": "fail", "feedback": "Zero means no uncertainty."}]}


def test_key_is_shown_to_the_places_asked_for():
    assert key_text(ITEM) == "1.39 nats"
    assert key_text({"answer": 0.2}) == "0.2"
    assert key_text({"answer": 3.0, "decimals": 0, "unit": "min"}) == "3 min"


def test_right():
    g = grade_numeric(ITEM, 1.39)
    assert g == {"result": "pass", "feedback": "Right.", "diagnosed": True, "missed": []}


def test_missed_points_only_when_known():
    item = {**ITEM, "near": [{"value": 2.0, "feedback": "Bits.", "missed": ["units"]}, {"value": 0.0, "feedback": "Z"}]}
    assert grade_numeric(item, 2)["missed"] == ["units"]
    assert "missed" not in grade_numeric(item, 0)      # near entry without missed
    assert "missed" not in grade_numeric(item, -1.39)  # generic sign slip
    assert "missed" not in grade_numeric(item, 3)      # undiagnosed


def test_sign_slip_is_partial_and_named():
    g = grade_numeric(ITEM, -1.39)
    assert g["result"] == "partial" and g["diagnosed"]
    assert "size is right" in g["feedback"] and "sign" in g["feedback"] and "1.39 nats" in g["feedback"]
    assert "±" not in g["feedback"] and "1.386" not in g["feedback"]


def test_authored_near_miss_wins_and_says_what_was_right():
    g = grade_numeric(ITEM, 2)
    assert g["result"] == "partial" and g["diagnosed"]
    assert g["feedback"] == "2 is the entropy in bits. The answer is 1.39 nats."


def test_near_miss_can_be_a_fail():
    g = grade_numeric(ITEM, 0)
    assert g["result"] == "fail" and g["diagnosed"] and "Zero means" in g["feedback"]


def test_authored_sign_entry_beats_the_generic_one():
    item = {**ITEM, "near": [{"value": -1.386, "feedback": "Entropy is never negative."}]}
    assert grade_numeric(item, -1.39)["feedback"].startswith("Entropy is never negative.")


def test_unknown_slip_is_left_for_the_teacher():
    g = grade_numeric(ITEM, 3)
    assert g["result"] == "fail" and not g["diagnosed"]
    assert "teacher will look" in g["feedback"] and not g["feedback"].startswith("Wrong")


def test_zero_answer_has_no_sign_slip():
    g = grade_numeric({"answer": 0.0, "tolerance": 0.01}, 0.5)
    assert g["result"] == "fail" and not g["diagnosed"]
