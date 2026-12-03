"""Browser tests. Install playwright==1.51.0 and use an installed Chromium browser."""

import os
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from app.main import app
from test_hosted_mode import demo_database, fake_provider  # noqa: F401 imported pytest fixtures


@pytest.fixture
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as engine:
        executable = os.environ.get("PIPELINE_RESCUE_BROWSER")
        browser = engine.chromium.launch(headless=True, executable_path=executable)
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def http_server(demo_database):
    config = uvicorn.Config(app, log_level="warning", lifespan="on")
    server = uvicorn.Server(config)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and time.monotonic() < deadline:
                time.sleep(0.05)
            assert server.started
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            worker.join(timeout=12)


def test_browser_recorded_selection_evidence_timeline_and_recovery_isolation(browser, http_server):
    playwright = pytest.importorskip("playwright.sync_api")
    expect = playwright.expect
    page = browser.new_page(viewport={"width": 1440, "height": 1050})
    external = os.environ.get("PIPELINE_RESCUE_UI_URL")
    page.goto(external or http_server)
    expect(page.get_by_role("heading", name="Pipeline investigation")).to_be_visible()
    expect(page.get_by_text("Replay mode", exact=True)).to_be_visible()
    expect(page.get_by_text("20 / 20", exact=True)).to_be_visible()
    expect(page.get_by_text("7 / 8", exact=True)).to_be_visible()
    page.get_by_role("searchbox", name="Find a failed run").fill("rescue_case_20")
    page.get_by_role("button", name="Rescue case 20", exact=False).click()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=10000)
    expect(page.get_by_text("Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2")).to_be_visible()
    expect(page.get_by_role("heading", name="Upstream partial delivery")).to_be_visible()
    expect(page.get_by_text("58", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Investigation timeline")).to_be_visible()
    expect(page.get_by_text("Read-only", exact=True)).to_be_visible()
    assert page.get_by_role("button", name="Approve retry").count() == 0
    assert page.evaluate("document.cookie").find("pipeline_rescue_session") == -1
    if external and (destination := os.environ.get("PIPELINE_RESCUE_SCREENSHOTS")):
        root = Path(destination)
        root.mkdir(parents=True, exist_ok=True)
        page.get_by_role("searchbox").fill("")
        page.screenshot(path=root / "pipeline-rescue-desktop.png", full_page=True, animations="disabled")
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        mobile.goto(external)
        expect(mobile.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=10000)
        mobile.screenshot(path=root / "pipeline-rescue-mobile.png", full_page=True, animations="disabled")
        mobile.close()
    page.close()


def test_browser_mocked_live_diagnosis_and_human_decisions(browser, http_server, fake_provider):
    expect = pytest.importorskip("playwright.sync_api").expect
    page = browser.new_page(viewport={"width": 1440, "height": 950})
    page.goto(http_server)
    expect(page.get_by_text("Live AI available", exact=True)).to_be_visible()
    page.get_by_role("button", name="Run live diagnosis").click()
    expect(page.get_by_text("Live AI diagnosis", exact=True)).to_be_visible(timeout=15000)
    expect(page.get_by_text("250 input / 50 output tokens")).to_be_visible()
    page.get_by_role("button", name="Approve retry").click()
    expect(page.get_by_text("Simulated retry", exact=True)).to_be_visible()
    page.get_by_role("button", name="Run live diagnosis").click()
    page.get_by_role("button", name="Reject", exact=True).click()
    expect(page.get_by_text("Rejected", exact=True)).to_be_visible()
    expect(page.get_by_text("Recorded fallback", exact=True)).to_be_visible()
    page.get_by_role("button", name="View recorded diagnosis").click()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible()
    assert page.get_by_role("button", name="Approve retry").count() == 0
    page.close()
