"""Phase 1 acceptance tests: synthetic inventory, import, and validation."""

import copy
import json

import pytest

from migassess.cli import EXIT_INVALID_DATA, EXIT_OK, EXIT_USAGE, main
from migassess.generate import generate_inventory
from migassess.io import load_inventory, write_csv, write_json
from migassess.validate import ERROR, WARNING, validate_records


@pytest.fixture(scope="module")
def inventory():
    return generate_inventory()


def codes(result, severity=None):
    return [i.code for i in result.issues if severity is None or i.severity == severity]


# --- Generator -------------------------------------------------------------

def test_generates_40_unique_workloads(inventory):
    ids = [r["workload_id"] for r in inventory]
    assert len(ids) == 40
    assert len(set(ids)) == 40


def test_generation_is_deterministic():
    assert generate_inventory(seed=7) == generate_inventory(seed=7)
    assert generate_inventory(seed=7) != generate_inventory(seed=8)


def test_generated_inventory_has_no_errors_and_expected_warnings(inventory):
    result = validate_records(inventory)
    assert result.ok, [i for i in result.errors]
    assert len(result.valid_records) == 40
    for expected in ("UNKNOWN_DEPENDENCY", "ZERO_COST_BASELINE", "SHORT_OBSERVATION_WINDOW",
                     "MISSING_RECOMMENDED"):
        assert expected in codes(result, WARNING)


def test_portfolio_covers_inputs_needed_for_all_strategies(inventory):
    """Not a strategy test: checks the data contains the signals each strategy needs."""
    assert any(r["lifecycle_status"] == "sunset_planned" for r in inventory)            # retire
    assert any("non_x86_architecture" in r["compatibility"]["constraints"] for r in inventory)  # retain
    assert any(r["hosting"]["platform"] == "vmware_vm" for r in inventory)              # relocate
    assert any(r["compatibility"].get("saas_alternative_available") for r in inventory)  # repurchase
    assert any(r["database"]["engine"] != "none" for r in inventory)                    # replatform
    assert any(r["migration"]["change_appetite"] == "high" for r in inventory)          # refactor


# --- Validation: errors ----------------------------------------------------

def test_duplicate_ids_flag_both_records(inventory):
    records = copy.deepcopy(inventory[:3])
    records[2]["workload_id"] = records[0]["workload_id"]
    result = validate_records(records)
    dupes = [i for i in result.issues if i.code == "DUPLICATE_ID"]
    assert len(dupes) == 2
    assert len(result.valid_records) == 1


def test_self_dependency_is_an_error(inventory):
    records = copy.deepcopy(inventory)
    records[0]["dependencies"]["workloads"].append(records[0]["workload_id"])
    assert "SELF_DEPENDENCY" in codes(validate_records(records), ERROR)


def test_invalid_enum_and_types(inventory):
    record = copy.deepcopy(inventory[0])
    record["data"]["classification"] = "top_secret"
    record["cpu"]["vcpus"] = "eight"
    record["cpu"]["avg_util_pct"] = True
    result = validate_records([record])
    assert "INVALID_ENUM" in codes(result, ERROR)
    assert codes(result, ERROR).count("INVALID_VALUE") == 2


def test_out_of_range_percentage(inventory):
    record = copy.deepcopy(inventory[0])
    record["cpu"]["peak_util_pct"] = 140
    assert "INVALID_VALUE" in codes(validate_records([record]), ERROR)


def test_average_above_peak_is_contradictory(inventory):
    record = copy.deepcopy(inventory[0])
    record["cpu"]["avg_util_pct"], record["cpu"]["peak_util_pct"] = 80, 40
    assert "INCONSISTENT_VALUES" in codes(validate_records([record]), ERROR)


def test_missing_required_field(inventory):
    record = copy.deepcopy(inventory[0])
    del record["data"]["classification"]
    result = validate_records([record])
    assert "MISSING_REQUIRED" in codes(result, ERROR)
    assert result.valid_records == []


def test_bad_id_format(inventory):
    record = copy.deepcopy(inventory[0])
    record["workload_id"] = "APP-1"
    result = validate_records([record])
    assert "INVALID_VALUE" in codes(result, ERROR)
    assert result.issues[0].workload == "record #1"


# --- Validation: warnings --------------------------------------------------

def test_unknown_field_is_reported_not_silently_dropped(inventory):
    record = copy.deepcopy(inventory[0])
    record["cpu"]["vcpu"] = 4  # typo for vcpus
    result = validate_records([record])
    assert any(i.code == "UNKNOWN_FIELD" and i.field == "cpu.vcpu" for i in result.issues)


def test_past_deadline_warns(inventory):
    record = copy.deepcopy(inventory[0])
    record["migration"]["deadline"] = "2025-01-01"
    assert "DEADLINE_PASSED" in codes(validate_records([record]), WARNING)


def test_zero_cost_is_warning_not_error(inventory):
    record = copy.deepcopy(inventory[0])
    for k in record["cost"]:
        if k != "basis":
            record["cost"][k] = 0
    result = validate_records([record])
    assert result.ok
    assert "ZERO_COST_BASELINE" in codes(result, WARNING)


def test_null_is_treated_as_missing(inventory):
    record = copy.deepcopy(inventory[0])
    record["storage"]["size_gb"] = None
    result = validate_records([record])
    assert any(i.code == "MISSING_RECOMMENDED" and i.field == "storage.size_gb" for i in result.issues)


# --- Import / export -------------------------------------------------------

def test_csv_round_trip_preserves_records(inventory, tmp_path):
    original = validate_records(inventory).valid_records
    csv_path = tmp_path / "inventory.csv"
    write_csv(original, csv_path)
    reloaded = validate_records(load_inventory(csv_path))
    assert reloaded.ok
    assert reloaded.valid_records == original


def test_csv_empty_list_token_means_confirmed_none(inventory, tmp_path):
    no_deps = [r for r in inventory if r["dependencies"]["workloads"] == []]
    assert no_deps, "fixture should contain a workload with no dependencies"
    csv_path = tmp_path / "one.csv"
    write_csv(validate_records(no_deps[:1]).valid_records, csv_path)
    assert ",none," in csv_path.read_text()
    assert validate_records(load_inventory(csv_path)).valid_records[0]["dependencies"]["workloads"] == []


def test_json_accepts_wrapped_and_bare_lists(inventory, tmp_path):
    wrapped, bare = tmp_path / "w.json", tmp_path / "b.json"
    write_json(inventory, wrapped, {"note": "x"})
    write_json(inventory, bare)
    assert load_inventory(wrapped) == load_inventory(bare)


# --- CLI exit codes --------------------------------------------------------

def test_cli_exit_codes(inventory, tmp_path, capsys):
    good = tmp_path / "good.json"
    write_json(inventory, good)
    assert main(["validate", str(good)]) == EXIT_OK

    bad_records = copy.deepcopy(inventory)
    bad_records[1]["workload_id"] = bad_records[0]["workload_id"]
    bad = tmp_path / "bad.json"
    write_json(bad_records, bad)
    assert main(["validate", str(bad)]) == EXIT_INVALID_DATA

    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    assert main(["validate", str(broken)]) == EXIT_USAGE
    assert main(["validate", str(tmp_path / "missing.json")]) == EXIT_USAGE
    assert main(["validate", str(tmp_path / "inventory.xlsx")]) == EXIT_USAGE


def test_cli_json_report(inventory, tmp_path, capsys):
    src = tmp_path / "inv.json"
    write_json(inventory, src)
    report = tmp_path / "out" / "report.json"
    assert main(["validate", str(src), "--format", "json", "--report", str(report)]) == EXIT_OK
    data = json.loads(report.read_text())
    assert data["total_records"] == 40 and data["error_count"] == 0
