import json
import re
from pathlib import Path

import pytest

from app.agent import FUNCTIONS, SYSTEM_PROMPT
from app.model_client import RESPONSE_FORMAT
from scenarios.capture import RECORDING, case_identity, read_fixture

EVAL = Path(__file__).resolve().parents[1] / "eval"
CASES = json.loads((EVAL / "cases.json").read_text())
LABELS = json.loads((EVAL / "labels.json").read_text())
FIXTURES = read_fixture("catalog.json")


def recording():
    return json.loads(RECORDING.read_text(encoding="utf-8"))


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
    for data in (FIXTURES, recording(), FUNCTIONS, SYSTEM_PROMPT):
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
