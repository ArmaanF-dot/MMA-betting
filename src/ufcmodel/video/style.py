"""Style matcher (plan Step 1): pick the past opponent most like a fighter's upcoming opponent.

No leakage, by construction:
  * a past opponent O who met fighter F on date d is described ONLY by O's fights dated strictly before d;
  * the upcoming opponent U is described ONLY by fights dated strictly before the event;
  * the within-weight-class standardisation uses only fights dated strictly before the relevant cut-off.

Measures (per plan): takedown attempts and control seconds per 15 min; share of significant strikes landed at
distance / clinch / ground; share to head / body / leg; significant strikes attempted per minute; plus stance,
height and reach. Rates are pooled over fights and shrunk to the weight-class mean (PRIOR_MIN pseudo-minutes).
Distance is a weighted RMS of z-scores (equal weights to start), computed over the measures both sides have.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

RATE_MEASURES = ["td_a_15", "ctrl_15", "sig_a_pm"]
SHARE_MEASURES = ["dist_sh", "clinch_sh", "ground_sh", "head_sh", "body_sh", "leg_sh"]
BODY_MEASURES = ["height_cm", "reach_cm"]
MEASURES = RATE_MEASURES + SHARE_MEASURES + BODY_MEASURES
WEIGHTS = {m: 1.0 for m in MEASURES}          # equal to start (plan)
STANCE_WEIGHT = 1.0                            # stance mismatch counts as one z-unit on one measure

PRIOR_MIN = 5.0          # pseudo-minutes of weight-class average blended into every profile
PRIOR_SIG = 20.0         # pseudo significant strikes for the share measures
MIN_FIGHTS = 2           # a past opponent needs this many earlier UFC fights to be describable
RECENCY_HALF_LIFE_Y = 3.0
# Similarity = 1 / (1 + distance). THRESHOLD is the minimum raw similarity for a match to count.
# Chosen from random same-weight-class pairs of fighters (5 classes, 3,000 pairs, as of 2024-06): the 25th percentile
# of distance is 0.81 (similarity 0.552), the median 1.03 (0.493). 0.55 admits roughly the closest quarter of pairs.
SIM_THRESHOLD = 0.55

_STANCE_NEAR = {frozenset(["Orthodox", "Southpaw"]): 1.0, frozenset(["Orthodox", "Switch"]): 0.5,
                frozenset(["Southpaw", "Switch"]): 0.5}


@dataclass
class Match:
    fighter_id: str
    event_id: str
    matched_bout_id: str | None
    matched_opponent_id: str | None
    similarity: float | None          # raw similarity of the chosen opponent (no recency penalty)
    score: float | None               # similarity after recency penalty (used for ranking)
    faced_similar_style: bool
    n_recent: int                      # how many last-fights exist (<=3)
    recent_bout_ids: list = field(default_factory=list)
    reason: str = ""
    weight_class: str = ""             # class used for standardisation (catch weight etc. resolved)


def load_table(con) -> pd.DataFrame:
    """One row per fighter per bout: stats, date, weight class, opponent."""
    df = con.execute("""
        SELECT t.bout_id, t.fighter_id, o.fighter_id AS opp_id, b.event_id, e.date, b.weight_class,
               b.card_position, b.fight_seconds,
               t.sig_l, t.sig_a, t.head_l, t.body_l, t.leg_l, t.dist_l, t.clinch_l, t.ground_l,
               t.td_a, t.ctrl_sec
        FROM bout_totals t
        JOIN bout_totals o ON o.bout_id = t.bout_id AND o.fighter_id <> t.fighter_id
        JOIN bouts b ON b.bout_id = t.bout_id
        JOIN events e ON e.event_id = b.event_id
        WHERE b.fight_seconds IS NOT NULL AND b.fight_seconds > 0
    """).df()
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["date", "bout_id"]).reset_index(drop=True)


def load_fighters(con) -> pd.DataFrame:
    return con.execute("SELECT fighter_id, stance, height_cm, reach_cm FROM fighters").df().set_index("fighter_id")


def _pooled(rows: pd.DataFrame) -> dict:
    s = rows[["fight_seconds", "td_a", "ctrl_sec", "sig_a", "sig_l", "head_l", "body_l", "leg_l",
              "dist_l", "clinch_l", "ground_l"]].fillna(0).sum()
    return {k: float(v) for k, v in s.items()}


STANDARD_CLASSES = {"Flyweight", "Bantamweight", "Featherweight", "Lightweight", "Welterweight", "Middleweight",
                    "Light Heavyweight", "Heavyweight", "Women's Strawweight", "Women's Flyweight", "Women's Bantamweight"}


class StyleMatcher:
    def __init__(self, table: pd.DataFrame, fighters: pd.DataFrame):
        self.t = table
        self.f = fighters
        self.by_fighter = {k: g for k, g in table.groupby("fighter_id")}
        self._wc_cache: dict = {}

    # ---- weight-class prior and spread, using only fights strictly before `before` ----
    def _wc_stats(self, wc: str, before: pd.Timestamp):
        # floor to the month start: uses slightly fewer fights (never later ones), and caches well
        before = pd.Timestamp(before).to_period("M").to_timestamp()
        key = (wc, before)
        if key in self._wc_cache:
            return self._wc_cache[key]
        r = self.t[(self.t.weight_class == wc) & (self.t.date < before)]
        # fighter-level pooled profiles within the class give the spread that matters (between fighters)
        profs = []
        for _, g in r.groupby("fighter_id"):
            if len(g) >= MIN_FIGHTS:
                profs.append(self._raw(_pooled(g), None))
        pooled_all = self._raw(_pooled(r), None) if len(r) else None
        if len(profs) < 10 or pooled_all is None:
            res = None
        else:
            P = pd.DataFrame(profs)
            res = (pooled_all, P.mean(), P.std(ddof=0).replace(0, np.nan))
        self._wc_cache[key] = res
        return res

    @staticmethod
    def _raw(p: dict, prior: dict | None) -> dict:
        """Pooled sums -> measure values, optionally shrunk to a prior profile (dict of measure values)."""
        mins = p["fight_seconds"] / 60.0
        pm = PRIOR_MIN if prior else 0.0
        den_t = mins + pm
        def rate(num, prior_key):
            base = (prior or {}).get(prior_key, 0.0)
            return (num + base * pm) / den_t if den_t > 0 else float("nan")
        td_pm = rate(p["td_a"], "_td_pm")
        ctrl_pm = rate(p["ctrl_sec"] / 60.0, "_ctrl_pm")
        sig_pm = rate(p["sig_a"], "sig_a_pm")
        out = {"td_a_15": td_pm * 15, "ctrl_15": ctrl_pm * 15, "sig_a_pm": sig_pm, "_td_pm": td_pm, "_ctrl_pm": ctrl_pm}
        ps = PRIOR_SIG if prior else 0.0
        for share, num in [("dist_sh", "dist_l"), ("clinch_sh", "clinch_l"), ("ground_sh", "ground_l")]:
            tot = p["dist_l"] + p["clinch_l"] + p["ground_l"]
            b = (prior or {}).get(share, 0.0)
            out[share] = (p[num] + b * ps) / (tot + ps) if (tot + ps) > 0 else float("nan")
        for share, num in [("head_sh", "head_l"), ("body_sh", "body_l"), ("leg_sh", "leg_l")]:
            tot = p["head_l"] + p["body_l"] + p["leg_l"]
            b = (prior or {}).get(share, 0.0)
            out[share] = (p[num] + b * ps) / (tot + ps) if (tot + ps) > 0 else float("nan")
        return out

    def profile(self, fighter_id: str, before: pd.Timestamp, wc: str) -> dict | None:
        """z-scored style profile for `fighter_id` using fights strictly before `before`, standardised in `wc`."""
        g = self.by_fighter.get(fighter_id)
        if g is None:
            return None
        g = g[g.date < before]
        if len(g) < MIN_FIGHTS:
            return None
        ws = self._wc_stats(wc, before)
        if ws is None:
            return None
        prior, mu, sd = ws
        raw = self._raw(_pooled(g), prior)
        z = {m: (raw[m] - mu[m]) / sd[m] for m in RATE_MEASURES + SHARE_MEASURES if sd[m] == sd[m]}
        # body measures: static, standardised on fighters in the class who have fought before the cut-off
        pool_ids = self.t[(self.t.weight_class == wc) & (self.t.date < before)].fighter_id.unique()
        fh = self.f.reindex(pool_ids)
        for m in BODY_MEASURES:
            v = self.f.at[fighter_id, m] if fighter_id in self.f.index else np.nan
            s = fh[m].std(ddof=0)
            if v == v and s and s == s:
                z[m] = (v - fh[m].mean()) / s
        z["_stance"] = self.f.at[fighter_id, "stance"] if fighter_id in self.f.index else None
        return z

    @staticmethod
    def distance(a: dict, b: dict) -> float:
        num, den = 0.0, 0.0
        for m in MEASURES:
            if m in a and m in b:
                num += WEIGHTS[m] * (a[m] - b[m]) ** 2
                den += WEIGHTS[m]
        sa, sb = a.get("_stance"), b.get("_stance")
        if sa and sb and sa == sb:
            pen = 0.0
        elif sa and sb:
            pen = _STANCE_NEAR.get(frozenset([sa, sb]), 1.0)
        else:
            pen = None
        if pen is not None:
            num += STANCE_WEIGHT * pen ** 2
            den += STANCE_WEIGHT
        return math.sqrt(num / den) if den > 0 else float("nan")

    @staticmethod
    def similarity(dist: float) -> float:
        return 1.0 / (1.0 + dist)

    def resolve_wc(self, wc: str, fighter_ids, before) -> str:
        """Catch weight, BMF, open weight etc. have no usable standardisation group: use the most common standard
        class the fighters fought in before the event."""
        if wc in STANDARD_CLASSES:
            return wc
        counts: dict = {}
        for fid in fighter_ids:
            g = self.by_fighter.get(fid)
            if g is not None:
                for c in g[(g.date < pd.Timestamp(before)) & g.weight_class.isin(STANDARD_CLASSES)].weight_class:
                    counts[c] = counts.get(c, 0) + 1
        return max(counts, key=counts.get) if counts else wc

    def last_fights(self, fighter_id: str, event_date, n: int = 3) -> pd.DataFrame:
        g = self.by_fighter.get(fighter_id)
        if g is None:
            return self.t.iloc[0:0]
        return g[g.date < pd.Timestamp(event_date)].tail(n)

    def match(self, fighter_id: str, opponent_id: str, event_id: str, event_date, wc: str,
              has_footage: Callable[[str], bool] | None = None, n_recent: int = 3) -> Match:
        ed = pd.Timestamp(event_date)
        wc = self.resolve_wc(wc, [fighter_id, opponent_id], ed)
        recent = self.last_fights(fighter_id, ed, n_recent)
        m = Match(fighter_id, event_id, None, None, None, None, False, len(recent), list(recent.bout_id), weight_class=wc)
        target = self.profile(opponent_id, ed, wc)
        if target is None:
            m.reason = "upcoming opponent has too few earlier UFC fights to describe"
            return m
        hist = self.by_fighter.get(fighter_id)
        if hist is None:
            m.reason = "fighter has no earlier UFC fights"
            return m
        hist = hist[(hist.date < ed) & ~hist.bout_id.isin(m.recent_bout_ids)]
        cands = []
        for r in hist.itertuples():
            p = self.profile(r.opp_id, r.date, wc)
            if p is None:
                continue
            d = self.distance(target, p)
            if d != d:
                continue
            sim = self.similarity(d)
            age_y = (ed - r.date).days / 365.25
            cands.append((sim * 0.5 ** (age_y / RECENCY_HALF_LIFE_Y), sim, r))
        cands.sort(key=lambda c: -c[0])
        passed = [c for c in cands if c[1] >= SIM_THRESHOLD]
        if not passed:
            m.reason = ("no earlier opponent outside the last fights passes the similarity threshold" if cands
                        else "no earlier opponents outside the last fights could be described")
            return m
        for score, sim, r in passed:
            if has_footage is not None and not has_footage(r.bout_id):
                continue                      # rule 5: try the next closest
            m.matched_bout_id, m.matched_opponent_id = r.bout_id, r.opp_id
            m.similarity, m.score, m.faced_similar_style = float(sim), float(score), True
            m.reason = f"closest of {len(passed)} past opponents passing threshold {SIM_THRESHOLD}"
            return m
        m.reason = "matches pass the threshold but none has footage"
        return m
