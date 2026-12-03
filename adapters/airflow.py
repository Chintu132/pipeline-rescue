import asyncio
import json
import os

import httpx

from adapters.replay import (
    LOG_LIMIT, AdapterError, RejectedRecovery, ReplayAdapter, StaleRecovery, UnknownRecovery, read_scenario_file,
    redact_evidence,
)
from app.tool_contracts import (
    ActionProposal, DagRequest, DagStructure, DagTask, FailedRuns, HistoryMeasurements, ListRuns,
    ProposalRequest, ReferenceRun, RunHistory, SourceMeasurements, SourceRequest, SourceSnapshot,
    TaskLog, TaskRequest,
)

AIRFLOW_VERSION = "3.3.2"
MAX_RESPONSE_BYTES = 256 * 1024
TOKEN_PATH = "/auth/token"


class AirflowResponseError(AdapterError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class AirflowAdapter(ReplayAdapter):
    """Read only the disposable sandbox through the pinned Airflow API."""

    def __init__(self, dataset=None):
        super().__init__(dataset)
        self._password = os.environ.get("AIRFLOW_SANDBOX_PASSWORD", "")
        try:
            port = int(os.environ.get("AIRFLOW_PORT", "8080"))
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            raise AdapterError("Invalid local Airflow port.") from None
        self._client = httpx.AsyncClient(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, follow_redirects=False,
            timeout=httpx.Timeout(5, connect=2), headers={"Accept-Encoding": "identity"},
        )
        self._token = ""
        self._auth_lock = asyncio.Lock()
        self._source_fixtures = json.loads(read_scenario_file("catalog.json", self.dataset))

    async def close(self):
        await self._client.aclose()

    async def _read_json(self, method, path, **kwargs):
        try:
            async with self._client.stream(method, path, **kwargs) as response:
                if response.status_code == 404:
                    raise AirflowResponseError(404, "The sandbox resource is unavailable in Airflow.")
                if response.status_code in {401, 403}:
                    raise AirflowResponseError(response.status_code, "Airflow denied the sandbox request.")
                if not response.is_success:
                    raise AirflowResponseError(response.status_code, "Airflow returned an unexpected response.")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise AdapterError("Airflow returned an unsupported response encoding.")
                body = bytearray()
                async for chunk in response.aiter_raw(chunk_size=16_384):
                    if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise AdapterError("Airflow response exceeded the evidence limit.")
                    body.extend(chunk)
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError
            return payload
        except httpx.TransportError:
            raise AdapterError("Could not reach the local Airflow API within its connection limits.") from None
        except ValueError:
            raise AdapterError("Airflow returned invalid evidence.") from None

    async def _get(self, path, **params):
        if not self._token:
            async with self._auth_lock:
                if not self._token:
                    await self._authenticate()
        return await self._read_json(
            "GET", f"/api/v2{path}", params=params, headers={"Authorization": f"Bearer {self._token}"},
        )

    async def _authenticate(self):
        if not self._password:
            raise AdapterError("Set the server-side Airflow sandbox password.")
        payload = await self._read_json("POST", TOKEN_PATH, json={"username": "sandbox", "password": self._password})
        token = payload.get("access_token")
        if not isinstance(token, str) or not token or len(token) > 8192:
            raise AdapterError("Airflow returned invalid authentication data.")
        version = await self._read_json("GET", "/api/v2/version", headers={"Authorization": f"Bearer {token}"})
        if version.get("version") != AIRFLOW_VERSION:
            raise AdapterError("Airflow version does not match the sandbox pin.")
        self._token = token

    async def _event(self, task_path, attempt, prefix):
        content = (await self._get(f"{task_path}/logs/{attempt}", full_content="true"))["content"]
        lines = content.splitlines() if isinstance(content, str) else content
        for line in lines:
            if isinstance(line, str):
                try:
                    line = json.loads(line)
                except ValueError:
                    pass
            event = line.get("event", "") if isinstance(line, dict) else line
            if isinstance(event, str) and event.startswith(prefix):
                return redact_evidence(event.removeprefix(prefix).strip(), self._password, self._token)
        raise AdapterError("The sandbox task log does not contain the expected evidence.")

    async def _failed_task(self, request):
        self.case_for(request)
        path = f"/dags/{request.dag_id}/dagRuns/{request.run_id}/taskInstances/{request.task_id}"
        item = await self._get(path)
        if item["state"] != "failed" or item["map_index"] != -1:
            raise AdapterError("The sandbox task is not a single failed task instance.")
        return path, item["try_number"]

    async def get_failed_runs(self, request: ListRuns) -> FailedRuns:
        payload = await self._get("/dags/~/dagRuns", limit=100, state="failed", run_id_pattern="pr02_trial_%")
        if payload["total_entries"] > 100:
            raise AdapterError("The sandbox run list exceeded its evidence limit.")
        failures = {(item["dag_id"], item["dag_run_id"]) for item in payload["dag_runs"] if item["state"] == "failed"}
        runs = [case.failed_run for dag, case in self.cases.items() if (dag, case.failed_run.run_id) in failures]
        return FailedRuns(runs=runs[:request.limit])

    async def get_task_logs(self, request: TaskRequest) -> TaskLog:
        case = self.case_for(request)
        path, attempt = await self._failed_task(request)
        message = await self._event(path, attempt, "PR02_DIAGNOSTIC ")
        return TaskLog(
            **request.model_dump(), state="failed", try_number=attempt, message=message[:LOG_LIMIT],
            evidence_id=f"{case.evidence_key}:task_log",
        )

    async def get_dag_structure(self, request: DagRequest) -> DagStructure:
        case = self.case_for(request)
        payload = await self._get(f"/dags/{request.dag_id}/tasks")
        tasks = [
            DagTask(task_id=item["task_id"], downstream_task_ids=sorted(item["downstream_task_ids"]))
            for item in sorted(payload["tasks"], key=lambda item: item["task_id"])
        ]
        if tasks != case.dag_structure:
            raise AdapterError("The current DAG differs from the approved sandbox structure.")
        return DagStructure(dag_id=request.dag_id, tasks=tasks, evidence_id=f"{case.evidence_key}:dag_structure")

    async def get_run_history(self, request: DagRequest) -> RunHistory:
        case = self.case_for(request)
        run = case.run_history.run_id
        path = f"/dags/{request.dag_id}/dagRuns/{run}"
        prior = await self._get(path)
        task_path = f"{path}/taskInstances/{case.task_log.task_id}"
        task = await self._get(task_path)
        if prior["state"] != "success" or task["state"] != "success":
            raise AdapterError("The sandbox reference run did not succeed.")
        measurements = HistoryMeasurements.model_validate_json(
            await self._event(task_path, task["try_number"], "PR02_BASELINE ")
        )
        return RunHistory(
            dag_id=request.dag_id, evidence_id=f"{case.evidence_key}:history",
            reference=ReferenceRun(run_id=run, state="success", measurements=measurements),
        )

    async def check_source_file(self, request: SourceRequest) -> SourceSnapshot:
        case = self.case_for(request)
        await self._require_failed_run(request)
        snapshot = SourceMeasurements.model_validate(self._source_fixtures[case.case_id]["source"])
        return SourceSnapshot(
            **request.model_dump(), observations=snapshot, evidence_id=f"{case.evidence_key}:source",
        )

    async def _require_failed_run(self, request):
        item = await self._get(f"/dags/{request.dag_id}/dagRuns/{request.run_id}")
        if item["state"] != "failed":
            raise AdapterError("The sandbox run is no longer failed.")

    async def propose_action(self, request: ProposalRequest) -> ActionProposal:
        self.case_for(request)
        await self._require_failed_run(request)
        _, attempt = await self._failed_task(request)
        return self.proposal(request, attempt)


class AirflowRecovery(AirflowAdapter):
    """Approval-only executor for a disposable run. MCP uses AirflowAdapter."""

    @staticmethod
    def matches_instance(item, proposal):
        return (
            item.get("dag_id"), item.get("dag_run_id"), item.get("task_id"), item.get("map_index"),
        ) == (proposal.dag_id, proposal.run_id, proposal.task_id, -1)

    async def _disposable_run(self, proposal: ActionProposal):
        self.case_for(proposal)
        path = f"/dags/{proposal.dag_id}/dagRuns/{proposal.run_id}"
        run = await self._get(path)
        conf = run.get("conf")
        if not isinstance(conf, dict) or conf.get("purpose") != "pr05_recovery" or conf.get("sample") != "trial":
            raise StaleRecovery("Only a disposable recovery run can be cleared.")
        return path, run

    async def _read_instance(self, path, proposal):
        item = await self._get(f"{path}/taskInstances/{proposal.task_id}")
        if not self.matches_instance(item, proposal) or type(item.get("try_number")) is not int:
            raise StaleRecovery("The response does not match the approved task instance.")
        return item

    async def submit(self, proposal: ActionProposal) -> bool:
        path, run = await self._disposable_run(proposal)
        if run.get("state") != "failed":
            raise StaleRecovery("The DAG run is no longer failed.")
        item = await self._read_instance(path, proposal)
        expected = proposal.expected_state
        if item.get("state") != expected.state or item["try_number"] != expected.try_number:
            raise StaleRecovery("The task state or attempt changed before the retry.")

        body = {
            "dag_run_id": proposal.run_id,
            "task_ids": [[proposal.task_id, -1]],
            "dry_run": False,
            "only_failed": True,
            "only_running": False,
            "reset_dag_runs": True,
            "include_upstream": False,
            "include_downstream": False,
            "include_past": False,
            "include_future": False,
            "run_on_latest_version": False,
            "prevent_running_task": True,
        }
        try:
            result = await self._read_json(
                "POST", f"/api/v2/dags/{proposal.dag_id}/clearTaskInstances",
                json=body, headers={"Authorization": f"Bearer {self._token}"},
            )
        except AirflowResponseError as exc:
            if exc.status_code in {404, 409}:
                raise StaleRecovery("Airflow no longer has the matching failed task.") from None
            if exc.status_code in {400, 401, 403, 422}:
                raise RejectedRecovery("Airflow rejected the single-task clear request.") from None
            raise UnknownRecovery("Airflow did not confirm the clear request.") from None
        except AdapterError:
            raise UnknownRecovery("Airflow did not confirm the clear request.") from None
        instances = result.get("task_instances")
        if instances == [] and result.get("total_entries") == 0:
            raise StaleRecovery("Airflow found no matching failed task to clear.")
        if (
            not isinstance(instances, list) or len(instances) != 1
            or result.get("total_entries") != 1 or not isinstance(instances[0], dict)
            or not self.matches_instance(instances[0], proposal)
        ):
            raise UnknownRecovery("Airflow returned an unexpected clear result.")
        return False

    async def observe(self, proposal: ActionProposal) -> tuple[str | None, int]:
        path, _ = await self._disposable_run(proposal)
        item = await self._read_instance(path, proposal)
        return item.get("state"), item["try_number"]
