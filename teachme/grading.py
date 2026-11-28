"""Marking a numeric answer (SPEC section 5).

A wrong number is rarely all wrong. Before calling it a fail, look for a
slip that can be named: one the author listed (`near`), or a flipped sign.
"""


def key_text(item):
    """The answer as the learner is shown it: to the places the prompt asks for."""
    answer, places = item["answer"], item.get("decimals")
    text = f"{answer:.{places}f}" if isinstance(places, int) else f"{answer:g}"
    return f"{text} {item['unit']}" if item.get("unit") else text


def grade_numeric(item, x):
    """Return {"result", "feedback", "diagnosed"} for the number x, plus
    "missed" (rubric point ids) when it is known which points were missed.

    `diagnosed` is False only when the answer is wrong and no slip could be
    named; the teacher then looks at it by hand (`teachme review`).
    """
    answer, tol, key = item["answer"], item["tolerance"], key_text(item)
    if abs(x - answer) <= tol:
        return {"result": "pass", "feedback": "Right.", "diagnosed": True, "missed": []}
    for near in item.get("near", []):
        if abs(x - near["value"]) <= near.get("tolerance", tol):
            out = {"result": near.get("result", "partial"), "diagnosed": True,
                   "feedback": f"{near['feedback'].strip()} The answer is {key}."}
            if "missed" in near:
                out["missed"] = list(near["missed"])
            return out
    if answer != 0 and abs(x + answer) <= tol:
        return {"result": "partial", "diagnosed": True,
                "feedback": f"The size is right and the sign is wrong. The answer is {key}."}
    return {"result": "fail", "diagnosed": False,
            "feedback": f"Not right. The answer is {key}. The app cannot tell where the slip was; "
                        "the teacher will look at this answer when grading."}
