"""C2: JSON schemas + validator for the two vision passes. `unclear` is always allowed; guessing is not.

Vocabularies reuse the existing hand tagger (tools/tagger.html) so video output and hand tags compare directly.
Fighters are "A" and "B" (A = the first fighter named in the prompt); each round starts with an identification block
(shorts colour and features) so the reader can confirm who is who.
A reply that says `unclear` must not claim high confidence. Strike counts are never asked for (UFCStats has them).
Validation returns a list of error strings: empty = valid.
"""
from __future__ import annotations

PROMPT_VERSION_COARSE = "coarse-v1"
PROMPT_VERSION_CLOSEUP = "closeup-v1"
UNCLEAR = "unclear"
CONF = ["low", "medium", "high"]
WHO = ["A", "B", "none", UNCLEAR]

POSITIONS = ["distance", "clinch_open", "clinch_cage_A_pins_B", "clinch_cage_B_pins_A", "back_standing_A_on_B",
             "back_standing_B_on_A", "ground_guard", "ground_half_guard", "ground_side_control", "ground_mount",
             "ground_back", "ground_front_headlock", "ground_turtle", UNCLEAR]
LOCATION = ["fence", "open_mat", UNCLEAR]

COARSE_SEGMENT = {  # field -> enum list | "number" | "str"
    "start": "number", "end": "number", "position": POSITIONS, "controller": WHO, "location": LOCATION,
    "retreating": WHO, "confidence": CONF}

EVENT_FIELDS = {
    "takedown_attempt": {
        "kind": ["single", "double", "high_crotch", "body_lock", "inside_trip", "outside_trip", "ankle_pick", "reactive_double",
                 "throw", "kick_catch", "mat_return", UNCLEAR],
        "location": LOCATION,
        "setup": ["none", "jab", "cross", "overhand", "hook", "low_kick", "body_kick", "feint", "clinch", UNCLEAR],
        "defence": ["none", "sprawl", "wall_stand", "whizzer", "underhook", "head_hunt", "guard_pull", "other", UNCLEAR],
        "outcome": ["landed", "stuffed", "landed_up_10s", "landed_up_30s", UNCLEAR]},
    "pressure_sequence": {
        "exit": ["straight_back", "lateral", "pivot", "clinch", "counter", UNCLEAR],
        "ends_on_cage": ["yes", "no", UNCLEAR]},
    "hurt_event": {
        "kind": ["rocked", "knockdown", UNCLEAR],
        "response": ["fires_back", "clinches", "retreats", "shells", "shoots", UNCLEAR]},
    "get_up": {"method": ["wall_walk", "technical_standup", "scramble", "referee_standup", UNCLEAR]},
    "submission_attempt": {"outcome": ["escaped", "tapped", "round_ended", UNCLEAR]},
}


def _enum(errs, path, val, allowed):
    if allowed == "number":
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            errs.append(f"{path}: expected number, got {val!r}")
    elif allowed == "str":
        if not isinstance(val, str) or not val:
            errs.append(f"{path}: expected non-empty string")
    elif val not in allowed:
        errs.append(f"{path}: {val!r} not one of {allowed}")


def _check_obj(errs, path, obj, spec, extra_ok=False):
    if not isinstance(obj, dict):
        errs.append(f"{path}: expected object")
        return False
    for k, allowed in spec.items():
        if k not in obj:
            errs.append(f"{path}.{k}: missing")
        else:
            _enum(errs, f"{path}.{k}", obj[k], allowed)
    if not extra_ok:
        for k in obj:
            if k not in spec:
                errs.append(f"{path}.{k}: unexpected field")
    return True


def _check_unclear_conf(errs, path, obj):
    if isinstance(obj, dict) and obj.get("confidence") == "high" and any(v == UNCLEAR for v in obj.values()):
        errs.append(f"{path}: claims high confidence while answering 'unclear'")


def validate_coarse(obj: dict) -> list[str]:
    """{"bout_id", "prompt_version", "rounds":[{"round","identification":{round,A,B,confirmed},"segments":[...]}]}"""
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["$: expected object"]
    for k, allowed in {"bout_id": "str", "prompt_version": [PROMPT_VERSION_COARSE]}.items():
        if k not in obj:
            errs.append(f"$.{k}: missing")
        else:
            _enum(errs, f"$.{k}", obj[k], allowed)
    if not isinstance(obj.get("rounds"), list):
        return errs + ["$.rounds: expected list"]
    if not obj["rounds"]:
        errs.append("$.rounds: empty")
    for i, rd in enumerate(obj["rounds"]):
        p = f"$.rounds[{i}]"
        if not isinstance(rd, dict):
            errs.append(f"{p}: expected object")
            continue
        if "round" not in rd:
            errs.append(f"{p}.round: missing")
        else:
            _enum(errs, p + ".round", rd["round"], "number")
        _check_obj(errs, p + ".identification", rd.get("identification"),
                   {"A": "str", "B": "str", "confirmed": [True, False]})
        segs = rd.get("segments")
        if not isinstance(segs, list):
            errs.append(f"{p}.segments: expected list")
            continue
        prev_end = None
        for j, s in enumerate(segs):
            sp = f"{p}.segments[{j}]"
            if _check_obj(errs, sp, s, COARSE_SEGMENT):
                _check_unclear_conf(errs, sp, s)
                if isinstance(s.get("start"), (int, float)) and isinstance(s.get("end"), (int, float)):
                    if s["end"] <= s["start"]:
                        errs.append(f"{sp}: end must be after start")
                    if prev_end is not None and s["start"] < prev_end - 1e-9:
                        errs.append(f"{sp}: overlaps previous segment")
                    prev_end = s["end"]
    return errs


def validate_closeup(obj: dict) -> list[str]:
    """{"bout_id", "prompt_version", "events":[{"round","time","type","actor", <type fields>, "confidence"}]}"""
    errs: list[str] = []
    if not isinstance(obj, dict):
        return ["$: expected object"]
    for k, allowed in {"bout_id": "str", "prompt_version": [PROMPT_VERSION_CLOSEUP]}.items():
        if k not in obj:
            errs.append(f"$.{k}: missing")
        else:
            _enum(errs, f"$.{k}", obj[k], allowed)
    ev = obj.get("events")
    if not isinstance(ev, list):
        return errs + ["$.events: expected list"]
    for i, e in enumerate(ev):
        p = f"$.events[{i}]"
        if not isinstance(e, dict):
            errs.append(f"{p}: expected object")
            continue
        t = e.get("type")
        if t not in EVENT_FIELDS:
            errs.append(f"{p}.type: {t!r} not one of {sorted(EVENT_FIELDS)}")
            continue
        spec = {"round": "number", "time": "number", "type": [t], "actor": WHO, "confidence": CONF, **EVENT_FIELDS[t]}
        _check_obj(errs, p, e, spec)
        _check_unclear_conf(errs, p, e)
    return errs


def json_schema_hint(kind: str) -> dict:
    """Plain description of the expected reply, to paste into a prompt."""
    if kind == "coarse":
        return {"bout_id": "str", "prompt_version": PROMPT_VERSION_COARSE,
                "rounds": [{"round": "number", "identification": {"A": "shorts colour + features", "B": "...", "confirmed": "true|false"},
                            "segments": [{k: v for k, v in COARSE_SEGMENT.items()}]}]}
    return {"bout_id": "str", "prompt_version": PROMPT_VERSION_CLOSEUP,
            "events": [{"round": "number", "time": "seconds", "type": sorted(EVENT_FIELDS), "actor": WHO, "confidence": CONF,
                        "...": "plus the fields listed for that type"}], "fields_by_type": EVENT_FIELDS}
