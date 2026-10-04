"""Command-line entry point.

Exit codes:
  0  success (warnings allowed)
  1  data has validation errors
  2  the command could not run (bad file, unsupported format, bad arguments)
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .generate import DEFAULT_COUNT, DEFAULT_SEED, generate_inventory, inventory_metadata
from .io import InventoryFormatError, load_inventory, write_csv, write_json
from .validate import ValidationResult, validate_records

EXIT_OK, EXIT_INVALID_DATA, EXIT_USAGE = 0, 1, 2


def _write(records: list[dict], out: Path, metadata: dict | None = None) -> None:
    if out.suffix.lower() == ".csv":
        write_csv(records, out)
    elif out.suffix.lower() == ".json":
        write_json(records, out, metadata)
    else:
        raise InventoryFormatError(f"Unsupported output type '{out.suffix}'. Use .json or .csv")


def cmd_generate(args: argparse.Namespace) -> int:
    records = generate_inventory(seed=args.seed, count=args.count)
    _write(records, args.out, inventory_metadata(args.seed))
    print(f"Wrote {len(records)} synthetic workloads to {args.out} (seed {args.seed})")
    return EXIT_OK


def _print_text_report(result: ValidationResult, source: Path) -> None:
    print(f"Source:   {source}")
    print(f"Records:  {result.total_records}")
    print(f"Valid:    {len(result.valid_records)}")
    print(f"Errors:   {len(result.errors)}")
    print(f"Warnings: {len(result.warnings)}")
    for severity, issues in (("ERRORS", result.errors), ("WARNINGS", result.warnings)):
        if not issues:
            continue
        print(f"\n{severity} by code:")
        for code, n in sorted(Counter(i.code for i in issues).items()):
            print(f"  {code:<26} {n}")
        print(f"\n{severity}:")
        for i in issues:
            print(f"  [{i.code}] {i.workload} {i.field or ''}: {i.message}")
    print("\nResult: " + ("PASS (warnings reduce confidence later)" if result.ok else "FAIL"))


def cmd_validate(args: argparse.Namespace) -> int:
    records = load_inventory(args.path)
    result = validate_records(records)
    report = {
        "source": str(args.path),
        "total_records": result.total_records,
        "valid_records": len(result.valid_records),
        "error_count": len(result.errors),
        "warning_count": len(result.warnings),
        "issues": [i.to_dict() for i in result.issues],
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        _print_text_report(result, args.path)
        if args.report:
            print(f"Report written to {args.report}")
    return EXIT_OK if result.ok else EXIT_INVALID_DATA


def cmd_convert(args: argparse.Namespace) -> int:
    result = validate_records(load_inventory(args.source))
    if not result.ok:
        print(f"Refusing to convert: {len(result.errors)} validation errors. "
              f"Run 'migassess validate {args.source}' for details.", file=sys.stderr)
        return EXIT_INVALID_DATA
    _write(result.valid_records, args.out)
    print(f"Converted {len(result.valid_records)} records: {args.source} -> {args.out}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="migassess", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Create the synthetic 40-workload inventory")
    gen.add_argument("--seed", type=int, default=DEFAULT_SEED)
    gen.add_argument("--count", type=int, default=DEFAULT_COUNT)
    gen.add_argument("--out", type=Path, required=True, help=".json or .csv")
    gen.set_defaults(func=cmd_generate)

    val = sub.add_parser("validate", help="Check an inventory against the schema")
    val.add_argument("path", type=Path)
    val.add_argument("--format", choices=("text", "json"), default="text")
    val.add_argument("--report", type=Path, help="Also write the JSON report to this file")
    val.set_defaults(func=cmd_validate)

    conv = sub.add_parser("convert", help="Convert a valid inventory between JSON and CSV")
    conv.add_argument("source", type=Path)
    conv.add_argument("out", type=Path)
    conv.set_defaults(func=cmd_convert)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"File not found: {exc.filename}", file=sys.stderr)
    except (InventoryFormatError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
