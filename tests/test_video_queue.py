import datetime as dt

import pandas as pd
import pytest

from test_video_schemas import CLOSE, COARSE
from test_video_style import _row, _world, _wrestler
from ufcmodel.video import queue as Q, store
from ufcmodel.video.style import StyleMatcher

CFG = {"fights_per_week": 2, "main_card_bouts": 5, "recent_fights": 3, "closeup_for_latest": 2,
       "footage_dir": "x", "models": {}}


def result_for(task, vid):
    base = COARSE if task.kind == "coarse" else CLOSE
    return Q.PassResult({**base, "bout_id": task.bout_id}, 10, "m", 100)


def mk_world():
    ex = [_row(f"h{i}", "F", f"fill{i}", f"2020-0{i}-01") for i in range(1, 5)]
    ex += [_row(f"j{i}", "G", f"fill{i + 10}", f"2020-0{i}-15") for i in range(1, 4)]
    t, f = _world(ex)
    return StyleMatcher(t, f), t


def card(t):
    return pd.DataFrame([dict(fighter_id="F", opp_id="G", bout_id="new", weight_class="Lightweight", card_position=1)])


def test_queue_levels_and_order():
    m, t = mk_world()
    q = Q.build_queue(m, card(t), "ev", "2021-01-01", CFG)
    ids = [(x.bout_id, x.kind) for x in q]
    # F's latest two (h4, h3) and G's latest two (j3, j2) get close-up; third gets coarse only; every close-up also has coarse
    assert ("h4", "closeup") in ids and ("h4", "coarse") in ids and ("h2", "coarse") in ids and ("h2", "closeup") not in ids
    assert len({(x.bout_id, x.kind) for x in q}) == len(q)           # one task per fight and pass
    assert [x.priority for x in q] == sorted(x.priority for x in q)
    assert not any(x.bout_id == "new" for x in q)


def test_runner_weekly_cap_resume_and_missing_footage(tmp_path):
    m, t = mk_world()
    q = Q.build_queue(m, card(t), "ev", "2021-01-01", CFG)
    con = store.connect(":memory:")
    fights = sorted({x.bout_id for x in q})
    for b in fights[:-1]:                       # all but one fight have footage
        (tmp_path / f"{b}.mp4").write_bytes(b"x")
    cfg = {**CFG, "fights_per_week": 3}
    s1 = Q.run_queue(q, con, result_for, cfg, tmp_path)
    assert s1.stopped == "weekly_cap" and Q.fights_this_week(con) == 3
    n1 = con.execute("select count(*) from video_fights where status='done'").fetchone()[0]
    s1b = Q.run_queue(q, con, result_for, cfg, tmp_path)             # same week: nothing new is allowed, nothing redone
    assert s1b.done == 0 and con.execute("select count(*) from video_fights where status='done'").fetchone()[0] == n1
    nextweek = dt.date.today() + dt.timedelta(days=7)
    s2 = Q.run_queue(q, con, result_for, {**cfg, "fights_per_week": 10}, tmp_path, today=nextweek)
    assert s2.skipped_done >= n1 and s2.done > 0
    assert con.execute("select count(*) from video_fights where status='no_footage'").fetchone()[0] >= 1
    assert con.execute("select count(*) from video_segments s join video_fights f using(bout_id,prompt_version) "
                       "where f.status='no_footage'").fetchone()[0] == 0


def test_limit_stops_cleanly_and_invalid_is_retried(tmp_path):
    m, t = mk_world()
    q = Q.build_queue(m, card(t), "ev", "2021-01-01", CFG)
    con = store.connect(":memory:")
    for b in {x.bout_id for x in q}:
        (tmp_path / f"{b}.mp4").write_bytes(b"x")
    calls = []

    def flaky(task, vid):
        calls.append(task)
        if len(calls) == 2:
            raise Q.LimitReached("5h limit")
        return result_for(task, vid)

    cfg = {**CFG, "fights_per_week": 99}
    s = Q.run_queue(q, con, flaky, cfg, tmp_path)
    assert s.stopped == "limit" and s.done == 1
    assert not store.is_done(con, calls[1].bout_id, calls[1].prompt_version)     # limit-hit task is retried later
    bad = lambda task, vid: Q.PassResult({"bout_id": task.bout_id, "prompt_version": "x", "rounds": []}, 1, "m", 1)
    con2 = store.connect(":memory:")
    s2 = Q.run_queue(q[:2], con2, bad, cfg, tmp_path)
    assert s2.failed == 2 and s2.done == 0
    s3 = Q.run_queue(q, con, result_for, cfg, tmp_path)                           # resume finishes everything
    assert s3.stopped == "" and all(store.is_done(con, x.bout_id, x.prompt_version) for x in q)
