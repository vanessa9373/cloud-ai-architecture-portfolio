"""Reading and writing workload inventories as JSON or CSV.

JSON keeps the nested shape ({"cpu": {"vcpus": 4}}). CSV flattens it into
dotted column names ("cpu.vcpus") and joins list values with ";".
An empty list is written as "none" so that "confirmed no dependencies" is
distinguishable from an empty cell, which means "unknown".
Values read from CSV stay as strings here; the validator converts them.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .schema import FIELDS

LIST_SEPARATOR = ";"
EMPTY_LIST_TOKEN = "none"
MISSING = object()  # distinguishes "key absent" from an explicit null


class InventoryFormatError(Exception):
    """The file could not be parsed into a list of records."""


def get_path(record: dict, path: str) -> Any:
    node: Any = record
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return MISSING
        node = node[part]
    return node


def set_path(record: dict, path: str, value: Any) -> None:
    parts = path.split(".")
    node = record
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def flatten(record: dict, prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in record.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            flat.update(flatten(value, f"{path}."))
        else:
            flat[path] = value
    return flat


def unflatten(flat: dict[str, Any]) -> dict:
    record: dict = {}
    for path, value in flat.items():
        set_path(record, path, value)
    return record


def load_inventory(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return _load_json(path)
    if suffix == ".csv":
        return _load_csv(path)
    raise InventoryFormatError(f"Unsupported file type '{suffix}'. Use .json or .csv")


def _load_json(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InventoryFormatError(f"Invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    # Accept either a bare list or {"workloads": [...]} with metadata alongside.
    if isinstance(data, dict) and isinstance(data.get("workloads"), list):
        data = data["workloads"]
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise InventoryFormatError("JSON must be a list of objects or {\"workloads\": [...]}")
    return data


def _load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise InventoryFormatError("CSV has no header row")
        rows = []
        for row in reader:
            # Empty cells mean "not provided"; drop them so the validator sees them as missing.
            flat = {k: v.strip() for k, v in row.items() if k and v is not None and v.strip() != ""}
            rows.append(unflatten(flat))
        return rows


def write_json(records: list[dict], path: Path, metadata: dict | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: Any = {"metadata": metadata, "workloads": records} if metadata else records
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_csv(records: list[dict], path: Path) -> None:
    """Write records with one column per schema field, in schema order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [f.path for f in FIELDS]
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            row = {}
            for col, value in flatten(record).items():
                if isinstance(value, list):
                    value = LIST_SEPARATOR.join(str(v) for v in value) or EMPTY_LIST_TOKEN
                elif isinstance(value, bool):
                    value = "true" if value else "false"
                elif value is None:
                    value = ""
                row[col] = value
            writer.writerow(row)
