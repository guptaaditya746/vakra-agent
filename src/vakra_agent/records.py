"""Count and check result files before they are sent anywhere."""

_FIELDS = {"uuid": str, "domain": str, "status": str, "error": str, "duration_s": (int, float), "output": list}


def check_records(records, expected_ids=None):
    """Problems in one result file, in plain words. An empty list means it is fine."""
    problems, seen = [], set()
    for i, r in enumerate(records):
        bad = [k for k, kind in _FIELDS.items() if not isinstance(r.get(k), kind)]
        if bad:
            problems.append(f"record {i}: missing or wrong {', '.join(bad)}")
            continue
        if r["uuid"] in seen:
            problems.append(f"record {i}: the same uuid twice (the official scorer keeps only the last one)")
        seen.add(r["uuid"])
        for t in r["output"]:
            calls = (t.get("sequence") or {}).get("tool_call")
            if not isinstance(t.get("answer"), str) or not isinstance(calls, list) \
                    or any(not isinstance(c.get("name"), str) or not isinstance(c.get("arguments"), dict) for c in calls):
                problems.append(f"record {i}: a turn has no text answer or a malformed tool call")
    if expected_ids is not None and set(expected_ids) - seen:
        problems.append(f"{len(set(expected_ids) - seen)} questions have no answer")
    return problems
