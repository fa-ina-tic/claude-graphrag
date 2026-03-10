#!/usr/bin/env python3
"""Utility: write JSON data to parquet, or read parquet and print summary.

Used by Claude to persist community_reports and documents parquet files
after it has done its LLM reasoning work.

Usage:
    # Write JSON file to parquet
    python write_parquet.py --write --input data.json --output output/file.parquet

    # Read parquet and print summary
    python write_parquet.py --read --input output/entities.parquet

    # Read parquet and print full JSON (for Claude to inspect)
    python write_parquet.py --read --input output/entities.parquet --full
"""

import argparse
import json
import sys
from pathlib import Path


def write_json_to_parquet(input_path: Path, output_path: Path):
    try:
        import pandas as pd
    except ImportError:
        print("pandas required: pip install pandas pyarrow", file=sys.stderr)
        sys.exit(1)

    data = json.loads(input_path.read_text(encoding="utf-8"))

    if isinstance(data, dict):
        # Might be {"rows": [...]} wrapper
        if "rows" in data:
            data = data["rows"]
        else:
            data = [data]

    df = pd.DataFrame(data)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, compression="snappy", index=False)
    print(f"Written: {output_path} ({len(df)} rows, {list(df.columns)})")


def read_parquet_summary(input_path: Path, full: bool = False):
    try:
        import pandas as pd
    except ImportError:
        print("pandas required: pip install pandas pyarrow", file=sys.stderr)
        sys.exit(1)

    df = pd.read_parquet(input_path)
    print(f"File: {input_path}")
    print(f"Rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")
    print(f"dtypes:\n{df.dtypes}\n")

    if full:
        print(df.to_json(orient="records", indent=2, force_ascii=False))
    else:
        print("First 3 rows:")
        print(df.head(3).to_json(orient="records", indent=2, force_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="GraphRAG parquet utility")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write JSON → parquet")
    mode.add_argument("--read", action="store_true", help="Read parquet → summary")
    parser.add_argument("--input", required=True, help="Input file path")
    parser.add_argument("--output", help="Output parquet path (--write only)")
    parser.add_argument("--full", action="store_true", help="Print full JSON on --read")
    args = parser.parse_args()

    input_path = Path(args.input)

    if args.write:
        if not args.output:
            print("--output required for --write", file=sys.stderr)
            sys.exit(1)
        write_json_to_parquet(input_path, Path(args.output))
    else:
        read_parquet_summary(input_path, full=args.full)


if __name__ == "__main__":
    main()