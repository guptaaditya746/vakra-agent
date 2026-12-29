"""The submit check: fixed rules in code look at every answer before it counts. No model is asked.

`check_answer` returns None if the answer may go out, or (kind, reason in plain words). The agent sends the reason back
to the model, which can then use its tools again or write a better answer.
"""
import math
import re

_NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?:[eE][+-]?\d+)?(?![\w])")
_CALL_AS_TEXT = re.compile(r'<tool_call>|^\s*\{\s*"(?:name|function|tool)"\s*:')


def numbers(text):
    """[(value, decimals)] for every number in a text: 1,234.50 is one number, the 3 in H3K is none."""
    found = []
    for token in _NUMBER.findall(str(text)):
        token = token.rstrip(",").replace(",", "")
        fraction = re.search(r"\.(\d+)", token)
        try:
            value = float(token)
        except ValueError:
            continue
        if math.isfinite(value):
            found.append((value, len(fraction.group(1)) if fraction else 0))
    return found


def unsupported_numbers(answer, evidence):
    """Numbers of the answer that no evidence text contains. A rounded copy (3.14 for 3.14159) counts as supported."""
    known = {v for text in evidence for v, _ in numbers(text)}
    missing = []
    for value, decimals in numbers(answer):
        if value in known or any(abs(value - k) <= 0.5 * 10 ** -decimals + 1e-9 for k in known):
            continue
        missing.append(int(value) if value.is_integer() else value)
    return missing


def is_error(result):
    return result.lstrip().lower().startswith("error")


def check_answer(answer, results, given, refusal, can_try=False):
    """`results`: texts of the tool results; `given`: question and earlier turns. Returns None or (kind, reason).

    `can_try`: allowed tools exist and none was called, so a refusal comes too early. The agent asks for this once only.
    """
    if not answer.strip():
        return "empty", "The answer is empty."
    if _CALL_AS_TEXT.search(answer):
        return "tool call as text", "This is a tool call written as text. Make a real tool call, or write the answer in words."
    if answer.strip().rstrip(".").lower() == refusal.rstrip(".").lower():
        return ("gave up", "You did not try any tool. Call the tool that fits best. If it does not help, you can still refuse.") if can_try else None
    if not results:
        return "no evidence", f"No tool was used, so nothing supports this answer. Call a tool, or reply exactly: {refusal}"
    if all(map(is_error, results)):
        return "only errors", f"Every tool call failed, so nothing supports this answer. Try another call, or reply exactly: {refusal}"
    missing = unsupported_numbers(answer, [*results, *given])
    if missing:
        listed = ", ".join(map(str, missing[:5]))
        return "unknown number", f"No tool result contains: {listed}. Copy numbers exactly from the tool results, or call a tool that returns them."
    return None
