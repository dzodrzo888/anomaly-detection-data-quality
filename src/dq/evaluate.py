"""Phase 8: metrics.

Track A (record level): precision, recall, F1 at the operating threshold; ROC-AUC and PR-AUC for scored
methods (rules produce a single operating point, Decision D8); oracle best-F1 as an upper bound only;
recall per anomaly type and subtype (precision per type is undefined, false positives have no type).

Track B (batch level): see `batch_metrics`; every scenario is compared with a paired no-drift control
because the Olist stream also drifts naturally (logistics improvements, 2018 truckers' strike).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)


def record_metrics(y: np.ndarray, pred: np.ndarray, score: np.ndarray | None = None) -> dict:
    out = {
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "flag_rate": float(np.mean(pred)),
        "roc_auc": np.nan, "pr_auc": np.nan, "best_f1_oracle": np.nan,
    }
    if score is not None and 0 < y.sum() < len(y):
        out["roc_auc"] = roc_auc_score(y, score)
        out["pr_auc"] = average_precision_score(y, score)
        p, r, _ = precision_recall_curve(y, score)
        out["best_f1_oracle"] = float(np.nanmax(2 * p * r / np.where(p + r == 0, np.nan, p + r)))
    return out


def recall_by_type(row_ids: pd.Series, pred: np.ndarray, labels: pd.DataFrame) -> pd.DataFrame:
    """Recall per (anomaly_type, subtype) on the evaluated rows."""
    flagged = pd.Series(pred, index=row_ids.to_numpy())
    lab = labels[labels["_row_id"].isin(flagged.index)].copy()
    lab["hit"] = flagged.loc[lab["_row_id"]].to_numpy()
    by_sub = lab.groupby(["anomaly_type", "subtype"])["hit"].agg(recall="mean", n="size").reset_index()
    by_type = lab.groupby("anomaly_type")["hit"].agg(recall="mean", n="size").reset_index().assign(subtype="ALL")
    return pd.concat([by_type, by_sub], ignore_index=True)


def batch_metrics(batch_labels: pd.DataFrame, alarms: pd.Series, scores: pd.Series,
                  control_alarms: pd.Series, control_scores: pd.Series) -> dict:
    """Drift detection on a stream that also drifts naturally, measured against a paired no-drift control.

    - false_alarm_rate:   alarms in the no-drift control, over all monitored weeks;
    - detection_rate:     alarms in drifted weeks of the scenario (raw);
    - attributable_rate:  drifted weeks that alarm in the scenario but NOT in the control
                          (detections caused by the injected drift);
    - delay_weeks:        weeks from drift onset to the first attributable alarm;
    - paired_auc:         P(score in a drifted week > score of the same week without drift);
                          0.5 = the detector does not react to the injected drift.
    """
    d = (batch_labels.set_index("_batch_id")[["drifted"]]
         .join(pd.DataFrame({"alarm": alarms, "score": scores, "c_alarm": control_alarms, "c_score": control_scores}),
               how="inner").sort_index())
    drifted = d[d["drifted"] == 1]
    attributable = (drifted["alarm"] == 1) & (drifted["c_alarm"] == 0)
    first = drifted.index[attributable.to_numpy()]
    delay = np.nan if not len(first) else (pd.Timestamp(first[0]) - pd.Timestamp(drifted.index[0])).days // 7
    s, c = drifted["score"].to_numpy(), drifted["c_score"].to_numpy()
    # same week with vs without drift: the share of drifted weeks whose score the drift increased
    paired_auc = float((s > c).mean() + 0.5 * (s == c).mean()) if len(s) else np.nan
    return {
        "false_alarm_rate": float(d["c_alarm"].mean()),
        "detection_rate": float(drifted["alarm"].mean()) if len(drifted) else np.nan,
        "attributable_rate": float(attributable.mean()) if len(drifted) else np.nan,
        "delay_weeks": delay,
        "detected": int(len(first) > 0),
        "paired_auc": paired_auc,
    }
