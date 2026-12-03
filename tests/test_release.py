"""Local release contract and explicitly opt-in hosted read-only smoke checks."""
import os
import re
import struct
import subprocess
import sys
import warnings
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest


ROOT = Path(__file__).resolve().parents[1]
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
DOCUMENTS = ("README.md", "docs/demo.md", "docs/deployment.md", "docs/resume-evidence.md")


@pytest.mark.parametrize("filename", DOCUMENTS)
def test_release_document_links_resolve(filename):
    path = ROOT / filename
    source = path.read_text(encoding="utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", source):
        target = urlsplit(link)
        if target.scheme or not target.path:
            continue
        assert (path.parent / target.path).is_file(), f"{filename}: missing {link}"


@pytest.mark.parametrize(("size", "minimum_width"), [("desktop", 1200), ("mobile", 360)])
def test_release_includes_browser_screenshots(size, minimum_width):
    directory = os.environ.get("PIPELINE_RESCUE_RELEASE_SCREENSHOTS")
    if not directory:
        pytest.skip("Set PIPELINE_RESCUE_RELEASE_SCREENSHOTS to check the local release bundle assets.")
    data = (Path(directory) / f"pipeline-rescue-{size}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert data[12:16] == b"IHDR"
    width, height = struct.unpack(">II", data[16:24])
    assert width >= minimum_width and height >= 844
    if size == "mobile":
        assert width <= 430


@pytest.mark.parametrize(("hosted", "docs_status"), [("0", 200), ("1", 404)])
def test_docs_visibility_and_context_contract(hosted, docs_status):
    code = """
from fastapi.testclient import TestClient
from app.main import app
with TestClient(app) as client:
    assert all(client.get(path).status_code == DOCS_STATUS for path in ("/docs", "/redoc", "/openapi.json"))
    assert client.get("/demo/context").status_code == 401
    assert client.post("/sessions").status_code == 204
    response = client.get("/demo/context")
    assert response.status_code == 200
    context = response.json()
    assert set(context) == {"mode", "dataset", "provenance", "allowance"}
    assert context["mode"] == "replay" and context["dataset"] == "v2"
    assert not context["allowance"]["live_available"]
"""
    subprocess.run(
        [sys.executable, "-c", code.replace("DOCS_STATUS", str(docs_status))],
        env={**os.environ, "PIPELINE_RESCUE_HOSTED": hosted, "PIPELINE_RESCUE_ADAPTER": "replay",
             "PIPELINE_RESCUE_DATASET": "v2", "OPENAI_API_KEY": ""},
        cwd=ROOT, timeout=30, check=True,
    )


with warnings.catch_warnings():
    warnings.simplefilter("ignore", pytest.PytestUnknownMarkWarning)
    hosted = pytest.mark.hosted


@hosted
def test_hosted_recorded_release(request):
    if request.config.getoption("-m") != "hosted":
        pytest.skip("Only run -m hosted after an authorized deployment.")
    url = urlsplit(os.environ.get("DEMO_BASE_URL", ""))
    assert url.scheme == "https" and url.hostname and not url.username and not url.password
    assert url.path in ("", "/") and not url.query and not url.fragment

    with httpx.Client(base_url=url.geturl(), timeout=30, trust_env=False) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"app": "ready", "database": "ready"}
        home = client.get("/")
        assert home.status_code == 200 and "Replay mode" in home.text
        assert "content-security-policy" in home.headers
        assert all(client.get(path).status_code == 404 for path in DOCS_PATHS)
        assert client.get("/demo/context").status_code == 401
        session = client.post("/sessions")
        assert session.status_code == 204
        cookie = session.headers["set-cookie"].lower()
        assert all(flag in cookie.split("; ") for flag in ("secure", "httponly", "samesite=strict"))
        response = client.get("/demo/context")
        assert response.status_code == 200
        context = response.json()
        assert context["mode"] == "replay" and context["dataset"] == "v2"
        assert "metrics" not in context and not context["allowance"]["live_available"]
        runs = client.get("/failed-runs")
        assert runs.status_code == 200
        first = runs.json()["runs"][0]
        assert first["synthetic_emulation"]
        record = client.get("/demo/recorded", params={
            "dag_id": first["dag_id"], "run_id": first["run_id"], "task_id": "ingest_batch",
        })
        assert record.status_code == 200 and record.json()["mode"] == "recorded"
        assert record.json()["provenance"]["dataset"] == "v2"
