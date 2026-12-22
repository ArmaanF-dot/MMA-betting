"""C4: queue of fights to analyse, and a resumable runner with a weekly cap.

Queue for an event: main-card bouts in card order (main event first). For each fighter: last 3 fights (latest 2 get the
close-up pass too; the 3rd coarse only) plus the style-match fight (both passes). One fight covers both fighters, so a
bout appears once, at the highest level any fighter needs. Missing footage is recorded as `no_footage`, never zeros.

The runner is vision-agnostic: it takes `runner(task, video_path) -> PassResult`. See video/RUNNING.md for how the
passes are actually done (a Claude session reading the grids, or `claude -p` locally). No API key is ever read.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd
import yaml

from ufcmodel.video import footage, store
from ufcmodel.video.style import StyleMatcher

ROOT = Path(__file__).resolve().parents[3]
KIND_PV = {"coarse": "coarse-v1", "closeup": "closeup-v1"}


def load_config(path: Path | str = ROOT / "video" / "config.yaml") -> dict:
    return yaml.safe_load(Path(path).read_text())


class LimitReached(Exception):
    """Raised by a runner when the Claude usage limit is hit. The queue stops cleanly and resumes next run."""


@dataclass
class Task:
    bout_id: str
    kind: str                   # coarse | closeup
    priority: int               # lower first
    reason: str = ""

    @property
    def prompt_version(self) -> str:
        return KIND_PV[self.kind]


@dataclass
class PassResult:
    result: dict                # validated JSON reply
    frames_used: int
    model: str
    tokens_used: int = 0


def build_queue(matcher: StyleMatcher, bouts: pd.DataFrame, event_id: str, event_date, cfg: dict,
                has_footage: Callable[[str], bool] | None = None) -> list[Task]:
    """`bouts`: rows of the event with fighter_id, opp_id, bout_id, weight_class, card_position (one row per fighter)."""
    need: dict[str, tuple[int, str, str]] = {}      # bout_id -> (priority, level, reason)

    def want(bid, level, prio, why):
        cur = need.get(bid)
        if cur is None or (level == "closeup" and cur[1] == "coarse") or (level == cur[1] and prio < cur[0]):
            need[bid] = (prio if cur is None or level != cur[1] else min(prio, cur[0]), level, why)

    n_recent, n_close = cfg["recent_fights"], cfg["closeup_for_latest"]
    main = bouts[bouts.card_position.notna() & (bouts.card_position <= cfg["main_card_bouts"])]
    for r in main.sort_values("card_position").itertuples():
        for fid, oid in [(r.fighter_id, r.opp_id), (r.opp_id, r.fighter_id)]:
            last = matcher.last_fights(fid, event_date, n_recent)
            for rank, lf in enumerate(reversed(list(last.bout_id))):   # rank 0 = latest
                want(lf, "closeup" if rank < n_close else "coarse", int(r.card_position) * 10 + rank, f"last-{rank + 1} of {fid}")
            m = matcher.match(fid, oid, event_id, event_date, r.weight_class, has_footage=has_footage, n_recent=n_recent)
            if m.matched_bout_id:
                want(m.matched_bout_id, "closeup", int(r.card_position) * 10 + 5, f"style match of {fid}")
    tasks = []
    for bid, (prio, level, why) in need.items():
        tasks.append(Task(bid, level, prio, why))
        if level == "closeup":      # the close-up pass is guided by the coarse segments, so coarse always runs too
            tasks.append(Task(bid, "coarse", prio, why))
    order = {"coarse": 0, "closeup": 1}
    return sorted(tasks, key=lambda t: (t.priority, t.bout_id, order[t.kind]))


def fights_this_week(con, today: dt.date | None = None) -> int:
    today = today or dt.date.today()
    monday = today - dt.timedelta(days=today.weekday())
    return con.execute("SELECT count(DISTINCT bout_id) FROM video_fights WHERE status='done' AND processed_at >= ?",
                       [dt.datetime.combine(monday, dt.time())]).fetchone()[0]


@dataclass
class RunSummary:
    done: int = 0
    skipped_done: int = 0
    no_footage: int = 0
    failed: int = 0
    stopped: str = ""           # "", "weekly_cap", "limit"


def run_queue(tasks: list[Task], con, runner: Callable[[Task, Path], PassResult], cfg: dict,
              footage_dir: Path | str | None = None, today: dt.date | None = None) -> RunSummary:
    """Process tasks in order. Resumable: finished (bout, prompt_version) pairs are skipped. Stops cleanly at the weekly
    fights cap or on LimitReached; whatever finished is already saved."""
    s = RunSummary()
    fdir = footage_dir or (ROOT / cfg["footage_dir"])
    cap = cfg["fights_per_week"]
    for t in tasks:
        if store.is_done(con, t.bout_id, t.prompt_version):
            s.skipped_done += 1
            continue
        vid = footage.footage_path(t.bout_id, fdir)
        if vid is None:
            store.mark_status(con, t.bout_id, t.prompt_version, "no_footage", t.reason)
            s.no_footage += 1
            continue
        already_this_week = con.execute(
            "SELECT count(*) FROM video_fights WHERE bout_id=? AND status='done' AND processed_at >= ?",
            [t.bout_id, dt.datetime.combine((today or dt.date.today()) - dt.timedelta(days=(today or dt.date.today()).weekday()), dt.time())]).fetchone()[0]
        if not already_this_week and fights_this_week(con, today) >= cap:
            s.stopped = "weekly_cap"
            break
        try:
            pr = runner(t, vid)
            (store.save_coarse if t.kind == "coarse" else store.save_closeup)(
                con, pr.result, str(vid.name), pr.frames_used, pr.model, pr.tokens_used)
            s.done += 1
        except LimitReached as e:
            store.mark_status(con, t.bout_id, t.prompt_version, "failed", f"limit: {e}")
            s.stopped = "limit"
            break
        except ValueError as e:          # invalid JSON from the model: recorded, retried next run
            store.mark_status(con, t.bout_id, t.prompt_version, "invalid", str(e)[:300])
            s.failed += 1
    return s
