"""Portable CLI pipeline runner: Bronze -> Silver -> Gold.

Run locally against SQLite dev DB (zero Fabric trial required):
  python -m slash_de.pipeline --sqlite ../apps/api/slash_local_dev.sqlite3 --out ./local-lakehouse
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from slash_de.storage import extract_bronze_from_sqlite, read_jsonl, write_jsonl
from slash_de.transforms import build_gold_layer, build_silver_layer


def run_local_pipeline(sqlite_path: Path, out_dir: Path) -> dict[str, dict[str, int]]:
    bronze_counts = extract_bronze_from_sqlite(sqlite_path, out_dir)
    bronze_dir = out_dir / "bronze"

    silver = build_silver_layer(
        outbox_events=read_jsonl(bronze_dir / "outbox_events.jsonl"),
        campaigns=read_jsonl(bronze_dir / "campaigns.jsonl"),
        submissions=read_jsonl(bronze_dir / "submissions.jsonl"),
        metric_snapshots=read_jsonl(bronze_dir / "video_metric_snapshots.jsonl"),
    )
    silver_dir = out_dir / "silver"
    silver_counts: dict[str, int] = {}
    for name, rows in silver.items():
        write_jsonl(silver_dir / f"{name}.jsonl", rows)
        silver_counts[name] = len(rows)

    gold = build_gold_layer(silver)
    gold_dir = out_dir / "gold"
    gold_counts: dict[str, int] = {}
    for name, rows in gold.items():
        write_jsonl(gold_dir / f"{name}.jsonl", rows)
        gold_counts[name] = len(rows)

    return {"bronze": bronze_counts, "silver": silver_counts, "gold": gold_counts}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run portable SLASH DE Bronze/Silver/Gold pipeline")
    parser.add_argument("--sqlite", required=True, help="Path to SQLite operational database")
    parser.add_argument("--out", default="./local-lakehouse", help="Output open-format directory")
    args = parser.parse_args()

    summary = run_local_pipeline(Path(args.sqlite), Path(args.out))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
