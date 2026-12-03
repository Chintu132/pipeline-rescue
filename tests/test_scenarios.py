import json
import re
from pathlib import Path

import pytest

from app.agent import FUNCTIONS, SYSTEM_PROMPT
from app.model_client import RESPONSE_FORMAT
from app.tool_contracts import TOOLS
from scenarios.capture import RECORDING, ROOT, case_identity, read_fixture
from scenarios.selection import dataset_directory

EVAL = Path(__file__).resolve().parents[1] / "eval"
CASES = json.loads((EVAL / "cases.json").read_text())
LABELS = json.loads((EVAL / "labels.json").read_text())
FIXTURES = read_fixture("catalog.json")


def recording(version="v1"):
    directory = ROOT.joinpath(*dataset_directory(version))
    return json.loads((directory / RECORDING.name).read_text(encoding="utf-8"))


def fixtures(version):
    return read_fixture("catalog.json", ROOT.joinpath(*dataset_directory(version), "fixtures"))


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", value.lower()))


def test_catalog_covers_twenty_distinct_cases():
    ids = [case["case_id"] for case in CASES]
    assert ids == [f"case_{number:02}" for number in range(1, 21)]
    assert set(ids) == set(LABELS) == set(FIXTURES)
    assert len({row["root_cause"] for row in LABELS.values()}) == 20
    for case in CASES:
        assert case["dag_id"] == case_identity(case["case_id"], FIXTURES[case["case_id"]])[0]


@pytest.mark.parametrize("name", ["../capture.py", "../../eval/labels.json", "../../../secrets.json"])
def test_fixture_reader_stays_inside_fixture_root(name):
    with pytest.raises(ValueError, match="inside the sandbox"):
        read_fixture(name)


def test_capture_contains_every_case_and_a_successful_reference():
    captures = recording()
    assert [row["case_id"] for row in captures] == [case["case_id"] for case in CASES]
    for row in captures:
        fixture = FIXTURES[row["case_id"]]
        dag, reference, trial = case_identity(row["case_id"], fixture)
        assert row["synthetic_emulation"] is True
        assert row["failed_run"] == {"dag_id": dag, "run_id": trial, "state": "failed"}
        assert row["task_log"] == {
            "task_id": "ingest_batch", "state": "failed", "try_number": 1, "message": fixture["message"]
        }
        assert row["dag_structure"] == [{"task_id": "ingest_batch", "downstream_task_ids": []}]
        assert row["run_history"] == {
            "run_id": reference, "state": "success", "measurements": fixture["history"]
        }
        assert row["source_snapshot"] == fixture["source"]


def test_agent_visible_evidence_does_not_contain_labels_or_aliases():
    schemas = [(tool.request.model_json_schema(), tool.response.model_json_schema()) for tool in TOOLS.values()]
    for data in (FIXTURES, recording(), fixtures("v2"), recording("v2"), fixtures("holdout"),
                 recording("holdout"), FUNCTIONS, SYSTEM_PROMPT, schemas):
        text = f" {normalized(json.dumps(data))} "
        for label in LABELS.values():
            phrases = [label["root_cause"], *label["excluded_phrases"]]
            for phrase in phrases:
                assert f" {normalized(phrase)} " not in text, phrase

    choices = RESPONSE_FORMAT["json_schema"]["schema"]["properties"]["root_cause"]["anyOf"][0]["enum"]
    assert set(choices) == {label["root_cause"] for label in LABELS.values()}
    advertised = json.dumps(FUNCTIONS) + SYSTEM_PROMPT
    assert not re.search(r"\b(case_\d+|required_tools|excluded_phrases)\b", advertised)
    measurements = {item["function"]["name"]: item["function"]["description"] for item in FUNCTIONS}
    for tool in ("get_run_history", "check_source_file"):
        assert not re.search(r"\b(if|then|indicates|implies|diagnose)\b", measurements[tool], re.IGNORECASE)
    wording = "records_read counts complete data records the ingest reader decoded from the selected window's objects by the cutoff."
    assert wording in measurements["check_source_file"]
    assert not re.search(r"\b(incomplete|partial|empty|late|missing)\b", wording, re.IGNORECASE)


# These are domain alternatives from the review rubric. All mappings stay in the test.
MISSING = "missing_file"
LATE = "late_file"
EMPTY = "empty_extract"
PARTIAL = "upstream_partial_delivery"
TYPE_ERROR = "bad_data_type"
# A later producer completion of already readable data is distinct from the late-file
# label, which represents the complete object being unavailable at cutoff.
INTAKE = {
    "case_03": (0, 0, None, 240, {MISSING, LATE}, {MISSING, EMPTY}),
    "case_04": (0, 0, 17, 240, {MISSING, LATE}, {LATE, PARTIAL}),
    "case_13": (1, 0, None, 240, {EMPTY, PARTIAL}, {MISSING, EMPTY}),
    "case_20": (1, 58, 17, 240, {PARTIAL, TYPE_ERROR}, {LATE, PARTIAL}),
}
HOLDOUT = {
    "case_72": (0, 0, None, 237, {MISSING, LATE}, {MISSING, EMPTY}),
    "case_67": (0, 0, 23, 237, {MISSING, LATE}, {LATE, PARTIAL}),
    "case_96": (2, 0, None, 237, {EMPTY, PARTIAL}, {MISSING, EMPTY}),
    "case_46": (2, 71, 23, 237, {PARTIAL, TYPE_ERROR}, {LATE, PARTIAL}),
    "case_64": (0, 0, None, 389, {MISSING, LATE}, {MISSING, EMPTY}),
    "case_84": (0, 0, 31, 389, {MISSING, LATE}, {LATE, PARTIAL}),
    "case_42": (1, 0, None, 389, {EMPTY, PARTIAL}, {MISSING, EMPTY}),
    "case_53": (3, 152, 31, 389, {PARTIAL, TYPE_ERROR}, {LATE, PARTIAL}),
}


@pytest.mark.parametrize("version", ["v2", "holdout"])
def test_intake_domain_sufficiency_and_measurement_semantics(version):
    by_id = {row["case_id"]: row for row in recording(version)}
    catalog = fixtures(version)
    design = INTAKE if version == "v2" else HOLDOUT
    labels = LABELS if version == "v2" else json.loads((EVAL / "holdout/labels.json").read_text())
    assert set(by_id) == set(catalog) == set(labels)
    for case_id, row in by_id.items():
        fixture = catalog[case_id]
        source = row["source_snapshot"]
        history = row["run_history"]["measurements"]
        dag, reference, trial = case_identity(case_id, fixture)
        assert row["failed_run"] == {"dag_id": dag, "run_id": trial, "state": "failed"}
        assert row["run_history"]["run_id"] == reference and row["run_history"]["state"] == "success"
        assert row["task_log"]["message"] == fixture["message"]
        assert source == fixture["source"] and history == fixture["history"]
        assert ("records_read" in source) == ("opened_objects" in source)
        assert (source.get("records_read") is None) == (source.get("opened_objects") is None)
        if case_id not in design:
            assert source.get("records_read") is None
            continue
        opened, records, commit, previous, source_only, history_only = design[case_id]
        assert (source["opened_objects"], source["records_read"], history["producer_commit_minute"],
                history["previous_window_records"]) == (opened, records, commit, previous)
        if opened == 0:
            assert records == 0
        if records > 0:
            assert records % 10 and records < previous
        case_number = case_id.rsplit("_", 1)[-1]
        assert all(case_number not in str(value) and int(case_number) != value
                   for value in (opened, records, commit, previous) if value is not None)
        label = labels[case_id]["root_cause"]
        assert len(source_only) >= 2 and len(history_only) >= 2
        assert source_only | history_only <= {item["root_cause"] for item in LABELS.values()}
        assert label in source_only and label in history_only
        assert source_only & history_only == {label}


def test_v2_changes_only_the_approved_intake_observation_and_derived_ids():
    original = {row["case_id"]: row for row in recording()}
    revised = {row["case_id"]: row for row in recording("v2")}
    assert set(revised) == set(original)
    for case_id, old in original.items():
        new = revised[case_id]
        if case_id in INTAKE:
            assert new["failed_run"]["run_id"] != old["failed_run"]["run_id"]
            assert new["run_history"]["run_id"] != old["run_history"]["run_id"]
            new["failed_run"]["run_id"] = old["failed_run"]["run_id"]
            new["run_history"]["run_id"] = old["run_history"]["run_id"]
            assert new["source_snapshot"].pop("records_read") == INTAKE[case_id][1]
        assert new == old


def test_six_cases_require_two_evidence_sources():
    captures = {row["case_id"]: row for row in recording()}
    expected_tools = {"check_source_file", "get_run_history"}
    multi_tool = {case["case_id"] for case in CASES if set(case["required_tools"]) == expected_tools}
    intake_group = {"case_03", "case_04", "case_13", "case_20"}
    archive_group = {"case_14", "case_19"}
    assert multi_tool == intake_group | archive_group

    # Intake logs are identical. Each single observation has two possible causes.
    signal_pairs = {}
    for case in intake_group:
        row = captures[case]
        pair = (
            row["source_snapshot"]["opened_objects"],
            row["run_history"]["measurements"]["producer_commit_minute"] is not None,
        )
        signal_pairs[pair] = LABELS[case]["root_cause"]
    assert len({captures[case]["task_log"]["message"] for case in intake_group}) == 1
    assert signal_pairs == {
        (0, False): "missing_file",
        (0, True): "late_file",
        (1, False): "empty_extract",
        (1, True): "upstream_partial_delivery",
    }
    for index in range(2):
        for pair, cause in signal_pairs.items():
            assert len({other_cause for other, other_cause in signal_pairs.items() if other[index] == pair[index]}) == 2, cause

    # The same unreadable bytes could come from the producer or change after publication.
    assert len({captures[case]["task_log"]["message"] for case in archive_group}) == 1
    assert len({captures[case]["source_snapshot"]["observed_sha256"] for case in archive_group}) == 1
    digests = {captures[case]["run_history"]["measurements"]["published_sha256"] for case in archive_group}
    assert len(digests) == 2
    explanations = {
        (stored, published): "corrupt_file" if stored == published else "checksum_mismatch"
        for stored in digests for published in digests
    }
    for case in archive_group:
        row = captures[case]
        observed = row["source_snapshot"]["observed_sha256"]
        expected = row["run_history"]["measurements"]["published_sha256"]
        assert LABELS[case]["root_cause"] == explanations[(observed, expected)]
        assert {explanations[(observed, published)] for published in digests} == {"corrupt_file", "checksum_mismatch"}
        assert {explanations[(stored, expected)] for stored in digests} == {"corrupt_file", "checksum_mismatch"}
