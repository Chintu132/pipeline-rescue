import re
from importlib.resources import files
from typing import Literal

from pydantic import Field, TypeAdapter

from app.tool_contracts import (
    ActionProposal, CapturedLog, Contract, DagRequest, DagStructure, DagTask,
    ExpectedState, FailedRun, FailedRuns, ListRuns, ProposalRequest, ReferenceRun,
    RunHistory, SourceMeasurements, SourceRequest, SourceSnapshot, TaskLog, TaskRequest,
)
from scenarios.selection import case_count, dataset_directory, select_dataset

MAX_RECORDING_BYTES = 128 * 1024
LOG_LIMIT = 4096
_PRIVATE_TEXT = re.compile(
    r"(?i)(\bBearer\s+|\b(?:password|access_token|api_key)\s*=\s*)[^\s,;]+"
)


class AdapterError(Exception):
    """A fixed message that is safe to return to a tool caller."""


class StaleRecovery(AdapterError):
    pass


class UnknownRecovery(AdapterError):
    pass


class RejectedRecovery(AdapterError):
    pass


class RecordedCase(Contract):
    case_id: str
    synthetic_emulation: Literal[True]
    failed_run: FailedRun
    task_log: CapturedLog
    dag_structure: list[DagTask] = Field(min_length=1, max_length=20)
    run_history: ReferenceRun
    source_snapshot: SourceMeasurements

    @property
    def evidence_key(self):
        return f"{self.failed_run.dag_id}:{self.failed_run.run_id}"


def read_scenario_file(filename: str, dataset: str) -> bytes:
    resources = {"evidence.json": ("evidence.json",), "catalog.json": ("fixtures", "catalog.json")}
    if filename not in resources:
        raise AdapterError("Unknown bundled sandbox resource.")
    source = files("scenarios").joinpath(*dataset_directory(dataset), *resources[filename])
    with source.open("rb") as stream:
        contents = stream.read(MAX_RECORDING_BYTES + 1)
    if len(contents) > MAX_RECORDING_BYTES:
        raise AdapterError("The bundled sandbox evidence is too large.")
    return contents


def redact_evidence(text: str, *secrets: str) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return _PRIVATE_TEXT.sub(r"\1[REDACTED]", text)


class ReplayAdapter:
    def __init__(self, dataset=None):
        self.dataset = select_dataset(dataset)
        records = TypeAdapter(list[RecordedCase]).validate_json(read_scenario_file("evidence.json", self.dataset))
        self.cases = {record.failed_run.dag_id: record for record in records}
        if len(records) != case_count(self.dataset) or len(self.cases) != len(records):
            raise AdapterError("Unexpected number of distinct sandbox recordings.")

    def case_for(self, request):
        case = self.cases.get(request.dag_id)
        if case is None:
            raise AdapterError("Unknown sandbox DAG.")
        if hasattr(request, "run_id") and request.run_id != case.failed_run.run_id:
            raise AdapterError("Unknown sandbox run for this DAG.")
        if hasattr(request, "task_id") and request.task_id != case.task_log.task_id:
            raise AdapterError("Unknown sandbox task for this run.")
        return case

    async def get_failed_runs(self, request: ListRuns) -> FailedRuns:
        return FailedRuns(runs=[case.failed_run for case in self.cases.values()][:request.limit])

    async def get_task_logs(self, request: TaskRequest) -> TaskLog:
        case = self.case_for(request)
        log = case.task_log
        return TaskLog(
            **request.model_dump(), state=log.state, try_number=log.try_number,
            message=redact_evidence(log.message)[:LOG_LIMIT], evidence_id=f"{case.evidence_key}:task_log",
        )

    async def get_dag_structure(self, request: DagRequest) -> DagStructure:
        case = self.case_for(request)
        return DagStructure(
            dag_id=request.dag_id, tasks=case.dag_structure,
            evidence_id=f"{case.evidence_key}:dag_structure",
        )

    async def get_run_history(self, request: DagRequest) -> RunHistory:
        case = self.case_for(request)
        return RunHistory(
            dag_id=request.dag_id, reference=case.run_history, evidence_id=f"{case.evidence_key}:history",
        )

    async def check_source_file(self, request: SourceRequest) -> SourceSnapshot:
        case = self.case_for(request)
        return SourceSnapshot(
            **request.model_dump(), observations=case.source_snapshot, evidence_id=f"{case.evidence_key}:source",
        )

    async def propose_action(self, request: ProposalRequest) -> ActionProposal:
        case = self.case_for(request)
        return self.proposal(request, case.task_log.try_number)

    @staticmethod
    def proposal(request: ProposalRequest, attempt: int) -> ActionProposal:
        return ActionProposal(**request.model_dump(), expected_state=ExpectedState(state="failed", try_number=attempt))


class ReplayRecovery(ReplayAdapter):
    async def submit(self, proposal: ActionProposal) -> bool:
        case = self.case_for(proposal)
        if proposal.expected_state.try_number != case.task_log.try_number:
            raise StaleRecovery("The recorded attempt differs from the proposed attempt.")
        return True
