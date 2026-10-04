"""Project-wide paths, constants and the single place where random generators are created."""
from __future__ import annotations

import json
import platform
from importlib import metadata
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
DB_PATH = DATA_DIR / "dq.duckdb"
CONFIG_DIR = ROOT / "configs"
RESULTS_DIR = ROOT / "results"
TABLES_DIR = RESULTS_DIR / "tables"
FIGURES_DIR = RESULTS_DIR / "figures"

SEED = 42

# Study window: Olist is sparse before 2017 and after 2018-08 (Decision 6).
STUDY_START = "2017-01-01"
STUDY_END = "2018-09-01"  # exclusive
TRAIN_END = "2018-01-01"  # exclusive; train = 2017, test = 2018-01..2018-08

# Raw Olist file names (checked after unzip).
RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

# Columns of the central table, grouped by role. Everything downstream reads these.
ID_COLS = ["order_id", "customer_id", "product_id", "seller_id"]
TS_COLS = ["purchase_ts", "approved_ts", "delivered_carrier_ts", "delivered_customer_ts", "estimated_delivery_ts"]
NUM_COLS = [
    "price", "freight_value", "order_payment_value", "payment_installments",
    "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm", "product_photos_qty",
]
CAT_COLS = ["order_status", "payment_type", "product_category", "customer_state", "seller_state"]
META_COLS = ["_row_id", "_batch_id", "_source_loaded_at"]
KEY_COLS = ["order_id", "order_item_id"]
TS_FORMAT = "%Y-%m-%d %H:%M:%S"


def rng(seed: int | None = None) -> np.random.Generator:
    """The only constructor of random generators in the project."""
    return np.random.default_rng(SEED if seed is None else seed)


def load_yaml(name: str | Path) -> dict:
    path = Path(name)
    if not path.is_absolute():
        path = CONFIG_DIR / path
    with open(path) as fh:
        return yaml.safe_load(fh)


def environment_info() -> dict:
    """Library versions written into every results file (reproducibility)."""
    pkgs = ["duckdb", "pandas", "numpy", "scikit-learn", "pyod", "great_expectations", "torch", "scipy"]
    versions = {}
    for p in pkgs:
        try:
            versions[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            versions[p] = None
    return {"python": platform.python_version(), "platform": platform.platform(), "packages": versions}


def write_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=2, default=str)
