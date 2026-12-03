"""Reading and marking a numeric answer (SPEC section 5).

A number can be typed in more than one notation, and a rounded number is
the same answer. A wrong number is rarely all wrong: before calling it a
fail, look for a slip that can be named, one the author listed (`near`) or
a flipped sign.
"""
import math
import re

DEFAULT_REL_TOLERANCE = 0.05   # a number within 5 percent of the key is the key, rounded

_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_MANTISSA = r"[+-]?(?:\d+\.?\d*|\.\d+)"
_PLAIN = re.compile(rf"{_MANTISSA}(?:e[+-]?\d+)?")
_TIMES_TEN = re.compile(rf"(?:(?P<m>{_MANTISSA})(?:x|\*|×|·|⋅|\\times|\\cdot)|(?P<sign>[+-]?))"
                        r"10(?:\^|\*\*)\(?(?P<e>[+-]?\d+)\)?")


def parse_number(text):
    """The number a learner typed, or None if the text is not one number.

    Read as the same number: 0.000306, 3.06e-4, 3.06 E-4, 3.06x10^-4,
    3.06 × 10^-4, 3.06*10**-4, 3.06 \\times 10^{-4}, 3.06·10⁻⁴. Spaces are
    ignored. Nothing is worked out: "1/4" and "2+2" are not numbers here.
    """
    s = "".join(str(text or "").split()).lower()
    s = s.replace("−", "-").replace("–", "-").replace("{", "").replace("}", "")
    s = re.sub(r"10([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: "10^" + m.group(1).translate(_SUPERSCRIPTS), s)
    if _PLAIN.fullmatch(s):
        x = float(s)
    else:
        m = _TIMES_TEN.fullmatch(s)
        if not m:
            return None
        x = float(f"{m['m'] or m['sign'] + '1'}e{m['e']}")
    return x if math.isfinite(x) else None


def band(item, around, tolerance=None):
    """How far a number may be from `around` and still count as it: the
    absolute `tolerance`, or `rel_tolerance` of the value if that is wider."""
    tol = item.get("tolerance", 0) if tolerance is None else tolerance
    return max(tol, item.get("rel_tolerance", DEFAULT_REL_TOLERANCE) * abs(around))


def _powers_of_ten(text):
    """'3.06e-19' -> '3.06 × 10^-19'."""
    mantissa, exponent = text.split("e")
    return f"{mantissa} × 10^{int(exponent)}"


def key_text(item):
    """The answer as the learner is shown it. `decimals` is the number of
    places shown; for a key written in powers of ten (smaller than 0.001, or
    a million or more) it is the places of the leading number."""
    answer, places = item["answer"], item.get("decimals")
    if not isinstance(places, int):
        text = f"{answer:g}"
        text = _powers_of_ten(text) if "e" in text else text
    elif answer != 0 and not 1e-3 <= abs(answer) < 1e6:
        text = _powers_of_ten(f"{answer:.{places}e}")
    else:
        text = f"{answer:.{places}f}"
    return f"{text} {item['unit']}" if item.get("unit") else text


def grade_numeric(item, x):
    """Return {"result", "feedback", "diagnosed"} for the number x, plus
    "missed" (rubric point ids) when it is known which points were missed.

    `diagnosed` is False only when the answer is wrong and no slip could be
    named; the teacher then looks at it by hand (`teachme review`).
    """
    answer, key = item["answer"], key_text(item)
    if abs(x - answer) <= band(item, answer):
        return {"result": "pass", "feedback": "Right.", "diagnosed": True, "missed": []}
    for near in item.get("near", []):
        if abs(x - near["value"]) <= band(item, near["value"], near.get("tolerance")):
            out = {"result": near.get("result", "partial"), "diagnosed": True,
                   "feedback": f"{near['feedback'].strip()} The answer is {key}."}
            if "missed" in near:
                out["missed"] = list(near["missed"])
            return out
    if answer != 0 and abs(x + answer) <= band(item, answer):
        return {"result": "partial", "diagnosed": True,
                "feedback": f"The size is right and the sign is wrong. The answer is {key}."}
    return {"result": "fail", "diagnosed": False,
            "feedback": f"Not right. The answer is {key}. The app cannot tell where the slip was; "
                        "the teacher will look at this answer when grading."}
