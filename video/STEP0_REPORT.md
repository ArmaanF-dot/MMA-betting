# Step 0 report: what the predictor looks like (22 Dec 2026)

Checked by cloning `ArmaanF-dot/MMA-betting`, installing it, running `python -m ufcmodel update` and the 77 tests (all pass).

## 1. Language, layout, how it runs
- Python 3.11+ (`ufcmodel` package under `src/`), DuckDB database at `data/processed/ufc.duckdb`, CLI via `python -m ufcmodel <command>`.
- `update` pulls the UFCStats-derived CSVs from GitHub, converts, loads and runs 9 quality checks. It works in the cloud container (about 9,048 bouts, 42,480 round rows, latest event UFC 335 on 2026-12-12).
- A GitHub Actions workflow (`weekly.yml`, Mondays 09:00 UTC) runs update, tests and `phase10 --no-ablation`. It uploads only the aggregate markdown reports.
- The repo is **public**. `data/`, `cards/*.csv` and the fight-week HTML are git-ignored because they hold scraped odds.

## 2. Where fight data comes from
- UFCStats data via the `Greco1899/scrape_ufc_stats` GitHub CSVs. **Yes, it includes round-by-round numbers**: strikes by target (head, body, leg) and position (distance, clinch, ground), knockdowns, takedowns, submission attempts, reversals, control seconds.
- Odds: a single scraped pair per bout from `jansen88/ufc-data` (betmma.tips). No opening or closing label and no timestamp. The file **ends 2023-09-16**, so the locked holdout has no market odds.
- Not in the data: per-round judge scores, positions over time, fence versus open mat, venue. The `tags` table (hand tags from `tools/tagger.html`) exists for positional data but is mostly empty.

## 3. IDs
- `bout_id`, `event_id` and `fighter_id` are 16-character UFCStats hashes. Nine duplicate fighter names are merged as `x-<name>` with blank bio data. `fighter_aliases` holds name variants (exact, and fuzzy at 0.88+). `bouts.card_position` 1 is the main event. Video data should join on `bout_id` and `fighter_id`.
- Corners are assigned from a hash of the bout id, deliberately not from winner order.

## 4. Features, model, backtest
- As-of feature store (`features/asof.py`), 19 feature groups kept after ablation (Elo, record, experience, activity, age, physicals, striking, durability, grappling, cardio, style axes and interactions, opponent-adjusted accuracy, and others). Leakage is tested.
- Models: B1 Elo, B2 logistic (strong shrinkage), B3 LightGBM, M4 round-level simulator, a stack, and a blend with de-vigged market odds.
- Backtest: walk-forward by calendar year from 2015. The holdout (bouts from 2025-10-25) is scored **once** and the command refuses to run again.

## 5. Baseline to beat (log loss, Brier), win probability, decisive bouts
| Set | Model | n | Log loss | Brier |
|---|---|---|---|---|
| Locked holdout | B3 LightGBM | 552 | 0.6315 | 0.2207 |
| Locked holdout | B2 logistic | 552 | 0.6372 | 0.2224 |
| Locked holdout | Stack (no market) | 552 | 0.6358 | 0.2218 |
| Walk-forward 2015 to holdout | B2 logistic | 5,256 | 0.6430 | 0.2259 |
| Walk-forward with odds, 2017 on | Market (Shin) | 2,884 | 0.6128 | 0.2124 |
| Same set | Stack (no market) | 2,884 | 0.6473 | 0.2279 |

The model is about 0.035 log loss behind the market on the common set. Coin flip is 0.6931.

## Conflicts between the plan and the predictor
1. **Holdout rule.** The holdout is spent. The video backtest must use walk-forward folds, not the holdout, or it contaminates the predictor's one clean test. Fights after the holdout start (2025-10-25) can serve as forward data.
2. **Sample size.** The paired-bootstrap interval on log loss is about plus or minus 0.005 with 500 fights. A video feature will help by less than that unless footage exists for hundreds of fights. A main-card-only plan covers roughly 5 fights per card, so the backtest is underpowered for years.
3. **Footage for old fights.** The plan only finds footage for last-3 and style-match fights of current main cards. A historical backtest needs the same video for past cards, which nobody has yet.
4. **Weekly Actions job cannot do vision.** It runs plain Python on GitHub runners. The video passes need a Claude session and footage, so they cannot live in `weekly.yml`.
5. **Existing hand tagging.** `tools/tagger.html` and the `tags` table already hold positional tags. The video features should reuse that schema where possible, and the 10-fight accuracy test could use those tags as labels.
6. **Public repo.** Do not commit footage, frames or anything scraped. `.gitignore` needs `video/data/`.
