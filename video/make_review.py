"""B2: style-match review for the main card of the N most recent completed events. Writes video/reports/style_matches_review.md."""
import sys
from pathlib import Path

import duckdb
import pandas as pd

from ufcmodel.video import style as S

ROOT = Path(__file__).resolve().parents[1]
con = duckdb.connect(str(ROOT / "data/processed/ufc.duckdb"), read_only=True)
t, fr = S.load_table(con), S.load_fighters(con)
names = con.execute("select fighter_id,name from fighters").df().set_index("fighter_id")["name"]
m = S.StyleMatcher(t, fr)
events = con.execute("select event_id,name,date from events where event_id in (select event_id from bouts) order by date desc limit 3").df()
N_MAIN = 5
out = ["# Style match review (Stage B gate)", "",
       f"Threshold: similarity >= {S.SIM_THRESHOLD} (similarity = 1/(1+distance), distance = RMS z-score gap within weight class, "
       f"equal weights). Ranking uses similarity x 0.5^(years since fight / {S.RECENCY_HALF_LIFE_Y}). "
       "The matched fight is the past opponent whose style (as of when they met) is closest to the upcoming opponent (as of the event).", ""]
nm = lambda i: names.get(i, i)
def desc(f, before, wc):
    return ""
for ev in events.itertuples():
    out += [f"## {ev.name} ({str(ev.date)[:10]})", ""]
    bouts = t[(t.event_id == ev.event_id)].sort_values("card_position")
    seen = set()
    for r in bouts.itertuples():
        if r.bout_id in seen or r.card_position is None or r.card_position > N_MAIN:
            continue
        seen.add(r.bout_id)
        out.append(f"### Bout {r.card_position}: {nm(r.fighter_id)} vs {nm(r.opp_id)} ({r.weight_class})\n")
        for fid, oid in [(r.fighter_id, r.opp_id), (r.opp_id, r.fighter_id)]:
            res = m.match(fid, oid, ev.event_id, ev.date, r.weight_class)
            last = t[t.bout_id.isin(res.recent_bout_ids) & (t.fighter_id == fid)].sort_values("date")
            lf = "; ".join(f"{str(x.date)[:7]} vs {nm(x.opp_id)}" for x in last.itertuples()) or "none"
            out.append(f"**{nm(fid)}** (faces {nm(oid)})")
            out.append(f"- Last {res.n_recent}: {lf}")
            if res.faced_similar_style:
                mt = t[(t.bout_id == res.matched_bout_id) & (t.fighter_id == fid)].iloc[0]
                out.append(f"- Style match: {nm(res.matched_opponent_id)} ({str(mt.date)[:7]}), similarity {res.similarity:.2f}, "
                           f"recency-adjusted {res.score:.2f}")
                tp = m.profile(oid, pd.Timestamp(ev.date), res.weight_class)
                mp = m.profile(res.matched_opponent_id, mt.date, res.weight_class)
                close = sorted([(abs(tp[k] - mp[k]), k) for k in S.MEASURES if k in tp and k in mp])[:3]
                far = sorted([(abs(tp[k] - mp[k]), k) for k in S.MEASURES if k in tp and k in mp])[-1]
                out.append(f"- Why: closest on {', '.join(k for _, k in close)}; biggest gap {far[1]} ({far[0]:.1f} sd); "
                           f"stance {tp.get('_stance')} vs {mp.get('_stance')}. {res.reason}")
            else:
                out.append(f"- Style match: none (faced_similar_style = false). {res.reason}")
            out.append("")
(ROOT / "video/reports/style_matches_review.md").write_text("\n".join(out))
print(len(out), "lines")
