const form = document.querySelector("#case-form");
const input = document.querySelector("#case");
const result = document.querySelector("#result");
const feedback = document.querySelector("#status");
const run = document.querySelector("#run");
const sample = document.querySelector("#sample");
const mode = document.querySelector("#mode");
const analysis = document.querySelector("#analysis-content");

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function heading() {
  const title = element("h2", "Roadmap");
  title.id = "result-title";
  return title;
}

function details(title, items, describe) {
  const section = element("details", "");
  const list = element("ul", "");
  if (!items.length) list.append(element("li", "No information returned."));
  for (const item of items) list.append(element("li", describe(item)));
  section.append(element("summary", title), list);
  return section;
}

function showRoadmap(data) {
  const content = element("div", "", "reveal");
  content.append(heading());
  if (data.mode === "demo") {
    content.append(element("p", "Sample result. Demo mode displays the same bike shop roadmap for every case.", "notice"));
  }
  content.append(element("p", data.summary, "overview"));
  const metrics = element("div", "", "metrics");
  for (const [count, label] of [
    [data.initiatives.length, "Initiatives"],
    [new Set(data.initiatives.map(item => item.phase)).size, "Phases"],
    [data.sources.length, "Sources"],
  ]) {
    const metric = element("div", "", "metric");
    metric.append(element("strong", String(count)), label);
    metrics.append(metric);
  }
  content.append(metrics, element("h3", "Implementation flow"));
  if (data.initiatives.length) {
    content.append(element("p", "Select an initiative to view its objective, delivery details, and cited evidence.", "overview flow-help"));
    const steps = element("ol", "", "flowchart");
    const detail = element("section", "", "step-detail");
    detail.id = "initiative-details";
    detail.setAttribute("aria-label", "Selected initiative details");
    detail.setAttribute("aria-live", "polite");
    const sources = new Map(data.sources.map(source => [source.id, source]));
    const buttons = [];

    function selectInitiative(index) {
      const item = data.initiatives[index];
      buttons.forEach((button, position) => button.setAttribute("aria-pressed", String(position === index)));
      const body = element("div", "", "reveal");
      body.append(element("p", item.phase, "phase"), element("h3", item.title), element("p", item.objective, "overview"));
      const fields = element("dl", "", "delivery");
      for (const [label, value] of [["Owner", item.owner], ["Budget", item.budget], ["Success measure", item.kpi]]) {
        const field = element("div", "");
        field.append(element("dt", label), element("dd", value));
        fields.append(field);
      }
      body.append(fields);
      if (item.source_ids.length) {
        body.append(details("Cited evidence", item.source_ids, id => {
          const source = sources.get(id);
          return source ? source.title + " — " + source.excerpt : id + " — excerpt unavailable";
        }));
      }
      detail.replaceChildren(body);
    }

    let currentPhase;
    let laneSteps;
    let laneCount = 0;
    data.initiatives.forEach((item, index) => {
      if (!laneSteps || item.phase !== currentPhase) {
        currentPhase = item.phase;
        const lane = element("li", "", "phase-lane");
        lane.dataset.palette = String(laneCount % 4);
        laneCount += 1;
        laneSteps = element("ol", "", "lane-steps");
        lane.append(element("h4", currentPhase, "lane-title"), laneSteps);
        steps.append(lane);
      }
      const step = element("li", "", "lane-node");
      const button = element("button", "", "flow-step");
      button.type = "button";
      button.setAttribute("aria-controls", detail.id);
      button.append(
        element("span", String(index + 1).padStart(2, "0"), "step-number"),
        element("strong", item.title),
      );
      button.addEventListener("click", () => selectInitiative(index));
      buttons.push(button);
      step.append(button);
      laneSteps.append(step);
    });
    content.append(steps, detail);
    selectInitiative(0);
  } else {
    content.append(element("p", "No initiatives returned.", "overview"));
  }
  const insights = document.createDocumentFragment();
  if (data.initiatives.length) {
    const coverage = element("details", "");
    coverage.append(element("summary", "Evidence coverage by initiative"));
    const chart = element("div", "", "chart");
    const knownSources = new Set(data.sources.map(source => source.id));
    for (const item of data.initiatives) {
      const count = new Set(item.source_ids.filter(id => knownSources.has(id))).size;
      const row = element("div", "", "chart-row");
      const bar = element("meter", "");
      bar.max = Math.max(1, knownSources.size);
      bar.value = count;
      bar.setAttribute("aria-label", item.title + " cited sources");
      row.append(element("span", item.title), bar, element("span", String(count)));
      chart.append(row);
    }
    coverage.append(chart);
    coverage.open = true;
    insights.append(coverage);
  }
  insights.append(
    details("Evidence and sources", data.sources, s => `${s.id} · ${s.title} — ${s.excerpt}`),
    details("Agent stages and models", data.stages, s => `${s.name} · ${s.model} — ${s.summary}`),
  );
  const comparison = element("details", "");
  comparison.append(element("summary", "Model comparison"));
  if (data.mode === "demo") {
    comparison.append(element("p", "Illustrative routing options. No models ran in this demo.", "overview"));
    const options = element("dl", "");
    for (const [model, role] of [
      ["Gemini Flash", "Example option for extraction and planning."],
      ["Gemini Pro", "Example option for complex analysis and roadmap synthesis."],
      ["Local Llama", "Example option for repetitive tasks or local fallback."],
    ]) options.append(element("dt", model), element("dd", role));
    comparison.append(options);
  } else if (data.stages.length) {
    comparison.append(element("p", "Reported stages per model for this run.", "overview"));
    const counts = new Map();
    for (const {model} of data.stages) counts.set(model, (counts.get(model) ?? 0) + 1);
    const chart = element("div", "", "chart");
    for (const [model, count] of counts) {
      const row = element("div", "", "chart-row");
      const bar = element("meter", "");
      bar.max = data.stages.length;
      bar.value = count;
      bar.setAttribute("aria-label", model);
      row.append(element("span", model), bar, element("span", String(count)));
      chart.append(row);
    }
    comparison.append(chart);
  } else {
    comparison.append(element("p", "The pipeline returned no model usage data.", "overview"));
  }
  comparison.open = true;
  insights.append(comparison);
  analysis.replaceChildren(insights);
  result.replaceChildren(content);
}

sample.addEventListener("click", () => {
  input.value = "A neighborhood bike shop wants to improve service and reduce operational delays. Repair bookings are handled by phone and workshop progress is tracked on paper. Common spare parts sometimes run out before staff notice. The shop has a small team and a limited budget.";
  feedback.dataset.error = "false";
  feedback.textContent = "Bike shop sample loaded. Generate the roadmap to see the result.";
  input.classList.remove("sample-loaded");
  void input.offsetWidth;
  input.classList.add("sample-loaded");
  input.focus();
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  const businessCase = input.value.trim();
  if (!businessCase) {
    feedback.textContent = "Enter a business case first.";
    feedback.dataset.error = "true";
    input.focus();
    return;
  }
  run.disabled = sample.disabled = input.disabled = true;
  result.setAttribute("aria-busy", "true");
  analysis.replaceChildren(element("p", "Analysis will appear when the roadmap is ready.", "overview"));
  result.replaceChildren(heading(), element("p", "Preparing the roadmap…", "empty loading"));
  feedback.textContent = "";
  feedback.dataset.error = "false";
  try {
    const response = await fetch("/api/roadmaps", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({business_case: businessCase}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    showRoadmap(data);
    result.scrollIntoView({block: "start"});
    feedback.textContent = data.mode === "demo" ? "Sample roadmap ready." : "Roadmap ready.";
  } catch (error) {
    result.replaceChildren(heading(), element("p", "No roadmap is available for this request.", "empty"));
    feedback.dataset.error = "true";
    analysis.replaceChildren(element("p", "No analysis is available for this request.", "overview"));
    feedback.textContent = error.message || "Could not load the roadmap. Try again.";
  } finally {
    result.setAttribute("aria-busy", "false");
    run.disabled = sample.disabled = input.disabled = false;
  }
});

fetch("/api/health")
  .then(response => response.json())
  .then(data => { mode.textContent = data.mode === "live" ? "Live pipeline" : "Demo mode"; })
  .catch(() => { mode.textContent = "API unavailable"; });
