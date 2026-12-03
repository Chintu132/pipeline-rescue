"use strict";

const $ = id => document.getElementById(id);
const state = {context: null, runs: [], selected: null, result: null, generation: 0, busy: false, detailsLoading: false};
const availability = {
  model_not_configured: "Server model key is unavailable",
  demo_model_not_approved: "The configured model is outside the demo allowance",
  demo_budget_not_configured: "Server budget is unavailable",
  demo_budget_unavailable: "Server budget is temporarily unavailable",
  demo_session_cap: "Session allowance exhausted",
  demo_daily_cap: "Daily allowance exhausted",
};
const labels = {
  succeeded: "Succeeded", failed: "Failed", blocked: "Blocked", approved: "Approved", pending: "Pending",
  rejected: "Rejected", simulated: "Simulated retry", submitted: "Submitted to Airflow",
  claimed: "Execution claimed", unknown: "Outcome unknown", stale: "Stale",
};

function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function words(value) {
  return value ? value.replaceAll("_", " ") : "—";
}

function title(value) {
  const text = words(value);
  return text[0].toUpperCase() + text.slice(1);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options, credentials: "same-origin", cache: "no-store",
      headers: options.body ? {"Content-Type": "application/json"} : undefined,
    });
  } catch (_) {
    throw new Error("network_unavailable");
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    const failure = new Error(payload?.detail?.code || "request_failed");
    failure.status = response.status;
    throw failure;
  }
  return response.status === 204 ? null : response.json();
}

function post(path, value) {
  return api(path, {method: "POST", body: JSON.stringify(value || {})});
}

function showNotice(text, error = false) {
  const notice = $("notice");
  notice.hidden = !text;
  notice.classList.toggle("error", error);
  notice.textContent = text;
}

function paintContext() {
  const {mode, dataset, allowance} = state.context;
  $("adapter-label").textContent = mode === "airflow" ? "Airflow sandbox" : "Replay mode";
  $("dataset-label").textContent = "Dataset " + dataset;
  $("model-state").textContent = allowance.live_available ? "Live AI available" : "Recorded fallback";
  const micros = value => "$" + (value / 1e6).toFixed(4);
  $("budget-state").textContent = allowance.live_available
    ? "Reserved today " + micros(allowance.daily.reserved_micros) + " of " + micros(allowance.daily.limit_micros)
      + " · session " + allowance.session.runs + " of " + allowance.session.limit + " runs"
    : availability[allowance.reason] || "Live AI is unavailable";
  controls();
}

function controls() {
  const live = state.context?.allowance?.live_available;
  $("diagnose").textContent = live ? "Run live diagnosis" : "View recorded diagnosis";
  $("diagnose").disabled = state.busy || !state.selected || (live && state.detailsLoading);
  $("show-recorded").disabled = state.busy || !state.selected;
  $("show-recorded").hidden = !live;
}

function paintRuns() {
  const filter = $("filter-runs").value.toLowerCase();
  const rows = state.runs.filter(run => (run.dag_id + " " + run.run_id).includes(filter));
  $("run-count").textContent = state.runs.length;
  $("incident-list").replaceChildren(...rows.map(run => {
    const button = node("button", null, "run-button");
    button.type = "button";
    button.setAttribute("aria-current", String(run.run_id === state.selected?.run_id));
    button.append(node("strong", title(run.dag_id)), node("small", run.run_id));
    button.onclick = () => choose(run, true);
    return button;
  }));
  if (!rows.length) $("incident-list").append(node("p", "No matching failed runs."));
}

function measurements(target, values) {
  target.replaceChildren(...Object.entries(values || {}).flatMap(([key, value]) => [
    node("dt", title(key)), node("dd", value == null ? "Not observed" : Array.isArray(value) ? value.join(", ") : value),
  ]));
}

function paintEvidence(result) {
  $("task-graph").textContent = result.graph.tasks.map(task =>
    task.task_id + (task.downstream_task_ids.length ? " → " + task.downstream_task_ids.join(", ") : ""),
  ).join(" · ");
  $("task-log").textContent = result.log.message;
  measurements($("source-measurements"), result.source.observations);
  measurements($("history-measurements"), result.history.reference.measurements);
}

function paintTrace(steps) {
  const models = steps.filter(step => step.kind === "model");
  const measured = models.filter(step => (step.input_tokens ?? step.usage?.input_tokens) != null);
  const input = measured.reduce((sum, step) => sum + (step.input_tokens ?? step.usage?.input_tokens ?? 0), 0);
  const output = measured.reduce((sum, step) => sum + (step.output_tokens ?? step.usage?.output_tokens ?? 0), 0);
  const spent = measured.reduce((sum, step) => sum + Number(step.estimated_cost_usd ?? step.usage?.estimated_cost_usd ?? 0), 0);
  const time = steps.reduce((sum, step) => sum + (step.elapsed_ms || 0), 0);
  $("run-usage").replaceChildren(...(steps.length ? [
    measured.length ? input + " input / " + output + " output tokens" : "Token usage unavailable",
    (time / 1000).toFixed(2) + " s",
    measured.length ? "$" + spent.toFixed(5) + " estimated" : "Cost unavailable",
    ...(measured.length && measured.length < models.length ? ["Partial usage"] : []),
  ].map(text => node("span", text)) : []));
  $("trace-steps").replaceChildren(...steps.map(step => {
    const item = node("li");
    const type = step.kind === "tool" ? "MCP" : "AI";
    const name = step.tool_name || step.tool || step.model || "Model request";
    item.append(node("span", type, "step-kind"), node("span", name + " · " + (labels[step.status] || title(step.status))),
                node("span", step.elapsed_ms + " ms", "step-time"));
    return item;
  }));
  if (!steps.length) $("trace-steps").append(node("li", "No investigation steps.", "muted"));
}

function paragraph(container, heading, text) {
  if (text) container.append(node("h4", heading), node("p", text));
}

function paintDiagnosis(result) {
  const body = $("diagnosis-content");
  body.replaceChildren();
  $("trace-mode").textContent = result.mode === "recorded" ? "Recorded evaluation trace" : "Live AI diagnosis";
  $("trace-provenance").textContent = result.mode === "recorded" ? result.provenance.label : "Generated for this session";
  if (!result.diagnosis) {
    body.append(node("p", "Diagnosis unavailable for this run.", "muted"));
  } else {
    const diagnosis = result.diagnosis;
    body.append(node("h3", diagnosis.root_cause ? title(diagnosis.root_cause) : "Diagnosis uncertain"));
    paragraph(body, "Explanation", diagnosis.explanation);
    paragraph(body, "Suggested fix", diagnosis.proposed_fix);
    paragraph(body, "Uncertainty", diagnosis.uncertainty);
    if (diagnosis.evidence.length) {
      body.append(node("h4", "Cited evidence"));
      const group = node("div", null, "citations");
      for (const item of diagnosis.evidence) {
        const link = node("a", item.tool_name, "citation");
        link.href = "#evidence-title";
        link.title = item.evidence_id;
        group.append(link);
      }
      body.append(group);
    }
  }
  paintTrace(result.steps || []);
}

function revealDiagnosis() {
  const heading = $("analysis-title");
  heading.focus({preventScroll: true});
  heading.scrollIntoView({block: "start"});
}

function retryDescription(proposal) {
  return "Clear and retry one failed task: " + proposal.task_id + " · expected attempt " + proposal.expected_state.try_number;
}

function paintRecovery(result, record) {
  const target = $("recovery-content");
  target.replaceChildren();
  if (result?.mode === "recorded") {
    $("recovery-state").textContent = "Read-only";
    target.append(node("p", result.proposal_only
      ? "This recorded investigation proposed a single-task retry. The replay does not create a recovery request."
      : "No actionable proposal is attached to this recorded investigation."));
    if (result.proposal_only) target.append(node("p", retryDescription(result.proposal_only)));
    return;
  }
  if (!result?.proposal_id || !record) {
    $("recovery-state").textContent = "No proposal";
    target.append(node("p", "No recovery proposal for this investigation.", "muted"));
    return;
  }
  $("recovery-state").textContent = labels[record.outcome] || title(record.outcome);
  const proposal = record.proposal.payload;
  target.append(node("p", retryDescription(proposal)));
  if (record.outcome === "pending") {
    const actions = node("div", null, "action-buttons");
    const approve = node("button", "Approve retry", "primary");
    approve.onclick = () => decide(result, "approve");
    const reject = node("button", "Reject", "destructive");
    reject.onclick = () => decide(result, "reject");
    actions.append(approve, reject);
    target.append(actions);
  } else if (["submitted", "unknown", "claimed"].includes(record.outcome)) {
    const check = node("button", "Check Airflow result", "secondary");
    check.onclick = () => decide(result, "reconcile");
    target.append(check);
  }
  if (record.audit.length) {
    const audit = node("ol");
    for (const item of record.audit) {
      audit.append(node("li", title(item.event_type) + " · " + new Date(item.created_at).toLocaleTimeString()
        + (item.details.code ? " · " + words(item.details.code) : ""), "audit-item"));
    }
    target.append(audit);
  }
}

function proposalPath(result) {
  return "/incidents/" + result.incident_id + "/proposals/" + result.proposal_id;
}

async function decide(result, verb) {
  const buttons = [...$("recovery-content").querySelectorAll("button")];
  buttons.forEach(button => button.disabled = true);
  try {
    const record = await post(proposalPath(result) + "/" + verb);
    if (state.result === result) paintRecovery(result, record);
  } catch (error) {
    if (state.result === result) {
      if (error.status === 409) {
        try {
          const record = await api(proposalPath(result));
          if (state.result === result) paintRecovery(result, record);
        } catch (_) {}
      }
      showNotice("The recovery decision could not be applied. Check the audit before trying again.", true);
    }
  } finally {
    buttons.forEach(button => button.disabled = false);
  }
}

function selectionQuery(selection) {
  return new URLSearchParams(selection).toString();
}

async function choose(run, scrollToIncident = false) {
  const generation = ++state.generation;
  state.selected = {dag_id: run.dag_id, run_id: run.run_id, task_id: "ingest_batch"};
  state.result = null;
  state.busy = false;
  state.detailsLoading = true;
  controls();
  paintRuns();
  $("incident-case").textContent = "Synthetic incident";
  $("incident-title").textContent = run.dag_id;
  $("incident-meta").textContent = run.run_id + " · ingest_batch";
  $("task-log").textContent = "Loading selected task log…";
  $("task-graph").textContent = "Loading…";
  measurements($("source-measurements"));
  measurements($("history-measurements"));
  $("diagnosis-content").replaceChildren(node("p", "Choose an investigation mode.", "muted"));
  $("trace-mode").textContent = "Awaiting diagnosis";
  $("trace-provenance").textContent = "Selected failed task";
  showNotice("");
  paintTrace([]);
  paintRecovery();
  if (scrollToIncident && window.matchMedia("(max-width: 700px)").matches) {
    $("incident-title").scrollIntoView({block: "start"});
  }
  const selection = state.selected;
  if (!state.context.allowance.live_available) void investigate(true, false);
  try {
    const evidence = await api("/demo/details?" + selectionQuery(selection));
    if (state.generation === generation) paintEvidence(evidence);
  } catch (_) {
    if (state.generation === generation) {
      $("task-log").textContent = "Task log unavailable.";
      $("task-graph").textContent = "Pipeline evidence could not be loaded.";
    }
  } finally {
    if (state.generation === generation) {
      state.detailsLoading = false;
      controls();
    }
  }
}

async function showRecording(selection, generation, message) {
  const recorded = await api("/demo/recorded?" + selectionQuery(selection));
  if (state.generation !== generation) return;
  state.result = recorded;
  paintDiagnosis(recorded);
  paintRecovery(recorded);
  showNotice(message || "Showing the recorded investigation.");
}

async function investigate(forceRecorded = false, reveal = true) {
  if (state.busy || !state.selected) return;
  const {selected, generation} = state;
  const useLive = !forceRecorded && state.context.allowance.live_available;
  if (!useLive && state.result?.mode === "recorded") {
    if (reveal) revealDiagnosis();
    return;
  }
  state.busy = true;
  controls();
  try {
    if (!useLive) {
      await showRecording(selected, generation, availability[state.context.allowance.reason]);
      if (reveal && state.generation === generation) revealDiagnosis();
      return;
    }
    showNotice("Live investigation is running.");
    const incident = await post("/incidents", selected);
    const steps = await api("/incidents/" + incident.incident_id + "/steps");
    if (state.generation !== generation) return;
    const result = {...incident, steps, mode: "live"};
    state.result = result;
    paintDiagnosis(result);
    paintRecovery(result);
    if (result.proposal_id) {
      const record = await api(proposalPath(result));
      if (state.result === result) paintRecovery(result, record);
    }
    if (state.generation === generation) {
      showNotice("Live investigation complete.");
      if (reveal) revealDiagnosis();
    }
  } catch (error) {
    if (state.generation !== generation) return;
    if (useLive && (availability[error.message] || error.message === "network_unavailable"
        || [502, 503, 504].includes(error.status))) {
      try {
        await showRecording(selected, generation, availability[error.message] || "Live AI unavailable. Showing the recording.");
        if (reveal && state.generation === generation) revealDiagnosis();
        return;
      } catch (_) {}
    }
    showNotice(error.message === "recording_unavailable" ? "No recording is available for this run."
      : "This investigation could not be completed.", true);
  } finally {
    if (state.generation === generation) {
      if (useLive) {
        try {
          const context = await api("/demo/context");
          if (state.generation === generation) {
            state.context = context;
            paintContext();
          }
        } catch (_) {}
      }
      if (state.generation === generation) {
        state.busy = false;
        controls();
      }
    }
  }
}

async function boot() {
  try {
    try {
      state.context = await api("/demo/context");
    } catch (error) {
      if (error.status !== 401) throw error;
      await post("/sessions");
      state.context = await api("/demo/context");
    }
    paintContext();
    state.runs = (await api("/failed-runs")).runs;
    paintRuns();
    if (state.runs.length) await choose(state.runs[0]);
  } catch (_) {
    showNotice("The demo could not connect to the synthetic incident service.", true);
  }
}

$("filter-runs").addEventListener("input", paintRuns);
$("diagnose").onclick = () => investigate();
$("show-recorded").onclick = () => investigate(true);
boot();
