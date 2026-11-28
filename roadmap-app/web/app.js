const form = document.querySelector("#case-form");
const input = document.querySelector("#case");
const result = document.querySelector("#result");
const status = document.querySelector("#status");
const run = document.querySelector("#run");
const sample = document.querySelector("#sample");
const mode = document.querySelector("#mode");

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
  for (const item of items) list.append(element("li", describe(item)));
  section.append(element("summary", title), list);
  return section;
}

function showRoadmap(data) {
  const content = document.createDocumentFragment();
  content.append(heading());
  if (data.mode === "demo") {
    content.append(element("p", "Sample result. Demo mode displays the same bike shop roadmap for every case.", "notice"));
  }
  content.append(element("p", data.summary));
  for (const item of data.initiatives) {
    const card = element("article", "", "initiative");
    card.append(element("p", item.phase, "phase"), element("h3", item.title), element("p", item.objective));
    const fields = element("dl", "");
    for (const [label, value] of [
      ["Owner", item.owner], ["Budget", item.budget], ["KPI", item.kpi],
      ["Sources", item.source_ids.join(", ") || "None listed"],
    ]) fields.append(element("dt", label), element("dd", value));
    card.append(fields);
    content.append(card);
  }
  content.append(
    details("Evidence and sources", data.sources, s => `${s.id} · ${s.title} — ${s.excerpt}`),
    details("Agent stages and models", data.stages, s => `${s.name} · ${s.model} — ${s.summary}`),
  );
  result.replaceChildren(content);
}

sample.addEventListener("click", () => {
  input.value = "A neighborhood bike shop wants to improve service and reduce operational delays. Repair bookings are handled by phone and workshop progress is tracked on paper. Common spare parts sometimes run out before staff notice. The shop has a small team and a limited budget.";
  input.focus();
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  const businessCase = input.value.trim();
  if (!businessCase) {
    status.textContent = "Enter a business case first.";
    status.dataset.error = "true";
    input.focus();
    return;
  }
  run.disabled = sample.disabled = input.disabled = true;
  result.setAttribute("aria-busy", "true");
  result.replaceChildren(heading(), element("p", "Preparing the roadmap…", "empty"));
  status.textContent = "";
  status.dataset.error = "false";
  try {
    const response = await fetch("/api/roadmaps", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({business_case: businessCase}),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    showRoadmap(data);
    status.textContent = data.mode === "demo" ? "Sample roadmap ready." : "Roadmap ready.";
  } catch (error) {
    result.replaceChildren(heading(), element("p", "No roadmap is available for this request.", "empty"));
    status.dataset.error = "true";
    status.textContent = error.message || "Could not load the roadmap. Try again.";
  } finally {
    result.setAttribute("aria-busy", "false");
    run.disabled = sample.disabled = input.disabled = false;
  }
});

fetch("/api/health")
  .then(response => response.json())
  .then(data => { mode.textContent = data.mode === "live" ? "Live pipeline" : "Demo mode"; })
  .catch(() => { mode.textContent = "API unavailable"; });
