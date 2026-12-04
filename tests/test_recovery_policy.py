"""The recovery policy decides which recovery is allowed. The model only diagnoses."""
import asyncio
import logging
import typing

import pytest

from app.incidents import CLASSES, POLICY, NO_CAUSE, recovery_advice
from app.main import app
from app.schemas import RootCause
from test_actions import action_db, client, seed  # noqa: F401 imported pytest fixture
from test_hosted_mode import demo_database  # noqa: F401 imported pytest fixture

CAUSES = typing.get_args(RootCause)
EXPECTED = {
    "retry": {"api_throttling", "api_timeout", "db_deadlock", "dns_failure", "hung_task"},
    "fix_then_rerun": {
        "schema_drift", "bad_data_type", "invalid_partition", "disk_full", "oom",
        "permission_denied", "expired_credentials",
    },
    "escalate": {
        "missing_file", "late_file", "empty_extract", "upstream_partial_delivery", "corrupt_file",
        "checksum_mismatch", "dependency_failure",
    },
    "do_not_rerun": {"duplicate_load"},
}
SCOPE = {"dag_id": "rescue_case_01", "run_id": "pr02_trial_b733f184e497", "task_id": "ingest_batch"}


def advice(cause, **extra):
    return recovery_advice(cause, **SCOPE, explanation="The log shows a problem.", **extra)


def test_every_root_cause_has_exactly_one_policy():
    assert len(CAUSES) == 20
    assert set(POLICY) == set(CAUSES)
    assert {cause for group in EXPECTED.values() for cause in group} == set(CAUSES)
    for policy, group in EXPECTED.items():
        assert {cause for cause in CAUSES if POLICY[cause][0] == policy} == group


@pytest.mark.parametrize("cause", CAUSES)
def test_each_mapping_has_a_reason_and_a_short_checklist(cause):
    policy, reason, checklist = POLICY[cause]
    assert policy in CLASSES and reason.strip()
    assert 2 <= len(checklist) <= 6
    result = advice(cause)
    assert result.policy == policy and result.reason == reason
    assert result.retry_allowed == (policy != "do_not_rerun")
    assert result.needs_fix_confirmation == (policy == "fix_then_rerun")
    assert result.needs_input_confirmation == (policy == "escalate")
    assert (result.escalation_note is not None) == (policy == "escalate")


def test_schema_drift_checklist_follows_the_expected_steps():
    steps = " ".join(advice("schema_drift").checklist).lower()
    for part in ("confirm with the source owner", "compare the source columns", "mapping or the destination schema",
                 "sample", "downstream tables and backfill", "rerun"):
        assert part in steps
    assert "partial output" in " ".join(advice("hung_task").checklist)


@pytest.mark.parametrize("cause", [None, "not_a_real_cause"])
def test_abstained_or_unknown_diagnosis_escalates_for_investigation(cause):
    result = advice(cause)
    assert result.policy == "escalate" and not result.retry_allowed and not result.needs_input_confirmation
    assert result.label == "Needs investigation" and "needs investigation" in result.reason
    assert result.root_cause is None and result.reason == NO_CAUSE[1]


def test_escalation_note_is_filled_from_the_incident():
    note = advice("missing_file", evidence_tools=["get_task_logs", "check_source_file", "get_task_logs"]).escalation_note
    for text in ("rescue_case_01", "ingest_batch", "pr02_trial_b733f184e497", "missing file",
                 "The log shows a problem.", "task log, source file."):
        assert text in note
    assert "{" not in note


def approve_body(fix):
    return {} if fix is None else {"fix_applied": fix}


@pytest.mark.parametrize("fix", [None, False])
def test_plain_retry_is_refused_for_schema_drift_until_the_fix_is_confirmed(action_db, fix):
    async def verify():
        async with client() as api:
            _, path = await seed(api, cause="schema_drift")
            refused = await api.post(path + "/approve", json=approve_body(fix))
            assert refused.status_code == 409
            detail = refused.json()["detail"]
            assert detail["code"] == "fix_confirmation_required" and detail["policy"] == "fix_then_rerun"
            record = (await api.get(path)).json()
            assert record["outcome"] == "pending" and record["audit"] == []
            assert record["recovery"]["policy"] == "fix_then_rerun"
            accepted = await api.post(path + "/approve", json={"fix_applied": True})
            assert accepted.status_code == 200 and accepted.json()["outcome"] == "simulated"
            details = accepted.json()["audit"][0]["details"]
            assert details["policy"] == "fix_then_rerun" and details["fix_confirmed"] is True

    asyncio.run(verify())


def test_do_not_rerun_is_always_refused_and_the_refusal_is_logged(action_db, caplog):
    async def verify():
        async with client() as api:
            listing, path = await seed(api, cause="duplicate_load")
            proposal = path.rsplit("/", 1)[1]
            incident = listing.split("/")[2]
            body = {"fix_applied": True, "input_ready": True}
            with caplog.at_level(logging.WARNING, logger="pipeline_rescue.actions"):
                refused = await api.post(path + "/approve", json=body)
            assert refused.status_code == 409
            detail = refused.json()["detail"]
            assert detail["code"] == "retry_not_allowed" and detail["reason"] == POLICY["duplicate_load"][1]
            line = caplog.records[-1]
            assert line.levelno == logging.WARNING
            for text in (incident, proposal, "policy=do_not_rerun", "code=retry_not_allowed"):
                assert text in line.getMessage()
            assert (await api.get(path)).json()["audit"] == []
            rejected = await api.post(path + "/reject")
            assert rejected.status_code == 200 and rejected.json()["outcome"] == "rejected"
            assert rejected.json()["audit"][0]["details"]["policy"] == "do_not_rerun"

    asyncio.run(verify())


@pytest.mark.parametrize("cause", ["missing_file", "empty_extract"])
def test_escalated_incident_needs_the_input_confirmation_before_a_rerun(action_db, caplog, cause):
    async def verify():
        async with client() as api:
            _, path = await seed(api, cause=cause)
            for body in ({}, {"fix_applied": True}, {"input_ready": False}):
                with caplog.at_level(logging.WARNING, logger="pipeline_rescue.actions"):
                    refused = await api.post(path + "/approve", json=body)
                assert refused.status_code == 409
                assert refused.json()["detail"]["code"] == "input_confirmation_required"
                assert "code=input_confirmation_required" in caplog.records[-1].getMessage()
            assert (await api.get(path)).json()["audit"] == []
            accepted = await api.post(path + "/approve", json={"input_ready": True, "fix_note": "Owner resent the file."})
            assert accepted.status_code == 200 and accepted.json()["outcome"] == "simulated"
            details = accepted.json()["audit"][0]["details"]
            assert details["policy"] == "escalate" and details["input_confirmed"] is True
            assert details["fix_confirmed"] is False and details["fix_note"] == "Owner resent the file."

    asyncio.run(verify())


def test_fix_note_is_stored_with_the_fix_confirmation(action_db):
    async def verify():
        async with client() as api:
            _, path = await seed(api, cause="schema_drift")
            accepted = await api.post(path + "/approve", json={"fix_applied": True, "fix_note": "  Mapped price_cents.  "})
            details = accepted.json()["audit"][0]["details"]
            assert details["fix_confirmed"] is True and details["fix_note"] == "Mapped price_cents."
            assert details["input_confirmed"] is False

    asyncio.run(verify())


@pytest.mark.parametrize("note", ["x" * 301, "line one\nline two", "bell\x07"])
def test_fix_note_is_length_limited_plain_text(action_db, note):
    async def verify():
        async with client() as api:
            _, path = await seed(api, cause="schema_drift")
            response = await api.post(path + "/approve", json={"fix_applied": True, "fix_note": note})
            assert response.status_code == 422
            assert (await api.get(path)).json()["outcome"] == "pending"

    asyncio.run(verify())


def test_retry_class_cause_is_accepted_directly(action_db):
    async def verify():
        async with client() as api:
            _, path = await seed(api, cause="api_throttling")
            accepted = await api.post(path + "/approve")
            assert accepted.status_code == 200 and accepted.json()["outcome"] == "simulated"
            assert accepted.json()["audit"][0]["details"]["policy"] == "retry"
            assert accepted.json()["audit"][0]["details"]["fix_confirmed"] is False

        # A retry-class cause ignores the confirmations and the note. Nothing is recorded as confirmed.
        async with client() as second:
            _, other = await seed(second, cause="dns_failure")
            body = {"fix_applied": True, "input_ready": True, "fix_note": "ignored"}
            ignored = (await second.post(other + "/approve", json=body)).json()["audit"][0]["details"]
            assert ignored["fix_confirmed"] is False and ignored["input_confirmed"] is False
            assert ignored["fix_note"] is None

    asyncio.run(verify())


def test_a_proposal_with_no_stored_diagnosis_fails_closed(action_db):
    async def verify():
        async with client() as api:
            _, path = await seed(api, scope={"result": None})
            assert (await api.post(path + "/approve")).status_code == 409
            assert (await api.get(path)).json()["recovery"]["policy"] == "escalate"

    asyncio.run(verify())


def test_unknown_fields_in_the_approval_body_are_rejected(action_db):
    async def verify():
        async with client() as api:
            _, path = await seed(api)
            assert (await api.post(path + "/approve", json={"fix_applied": "yes"})).status_code == 422
            assert (await api.post(path + "/approve", json={"policy": "retry"})).status_code == 422

    asyncio.run(verify())


def test_recorded_mode_shows_the_recommended_step_for_all_twenty_incidents(demo_database):
    async def verify():
        async with client() as api:
            assert (await api.post("/sessions")).status_code == 204
            runs = (await api.get("/failed-runs")).json()["runs"]
            titles = (await api.get("/demo/titles")).json()
            assert len(runs) == 20 and set(titles) == {run["run_id"] for run in runs}
            seen, seen_titles = set(), []
            for run in runs:
                params = {"dag_id": run["dag_id"], "run_id": run["run_id"], "task_id": "ingest_batch"}
                body = (await api.get("/demo/recorded", params=params)).json()
                cause = body["diagnosis"]["root_cause"]
                seen.add(cause)
                assert body["recovery"]["policy"] == POLICY[cause][0]
                assert body["recovery"]["checklist"] == list(POLICY[cause][2])
                seen_titles.append(titles[run["run_id"]])
            assert seen == set(CAUSES)
            # Titles come from the task and the error class in the log, so they never name the cause.
            assert len(set(seen_titles)) == 20
            assert titles["pr02_trial_b733f184e497"] == "ingest_batch · UndefinedColumn · case 01"
            for title in seen_titles:
                for cause in CAUSES:
                    assert cause.replace("_", " ") not in title.lower() and cause not in title.lower()

    asyncio.run(verify())


def test_landing_page_leads_with_the_incident_and_labels_the_evaluation(demo_database):
    async def verify():
        async with client() as api:
            page = (await api.get("/")).text
        assert "Recommended next step" in page
        assert "Controlled acceptance" not in page and "Original gate" not in page
        assert page.index("Recommended next step") < page.index('id="evaluation-title"')

    asyncio.run(verify())
