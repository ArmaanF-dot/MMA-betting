# Needs Armaan

## 1. Stage B gate: do the style matches look sensible?
Read `video/reports/style_matches_review.md` (main-card fighters of the 3 most recent cards: last 3 fights, chosen match, similarity, why).
Reply by committing a line here (or telling Claude): **sensible**, or what looks wrong (threshold too loose or tight, a measure that should count more, a match you would not pick).
Things to know: 14 of 30 fighter slots are empty (debutants, or nobody passed the 0.55 similarity threshold), which is by design (plan rule 4).

## 2. Still open from the plan (needed for stages C-test, D, E, F, G)
1. Which fight files can be used for stages C and D? (drop them in `video/data/footage/<bout_id>.<ext>`)
2. Where should the weekly job run? It needs the footage and a Claude sign-in.
3. Is the Gemini fallback acceptable if no automatic footage source is found?
