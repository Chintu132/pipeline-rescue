from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StringConstraints, model_validator

from app.tool_contracts import ActionProposal, Contract, DagId, TaskId, TrialId

RootCause = Literal[
    "api_throttling", "api_timeout", "bad_data_type", "checksum_mismatch", "corrupt_file",
    "db_deadlock", "dependency_failure", "disk_full", "dns_failure", "duplicate_load",
    "empty_extract", "expired_credentials", "hung_task", "invalid_partition", "late_file",
    "missing_file", "oom", "permission_denied", "schema_drift", "upstream_partial_delivery",
]
EvidenceId = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=900)]


class DiagnosisDraft(Contract):
    root_cause: RootCause | None
    evidence_ids: list[EvidenceId] = Field(max_length=8)
    explanation: Note
    proposed_fix: Note
    uncertainty: Note | None
    request_recovery: bool

    @model_validator(mode="after")
    def check_support(self):
        if self.root_cause is None:
            if not self.uncertainty or self.request_recovery:
                raise ValueError("Abstaining requires uncertainty and no recovery proposal.")
        elif not self.evidence_ids:
            raise ValueError("A root cause requires supporting evidence.")
        if len(self.evidence_ids) != len(set(self.evidence_ids)):
            raise ValueError("Evidence references must be distinct.")
        return self


class Evidence(Contract):
    evidence_id: EvidenceId
    tool_name: Literal["get_task_logs", "get_dag_structure", "get_run_history", "check_source_file"]
    observation: dict
    untrusted: Literal[True] = True


class Diagnosis(Contract):
    root_cause: RootCause | None
    evidence: list[Evidence]
    explanation: Note
    proposed_fix: Note
    uncertainty: Note | None


class Incident(Contract):
    incident_id: UUID
    dag_id: DagId
    run_id: TrialId
    diagnosis: Diagnosis | None
    proposal_id: UUID | None
    error: str | None


class Step(Contract):
    step_number: int
    kind: Literal["model", "tool"]
    tool_name: str | None
    sanitized_inputs: dict
    elapsed_ms: int
    status: Literal["succeeded", "failed", "timeout", "blocked"]
    origin: Literal["harness", "model"] | None
    provider: str | None
    model: str | None
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: Decimal | None
    created_at: datetime


class Proposal(Contract):
    proposal_id: UUID
    incident_id: UUID
    payload: ActionProposal
    status: Literal["pending", "approved", "rejected", "stale"]


class RecoveryDecision(Contract):
    """The proposal ID in the URL binds the decision."""


class ActionEvent(Contract):
    event_type: Literal["approved", "rejected", "claimed", "submitted", "succeeded", "failed", "unknown"]
    details: dict
    created_at: datetime


class RecoveryRecord(Contract):
    proposal: Proposal
    outcome: Literal["pending", "rejected", "claimed", "submitted", "succeeded", "failed", "unknown", "simulated"]
    audit: list[ActionEvent]
