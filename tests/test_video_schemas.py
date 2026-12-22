import copy

from ufcmodel.video import schemas as S

SEG = {"start": 0, "end": 10, "position": "distance", "controller": "none", "location": "open_mat", "retreating": "B", "confidence": "high"}
COARSE = {"bout_id": "b1", "prompt_version": "coarse-v1", "rounds": [
    {"round": 1, "identification": {"A": "black shorts, tattoo left arm", "B": "red shorts", "confirmed": True}, "segments": [SEG]}]}
TD = {"round": 1, "time": 42.5, "type": "takedown_attempt", "actor": "A", "kind": "double", "location": "fence", "setup": "jab",
      "defence": "sprawl", "outcome": "stuffed", "confidence": "medium"}
CLOSE = {"bout_id": "b1", "prompt_version": "closeup-v1", "events": [TD]}


def test_valid_examples():
    assert S.validate_coarse(COARSE) == []
    assert S.validate_closeup(CLOSE) == []
    assert S.validate_closeup({**CLOSE, "events": []}) == []


def test_unclear_is_allowed_but_not_with_high_confidence():
    c = copy.deepcopy(COARSE)
    c["rounds"][0]["segments"][0].update(position="unclear", confidence="low")
    assert S.validate_coarse(c) == []
    c["rounds"][0]["segments"][0]["confidence"] = "high"
    assert any("high confidence" in e for e in S.validate_coarse(c))
    e = copy.deepcopy(CLOSE)
    e["events"][0].update(defence="unclear")
    assert any("high confidence" in x for x in S.validate_closeup(e)) is False  # medium + unclear is fine
    e["events"][0]["confidence"] = "high"
    assert any("high confidence" in x for x in S.validate_closeup(e))


def test_rejects_guesses_and_junk():
    c = copy.deepcopy(COARSE)
    c["rounds"][0]["segments"][0]["position"] = "maybe_mount"
    c["rounds"][0]["segments"][0]["strikes_landed"] = 12          # strike counts are never asked for
    errs = S.validate_coarse(c)
    assert any("position" in e for e in errs) and any("strikes_landed" in e for e in errs)
    assert S.validate_coarse({}) and S.validate_coarse("x") and S.validate_closeup([])
    bad = copy.deepcopy(CLOSE); bad["events"][0]["type"] = "knockout_of_the_year"
    assert S.validate_closeup(bad)
    bad = copy.deepcopy(CLOSE); del bad["events"][0]["outcome"]
    assert any("outcome: missing" in e for e in S.validate_closeup(bad))
    bad = copy.deepcopy(CLOSE); bad["prompt_version"] = "old"
    assert S.validate_closeup(bad)


def test_segment_ordering_and_identification():
    c = copy.deepcopy(COARSE)
    c["rounds"][0]["segments"] = [SEG, {**SEG, "start": 5, "end": 8}]
    assert any("overlaps" in e for e in S.validate_coarse(c))
    c = copy.deepcopy(COARSE)
    c["rounds"][0]["segments"][0].update(start=9, end=3)
    assert any("end must be after start" in e for e in S.validate_coarse(c))
    c = copy.deepcopy(COARSE)
    del c["rounds"][0]["identification"]
    assert S.validate_coarse(c)


def test_vocabularies_match_hand_tagger():
    import re
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "tools" / "tagger.html").read_text()
    for pos in S.POSITIONS:
        if pos != "unclear":
            assert f'"{pos}"' in html
    for k in S.EVENT_FIELDS["takedown_attempt"]["kind"]:
        if k != "unclear":
            assert f'"{k}"' in html
