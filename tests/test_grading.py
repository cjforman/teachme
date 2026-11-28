from teachme.grading import grade_numeric, key_text

ITEM = {"answer": 1.386, "tolerance": 0.01, "decimals": 2, "unit": "nats",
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
