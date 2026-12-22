"""F0: walk-forward backtest harness for video features. Four versions, each scored on fights the fit never saw:

  baseline     the existing predictor's win probability, unchanged
  last3        baseline logit + video features from the fighters' last 3 fights (columns starting `last3_`)
  style_match  baseline logit + features from the style-match fight (columns starting `style_`)
  both         baseline logit + both sets

Inputs
  base   DataFrame: bout_id, date (YYYY-MM-DD), y (1 = corner A won, 0 = B; others ignored), p_base (P(A) from the existing
         predictor, itself produced walk-forward), optional `finish` (0/1) for the selection check.
  feats  DataFrame: bout_id plus numeric columns oriented A minus B (antisymmetric: swapping corners flips the sign).
         A bout with no footage has NO row (missing is missing, never zero). May be empty or None.

Rules: split by calendar year, fit only on earlier years, never the locked holdout (callers must pass only dates before the
holdout start; `HOLDOUT_START` guard refuses later dates). Video terms are fitted on covered bouts only and applied to covered
bouts only; uncovered bouts keep p_base. Strong L2 shrinkage; features are standardised on the training years.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from ufcmodel.eval import metrics as M

HOLDOUT_START = "2025-10-25"       # the predictor's locked holdout begins here (never scored; see STEP0_REPORT)
VERSIONS = ("baseline", "last3", "style_match", "both")
PREFIX = {"last3": ("last3_",), "style_match": ("style_",), "both": ("last3_", "style_")}
MIN_COVERED_TRAIN = 100
C_DEFAULT = 0.05


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _cols(feats: pd.DataFrame, version: str) -> list[str]:
    if feats is None or version == "baseline":
        return []
    return [c for c in feats.columns if c != "bout_id" and c.startswith(PREFIX[version])]


def _fit_predict(Xtr, ytr, Xte, C):
    """Antisymmetric logistic without intercept; column 0 is the base logit. Trained on both corner orders."""
    sd = Xtr.std(axis=0)
    sd[0] = 1.0
    sd[sd < 1e-9] = 1.0
    Z = Xtr / sd
    m = LogisticRegression(C=C, fit_intercept=False, max_iter=2000).fit(np.vstack([Z, -Z]), np.concatenate([ytr, 1 - ytr]))
    return 1 / (1 + np.exp(-(Xte / sd) @ m.coef_[0])), m.coef_[0] / sd


def run_backtest(base: pd.DataFrame, feats: pd.DataFrame | None, first_year: int = 2016, C: float = C_DEFAULT,
                 n_boot: int = 2000, seed: int = 0) -> dict:
    b = base.copy()
    b["y"] = pd.to_numeric(b["y"], errors="coerce")
    if (b["date"] >= HOLDOUT_START).any():
        raise ValueError(f"base contains bouts on/after the locked holdout start {HOLDOUT_START}; refuse to score them")
    b = b[b.y.isin([0, 1])].copy()
    b["year"] = b["date"].str[:4].astype(int)
    feats = feats if feats is not None and len(feats) else pd.DataFrame({"bout_id": []})
    f = feats.drop_duplicates("bout_id").set_index("bout_id")
    b["covered"] = b.bout_id.isin(f.index)
    allc = [c for c in f.columns if c.startswith(("last3_", "style_"))]
    P = {v: b.p_base.to_numpy(float).copy() for v in VERSIONS}
    notes, coefs = [], {}
    test_mask = np.zeros(len(b), bool)
    for yr in sorted(b.year.unique()):
        if yr < first_year:
            continue
        te = (b.year == yr).to_numpy()
        test_mask |= te
        tr = (b.year < yr).to_numpy() & b.covered.to_numpy()
        for v in VERSIONS[1:]:
            cols = _cols(f.reset_index(), v)
            tei = te & b.covered.to_numpy()
            if not cols or tr.sum() < MIN_COVERED_TRAIN or not tei.any():
                if cols and tei.any():
                    notes.append(f"{yr} {v}: only {int(tr.sum())} covered training bouts (< {MIN_COVERED_TRAIN}); left at baseline")
                continue
            def X(mask):
                ids = b.loc[mask, "bout_id"]
                V = f.loc[ids, cols].to_numpy(float)
                V = np.nan_to_num(V, nan=0.0)          # a measure unavailable inside a covered fight = no information
                return np.column_stack([_logit(b.loc[mask, "p_base"]), V])
            p, coef = _fit_predict(X(tr), b.loc[tr, "y"].to_numpy(float), X(tei), C)
            P[v][np.where(tei)[0]] = p
            coefs[(yr, v)] = dict(zip(["base_logit"] + cols, coef))
    t = b[test_mask].reset_index(drop=True)
    P = {v: p[test_mask] for v, p in P.items()}
    y = t.y.to_numpy(float)
    cov = t.covered.to_numpy()
    rng_seed = seed

    def stats(mask):
        out = {}
        for v in VERSIONS:
            p = P[v][mask]
            if mask.sum() == 0:
                out[v] = None
                continue
            ll = M.per_bout_log_loss(p, y[mask])
            row = dict(n=int(mask.sum()), log_loss=float(ll.mean()), brier=M.brier(p, y[mask]), ece=M.ece(p, y[mask], bins=5 if mask.sum() < 200 else 10))
            if v != "baseline":
                base_ll = M.per_bout_log_loss(P["baseline"][mask], y[mask])
                row["diff_vs_baseline"] = M.paired_bootstrap_diff(ll, base_ll, n_boot=n_boot, seed=rng_seed) if mask.sum() > 1 else None
            out[v] = row
        return out

    sel = {}
    if cov.any() and (~cov).any():
        for name, col in [("favourite_wins", None), ("mean_abs_logit", None), ("finish_rate", "finish")]:
            if name == "favourite_wins":
                fav = ((t.p_base > 0.5) == (t.y == 1)).to_numpy()
                sel[name] = (float(fav[cov].mean()), float(fav[~cov].mean()))
            elif name == "mean_abs_logit":
                a = np.abs(_logit(t.p_base))
                sel[name] = (float(a[cov].mean()), float(a[~cov].mean()))
            elif col in t.columns and t[col].notna().all():
                sel[name] = (float(t.loc[cov, col].mean()), float(t.loc[~cov, col].mean()))
    return dict(n_test=len(t), n_covered=int(cov.sum()), coverage_by_year=t.groupby("year").covered.agg(["sum", "count"]).to_dict("index"),
                covered=stats(cov), all=stats(np.ones(len(t), bool)), selection=sel, notes=notes, coefs=coefs,
                reliability={v: M.reliability(P[v][cov], y[cov], bins=5) for v in VERSIONS} if cov.sum() >= 25 else {},
                first_year=first_year, C=C, feature_columns={v: _cols(f.reset_index(), v) for v in VERSIONS})


def report(res: dict, synthetic: bool = False) -> str:
    L = ["# Video features: walk-forward backtest", ""]
    if synthetic:
        L += ["> **SYNTHETIC DATA. This only shows the harness runs end to end. Draw no conclusions.**", ""]
    L += [f"Folds by calendar year from {res['first_year']}; each fold fits only on earlier years. Locked holdout never scored. "
          f"L2 C = {res['C']}.", "",
          f"Test bouts: {res['n_test']}. With footage: {res['n_covered']} "
          f"({(res['n_covered'] / res['n_test'] if res['n_test'] else 0):.1%}). Missing footage keeps the baseline probability.", ""]

    def table(title, d):
        out = [f"## {title}", "", "| Version | n | Log loss | Brier | ECE | Log loss minus baseline [95% CI] |", "|---|---|---|---|---|---|"]
        for v in VERSIONS:
            r = d.get(v)
            if not r:
                out.append(f"| {v} | 0 | | | | |")
                continue
            df = r.get("diff_vs_baseline")
            dtxt = f"{df[0]:+.4f} [{df[1]:+.4f}, {df[2]:+.4f}]" if df else "-"
            out.append(f"| {v} | {r['n']} | {r['log_loss']:.4f} | {r['brier']:.4f} | {r['ece']:.3f} | {dtxt} |")
        return out + [""]

    L += table("Fights with footage (the fair comparison)", res["covered"])
    L += table("All test fights (uncovered fights unchanged)", res["all"])
    if res["selection"]:
        L += ["## Do fights with footage differ from the rest?", "", "| Measure | With footage | Without |", "|---|---|---|"]
        for k, (a, b) in res["selection"].items():
            L.append(f"| {k} | {a:.3f} | {b:.3f} |")
        L += ["", "Free footage may lean towards favourites, wins and finishes; a gap here means the covered set is not representative.", ""]
    L += ["## Coverage by year", "", "| Year | With footage | Bouts |", "|---|---|---|"]
    for y_, r in sorted(res["coverage_by_year"].items()):
        L.append(f"| {y_} | {int(r['sum'])} | {int(r['count'])} |")
    L += [""]
    if res["reliability"]:
        L += ["## Calibration (covered fights, 5 equal-count bins: mean prediction vs observed)", ""]
        for v, rel in res["reliability"].items():
            L.append(f"- {v}: " + "; ".join(f"{r['mean_p']:.2f}->{r['observed']:.2f} (n={r['n']})" for r in rel))
        L += [""]
    if res["notes"]:
        L += ["## Notes", ""] + [f"- {n}" for n in res["notes"]] + [""]
    L += ["With few covered fights a small gap in log loss may be luck: read the interval, not the mean. The predictor's own "
          "interval is about +/-0.005 at 500 fights."]
    return "\n".join(L)


def synthetic_inputs(n_years=6, per_year=400, coverage=0.5, effect=0.0, seed=0):
    """Fake base predictions and fake video features for plumbing tests only."""
    rng = np.random.default_rng(seed)
    rows, fe = [], []
    for k, yr in enumerate(range(2016, 2016 + n_years)):
        for i in range(per_year):
            z = rng.normal(0, 0.7)
            hidden = rng.normal(0, 1)
            p_true = 1 / (1 + np.exp(-(z + effect * hidden)))
            bid = f"s{yr}_{i}"
            rows.append(dict(bout_id=bid, date=f"{yr}-{1 + i % 12:02d}-{1 + i % 27:02d}", y=int(rng.random() < p_true),
                             p_base=1 / (1 + np.exp(-z)), finish=int(rng.random() < 0.5)))
            if rng.random() < coverage:
                fe.append(dict(bout_id=bid, last3_td_fence=hidden + rng.normal(0, 1), last3_ctrl=rng.normal(),
                               style_td_diff=hidden + rng.normal(0, 1)))
    return pd.DataFrame(rows), pd.DataFrame(fe)


def base_from_predictor(con) -> pd.DataFrame:
    """Walk-forward B2 logistic probabilities from the existing predictor, fold years 2015..holdout, holdout excluded.
    Slow (builds all as-of features). Corner A = the row's corner A. Never scores the holdout."""
    from ufcmodel.eval import phase10 as P10
    from ufcmodel.features.asof import build_features, load_raw
    raw, statics = load_raw(con)
    rows = build_features(raw, statics)
    d = P10.Data(rows)
    hold = P10.holdout_start(rows)
    folds = P10.make_folds(hold, include_holdout=False)
    preds, _ = P10.walk_forward("lr", P10.KEPT_COLS, d, folds)
    out = [dict(bout_id=d.bid[i], date=str(d.date[i]), y=d.y[i], p_base=p) for i, p in preds.items() if d.dec[i] and str(d.date[i]) < HOLDOUT_START]   # the data now runs past the spent holdout: cut at its fixed start
    return pd.DataFrame(out)
