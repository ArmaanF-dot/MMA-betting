# Video features: walk-forward backtest

Folds by calendar year from 2016; each fold fits only on earlier years. Locked holdout never scored. L2 C = 0.05.

Test bouts: 4792. With footage: 0 (0.0%). Missing footage keeps the baseline probability.

## Fights with footage (the fair comparison)

| Version | n | Log loss | Brier | ECE | Log loss minus baseline [95% CI] |
|---|---|---|---|---|---|
| baseline | 0 | | | | |
| last3 | 0 | | | | |
| style_match | 0 | | | | |
| both | 0 | | | | |

## All test fights (uncovered fights unchanged)

| Version | n | Log loss | Brier | ECE | Log loss minus baseline [95% CI] |
|---|---|---|---|---|---|
| baseline | 4792 | 0.6416 | 0.2252 | 0.015 | - |
| last3 | 4792 | 0.6416 | 0.2252 | 0.015 | +0.0000 [+0.0000, +0.0000] |
| style_match | 4792 | 0.6416 | 0.2252 | 0.015 | +0.0000 [+0.0000, +0.0000] |
| both | 4792 | 0.6416 | 0.2252 | 0.015 | +0.0000 [+0.0000, +0.0000] |

## Coverage by year

| Year | With footage | Bouts |
|---|---|---|
| 2016 | 0 | 483 |
| 2017 | 0 | 446 |
| 2018 | 0 | 469 |
| 2019 | 0 | 506 |
| 2020 | 0 | 444 |
| 2021 | 0 | 497 |
| 2022 | 0 | 506 |
| 2023 | 0 | 504 |
| 2024 | 0 | 513 |
| 2025 | 0 | 424 |

With few covered fights a small gap in log loss may be luck: read the interval, not the mean. The predictor's own interval is about +/-0.005 at 500 fights.

(Empty video features: the check only proves the harness runs on the real baseline. No video conclusion.)
