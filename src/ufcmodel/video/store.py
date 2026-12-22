"""C3: DuckDB storage for video results. Separate file (video/data/video.duckdb, git-ignored) so `ufcmodel update`
never wipes it. Everything joins on bout_id / fighter_id / event_id (UFCStats hashes).

Idempotent: saving a pass for (bout_id, prompt_version) replaces that pass's rows; a fight is never processed twice
unless the prompt version changes (`is_done`). Missing footage is stored as status 'no_footage', never as zeros.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

from ufcmodel.video import schemas

DEFAULT_DB = Path(__file__).resolve().parents[3] / "video" / "data" / "video.duckdb"

DDL = """
CREATE TABLE IF NOT EXISTS video_fights (
  bout_id VARCHAR, prompt_version VARCHAR, source VARCHAR, frames_used INTEGER, model VARCHAR,
  tokens_used BIGINT, status VARCHAR,  -- done | no_footage | failed | invalid
  detail VARCHAR, processed_at TIMESTAMP DEFAULT current_timestamp,
  PRIMARY KEY (bout_id, prompt_version));
CREATE TABLE IF NOT EXISTS video_segments (
  bout_id VARCHAR, prompt_version VARCHAR, round INTEGER, start_s DOUBLE, end_s DOUBLE, position VARCHAR,
  controller VARCHAR, location VARCHAR, retreating VARCHAR, confidence VARCHAR,
  ident_a VARCHAR, ident_b VARCHAR, ident_confirmed BOOLEAN);   -- A/B = first/second fighter as named in the prompt
CREATE TABLE IF NOT EXISTS video_events (
  bout_id VARCHAR, prompt_version VARCHAR, round INTEGER, t_sec DOUBLE, type VARCHAR, actor VARCHAR,
  fields VARCHAR,  -- JSON of the type-specific fields
  confidence VARCHAR);
CREATE TABLE IF NOT EXISTS style_matches (
  event_id VARCHAR, fighter_id VARCHAR, matcher_version VARCHAR, matched_bout_id VARCHAR, matched_opponent_id VARCHAR,
  similarity DOUBLE, score DOUBLE, faced_similar_style BOOLEAN, n_recent INTEGER, reason VARCHAR,
  PRIMARY KEY (event_id, fighter_id, matcher_version));
"""


def connect(path: Path | str = DEFAULT_DB) -> duckdb.DuckDBPyConnection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(DDL)
    return con


def is_done(con, bout_id: str, prompt_version: str) -> bool:
    r = con.execute("SELECT status FROM video_fights WHERE bout_id=? AND prompt_version=?", [bout_id, prompt_version]).fetchone()
    return bool(r) and r[0] in ("done", "no_footage")


def _replace_fight(con, bout_id, prompt_version, source, frames_used, model, tokens, status, detail):
    con.execute("DELETE FROM video_segments WHERE bout_id=? AND prompt_version=?", [bout_id, prompt_version])
    con.execute("DELETE FROM video_events WHERE bout_id=? AND prompt_version=?", [bout_id, prompt_version])
    con.execute("DELETE FROM video_fights WHERE bout_id=? AND prompt_version=?", [bout_id, prompt_version])
    con.execute("INSERT INTO video_fights (bout_id,prompt_version,source,frames_used,model,tokens_used,status,detail) "
                "VALUES (?,?,?,?,?,?,?,?)", [bout_id, prompt_version, source, frames_used, model, tokens, status, detail])


def mark_status(con, bout_id, prompt_version, status, detail="", source=None, model=None):
    """Record no_footage / failed without any segment or event rows."""
    con.execute("BEGIN")
    try:
        _replace_fight(con, bout_id, prompt_version, source, 0, model, 0, status, detail)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def save_coarse(con, result: dict, source: str, frames_used: int, model: str, tokens_used: int) -> None:
    errs = schemas.validate_coarse(result)
    if errs:
        raise ValueError("invalid coarse result: " + "; ".join(errs[:5]))
    b, pv = result["bout_id"], result["prompt_version"]
    con.execute("BEGIN")
    try:
        _replace_fight(con, b, pv, source, frames_used, model, tokens_used, "done", "")
        for rd in result["rounds"]:
            idn = rd["identification"]
            for s in rd["segments"]:
                con.execute("INSERT INTO video_segments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            [b, pv, int(rd["round"]), s["start"], s["end"], s["position"], s["controller"], s["location"],
                             s["retreating"], s["confidence"], idn["A"], idn["B"], idn["confirmed"]])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def save_closeup(con, result: dict, source: str, frames_used: int, model: str, tokens_used: int) -> None:
    errs = schemas.validate_closeup(result)
    if errs:
        raise ValueError("invalid close-up result: " + "; ".join(errs[:5]))
    b, pv = result["bout_id"], result["prompt_version"]
    con.execute("BEGIN")
    try:
        _replace_fight(con, b, pv, source, frames_used, model, tokens_used, "done", "")
        for e in result["events"]:
            extra = {k: v for k, v in e.items() if k not in ("round", "time", "type", "actor", "confidence")}
            con.execute("INSERT INTO video_events VALUES (?,?,?,?,?,?,?,?)",
                        [b, pv, int(e["round"]), e["time"], e["type"], e["actor"], json.dumps(extra, sort_keys=True), e["confidence"]])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def save_style_match(con, m, matcher_version: str = "style-v1") -> None:
    """`m` is a style.Match."""
    con.execute("DELETE FROM style_matches WHERE event_id=? AND fighter_id=? AND matcher_version=?",
                [m.event_id, m.fighter_id, matcher_version])
    con.execute("INSERT INTO style_matches VALUES (?,?,?,?,?,?,?,?,?,?)",
                [m.event_id, m.fighter_id, matcher_version, m.matched_bout_id, m.matched_opponent_id, m.similarity, m.score,
                 m.faced_similar_style, m.n_recent, m.reason])
