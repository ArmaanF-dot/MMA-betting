import pandas as pd
import pytest

from ufcmodel.video import style as S


def _row(bout, f, opp, date, wc="Lightweight", secs=900, **kw):
    base = dict(bout_id=bout, fighter_id=f, opp_id=opp, event_id="e" + bout, date=pd.Timestamp(date), weight_class=wc,
                card_position=1, fight_seconds=secs, sig_l=30, sig_a=60, head_l=20, body_l=5, leg_l=5, dist_l=24,
                clinch_l=3, ground_l=3, td_a=1, ctrl_sec=60)
    base.update(kw)
    return base


def _world(extra=()):
    """40 filler fighters in one weight class plus a small scripted story. Returns (table, fighters)."""
    rows, k = [], 0
    for i in range(40):
        for j in range(3):
            k += 1
            a, b = f"fill{i}", f"fill{(i + j + 1) % 40}"
            d = f"2018-0{1 + j}-{10 + i % 10}"
            rows.append(_row(f"fb{k}", a, b, d, td_a=i % 5, ctrl_sec=30 * (i % 7), sig_a=40 + i))
            rows.append(_row(f"fb{k}", b, a, d, td_a=(i + 2) % 5, ctrl_sec=20 * (i % 6), sig_a=45 + i))
    rows += list(extra)
    t = pd.DataFrame(rows)
    t["date"] = pd.to_datetime(t["date"])
    t = t.sort_values(["date", "bout_id"]).reset_index(drop=True)
    ids = set(t.fighter_id) | set(t.opp_id)
    f = pd.DataFrame({"fighter_id": sorted(ids), "stance": "Orthodox", "height_cm": 178.0, "reach_cm": 180.0}).set_index("fighter_id")
    return t, f


def _wrestler(fid, opp, bout, date):
    return _row(bout, fid, opp, date, td_a=12, ctrl_sec=500, sig_a=30, dist_l=5, clinch_l=5, ground_l=20)


def test_profile_uses_only_earlier_fights():
    ex = [_wrestler("W", "fill1", "w1", "2020-01-01"), _wrestler("W", "fill2", "w2", "2020-06-01"),
          _wrestler("W", "fill3", "w3", "2021-01-01")]
    t, f = _world(ex)
    m = S.StyleMatcher(t, f)
    p_before = m.profile("W", pd.Timestamp("2020-07-01"), "Lightweight")   # sees w1, w2
    # change a LATER fight drastically; the earlier-dated profile must not move
    t2 = t.copy()
    t2.loc[t2.bout_id == "w3", ["td_a", "ctrl_sec"]] = 0
    p_same = S.StyleMatcher(t2, f).profile("W", pd.Timestamp("2020-07-01"), "Lightweight")
    assert p_before == p_same
    # and a fight ON the cut-off date is excluded too
    assert m.profile("W", pd.Timestamp("2020-06-01"), "Lightweight") is None   # only w1 earlier -> too few


def test_match_ignores_future_changes_to_opponents():
    """Past opponents are described as of when they met the fighter; the upcoming opponent as of the event."""
    ex = [_wrestler("W", "fill1", "w1", "2019-01-01"), _wrestler("W", "fill2", "w2", "2019-02-01"),
          _row("x1", "F", "OLD1", "2019-05-01"), _row("x2", "F", "OLD2", "2019-08-01"),
          _row("x3", "F", "OLD3", "2020-01-01"), _row("x4", "F", "OLD4", "2020-03-01"),
          _row("x5", "F", "OLD5", "2020-05-01"), _row("x6", "F", "OLD6", "2020-06-01")]
    t, f = _world(ex)
    # give each OLD opponent two prior fights so they can be described
    extra = []
    for i in range(1, 7):
        for j in range(2):
            args = (f"o{i}{j}", f"OLD{i}", f"fill{i + j}", f"2018-0{4 + j}-01")
            # OLD1, OLD2 grapple like W; the rest do not
            extra.append(_wrestler(args[1], args[2], args[0], args[3]) if i <= 2 else _row(*args))
    t = pd.concat([t, pd.DataFrame(extra)]).sort_values(["date", "bout_id"]).reset_index(drop=True)
    for fid in [f"OLD{i}" for i in range(1, 7)]:
        f.loc[fid] = ["Orthodox", 178.0, 180.0]
    m = S.StyleMatcher(t, f)
    base = m.match("F", "W", "ev", "2021-01-01", "Lightweight")
    assert base.similarity is not None, base.reason   # the comparison below must be non-trivial
    # rewrite everything that happens AFTER the event or after the relevant meeting date
    t2 = t.copy()
    late = t2.date > pd.Timestamp("2020-06-02")
    t2.loc[late & (t2.fighter_id == "W"), ["td_a", "ctrl_sec"]] = 0
    t2 = pd.concat([t2, pd.DataFrame([_row("late", "OLD1", "fill9", "2022-01-01", td_a=30, ctrl_sec=800)])])
    t2["date"] = pd.to_datetime(t2["date"])
    t2 = t2.sort_values(["date", "bout_id"]).reset_index(drop=True)
    after = S.StyleMatcher(t2, f).match("F", "W", "ev", "2021-01-01", "Lightweight")
    assert (base.matched_bout_id, base.similarity) == (after.matched_bout_id, after.similarity)


def test_best_match_in_last_three_is_skipped_and_slots_empty_when_nobody_passes():
    t, f = _world([_wrestler("W", "fill1", "w1", "2019-01-01"), _wrestler("W", "fill2", "w2", "2019-02-01")])
    m = S.StyleMatcher(t, f)
    # fill5 has only 3 fights, all of which are its "last 3" -> no candidates outside them
    r = m.match("fill5", "W", "ev", "2022-01-01", "Lightweight")
    assert r.n_recent == 3 and r.matched_bout_id is None and r.faced_similar_style is False and r.reason
    assert r.matched_bout_id not in r.recent_bout_ids


def test_fewer_than_three_fights_records_count():
    t, f = _world([_row("n1", "NEW", "fill1", "2020-01-01")])
    r = S.StyleMatcher(t, f).match("NEW", "fill2", "ev", "2021-01-01", "Lightweight")
    assert r.n_recent == 1 and not r.faced_similar_style


def test_recency_and_footage_rules(monkeypatch):
    # two identical-style past opponents, one recent one old: the recent one wins; no footage -> next one
    ex = []
    for name, d in [("NEARX", "2020-03-01"), ("FARX", "2013-03-01")]:
        for j in range(2):
            ex.append(_wrestler(name, f"fill{j + 3}", f"p{name}{j}", f"{d[:4]}-01-0{j + 1}" if False else f"{int(d[:4]) - 1}-0{j + 1}-01"))
    ex += [_row("m1", "F", "NEARX", "2020-03-01"), _row("m2", "F", "FARX", "2013-03-01")]
    ex += [_row(f"r{i}", "F", f"fill{i}", f"2020-0{4 + i}-01") for i in range(1, 4)]
    ex += [_wrestler("W", "fill8", "w1", "2019-01-01"), _wrestler("W", "fill9", "w2", "2019-02-01")]
    t, f = _world(ex)
    f = f.reindex(sorted(set(f.index) | set(t.fighter_id) | set(t.opp_id)))
    f[["stance", "height_cm", "reach_cm"]] = f[["stance", "height_cm", "reach_cm"]].fillna({"stance": "Orthodox", "height_cm": 178.0, "reach_cm": 180.0})
    m = S.StyleMatcher(t, f)
    r = m.match("F", "W", "ev", "2021-01-01", "Lightweight")
    assert r.matched_bout_id == "m1" and r.faced_similar_style
    assert 0 < r.score < r.similarity <= 1
    r2 = m.match("F", "W", "ev", "2021-01-01", "Lightweight", has_footage=lambda b: b != "m1")
    assert r2.matched_bout_id in (None, "m2")


def test_distance_stance_and_symmetry():
    a = {m: 0.0 for m in S.MEASURES}; b = dict(a)
    a["_stance"], b["_stance"] = "Orthodox", "Orthodox"
    assert S.StyleMatcher.distance(a, b) == 0
    b["_stance"] = "Southpaw"
    d = S.StyleMatcher.distance(a, b)
    assert d > 0 and d == S.StyleMatcher.distance(b, a)
    assert S.StyleMatcher.similarity(0) == 1.0


def test_real_database_smoke():
    import duckdb
    from pathlib import Path
    DB_PATH = Path(__file__).resolve().parents[1] / 'data' / 'processed' / 'ufc.duckdb'
    if not DB_PATH.exists():
        pytest.skip("no database")
    con = duckdb.connect(str(DB_PATH), read_only=True)
    t = S.load_table(con)
    assert {"opp_id", "date", "weight_class"} <= set(t.columns)
    assert (t.fighter_id != t.opp_id).all()


def test_nonstandard_weight_class_resolves_to_fighters_usual_class():
    t, f = _world()
    m = S.StyleMatcher(t, f)
    assert m.resolve_wc("Catch Weight", ["fill1", "fill2"], "2022-01-01") == "Lightweight"
    assert m.resolve_wc("Lightweight", ["fill1"], "2022-01-01") == "Lightweight"
