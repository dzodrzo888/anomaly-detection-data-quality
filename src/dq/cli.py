"""`dqmon`: command-line front end of the hybrid monitor (Phase 11).

    dqmon fit  --reference clean.parquet --out monitor.pkl [--model lof] [--quantile 0.99] [--sources duckdb]
    dqmon scan new_batch.parquet --monitor monitor.pkl --out scan_report/ [--labels labels.parquet]
    dqmon rules --monitor monitor.pkl
    dqmon demo                         # fit on clean 2017, scan the 5 % injected 2018 data, score against labels
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

# Selected on the seed-0 injection by scripts/eval_hybrid.py (best "rules OR ML" F1).
DEFAULTS = {"model": "autoencoder", "quantile": 0.99}


def _sources(kind: str) -> dict:
    if kind == "none":
        return {}
    from dq.rules import load_source_reference
    return load_source_reference()


def _params(model: str) -> dict:
    """Tuned hyperparameters for the clean-training regime, if available."""
    try:
        from dq.config import load_yaml
        return load_yaml("tuned_params.yaml").get(model, {}).get("clean", {})
    except FileNotFoundError:
        return {}


def cmd_fit(a) -> None:
    from dq.monitor import Monitor, read_table
    ref = read_table(a.reference)
    t0 = time.perf_counter()
    mon = Monitor(model=a.model, params=_params(a.model), quantile=a.quantile).fit(ref, _sources(a.sources))
    mon.save(a.out)
    print(f"fitted on {len(ref):,} reference rows in {time.perf_counter() - t0:.1f}s: "
          f"{len(mon.rule_table())} rules + {a.model} (threshold = q{a.quantile:g} of reference scores) -> {a.out}")


def cmd_scan(a) -> None:
    from dq.monitor import Monitor, read_table, summarize
    mon = Monitor.load(a.monitor)
    df = read_table(a.table)
    t0 = time.perf_counter()
    report = mon.scan(df)
    secs = time.perf_counter() - t0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report.to_csv(out / "rows.csv", index=False)
    summary = summarize(report)
    if a.labels:
        summary += _score(report, pd.read_parquet(a.labels))
    (out / "summary.md").write_text(summary)
    print(summary.split("\n## ")[0])
    if a.labels:
        print(summary[summary.index("## Against labels"):])
    print(f"scanned {len(df):,} rows in {secs:.1f}s -> {out}/rows.csv, {out}/summary.md")


def _score(report: pd.DataFrame, labels: pd.DataFrame) -> str:
    from dq.evaluate import record_metrics, recall_by_type
    y = report["_row_id"].isin(labels["_row_id"]).astype(int).to_numpy()
    err = (report["severity"] == "error").to_numpy().astype(int)
    warn = (report["severity"] == "warning").to_numpy()
    m_all, m_err = record_metrics(y, report["flag"].to_numpy()), record_metrics(y, err)
    warn_prec = y[warn].mean() if warn.any() else float("nan")
    r = recall_by_type(report["_row_id"], report["flag"].to_numpy(), labels)
    r_err = recall_by_type(report["_row_id"], err, labels)
    r = r[r["subtype"] == "ALL"][["anomaly_type", "n", "recall"]].merge(
        r_err[r_err["subtype"] == "ALL"][["anomaly_type", "recall"]].rename(columns={"recall": "recall_errors_only"}))
    return ("\n## Against labels\n\n"
            f"| tier | precision | recall | F1 |\n|---|---:|---:|---:|\n"
            f"| errors only (rules) | {m_err['precision']:.3f} | {m_err['recall']:.3f} | {m_err['f1']:.3f} |\n"
            f"| errors + warnings | {m_all['precision']:.3f} | {m_all['recall']:.3f} | {m_all['f1']:.3f} |\n"
            f"| warnings alone | {warn_prec:.3f} | | |\n\n"
            + r.round(3).to_markdown(index=False) + "\n")


def cmd_rules(a) -> None:
    from dq.monitor import Monitor
    t = Monitor.load(a.monitor).rule_table()
    with pd.option_context("display.max_colwidth", 90, "display.width", 200):
        print(t.to_string(index=False))


def cmd_demo(a) -> None:
    from dq.config import INTERIM_DIR, PROCESSED_DIR, TRAIN_END
    from dq.etl import load_clean
    from dq.experiment import get_dataset
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    clean = load_clean()
    dirty, labels = get_dataset(clean, 0.05, 1, "injection_base.yaml")
    ref_path, scan_path, lab_path = out / "reference_2017.parquet", out / "scan_2018.parquet", out / "labels.parquet"
    clean[clean["_batch_id"] < TRAIN_END].to_parquet(ref_path, index=False)
    dirty[dirty["_batch_id"] >= TRAIN_END].to_parquet(scan_path, index=False)
    labels.to_parquet(lab_path, index=False)
    ns = argparse.Namespace
    cmd_fit(ns(reference=ref_path, out=out / "monitor.pkl", model=a.model, quantile=a.quantile, sources="duckdb"))
    cmd_scan(ns(table=scan_path, monitor=out / "monitor.pkl", out=out / "scan", labels=lab_path))


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="dqmon",
                                description="Hybrid data-quality monitor: rules + ML trained on clean history.")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fit", help="learn rules, features and the ML model from trusted reference data")
    f.add_argument("--reference", required=True, help="clean reference table (.parquet or .csv)")
    f.add_argument("--out", required=True, help="where to save the fitted monitor (.pkl)")
    f.add_argument("--model", default=DEFAULTS["model"], choices=["lof", "autoencoder", "iforest"])
    f.add_argument("--quantile", type=float, default=DEFAULTS["quantile"],
                   help="ML threshold = this quantile of the reference scores")
    f.add_argument("--sources", default="duckdb", choices=["duckdb", "none"],
                   help="master data for referential checks: the project's DuckDB source services, or none")
    f.set_defaults(func=cmd_fit)

    s = sub.add_parser("scan", help="check a table and write a row-level report plus a summary")
    s.add_argument("table")
    s.add_argument("--monitor", required=True)
    s.add_argument("--out", required=True, help="output directory")
    s.add_argument("--labels", help="optional ground-truth labels (.parquet) to score the scan")
    s.set_defaults(func=cmd_scan)

    r = sub.add_parser("rules", help="print the rules a fitted monitor checks")
    r.add_argument("--monitor", required=True)
    r.set_defaults(func=cmd_rules)

    d = sub.add_parser("demo", help="end-to-end demo on the Olist data (fit 2017, scan injected 2018)")
    d.add_argument("--out", default="dqmon_demo")
    d.add_argument("--model", default=DEFAULTS["model"], choices=["lof", "autoencoder", "iforest"])
    d.add_argument("--quantile", type=float, default=DEFAULTS["quantile"])
    d.set_defaults(func=cmd_demo)

    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main(sys.argv[1:])
