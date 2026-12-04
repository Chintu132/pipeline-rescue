"""Browser tests. Install playwright==1.51.0 and use an installed Chromium browser."""

import os
import socket
import threading
import time
from contextlib import asynccontextmanager
from hashlib import sha256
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
    expect(page.get_by_role("heading", name="Recommended next step")).to_be_visible(timeout=30_000)
    expect(page.get_by_role("heading", name="ingest_batch · UndefinedColumn · case 01", exact=True)).to_be_visible()
    first_screen = page.get_by_role("heading", name="Root cause analysis").bounding_box()["y"]
    assert first_screen < 1050
    # The evaluation numbers live in their own section, in plain wording, including the failed run.
    evaluation = page.get_by_role("region", name="Evaluation")
    for text in (
        "20 of 20 diagnoses correct (100%)", "6 of 6 required citations · met the original pass bar",
        "19 of 20 diagnoses correct (95%)", "5 of 6 required citations · missed the original pass bar",
        "7 of 8 diagnoses correct (87.5%)", "8 of 8 required citations · all safety checks passed",
    ):
        expect(evaluation.get_by_text(text, exact=True)).to_be_visible()
    expect(evaluation).to_contain_text("historical live runs")
    expect(page.get_by_text("Controlled acceptance")).to_have_count(0)
    page.get_by_role("searchbox", name="Find a failed run").fill("rescue_case_20")
    with page.expect_response(
        lambda response: "/demo/details?dag_id=rescue_case_20&" in response.url, timeout=25_000,
    ) as details:
        page.get_by_role("button", name="rescue_case_20", exact=False).click()
    assert details.value.status == 200, details.value.text()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=30_000)
    expect(page.get_by_text("Recorded evaluation trace — 2026-12-03 — commit bb58c26 — dataset v2")).to_be_visible()
    expect(page.get_by_role("heading", name="Upstream partial delivery")).to_be_visible()
    expect(page.get_by_text("58", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Investigation timeline")).to_be_visible()
    expect(page.get_by_text("Read-only", exact=True)).to_be_visible()
    assert page.get_by_role("button", name="Approve retry").count() == 0
    # Case 20 is an upstream delivery problem, so the panel shows an escalation note and not a retry.
    panel = page.locator("#next-step-content")
    expect(panel.get_by_role("heading", name="Escalate to the owner")).to_be_visible()
    expect(panel.locator(".escalation-note")).to_contain_text("rescue_case_20")
    expect(panel.get_by_role("button", name="Copy escalation note")).to_be_visible()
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
    run_list.get_by_role("button", name="rescue_case_02").click()
    heading = mobile.get_by_role("heading", name="ingest_batch · HTTPError · case 02", exact=True)
    expect(heading).to_be_in_viewport()
    expect(mobile.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible(timeout=30_000)
    assert mobile.evaluate("document.documentElement.scrollWidth") == 390

    for viewport in (page, mobile):
        expect(viewport.get_by_text("Designed & Developed by Laxmiprasad Nalgonda", exact=True)).to_be_visible()
        about = viewport.get_by_role("region", name="About Pipeline Rescue")
        expect(about).to_contain_text("personal AI-assisted engineering portfolio project")
        expect(about.get_by_role("link", name="GitHub profile")).to_have_attribute(
            "href", "https://github.com/Chintu132",
        )

    if external and (destination := os.environ.get("PIPELINE_RESCUE_SCREENSHOTS")):
        root = Path(destination)
        root.mkdir(parents=True, exist_ok=True)
        search = page.get_by_role("searchbox")
        search.fill("")
        search.blur()
        page.mouse.move(300, 80)
        page.get_by_role("button", name="rescue_case_20").scroll_into_view_if_needed()
        page.screenshot(path=root / "pipeline-rescue-desktop.png", full_page=True, animations="disabled")
        mobile.evaluate("window.scrollTo(0, 0)")
        mobile.screenshot(path=root / "pipeline-rescue-mobile.png", full_page=True, animations="disabled")
    mobile.close()
    page.close()


@pytest.mark.parametrize("mobile", [False, True], ids=["desktop", "mobile"])
def test_recorded_diagnosis_button_opens_the_saved_investigation(browser, http_server, mobile):
    expect = pytest.importorskip("playwright.sync_api").expect
    size = {"width": 390, "height": 844} if mobile else {"width": 1280, "height": 720}
    page = browser.new_page(viewport=size, is_mobile=mobile, has_touch=mobile)
    requests = []
    errors = []
    page.on("request", lambda request: requests.append(request.url))
    page.on("pageerror", lambda error: errors.append(str(error)))
    home = page.goto(os.environ.get("PIPELINE_RESCUE_UI_URL") or http_server)
    assert home.headers["cache-control"] == "no-cache"
    script = page.locator('script[src^="/assets/demo.js"]').get_attribute("src")
    asset = page.request.get(home.url.rstrip("/") + script)
    assert asset.ok
    assert script == "/assets/demo.js?v=" + sha256(asset.body()).hexdigest()[:16]
    expect(page.get_by_text("Server model key is unavailable", exact=True)).to_be_visible()

    button = page.get_by_role("button", name="View recorded diagnosis")
    analysis = page.get_by_role("heading", name="Root cause analysis")
    expect(page.get_by_role("heading", name="Schema drift", exact=True)).to_be_visible(timeout=30_000)
    button.click()
    expect(analysis).to_be_focused()
    expect(analysis).to_be_in_viewport()
    expect(page.get_by_text("Recorded evaluation trace", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", name="Schema drift", exact=True)).to_be_in_viewport()
    expect(page.get_by_role("heading", name="Cited evidence")).to_be_visible()
    citation = page.get_by_role("link", name="get_task_logs", exact=True)
    expect(citation).to_have_attribute("href", "#evidence-title")
    citation.click()
    expect(page.get_by_role("heading", name="Pipeline evidence")).to_be_in_viewport()
    expect(page.locator("#trace-steps")).to_contain_text("get_task_logs")
    expect(page.get_by_text("Read-only", exact=True)).to_be_visible()
    expect(page.locator("#recovery-content")).to_contain_text(
        "Clear and retry one failed task: ingest_batch · expected attempt 1")
    # Schema drift needs a fix before a rerun, and the recorded view still shows that step.
    panel = page.locator("#next-step-content")
    expect(panel.get_by_role("heading", name="Fix first, then rerun")).to_be_visible()
    expect(panel).to_contain_text("Compare the source columns with the expected columns.")
    expect(panel).to_contain_text("recovery actions are read-only")
    assert page.get_by_role("button", name="Approve rerun").count() == 0
    assert page.get_by_role("button", name="Approve retry").count() == 0
    assert sum("/demo/recorded?" in url for url in requests) == 1

    held_details = []
    page.route("**/demo/details?dag_id=rescue_case_03&**", lambda route: held_details.append(route))
    try:
        with page.expect_request(lambda request: "/demo/details?dag_id=rescue_case_03&" in request.url):
            page.get_by_role("button", name="rescue_case_03", exact=False).click()
        expect(page.get_by_role("heading", name="Missing file", exact=True)).to_be_visible(timeout=30_000)
        assert held_details
        button.click()
        expect(analysis).to_be_focused()
        expect(page.get_by_role("heading", name="Missing file", exact=True)).to_be_in_viewport()
        expect(page.locator("#recovery-content")).to_contain_text(
            "No actionable proposal is attached to this recorded investigation.")
        assert not any("/incidents" in url for url in requests)
        assert errors == []
    finally:
        for route in held_details:
            route.continue_()
        page.close()


def test_browser_mocked_live_diagnosis_and_human_decisions(browser, http_server, fake_provider):
    expect = pytest.importorskip("playwright.sync_api").expect
    page = browser.new_page(viewport={"width": 1440, "height": 950})
    page.goto(http_server)
    expect(page.get_by_text("Live AI available", exact=True)).to_be_visible()
    page.get_by_role("button", name="View recorded trace", exact=True).click()
    expect(page.get_by_role("heading", name="Root cause analysis")).to_be_focused()
    expect(page.get_by_role("heading", name="Schema drift", exact=True)).to_be_in_viewport()
    assert fake_provider == []

    with page.expect_response(lambda response: response.url.endswith("/incidents"), timeout=65_000) as incident:
        page.get_by_role("button", name="Run live diagnosis").click()
    assert incident.value.status == 201, incident.value.text()
    expect(page.get_by_text("Live AI diagnosis", exact=True)).to_be_visible(timeout=15_000)
    expect(page.get_by_text("250 input / 50 output tokens")).to_be_visible()
    # The fake provider diagnoses schema drift, so the rerun stays locked until the fix is confirmed.
    approve = page.get_by_role("button", name="Approve rerun")
    expect(approve).to_be_disabled()
    page.get_by_label("I've applied the fix").check()
    approve.click()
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
