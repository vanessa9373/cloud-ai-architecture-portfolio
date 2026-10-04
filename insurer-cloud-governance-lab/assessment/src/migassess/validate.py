"""Validate and normalize raw workload records against the schema.

Two outcomes per problem:
  ERROR   - the record cannot be assessed as-is (wrong type, bad enum,
            duplicate ID, contradictory values). It is excluded from
            valid_records.
  WARNING - the record can be assessed, but something is missing or
            suspicious. Later phases lower recommendation confidence.

The validator never guesses a missing value. Unknown stays unknown.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from .io import EMPTY_LIST_TOKEN, LIST_SEPARATOR, MISSING, flatten, get_path, set_path
from .schema import ASSESSMENT_DATE, COST_FIELDS, ENUMS, FIELDS, FIELDS_BY_PATH, ID_PATTERN, Field

ERROR = "ERROR"
WARNING = "WARNING"

TRUE_WORDS = {"true", "yes", "y", "1"}
FALSE_WORDS = {"false", "no", "n", "0"}
MIN_OBSERVATION_DAYS = 30


@dataclass
class Issue:
    severity: str
    code: str
    workload: str          # workload_id, or "record #N" when the ID is unusable
    field: str | None
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ValidationResult:
    valid_records: list[dict] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    total_records: int = 0

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == ERROR]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == WARNING]

    @property
    def ok(self) -> bool:
        return not self.errors


class CoercionError(ValueError):
    pass


def coerce(value: Any, spec: Field) -> Any:
    """Convert a JSON value or CSV string to the field's type, or raise CoercionError."""
    kind = spec.kind
    if kind == "str":
        if isinstance(value, str):
            return value.strip()
        raise CoercionError(f"expected text, got {type(value).__name__}")

    if kind in ("int", "float"):
        # bool is a subclass of int in Python; reject it explicitly.
        if isinstance(value, bool):
            raise CoercionError("expected a number, got true/false")
        try:
            number = float(value) if isinstance(value, str) else value
        except ValueError:
            raise CoercionError(f"expected a number, got '{value}'") from None
        if not isinstance(number, (int, float)) or math.isnan(number) or math.isinf(number):
            raise CoercionError(f"expected a finite number, got '{value}'")
        if kind == "int":
            if number != int(number):
                raise CoercionError(f"expected a whole number, got {value}")
            number = int(number)
        if spec.minimum is not None and number < spec.minimum:
            raise CoercionError(f"{number} is below the minimum {spec.minimum}")
        if spec.maximum is not None and number > spec.maximum:
            raise CoercionError(f"{number} is above the maximum {spec.maximum}")
        return number

    if kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in TRUE_WORDS:
            return True
        if text in FALSE_WORDS:
            return False
        raise CoercionError(f"expected true/false, got '{value}'")

    if kind == "date":
        try:
            return date.fromisoformat(str(value).strip()).isoformat()
        except ValueError:
            raise CoercionError(f"expected a date as YYYY-MM-DD, got '{value}'") from None

    if kind == "enum":
        text = str(value).strip().lower()
        allowed = ENUMS[spec.enum]
        if text not in allowed:
            raise CoercionError(f"'{value}' is not one of: {', '.join(allowed)}")
        return text

    if kind == "list":
        if isinstance(value, str):
            text = value.strip()
            items = [] if text.lower() == EMPTY_LIST_TOKEN else [p.strip() for p in text.split(LIST_SEPARATOR)]
        elif isinstance(value, list):
            items = value
        else:
            raise CoercionError(f"expected a list, got {type(value).__name__}")
        cleaned = []
        for item in items:
            if not isinstance(item, str):
                raise CoercionError(f"list items must be text, got {type(item).__name__}")
            item = item.strip()
            if not item:
                continue
            if spec.enum:
                item = item.lower()
                if item not in ENUMS[spec.enum]:
                    raise CoercionError(f"'{item}' is not one of: {', '.join(ENUMS[spec.enum])}")
            cleaned.append(item)
        return cleaned

    raise AssertionError(f"unhandled field kind {kind}")


def _is_missing(value: Any) -> bool:
    return value is MISSING or value is None or (isinstance(value, str) and value.strip() == "")


def _label(raw: dict, index: int) -> str:
    wid = raw.get("workload_id")
    if isinstance(wid, str) and re.match(ID_PATTERN, wid.strip()):
        return wid.strip()
    return f"record #{index + 1}"


def validate_records(raw_records: list[dict]) -> ValidationResult:
    result = ValidationResult(total_records=len(raw_records))
    normalized: list[tuple[dict, list[Issue]]] = []

    for index, raw in enumerate(raw_records):
        label = _label(raw, index)
        issues: list[Issue] = []

        def add(severity: str, code: str, path: str | None, message: str) -> None:
            issues.append(Issue(severity, code, label, path, message))

        record: dict = {}
        for spec in FIELDS:
            value = get_path(raw, spec.path)
            if _is_missing(value):
                if spec.level == "required":
                    add(ERROR, "MISSING_REQUIRED", spec.path, "required field is missing")
                elif spec.level == "recommended":
                    add(WARNING, "MISSING_RECOMMENDED", spec.path, "not provided; treated as unknown")
                continue
            try:
                set_path(record, spec.path, coerce(value, spec))
            except CoercionError as exc:
                code = "INVALID_ENUM" if spec.kind == "enum" or spec.enum else "INVALID_VALUE"
                add(ERROR, code, spec.path, str(exc))

        for path in flatten(raw):
            if path not in FIELDS_BY_PATH:
                add(WARNING, "UNKNOWN_FIELD", path, "field is not in the schema and was ignored (typo?)")

        wid = record.get("workload_id")
        if wid is not None and not re.match(ID_PATTERN, wid):
            add(ERROR, "INVALID_VALUE", "workload_id", f"'{wid}' does not match WL-### format")

        _check_consistency(record, add)
        normalized.append((record, issues))

    _check_duplicates(normalized)
    _check_dependencies(normalized)

    for record, issues in normalized:
        result.issues.extend(issues)
        if not any(i.severity == ERROR for i in issues):
            result.valid_records.append(record)
    return result


def _check_consistency(record: dict, add) -> None:
    for group, avg_key, peak_key in (
        ("cpu", "avg_util_pct", "peak_util_pct"),
        ("memory", "avg_util_pct", "peak_util_pct"),
        ("traffic", "avg_tps", "peak_tps"),
    ):
        avg = get_path(record, f"{group}.{avg_key}")
        peak = get_path(record, f"{group}.{peak_key}")
        if avg is not MISSING and peak is not MISSING and avg > peak:
            add(ERROR, "INCONSISTENT_VALUES", f"{group}.{peak_key}",
                f"average ({avg}) is higher than peak ({peak})")

    days = get_path(record, "utilization.observation_days")
    if days is not MISSING and days < MIN_OBSERVATION_DAYS:
        add(WARNING, "SHORT_OBSERVATION_WINDOW", "utilization.observation_days",
            f"only {days} days of utilization data; seasonal peaks may be missing")

    engine = get_path(record, "database.engine")
    db_size = get_path(record, "database.size_gb")
    if engine not in (MISSING, "none") and db_size is MISSING:
        add(WARNING, "MISSING_RECOMMENDED", "database.size_gb",
            f"database engine is {engine} but size is unknown")
    if engine == "none" and db_size not in (MISSING, 0, 0.0):
        add(WARNING, "INCONSISTENT_VALUES", "database.size_gb",
            "database size given but engine is 'none'")

    provided = [get_path(record, p) for p in COST_FIELDS]
    provided = [v for v in provided if v is not MISSING]
    if provided and sum(provided) == 0:
        add(WARNING, "ZERO_COST_BASELINE", "cost",
            "current cost is zero; savings percentages are undefined for this workload "
            "(costs may be allocated to another cost center)")

    deadline = get_path(record, "migration.deadline")
    if deadline is not MISSING and deadline < ASSESSMENT_DATE:
        add(WARNING, "DEADLINE_PASSED", "migration.deadline",
            f"deadline {deadline} is before the assessment date {ASSESSMENT_DATE}")


def _check_duplicates(normalized: list[tuple[dict, list[Issue]]]) -> None:
    first_seen: dict[str, int] = {}
    for index, (record, issues) in enumerate(normalized):
        wid = record.get("workload_id")
        if wid is None:
            continue
        if wid in first_seen:
            msg = f"duplicate of record #{first_seen[wid] + 1}; IDs must be unique"
            issues.append(Issue(ERROR, "DUPLICATE_ID", wid, "workload_id", msg))
            # Mark the first occurrence too: we cannot tell which one is correct.
            first_record_issues = normalized[first_seen[wid]][1]
            if not any(i.code == "DUPLICATE_ID" for i in first_record_issues):
                first_record_issues.append(Issue(ERROR, "DUPLICATE_ID", wid, "workload_id",
                                                 f"ID also used by record #{index + 1}"))
        else:
            first_seen[wid] = index


def _check_dependencies(normalized: list[tuple[dict, list[Issue]]]) -> None:
    known_ids = {r.get("workload_id") for r, _ in normalized if r.get("workload_id")}
    for record, issues in normalized:
        wid = record.get("workload_id")
        deps = get_path(record, "dependencies.workloads")
        if deps is MISSING or wid is None:
            continue
        for dep in deps:
            if dep == wid:
                issues.append(Issue(ERROR, "SELF_DEPENDENCY", wid, "dependencies.workloads",
                                    "workload lists itself as a dependency"))
            elif dep not in known_ids:
                # Not fatal: discovery data often references servers outside the inventory.
                # Later phases treat it as an unresolved dependency that blocks wave planning.
                issues.append(Issue(WARNING, "UNKNOWN_DEPENDENCY", wid, "dependencies.workloads",
                                    f"'{dep}' is not in the inventory; confirm it or move it to "
                                    "dependencies.external"))
