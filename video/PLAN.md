# UFC video analysis: build plan for the MMA predictor

This is a handover from another Claude chat, written 22 December 2026. That chat could not see the predictor's code, so start with Step 0 and fit the plan to what exists.

## Goal

Each fight week, analyse video of the fighters on the main card and turn it into features for the existing MMA predictor. The features should capture what box-score stats miss: open mat against fence takedowns, set-ups, reaction to pressure, and habits.

Video features only go into the live model if they improve predictions on fights the model has not seen.

## Decisions already made

| Topic | Decision |
|---|---|
| Who watches the video | Claude only. Opus 5.6 does the detailed work, Sonnet 5.6 the coarse pass |
| Cost | Nothing beyond the Claude Max 5x plan. No API billing |
| Scope | Main card only at first (about 5 bouts, 10 fighters) |
| Fights per fighter | Last 3, plus 1 "style match" fight |
| Hardware | Laptop with integrated graphics, so no local GPU models |
| Manual input | None in the finished weekly run. The one-off accuracy test needs hand labels |

## Step 0: inspect the predictor first

Report back on these before writing any code:

1. Language, repo layout and how the model is run
2. Where fight data comes from, and whether it includes UFCStats round-by-round numbers
3. Fighter and fight ID format, so video data can join to it
4. Current features, model type and backtest method
5. Current log loss and Brier score on unseen fights. This is the baseline to beat

## Step 1: choose the fights

For each fighter on the main card:

- **Recent fights:** their last 3 UFC fights before the event.
- **Style match:** the past UFC opponent most similar to the upcoming opponent.

### Style similarity

Work this out from fight statistics, with no Claude usage. Compare opponents on:

- Takedown attempts and control time per 15 minutes
- Share of significant strikes at distance, in the clinch and on the ground
- Share of significant strikes to head, body and leg
- Significant strikes attempted per minute
- Stance, height and reach

Standardise each measure within weight class, then use a weighted distance. Start with equal weights.

### Rules

1. Describe each past opponent using only their fights before they met this fighter. Describe the upcoming opponent using only fights before the event.
2. Penalise older fights, so a slightly weaker match from last year beats a close one from six years ago.
3. If the best match is already in the last 3, take the next closest that passes the threshold.
4. If nobody passes the threshold, leave the slot empty and set `faced_similar_style = false`. Keep that as a feature.
5. If a chosen match has no footage, try the next closest that passes.
6. Store the similarity score with the fight.
7. If a fighter has fewer than 3 UFC fights, use what exists and record the count.

## Step 2: get the footage

Build this as a separate, swappable part: a function that takes a fight ID and returns a local video path or "not available".

- **First version:** read from a watched folder of fight files that Armaan has the right to use.
- **Do not download from YouTube, Paramount+ or UFC Fight Pass.** YouTube's rules do not allow it, and the others are expected to block it.
- **Open problem:** no official source has been found that provides fight video files automatically. The weekly run is not fully automatic until this is solved.
- **Fallback, only if Armaan agrees:** Gemini's API accepts public YouTube links directly, so it could write the timelines and Claude could do the analysis. This goes against the "Claude only" decision.

Record missing footage as missing, never as zero.

## Step 3: cut the frames

Claude is assumed to need images, not video files. Use ffmpeg on the CPU:

- **Coarse:** 1 frame every 2 seconds
- **Close-up:** about 5 frames per second, for short windows around position changes
- Put frames in grids with the timestamp printed on each one
- Drop walkouts, breaks between rounds and replays where they can be detected

Test different grid sizes. Larger grids use less of the plan, but small frames may hurt accuracy.

## Step 4: two passes

| Fight | Coarse pass (Sonnet 5.6) | Close-up pass (Opus 5.6) |
|---|---|---|
| Latest | Yes | Yes |
| Second latest | Yes | Yes |
| Third latest | Yes | No |
| Style match | Yes | Yes |

**Coarse pass, per time segment:** position, who is in control, fence or open mat, who is moving backwards, confidence.

**Close-up pass, per event:** takedown set-up, takedown location, defence used, outcome, reaction to pressure, visible reaction to being hurt, confidence.

Both passes must:

- Return JSON that is checked against a fixed schema
- Allow `unclear` as an answer, and never guess
- Tell the fighters apart by shorts colour and features, confirmed at the start of each round
- Leave strike counts to UFCStats

## Step 5: save everything

Suggested tables, to be adapted to the existing database:

- `video_fights`: fight ID, source, frames used, model, prompt version, tokens used, status
- `video_segments`: fight ID, round, start, end, position, controller, location, retreating fighter, confidence
- `video_events`: fight ID, round, time, type, actor, set-up, defence, outcome, confidence
- `style_matches`: event ID, fighter ID, matched fight ID, similarity score, reason if empty

Never process a fight twice unless the prompt version changes. Each processed fight covers both fighters.

## Step 6: build features

- Takedown attempts and success, split by open mat and fence
- Control time, split by fence and ground
- Share of time moving backwards, and how often in a straight line
- Takedown defence by set-up type
- Visible hurt reactions per round
- The same measures in the style-match fight, as a difference from the fighter's own average
- Similarity score, `faced_similar_style`, and number of fights with footage

Pull small samples towards the weight-class average, and give recent fights more weight. The style-match fight should adjust the profile, not override it, because it is one fight.

## Step 7: stay inside the plan

- Run through Claude Code (`claude -p`) signed in with the Max plan. As of November 2026 this was reported to count towards normal plan limits. Check the current rules first.
- Make sure no `ANTHROPIC_API_KEY` is set, and keep usage credits turned off, so that nothing can be charged on top.
- Process the main event first, then work down the card.
- Aim to use no more than half of the weekly limit. Set this as a number of fights in a config file, using the measurement below.
- When a limit is reached, save progress and resume later.

**Rough size:** about 150,000 tokens per fight, so 40 fights is about 6 million tokens for a first card. This is an estimate and has not been measured. Later cards need less, because saved fights are reused.

**Measure it:** process 3 fights and see how far the weekly usage bar moves. Until midnight UK time on 3 January 2027 usage counts half, so double the result if testing before then.

## Order of work and checks

| Stage | Do | Continue only if |
|---|---|---|
| A | Step 0 report | The data joins and the baseline score are clear |
| B | Style matcher on 3 past cards | The matches look sensible to Armaan |
| C | Frame cutter and both passes on 1 fight | Valid JSON, and the fighters are not mixed up |
| D | Accuracy test on 10 hand-labelled fights | See the targets below |
| E | Measure plan usage | A main card fits in half a week's limit |
| F | Backtest | Log loss improves on unseen fights |
| G | Weekly automation, with a phone alert through ntfy | Footage source is solved |

**Starting targets for stage D** (adjust after seeing the first results):

- Position correct in at least 85% of labelled segments
- Fence or open mat correct for at least 85% of takedowns
- Control time within 15% of UFCStats

## Backtest rules

- Use only information available before each fight, including for style matching.
- Split by date, never at random.
- Compare four versions: baseline, plus last 3, plus style match only, plus both.
- Report log loss, Brier score and calibration, along with how many fights had footage.
- Check whether fights with footage differ from the rest. Freely available fights may lean towards wins and finishes.
- With few fights, a small improvement may be luck. Report the uncertainty.

## Questions for Armaan

1. Which fight files can be used for stages C and D?
2. Where should the weekly job run? It needs the footage and a Claude Code sign-in.
3. Is the Gemini fallback acceptable if no automatic footage source is found?

## First message to act on

Do Step 0 only. Report what you find, list anything in this plan that conflicts with the existing predictor, and wait for a go-ahead before building.
