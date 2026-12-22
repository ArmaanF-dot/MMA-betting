import pytest

from ufcmodel.video import store as S
from ufcmodel.video.style import Match
from test_video_schemas import COARSE, CLOSE


@pytest.fixture
def con():
    return S.connect(":memory:")


def count(con, t):
    return con.execute(f"select count(*) from {t}").fetchone()[0]


def test_coarse_save_is_idempotent(con):
    assert not S.is_done(con, "b1", "coarse-v1")
    for _ in range(3):
        S.save_coarse(con, COARSE, "folder", 35, "sonnet", 1000)
    assert count(con, "video_fights") == 1 and count(con, "video_segments") == 1
    assert S.is_done(con, "b1", "coarse-v1") and not S.is_done(con, "b1", "coarse-v2")
    row = con.execute("select ident_a, ident_confirmed from video_segments").fetchone()
    assert row[0].startswith("black") and row[1] is True


def test_closeup_save_and_json_fields(con):
    S.save_closeup(con, CLOSE, "folder", 80, "opus", 5000)
    S.save_closeup(con, CLOSE, "folder", 80, "opus", 5000)
    assert count(con, "video_events") == 1
    f = con.execute("select json_extract_string(fields,'$.defence'), type from video_events").fetchone()
    assert f == ("sprawl", "takedown_attempt")


def test_invalid_results_rejected_and_nothing_written(con):
    bad = {**COARSE, "rounds": []}
    with pytest.raises(ValueError):
        S.save_coarse(con, bad, "f", 1, "m", 1)
    assert count(con, "video_fights") == 0


def test_missing_footage_is_a_status_not_zeros(con):
    S.mark_status(con, "b9", "coarse-v1", "no_footage")
    assert S.is_done(con, "b9", "coarse-v1")
    assert count(con, "video_segments") == 0 and count(con, "video_events") == 0
    S.mark_status(con, "b8", "coarse-v1", "failed", "limit")
    assert not S.is_done(con, "b8", "coarse-v1")           # failures are retried


def test_style_match_upsert(con):
    m = Match("f1", "e1", "b1", "o1", 0.6, 0.4, True, 3)
    S.save_style_match(con, m); S.save_style_match(con, m)
    assert count(con, "style_matches") == 1
    S.save_style_match(con, Match("f2", "e1", None, None, None, None, False, 1, reason="none"))
    assert con.execute("select count(*) from style_matches where matched_bout_id is null").fetchone()[0] == 1
