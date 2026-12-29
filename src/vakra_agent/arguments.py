"""Check a tool call before it is sent, so a small slip costs one message and not the whole question."""
import difflib

_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}


def _fits(value, kind):
    if isinstance(value, bool) and kind in ("integer", "number"):
        return False
    return kind not in _TYPES or isinstance(value, _TYPES[kind])


def _convert(value, kind):
    """Safe conversions only: "2018" to 2018, 3.0 to 3, 5 to "5"."""
    try:
        if kind == "integer" and (isinstance(value, str) or isinstance(value, float) and value.is_integer()):
            return int(value)
        if kind == "number" and isinstance(value, str):
            return float(value)
        if kind == "string" and isinstance(value, (int, float)) and not isinstance(value, bool):
            return str(value)
    except ValueError:
        pass
    return value


def _kinds(field):
    options = field.get("anyOf") or field.get("oneOf") or [field]
    kinds = []
    for o in options:
        t = o.get("type")
        kinds += t if isinstance(t, list) else [t]
    return kinds


def check_arguments(schema, arguments, tool_names=()):
    """Return (repaired arguments, list of problems in plain words). `tool_names`: a tool name is never a value."""
    fields, fixed, problems = schema.get("properties", {}), {}, []
    for name, value in arguments.items():
        if name not in fields:
            near = difflib.get_close_matches(name, [f for f in fields if f not in arguments], 1, 0.8)
            if not near:
                problems.append(f"unknown argument '{name}'; allowed: {', '.join(fields) or 'none'}")
                continue
            name = near[0]
        kinds = _kinds(fields[name])
        if value is None and "null" in kinds:
            fixed[name] = value
            continue
        if None not in kinds and not any(_fits(value, k) for k in kinds):
            value = next((v for k in kinds if _fits(v := _convert(value, k), k)), value)
            if not any(_fits(value, k) for k in kinds):
                problems.append(f"'{name}' must be {' or '.join(kinds)}, got {type(value).__name__}")
        choices = fields[name].get("enum")
        if choices and value not in choices:
            same = [c for c in choices if str(c).lower() == str(value).lower()]
            if same:
                value = same[0]
            else:
                problems.append(f"'{name}' must be one of {choices}")
        if isinstance(value, str) and value in tool_names and value not in (choices or ()):
            problems.append(f"'{name}' got the name of the tool '{value}'. Call that tool first, then use its result here")
        fixed[name] = value
    problems += [f"missing argument '{n}'" for n in schema.get("required", []) if n not in fixed]
    return fixed, problems
