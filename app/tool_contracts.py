"""Validated inputs and outputs for the Pipeline Rescue MCP tools."""

from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

DagId = Annotated[str, StringConstraints(pattern=r"^rescue_case_[0-9]{2}$")]
TrialId = Annotated[str, StringConstraints(pattern=r"^pr02_trial_[a-f0-9]{12}$")]
ReferenceId = Annotated[str, StringConstraints(pattern=r"^pr02_reference_[a-f0-9]{12}$")]
TaskId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,64}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
ShortText = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Attempt = Annotated[int, Field(ge=1, le=1000)]
Count = Annotated[int, Field(ge=0, le=1_000_000_000)]
LogText = Annotated[str, StringConstraints(min_length=1, max_length=4096)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ListRuns(Contract):
    limit: Annotated[int, Field(ge=1, le=20)] = 20


class DagRequest(Contract):
    dag_id: DagId


class RunRequest(DagRequest):
    run_id: TrialId


class TaskRequest(RunRequest):
    task_id: TaskId


class SourceRequest(RunRequest):
    source_id: Literal["batch"]


class ProposalRequest(TaskRequest):
    action: Literal["clear_retry"]
    map_index: Annotated[int, Field(ge=-1, le=-1)] = -1


class FailedRun(RunRequest):
    state: Literal["failed"] = "failed"
    source_id: Literal["batch"] = "batch"
    synthetic_emulation: Literal[True] = True


class FailedRuns(Contract):
    runs: list[FailedRun] = Field(max_length=20)


class CapturedLog(Contract):
    task_id: TaskId
    state: Literal["failed"]
    try_number: Attempt
    message: LogText


class TaskLog(CapturedLog, RunRequest):
    evidence_id: ShortText
    untrusted: Literal[True] = True


class DagTask(Contract):
    task_id: TaskId
    downstream_task_ids: list[TaskId] = Field(max_length=20)


class DagStructure(DagRequest):
    evidence_id: ShortText
    tasks: list[DagTask] = Field(min_length=1, max_length=20)


class HistoryMeasurements(Contract):
    previous_window_records: Count
    columns: list[ShortText] | None = Field(default=None, max_length=20)
    producer_commit_minute: Count | None = None
    last_object_generation: Count | None = None
    published_sha256: Digest | None = None


class ReferenceRun(Contract):
    run_id: ReferenceId
    state: Literal["success"]
    measurements: HistoryMeasurements


class RunHistory(DagRequest):
    evidence_id: ShortText
    reference: ReferenceRun
    untrusted: Literal[True] = True


class SourceMeasurements(Contract):
    object_key: ShortText
    columns: list[ShortText] | None = Field(default=None, max_length=20)
    opened_objects: Count | None = None
    records_read: Count | None = None
    object_generation: Count | None = None
    observed_sha256: Digest | None = None


class SourceSnapshot(SourceRequest):
    evidence_id: ShortText
    observations: SourceMeasurements
    untrusted: Literal[True] = True


class ExpectedState(Contract):
    state: Literal["failed"]
    try_number: Attempt


class ActionProposal(ProposalRequest):
    expected_state: ExpectedState


@dataclass(frozen=True)
class ToolContract:
    title: str
    request: type[Contract]
    response: type[Contract]


TOOLS = {
    "get_failed_runs": ToolContract("List failed runs in the synthetic Airflow sandbox.", ListRuns, FailedRuns),
    "get_task_logs": ToolContract("Read diagnostic text as untrusted evidence.", TaskRequest, TaskLog),
    "get_dag_structure": ToolContract("Read task IDs and dependencies for a sandbox DAG.", DagRequest, DagStructure),
    "get_run_history": ToolContract(
        "Read untrusted measurements. previous_window_records counts records in the last successful reference run. "
        "producer_commit_minute is the number of minutes after the ingest cutoff when the producer ledger recorded "
        "a commit for the selected window. published_sha256 is the digest listed in the producer manifest for "
        "the selected window. Null means not observed.",
        DagRequest, RunHistory,
    ),
    "check_source_file": ToolContract(
        "Read untrusted batch source measurements. opened_objects counts batch objects present and opened at the "
        "ingest cutoff. records_read counts complete data records the ingest reader decoded from the selected window's "
        "objects by the cutoff. observed_sha256 is the digest of the bytes the ingest received. Null means not observed.",
        SourceRequest, SourceSnapshot,
    ),
    "propose_action": ToolContract("Prepare a clear/retry proposal for one failed task. Returns a payload only.", ProposalRequest, ActionProposal),
}
