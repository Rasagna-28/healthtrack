/* HealthTrack front-end. Plain JavaScript, no build step, no dependencies. */
"use strict";

const MAX_DESCRIPTION = 500;
const REQUEST_TIMEOUT_MS = 8000;
const PATIENT_ID_RE = /^[A-Za-z0-9_.-]{1,64}$/;
const SVG_NS = "http://www.w3.org/2000/svg";

const $ = (id) => document.getElementById(id);
const els = {
  patientForm: $("patient-form"), patientId: $("patient-id"), patientError: $("patient-error"),
  form: $("symptom-form"), description: $("description"), descriptionError: $("description-error"),
  count: $("description-count"), scale: $("severity-scale"), severityError: $("severity-error"),
  saveBtn: $("save-btn"), formStatus: $("form-status"),
  sort: $("sort-order"), tableStatus: $("table-status"), table: $("log-table"),
  body: $("log-body"), chart: $("chart"),
};

let currentPatient = "";

/* ---------- helpers ---------- */

// Severity 1 -> green (hue 150), severity 10 -> red (hue 5).
function severityColors(severity) {
  const hue = Math.round(150 - ((severity - 1) * 145) / 9);
  return {
    "--tint": `hsl(${hue} 65% 88%)`,
    "--tint-ink": `hsl(${hue} 70% 20%)`,
    "--solid": `hsl(${hue} 60% 34%)`,
  };
}

function applyColors(el, severity) {
  for (const [name, value] of Object.entries(severityColors(severity))) {
    el.style.setProperty(name, value);
  }
}

function formatWhen(iso) {
  return new Date(iso).toLocaleString(undefined, {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

function setStatus(el, message, kind = "") {
  el.textContent = message;
  el.className = "status" + (kind ? " " + kind : "");
}

function showFieldError(input, errorEl, message) {
  errorEl.textContent = message;
  errorEl.hidden = !message;
  if (input) input.classList.toggle("invalid", Boolean(message));
}

function clearFormErrors() {
  showFieldError(els.description, els.descriptionError, "");
  showFieldError(null, els.severityError, "");
  setStatus(els.formStatus, "");
}

/* ---------- API calls ---------- */

class ApiError extends Error {
  constructor(message, fieldErrors = {}) {
    super(message);
    this.fieldErrors = fieldErrors;
  }
}

// fetch wrapper: adds a timeout and turns every failure into a readable ApiError.
async function api(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  let response;
  try {
    response = await fetch(path, { ...options, signal: controller.signal });
  } catch (err) {
    const reason = err.name === "AbortError" ? "The server took too long to respond." : "Could not reach the server.";
    throw new ApiError(`${reason} Check your connection and try again.`);
  } finally {
    clearTimeout(timer);
  }

  let data = null;
  try { data = await response.json(); } catch (_) { /* non-JSON body */ }

  if (!response.ok) {
    if (response.status === 422 && data && data.errors) {
      throw new ApiError("Some fields need attention.", data.errors);
    }
    throw new ApiError("Something went wrong on the server. Please try again in a moment.");
  }
  return data;
}

/* ---------- rendering ---------- */

function renderTable(logs) {
  els.body.replaceChildren();
  if (logs.length === 0) {
    els.table.hidden = true;
    setStatus(els.tableStatus, `No symptoms logged yet for ${currentPatient}. Add the first one on the left.`);
    return;
  }
  setStatus(els.tableStatus, `${logs.length} ${logs.length === 1 ? "entry" : "entries"} for ${currentPatient}.`);
  for (const log of logs) {
    const row = document.createElement("tr");

    const when = document.createElement("td");
    when.className = "when";
    when.textContent = formatWhen(log.timestamp);

    const what = document.createElement("td");
    what.className = "what";
    what.textContent = log.description; // textContent, never innerHTML: prevents XSS

    const sev = document.createElement("td");
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = log.severity;
    applyColors(chip, log.severity);
    sev.append(chip);

    row.append(when, what, sev);
    els.body.append(row);
  }
  els.table.hidden = false;
}

function svgEl(name, attrs = {}) {
  const node = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}

function renderChart(logs) {
  els.chart.replaceChildren();
  if (logs.length === 0) {
    const p = document.createElement("p");
    p.className = "chart-empty";
    p.textContent = "Your severity trend will appear here once you log a symptom.";
    els.chart.append(p);
    return;
  }

  // The chart always runs oldest -> newest, whatever order the table uses.
  const points = [...logs].sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp));

  const W = 640, H = 260, left = 38, right = 16, top = 14, bottom = 34;
  const plotW = W - left - right, plotH = H - top - bottom;
  const times = points.map((p) => new Date(p.timestamp).getTime());
  const tMin = times[0], tMax = times[times.length - 1];
  const x = (t) => (tMax === tMin ? left + plotW / 2 : left + ((t - tMin) / (tMax - tMin)) * plotW);
  const y = (s) => top + plotH - ((s - 1) / 9) * plotH; // severity 1..10

  const svg = svgEl("svg", {
    viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Line chart of symptom severity over time, ${points.length} points`,
  });

  for (let s = 1; s <= 10; s += 1) {
    if (s === 1 || s === 5 || s === 10 || s % 2 === 0) {
      svg.append(svgEl("line", { class: "grid", x1: left, x2: W - right, y1: y(s), y2: y(s) }));
      const label = svgEl("text", { class: "axis-label", x: left - 8, y: y(s) + 4, "text-anchor": "end" });
      label.textContent = s;
      svg.append(label);
    }
  }

  // Only label the first and last date to keep the axis readable.
  const dateLabel = (t, anchor, px) => {
    const node = svgEl("text", { class: "axis-label", x: px, y: H - 10, "text-anchor": anchor });
    node.textContent = new Date(t).toLocaleDateString(undefined, { day: "numeric", month: "short" });
    svg.append(node);
  };
  if (tMax === tMin) dateLabel(tMin, "middle", x(tMin));
  else { dateLabel(tMin, "start", left); dateLabel(tMax, "end", W - right); }

  svg.append(svgEl("polyline", { class: "line", points: points.map((p, i) => `${x(times[i])},${y(p.severity)}`).join(" ") }));

  points.forEach((p, i) => {
    const dot = svgEl("circle", { class: "dot", cx: x(times[i]), cy: y(p.severity), r: 5, fill: severityColors(p.severity)["--solid"] });
    const tip = svgEl("title");
    tip.textContent = `${formatWhen(p.timestamp)} - severity ${p.severity}: ${p.description}`;
    dot.append(tip);
    svg.append(dot);
  });

  els.chart.append(svg);
}

/* ---------- loading logs ---------- */

async function loadLogs() {
  if (!currentPatient) return;
  setStatus(els.tableStatus, "Loading your logs...");
  try {
    const logs = await api(`/api/patients/${encodeURIComponent(currentPatient)}/symptoms?order=${els.sort.value}`);
    renderTable(logs);
    renderChart(logs);
  } catch (err) {
    els.table.hidden = true;
    setStatus(els.tableStatus, err.message, "error");
  }
}

/* ---------- patient selection ---------- */

els.patientForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const id = els.patientId.value.trim();
    if (!id) {
    showFieldError(els.patientId, els.patientError, "Enter your patient ID first, for example P001.");
    return;
  }
  if (!PATIENT_ID_RE.test(id)) {
    showFieldError(els.patientId, els.patientError,
      "Use 1-64 letters, numbers, dots, dashes or underscores. Spaces are not allowed.");
    return;
  }
  if (!PATIENT_ID_RE.test(id)) {
    showFieldError(els.patientId, els.patientError,
      "Use 1-64 letters, numbers, dots, dashes or underscores. Spaces are not allowed.");
    return;
  }
  showFieldError(els.patientId, els.patientError, "");
  currentPatient = id;
  try { localStorage.setItem("healthtrack.patient", id); } catch (_) { /* storage may be blocked */ }
  loadLogs();
});

els.sort.addEventListener("change", loadLogs);

/* ---------- symptom form ---------- */

// Build the 1-10 severity buttons.
for (let s = 1; s <= 10; s += 1) {
  const input = document.createElement("input");
  input.type = "radio"; input.name = "severity"; input.id = `sev-${s}`; input.value = String(s);
  const label = document.createElement("label");
  label.htmlFor = input.id;
  label.textContent = s;
  label.title = `Severity ${s}`;
  applyColors(label, s);
  els.scale.append(input, label);
}

els.description.addEventListener("input", () => {
  els.count.textContent = `${els.description.value.length} / ${MAX_DESCRIPTION}`;
});

els.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormErrors();

  // Client-side checks give instant feedback. The server re-validates everything.
  if (!currentPatient) {
    showFieldError(els.patientId, els.patientError, "Enter your patient ID, then choose Load my logs.");
    els.patientId.focus();
    return;
  }
  const description = els.description.value.trim();
  const checked = els.form.querySelector('input[name="severity"]:checked');
  let valid = true;
  if (!description) {
    showFieldError(els.description, els.descriptionError, "Describe the symptom before saving.");
    valid = false;
  }
  if (!checked) {
    showFieldError(null, els.severityError, "Pick a severity from 1 to 10.");
    valid = false;
  }
  if (!valid) return;

  els.saveBtn.disabled = true;
  setStatus(els.formStatus, "Saving...");
  try {
    await api("/api/symptoms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ patient_id: currentPatient, description, severity: Number(checked.value) }),
    });
    els.form.reset();
    els.count.textContent = `0 / ${MAX_DESCRIPTION}`;
    setStatus(els.formStatus, "Symptom saved.", "ok");
    await loadLogs();
  } catch (err) {
    // The form is NOT cleared, so the person never loses what they typed.
    const fe = err.fieldErrors || {};
    if (fe.description) showFieldError(els.description, els.descriptionError, fe.description);
    if (fe.severity) showFieldError(null, els.severityError, fe.severity);
    if (fe.patient_id) showFieldError(els.patientId, els.patientError, fe.patient_id);
    setStatus(els.formStatus, err.message, "error");
  } finally {
    els.saveBtn.disabled = false;
  }
});

/* ---------- start-up: remember the last patient ID ---------- */

try {
  const saved = localStorage.getItem("healthtrack.patient");
  if (saved && PATIENT_ID_RE.test(saved)) {
    els.patientId.value = saved;
    currentPatient = saved;
    loadLogs();
  }
} catch (_) { /* ignore */ }
if (!currentPatient) setStatus(els.tableStatus, "Enter your patient ID above to see your logs.");
