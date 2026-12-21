"""Read three local CSV exports and emit one JSON object per invoice."""
import argparse
import csv
import json
from pathlib import Path

from review import load


def result(row):
    return {
        "invoice": row["ref"],
        "order": row["order"],
        "receipt": row.get("proof", {}).get("receipt"),
        "action": row["action"],
        "reason": row["reason"],
        "billed_cents": row["billed"],
        "supported_cents": row["due"],
        "variance_cents": row["delta"],
        "linehaul_variance_cents": row["base"] - row["target"] if "target" in row else None,
        "detention_variance_cents": row["wait"] - row["allowed"] if "allowed" in row else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="directory with invoices, orders and receipts CSVs")
    parser.add_argument("--exceptions-only", action="store_true", help="omit matched bills")
    args = parser.parse_args(argv)
    try:
        rows = load(args.folder)
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))
    for row in rows.values():
        if not args.exceptions_only or row["reason"] != "Matched":
            print(json.dumps(result(row)))


if __name__ == "__main__":
    main()
