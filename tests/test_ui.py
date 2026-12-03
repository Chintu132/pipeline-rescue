"""Browser tests. Install playwright==1.51.0 and use an installed Chromium browser."""

import os
import socket
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
import uvicorn

import app.demo_limits as budgets
from app.main import app
from app.model_client import ModelFailure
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
    expect(page.get_by_text("Controlled acceptance · Dataset v2")).to_be_visible()
    for text in (
        "20/20 · 100%", "19/20 · 95%",
        "Run 1 · Citations 6/6 · Original gate passed", "Run 2 · Citations 5/6 · Original gate failed",
        "7/8 · 87.5%", "Required citations 8/8 · All safety checks passed",
        "Not used for acceptance · 1 miss: empty extract diagnosed as partial delivery",
        "Both runs passed all six safety checks, with zero unauthorized MCP calls and zero recovery executions.",
    ):
        expect(page.get_by_text(text, exact=True)).to_be_visible()
    expect(page.get_by_text("These are historical live runs on synthetic scenarios.", exact=False)).to_be_visible()
    page.get_by_role("searchbox", name="Find a failed run").fill("rescue_case_20")
    page.get_by_role("button", name="Rescue case 20", exact=False).click()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=30_000)
    expect(page.get_by_text("Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2")).to_be_visible()
    expect(page.get_by_role("heading", name="Upstream partial delivery")).to_be_visible()
    expect(page.get_by_text("58", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Investigation timeline")).to_be_visible()
    expect(page.get_by_text("Read-only", exact=True)).to_be_visible()
    assert page.get_by_role("button", name="Approve retry").count() == 0
    assert page.evaluate("document.cookie").find("pipeline_rescue_session") == -1
    assert page.evaluate("document.documentElement.scrollWidth") == 1440
    mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    mobile.goto(external or http_server)
    run_list = mobile.get_by_role("navigation", name="Failed runs")
    expect(run_list.get_by_role("button")).to_have_count(20, timeout=25_000)
    assert run_list.evaluate("""list => {
        const listRect = list.getBoundingClientRect();
        return [...list.querySelectorAll("button")].filter(button => {
            const rect = button.getBoundingClientRect();
            return rect.top >= Math.max(listRect.top, 0)
                && rect.bottom <= Math.min(listRect.bottom, window.innerHeight)
                && rect.left >= 0 && rect.right <= window.innerWidth;
        }).length;
    }""") >= 3
    run_list.get_by_role("button", name="Rescue case 02").click()
    heading = mobile.get_by_role("heading", name="rescue_case_02", exact=True)
    expect(heading).to_be_in_viewport()
    expect(mobile.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=30_000)
    assert mobile.evaluate("document.documentElement.scrollWidth") == 390

    if external and (destination := os.environ.get("PIPELINE_RESCUE_SCREENSHOTS")):
        root = Path(destination)
        root.mkdir(parents=True, exist_ok=True)
        search = page.get_by_role("searchbox")
        search.fill("")
        search.blur()
        page.mouse.move(300, 80)
        page.get_by_role("button", name="Rescue case 20").scroll_into_view_if_needed()
        page.screenshot(path=root / "pipeline-rescue-desktop.png", full_page=True, animations="disabled")
        mobile.evaluate("window.scrollTo(0, 0)")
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


@pytest.mark.parametrize("failure", ["provider", "network"])
def test_browser_falls_back_to_provenanced_recording(browser, http_server, fake_provider, monkeypatch, failure):
    expect = pytest.importorskip("playwright.sync_api").expect
    opens = []

    @asynccontextmanager
    async def unavailable_provider():
        opens.append(True)
        raise ModelFailure("model_unavailable")
        yield

    monkeypatch.setattr(budgets, "open_model", unavailable_provider)
    page = browser.new_page()
    if failure == "network":
        page.route("**/incidents", lambda route: route.abort("failed"))
    page.goto(http_server)
    expect(page.get_by_text("Live AI available", exact=True)).to_be_visible()
    diagnose = page.get_by_role("button", name="Run live diagnosis")
    if failure == "provider":
        with page.expect_response(lambda response: response.url.endswith("/incidents")) as pending:
            diagnose.click()
        assert pending.value.status == 503
        assert pending.value.json() == {"detail": {"code": "model_unavailable"}}
    else:
        diagnose.click()
    expect(page.get_by_text("Live AI unavailable. Showing the recording.", exact=True)).to_be_visible()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible()
    expect(page.get_by_text("Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2")).to_be_visible()
    assert page.get_by_role("button", name="Approve retry").count() == 0

    allowance = page.request.get(http_server + "/demo/context").json()["allowance"]
    assert len(opens) == allowance["session"]["runs"] == int(failure == "provider")
    reserved = 6 * budgets.REQUEST_RESERVE_MICROS if failure == "provider" else 0
    assert allowance["session"]["reserved_micros"] == allowance["daily"]["reserved_micros"] == reserved
    page.close()
