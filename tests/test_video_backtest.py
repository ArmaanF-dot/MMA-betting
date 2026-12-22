import pandas as pd
import pytest

from ufcmodel.video import backtest as B


def test_runs_with_empty_and_missing_features():
    base, _ = B.synthetic_inputs(coverage=0.0)
    for feats in (None, pd.DataFrame(), pd.DataFrame({"bout_id": []})):
        r = B.run_backtest(base, feats, n_boot=50)
        assert r["n_covered"] == 0 and r["n_test"] > 0
        assert r["covered"]["baseline"] is None
        assert r["all"]["last3"]["log_loss"] == r["all"]["baseline"]["log_loss"]      # nothing changes without footage
        assert "SYNTHETIC" in B.report(r, synthetic=True)


def test_runs_end_to_end_on_synthetic_and_never_uses_future_years():
    base, feats = B.synthetic_inputs(coverage=0.6, effect=0.0, seed=1)
    r = B.run_backtest(base, feats, n_boot=100)
    assert r["n_covered"] > 0 and all(r["covered"][v] for v in B.VERSIONS)
    assert set(r["feature_columns"]["both"]) == set(r["feature_columns"]["last3"]) | set(r["feature_columns"]["style_match"])
    # every coefficient set comes from a fold fitted on strictly earlier years only: the first test year has no training
    assert (2016, "both") not in r["coefs"]
    txt = B.report(r, synthetic=True)
    assert "Do fights with footage differ" in txt and "Calibration" in txt


def test_harness_detects_a_planted_effect_but_not_noise():
    base, feats = B.synthetic_inputs(per_year=800, coverage=1.0, effect=1.2, seed=3)
    good = B.run_backtest(base, feats, n_boot=200)["covered"]
    assert good["both"]["log_loss"] < good["baseline"]["log_loss"] - 0.02
    lo, hi = good["both"]["diff_vs_baseline"][1:]
    assert hi < 0
    base, feats = B.synthetic_inputs(per_year=800, coverage=1.0, effect=0.0, seed=3)
    null = B.run_backtest(base, feats, n_boot=200)["covered"]
    assert null["both"]["diff_vs_baseline"][2] > -0.002      # no real gain on pure noise


def test_refuses_locked_holdout_dates():
    base, feats = B.synthetic_inputs()
    base.loc[0, "date"] = "2025-11-01"
    with pytest.raises(ValueError):
        B.run_backtest(base, feats)


def test_too_little_footage_leaves_baseline_with_note():
    base, feats = B.synthetic_inputs(per_year=60, coverage=0.2, seed=2)
    r = B.run_backtest(base, feats, n_boot=50)
    assert r["notes"] and r["covered"]["both"]["log_loss"] == r["covered"]["baseline"]["log_loss"]
