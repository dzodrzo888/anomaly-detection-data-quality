"""Phase 11: the hybrid data-quality monitor packaged for reuse (rules OR one ML detector trained on clean history).

The design follows the thesis results: deterministic rules for what can be specified (completeness, validity,
uniqueness, consistency) and an ML detector trained on trusted history for what cannot (contextual and
collective outliers). A plain OR of the two raises recall but lowers F1 (scripts/eval_hybrid.py), so flags are
tiered by severity:
    error    a deterministic rule is violated (high precision: block, quarantine or fix);
    warning  only the ML detector fired (review queue for anomalies no rule can express).
Every flag carries an explanation: the violated rules (with their dimension) and, for ML flags, the features
that deviate most from the reference.

Scope: the monitor expects the landing-table schema of this project (`dq.config` column groups). Making the
schema configurable is future work and is kept outside the thesis claims (roadmap Phase 11).
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from dq.config import ID_COLS, SEED, TS_COLS
from dq.features import FeatureBuilder
from dq.models import make_model, training_scores
from dq.rules import FAMILIES, RuleBaseline
from dq.rules.gx_suite import build_rules

DIMENSION_NAMES = {"C": "completeness", "V": "validity", "U": "uniqueness", "K": "consistency", "S": "accuracy",
                   "T": "timeliness"}


class Monitor:
    def __init__(self, model: str = "autoencoder", params: dict | None = None, quantile: float = 0.99,
                 structural: bool = True, seed: int = SEED):
        self.model_name, self.params, self.quantile = model, params or {}, quantile
        self.structural, self.seed = structural, seed

    # ---- training ------------------------------------------------------------------------------
    def fit(self, reference: pd.DataFrame, sources: dict | None = None) -> "Monitor":
        """reference: trusted, clean history. sources: master data for referential checks (None = none)."""
        self._rules = RuleBaseline().fit(reference, sources if sources is not None else {})
        self.features = FeatureBuilder(structural=self.structural).fit(reference)
        X = self.features.transform(reference)
        self.model = make_model(self.model_name, self.seed, **self.params).fit(X)
        self.threshold = float(np.quantile(training_scores(self.model, X), self.quantile))
        self.n_reference = len(reference)
        return self

    @property
    def rules(self) -> RuleBaseline:
        return self._rules

    def rule_table(self) -> pd.DataFrame:
        """Human-readable list of the deterministic rules learned from the reference."""
        rows = []
        for r in build_rules(self._rules.profile):
            skip = {"result_format", "catch_exceptions", "include_config", "batch_id", "mostly"}
            cfg = {k: v for k, v in r.expectation.configuration.kwargs.items() if k not in skip and v is not None}
            for k in ("value_set",):
                if k in cfg and len(cfg[k]) > 8:
                    cfg[k] = f"<{len(cfg[k])} allowed values>"
            rows.append({"rule": r.name, "dimension": DIMENSION_NAMES[r.dimension],
                         "expectation": type(r.expectation).__name__, "parameters": cfg})
        return pd.DataFrame(rows)

    # ---- scanning ------------------------------------------------------------------------------
    def scan(self, df: pd.DataFrame, top_k: int = 3) -> pd.DataFrame:
        df = df.reset_index(drop=True)
        _, hits, _ = self._rules.predict(df)
        det_cols = [c for c in hits.columns if c.split(":")[0] not in FAMILIES]
        hits = hits[det_cols].loc[df["_row_id"]]
        dim_of = {r.name: DIMENSION_NAMES[r.dimension] for r in build_rules(self._rules.profile)}

        X = self.features.transform(df)
        score = self.model.score(X)
        ml_flag = score > self.threshold
        rule_flag = hits.any(axis=1).to_numpy()

        names = np.array(self.features.columns_)
        top = np.argsort(-np.abs(X), axis=1)[:, :top_k]
        explain = ["; ".join(f"{names[j]}={X[i, j]:+.1f}" for j in top[i]) if ml_flag[i] else ""
                   for i in range(len(df))]
        hit_mat = hits.to_numpy()
        violated = [";".join(hits.columns[hit_mat[i]]) for i in range(len(df))]
        dims = [";".join(sorted({dim_of[c] for c in hits.columns[hit_mat[i]]})) for i in range(len(df))]

        reason = np.select([rule_flag & ml_flag, rule_flag, ml_flag], ["rules+ml", "rules", "ml"], default="")
        return pd.DataFrame({
            "_row_id": df["_row_id"].to_numpy(),
            "_batch_id": df["_batch_id"].to_numpy(),
            "flag": (rule_flag | ml_flag).astype(int),
            "severity": np.select([rule_flag, ml_flag], ["error", "warning"], default=""),
            "reason": reason,
            "violated_rules": violated,
            "dimensions": dims,
            "ml_score": score,
            "ml_flag": ml_flag.astype(int),
            "ml_top_features": explain,
        })

    # ---- persistence ---------------------------------------------------------------------------
    def save(self, path: str | Path) -> None:
        validator = self._rules.validator
        self._rules.validator = None          # the GX context is not picklable; rebuilt on load
        try:
            with open(path, "wb") as fh:
                pickle.dump(self, fh)
        finally:
            self._rules.validator = validator

    @staticmethod
    def load(path: str | Path) -> "Monitor":
        from dq.rules.gx_suite import GXValidator
        with open(path, "rb") as fh:
            mon = pickle.load(fh)
        mon._rules.validator = GXValidator()
        return mon


def read_table(path: str | Path) -> pd.DataFrame:
    """Parquet or CSV; identifiers and timestamps are always read as text (Decision D7)."""
    path = Path(path)
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path, dtype={c: str for c in ID_COLS + TS_COLS + ["_batch_id", "_source_loaded_at"]})


def summarize(report: pd.DataFrame) -> str:
    """Markdown summary of a scan for humans."""
    n, f = len(report), int(report["flag"].sum())
    lines = [f"# Data-quality scan", "", f"- rows scanned: {n:,}", f"- rows flagged: {f:,} ({100 * f / max(n, 1):.2f} %)"]
    sev = report["severity"].value_counts()
    lines += [f"  - errors (rule violations): {int(sev.get('error', 0)):,}",
              f"  - warnings (ML only, review): {int(sev.get('warning', 0)):,}"]
    rules = report["violated_rules"].str.split(";").explode()
    rules = rules[rules != ""].value_counts()
    if len(rules):
        lines += ["", "## Violated rules", "", "| rule | rows |", "|---|---:|"]
        lines += [f"| `{k}` | {v:,} |" for k, v in rules.head(20).items()]
    feats = report.loc[report["ml_flag"] == 1, "ml_top_features"].str.split("; ").explode().str.split("=").str[0]
    if len(feats):
        lines += ["", "## Most frequent deviating features in ML flags", "", "| feature | rows |", "|---|---:|"]
        lines += [f"| `{k}` | {v:,} |" for k, v in feats.value_counts().head(10).items()]
    per_batch = report.groupby("_batch_id")["flag"].mean().mul(100).round(2)
    lines += ["", "## Flag rate per batch (%)", "", "| batch | flagged % |", "|---|---:|"]
    lines += [f"| {b} | {v} |" for b, v in per_batch.items()]
    return "\n".join(lines) + "\n"
