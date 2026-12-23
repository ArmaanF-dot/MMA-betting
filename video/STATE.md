# Video analysis: run state

Branch: `video-analysis`. Read `PLAN.md` (the plan) and `STEP0_REPORT.md` (what the predictor looks like) before doing anything.
This file is the memory between runs. Update it at the end of every run and commit it.

## Rules for unattended runs
- Work only on branch `video-analysis`. Never push to `main`, never edit `.github/workflows/`, `config/`, or existing predictor code except to add new files or imports.
- Never score the locked holdout (`python -m ufcmodel holdout`). Walk-forward folds only.
- Never download footage from YouTube, Paramount+, UFC Fight Pass or any other video site. Never commit footage, frames, or scraped odds (`video/data/` is git-ignored).
- No API billing: never read or use `ANTHROPIC_API_KEY`. No real money, no betting.
- Setup each run: `pip install -e '.[dev]'` then `python -m ufcmodel update` (data is not kept between runs). Run `python -m pytest -q` before every commit; do not commit with failing tests.
- Commit small and often, push after each task, so a usage limit never loses work. If a limit is hit or near, commit work in progress, record where you stopped under "Log", and stop. A later run resumes from this file.
- If the next task needs Armaan, write exactly what is needed into `video/NEEDS_ARMAAN.md`, set Status to WAITING, and end the run straight away with a one-line message. Do not start unrelated work and do not repeat the same checks.
- Keep each run's final message to a few lines: what changed, what is next, what is blocking.

## Status
WAITING (all tasks that do not need Armaan are done; see video/NEEDS_ARMAAN.md)

## Tasks (tick when done, with the commit hash)
- [x] A. Step 0 report (`STEP0_REPORT.md`)
- [x] B1. Style matcher: `src/ufcmodel/video/style.py`, following Step 1 rules 1 to 7, measures as listed in the plan, standardised within weight class, recency penalty, similarity threshold chosen and documented. Tests must prove no leakage (describe past opponents using only fights before they met the fighter; the upcoming opponent using only fights before the event). (937eacc)
- [x] B2. Run it on the 3 most recent completed cards. Write `video/reports/style_matches_review.md` with, for each main-card fighter: last 3 fights, chosen style match, similarity score, and why. Then set Status to WAITING and write in `NEEDS_ARMAAN.md` that he must say whether the matches look sensible (Stage B gate). Continue to C0 to C4 meanwhile because they do not depend on the gate. (a88c912)
- [x] C0. Footage provider: function from `bout_id` to a local path or `None`, reading a watched folder `video/data/footage/<bout_id>.<ext>`. No downloading. (3ebc353)
- [x] C1. Frame cutter with ffmpeg on CPU: coarse (1 frame per 2 s) and close-up (about 5 per second around position changes), timestamped grids, drop walkouts and round breaks where detectable. Test on a synthetic video made with ffmpeg `lavfi`. (3ebc353)
- [x] C2. JSON schemas and validator for the coarse and close-up passes. `unclear` is allowed, guessing is not. (b534ae4)
- [x] C3. DuckDB tables `video_fights`, `video_segments`, `video_events`, `style_matches`, idempotent by (bout_id, prompt_version). (5ec64aa)
- [x] C4. Queue runner with a `fights_per_week` cap in `video/config.yaml`, resumable, stops cleanly when a limit is reached. Document how the vision passes are run (inside a Claude session reading the frame grids, or `claude -p` locally). (89a8330)
- [x] F0. Backtest harness with the four versions (baseline, last 3, style match only, both) on walk-forward folds, report log loss, Brier, calibration, footage coverage and uncertainty. Verify it runs end to end with empty or synthetic video features. Do not draw conclusions from synthetic data. (b195a39)
- [ ] STOP D. Accuracy test on 10 hand-labelled fights. Needs footage files and hand labels from Armaan.
- [ ] STOP E. Measure plan usage on 3 fights. Needs Armaan's usage bar and footage.
- [ ] STOP F. Real backtest. Needs footage for enough fights (hundreds, see Step 0 conflict 2).
- [ ] STOP G. Weekly automation with ntfy alerts. Needs the footage source solved.

## Open questions for Armaan (from the plan)
1. Which fight files can be used for stages C and D?
2. Where should the weekly job run? It needs the footage and a Claude sign-in.
3. Is the Gemini fallback acceptable if no automatic footage source is found?

## Log
- 2026-12-22: Branch created, Step 0 done, setup verified in the cloud (77 tests pass, ffmpeg present, data to 2026-12-12).
- 2026-12-22 (run 2): B1 to C4 and F0 done, 109 tests pass. B2 review has 14 of 30 fighter slots empty (debutants or nothing above the 0.55 threshold). Stage B gate is waiting on Armaan (NEEDS_ARMAAN.md). F0 checked on the real walk-forward baseline (5,256 bouts, holdout cut at 2025-10-25) with empty video features: runs end to end. Added `video` extra in pyproject (pandas, pillow). Remaining tasks (D, E, F, G) need footage, labels or his usage bar.
- 2026-12-23: Armaan asked Claude to do the remaining work in the cloud. Claude reviewed the Stage B matches (note in NEEDS_ARMAAN.md), no code changes. D to G still need footage, hand labels and his usage bar.
