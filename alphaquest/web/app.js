"use strict";

const $ = (selector) => document.querySelector(selector);
const fmt = new Intl.NumberFormat("en-US");
let selectedFile = null;
const tickMode = () => $("#dataset-format").value === "ticks";
let validated = null;
let generation = 0;
let busy = false;
let datasets = [];
const deleting = new Set();
const MAX_BYTES = 1_000_000_000;

const strategyNames = new Map([
  ['event_stack', 'Event Stack'],
  ['twin_continuation', 'Twin Continuation'],
  ['vwap_pullback_adx', 'VWAP Pullback ADX'],
]);

function canonicalStrategyId(id) {
  return id === 'vwap_pullback_risk_sizing' ? 'vwap_pullback_adx' : id;
}

function strategyDisplayName(id, fallback = id) {
  return strategyNames.get(canonicalStrategyId(id)) ?? fallback;
}

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function bytes(value) {
  if (value >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(2)} GB`;
  return value >= 1024 * 1024
    ? `${(value / 1024 / 1024).toFixed(1)} MiB`
    : `${(value / 1024).toFixed(1)} KiB`;
}

function date(value) {
  return value.replace("T", " ").replace("Z", " UTC");
}
function spacing(dataset) {
  if (dataset.interval_kind !== "regular")
    return dataset.interval_kind === "single row" ? "Single row" : "Irregular";
  const s = dataset.interval_seconds;
  if (s % 86400 === 0) return `${s / 86400} day`;
  if (s % 3600 === 0) return `${s / 3600} hr`;
  if (s % 60 === 0) return `${s / 60} min`;
  return `${s} sec`;
}

function invalidate() {
  generation++;
  validated = null;
  $("#validation-result").hidden = true;
  $("#validation-result").replaceChildren();
  $("#operation-progress").hidden = true;
  $("#validate-button").disabled = !selectedFile || busy;
  $("#form-hint").textContent = selectedFile
    ? "Ready for a full-file check."
    : "Choose a file to get started.";
}

function pickFile(file) {
  if (busy || !file) return;
  selectedFile = file;
  $("#file-label").textContent = file.name;
  $("#file-hint").textContent =
    `${bytes(file.size)} · Click to choose another file`;
  $("#dataset-name").value = file.name.replace(/\.(csv|scid)$/i, "").slice(0, 120);
  invalidate();
}

function setBusy(value, action) {
  busy = value;
  if (value)
    $("#form-hint").textContent =
      action === "Saving…"
        ? "Saving your dataset…"
        : "Checking the complete CSV…";
  document.body.classList.toggle("busy", value);
  for (const input of document.querySelectorAll(
    "#upload-form input, #upload-form select",
  ))
    input.disabled = value;
  $("#validate-button").disabled = value || !selectedFile;
  $("#validate-button").textContent = value ? action : tickMode() ? "Import trade ticks →" : "Validate CSV →";
  const save = $("#save-button");
  if (save) save.disabled = value;
}

function showProgress(state, started, saving) {
  const labels = {
    uploading: "Uploading CSV",
    waiting: "Waiting for server",
    hashing: "Scanning file",
    validating: saving ? "Revalidating rows before save" : "Validating rows",
    saving: "Saving dataset",
    committing: "Finalizing save",
    done: saving ? "Dataset saved" : "Validation complete",
    failed: saving ? "Save failed" : "Validation failed",
  };
  const panel = $("#operation-progress");
  panel.hidden = false;
  panel.classList.toggle("failed", state.stage === "failed");
  $("#progress-title").textContent = labels[state.stage] || "Processing CSV";
  const determinate =
    state.total_bytes > 0 &&
    !["waiting", "committing", "failed"].includes(state.stage);
  const percent = determinate
    ? Math.min(100, (state.completed_bytes / state.total_bytes) * 100)
    : null;
  $("#progress-percent").textContent =
    percent === null ? "" : `${Math.floor(percent)}%`;
  const bar = $("#progress-bar");
  bar.hidden = state.stage === "failed";
  if (percent === null) bar.removeAttribute("value");
  else bar.value = percent;
  const details = [];
  if (["validating", "saving", "committing", "done"].includes(state.stage))
    details.push(
      `${fmt.format(state.rows_checked || 0)} rows ${state.stage === "validating" ? "checked" : "validated"}`,
    );
  if (determinate)
    details.push(
      `${bytes(state.completed_bytes)} / ${bytes(state.total_bytes)}`,
    );
  if (state.stage === "waiting")
    details.push("Upload sent. Waiting for processing to start.");
  if (state.stage === "committing")
    details.push("Writing the final database transaction.");
  $("#progress-detail").textContent = details.join(" · ");
  const seconds = Math.floor((performance.now() - started) / 1000);
  $("#progress-elapsed").textContent =
    seconds < 60
      ? `${seconds}s elapsed`
      : `${Math.floor(seconds / 60)}m ${seconds % 60}s elapsed`;
}

function upload(path) {
  const saving = path === "/api/datasets" || path === "/api/datasets/ticks";
  const operationId = crypto.randomUUID();
  const started = performance.now();
  const params = new URLSearchParams({
    filename: selectedFile.name,
    source_timezone: $("#source-timezone").value.trim(),
    progress_id: operationId,
    disclosure: $("#dataset-metadata-only").checked ? "metadata_only" : "standard",
  });
  if (path === "/api/datasets/ticks") params.set("disclosure", $("#dataset-metadata-only").checked ? "metadata_only" : "standard");
  if (saving) {
    params.set("name", $("#dataset-name").value.trim());
    params.set("symbol", $("#symbol").value.trim());
    if ($("#dataset-tick-size").value.trim() || $("#dataset-point-value").value.trim()) {
      params.set("tick_size", $("#dataset-tick-size").value.trim());
      params.set("point_value", $("#dataset-point-value").value.trim());
    }
  }
  let current = {
    stage: "uploading",
    completed_bytes: 0,
    total_bytes: selectedFile.size,
    rows_checked: 0,
  };
  const paint = (state) => {
    current = state;
    showProgress(state, started, saving);
  };
  paint(current);
  $("#operation-progress").scrollIntoView({
    block: "nearest",
    behavior: "smooth",
  });
  return new Promise((resolve, reject) => {
    let finished = false;
    let timer;
    const poll = async () => {
      try {
        const response = await window.portalLoading.fetch(`/api/progress/${operationId}`, {
          cache: "no-store",
        });
        if (response.ok && !finished) {
          const state = await response.json();
          if (finished) return;
          if (state.stage === "uploading") {
            if (current.stage === "uploading")
              paint({
                ...current,
                completed_bytes: Math.max(
                  current.completed_bytes,
                  state.completed_bytes,
                ),
              });
          } else if (!["done", "failed"].includes(state.stage)) paint(state);
        }
      } catch {
        // The main request still determines success or failure if polling fails.
      }
      if (!finished) {
        showProgress(current, started, saving);
        timer = setTimeout(poll, 500);
      }
    };
    const finish = (result, error) => {
      finished = true;
      clearTimeout(timer);
      paint({
        stage: error ? "failed" : "done",
        completed_bytes: result?.bytes || 0,
        total_bytes: result?.bytes || selectedFile.size,
        rows_checked: result?.row_count || current.rows_checked,
      });
      if (error) reject(error);
      else resolve(result);
    };
    const request = new XMLHttpRequest();
    request.open("POST", `${path}?${params}`);
    request.setRequestHeader("Content-Type", "text/csv");
    request.upload.onprogress = (event) => {
      if (current.stage === "uploading")
        paint({
          ...current,
          completed_bytes: event.loaded,
          total_bytes: event.lengthComputable ? event.total : selectedFile.size,
        });
    };
    request.upload.onload = () => {
      if (current.stage === "uploading")
        paint({ ...current, stage: "waiting" });
    };
    request.onload = () => {
      let result;
      try {
        result = JSON.parse(request.responseText);
      } catch {
        finish(null, {
          detail: `Server returned HTTP ${request.status}. Try again.`,
        });
        return;
      }
      if (request.status >= 200 && request.status < 300) finish(result, null);
      else finish(null, result);
    };
    request.onerror = () =>
      finish(null, {
        detail:
          "The server connection was interrupted. Reload the library to check whether a save completed before trying again.",
      });
    request.onabort = () =>
      finish(null, {
        detail:
          "The upload was interrupted. Reload the library to check its status.",
      });
    request.send(selectedFile);
    timer = setTimeout(poll, 200);
  });
}

function resultBox(className, title) {
  const box = node("div", `validation-box ${className}`);
  box.append(node("div", "validation-title", title));
  $("#validation-result").replaceChildren(box);
  $("#validation-result").hidden = false;
  return box;
}

function showError(error) {
  const box = resultBox("error", "Dataset needs attention");
  let message =
    typeof error.detail === "string"
      ? error.detail
      : error.message ||
        "The request failed. Check the server connection and try again.";
  box.append(node("p", "", message));
  const errors =
    error.errors ||
    (Array.isArray(error.detail)
      ? error.detail.map((e) => ({ column: e.loc?.at(-1), message: e.msg }))
      : []);
  if (errors.length) {
    const list = node("ul");
    for (const e of errors)
      list.append(
        node(
          "li",
          "",
          `${e.line ? `Line ${e.line}` : "File"}${e.column ? ` · ${e.column}` : ""}: ${e.message}`,
        ),
      );
    box.append(list);
  }
  if (error.truncated)
    box.append(
      node(
        "p",
        "",
        "Showing the first 20 errors. Fix them and validate again to check the full file.",
      ),
    );
}

function previewTable(dataset) {
  const wrap = node("div", "table-scroll preview-table");
  const table = node("table");
  const head = node("thead");
  const header = node("tr");
  const columns = dataset.columns.includes("Date")
    ? [...dataset.columns, "datetime"]
    : dataset.columns;
  for (const column of columns) {
    const th = node(
      "th",
      "",
      column === "datetime" ? "datetime (UTC)" : column,
    );
    th.scope = "col";
    header.append(th);
  }
  head.append(header);
  const body = node("tbody");
  for (const row of dataset.preview) {
    const tr = node("tr");
    for (const column of columns) tr.append(node("td", "", row[column]));
    body.append(tr);
  }
  table.append(head, body);
  wrap.append(table);
  return wrap;
}

function warnings(parent, dataset) {
  for (const warning of dataset.warnings)
    parent.append(node("div", "warning", warning));
}

function showValidation(dataset) {
  const box = resultBox("", "✓  Validation passed");
  box.append(
    node(
      "p",
      "",
      dataset.disclosure === "metadata_only" ? "All rows passed the CSV checks. Price previews remain hidden. Save the dataset, then reserve final session dates before accessing prices." : "All rows passed the CSV checks. Review the preview, then save this dataset to your library.",
    ),
  );
  const summary = node("div", "result-summary");
  for (const text of [
    `${fmt.format(dataset.row_count)} bars`,
    `${spacing(dataset)} spacing`,
    `${bytes(dataset.bytes)}`,
  ])
    summary.append(node("span", "", text));
  box.append(summary);
  warnings(box, dataset);
  box.append(
    node(
      "span",
      "preview-label",
      dataset.disclosure === "metadata_only" ? "METADATA ONLY · PRICE ROWS HIDDEN" : `FIRST ${dataset.preview.length} ROWS · ${dataset.columns.includes("Date") ? "SOURCE TIME + UTC" : "UTC"}`,
    ),
    previewTable(dataset),
  );
  const actions = node("div", "result-actions");
  actions.append(node("span", "small muted", "Validated. Not yet saved."));
  const button = node("button", "button primary", "Save dataset ↓");
  button.id = "save-button";
  button.type = "button";
  button.addEventListener("click", saveDataset);
  actions.append(button);
  box.append(actions);
}

async function saveDataset() {
  checkInstrumentInputs($("#dataset-tick-size"), $("#dataset-point-value"));
  if (busy || !validated || !$("#upload-form").reportValidity()) return;
  setBusy(true, "Saving…");
  try {
    const saved = await upload("/api/datasets");
    validated = null;
    const box = resultBox("saved", "✓  Dataset saved");
    box.dataset.savedDatasetId = saved.id;
    box.append(
      node(
        "p",
        "",
        `${saved.name} is now in your library. The original CSV and generated metadata are stored together.`,
      ),
    );
    const actions = node("div", "result-actions");
    const open = node("button", "button secondary", "View dataset →");
    open.type = "button";
    open.addEventListener("click", () => showDetails(saved));
    actions.append(
      node("span", "small muted", `${fmt.format(saved.row_count)} bars saved`),
      open,
    );
    try {
      const pending = sessionStorage.getItem('backtest-upload-return');
      if (pending?.startsWith('#backtests/new')) {
        const [route, query] = pending.split('?');
        const params = new URLSearchParams(query || '');
        params.set('dataset', saved.id);
        const back = node('a', 'button primary', 'Continue to backtest →');
        back.href = `${route}?${params}`;
        actions.append(back);
        sessionStorage.removeItem('backtest-upload-return');
      }
    } catch {}
    box.append(actions);
    await loadLibrary();
    $("#form-hint").textContent = "Saved. Choose another CSV to continue.";
  } catch (error) {
    validated = null;
    showError(error);
  } finally {
    setBusy(false);
  }
}

function deleteButton(dataset) {
  const button = node("button", "button danger", "Delete");
  button.type = "button";
  button.dataset.deleteId = dataset.id;
  button.setAttribute("aria-label", `Delete ${dataset.name}`);
  button.disabled = deleting.has(dataset.id);
  button.addEventListener("click", () => deleteDataset(dataset));
  return button;
}

async function deleteDataset(dataset) {
  if (deleting.has(dataset.id)) return;
  if (
    !window.confirm(
      `Delete “${dataset.name}”?\n\nThis removes its saved CSV and metadata from your library. This cannot be undone.`,
    )
  )
    return;
  deleting.add(dataset.id);
  for (const button of document.querySelectorAll("[data-delete-id]")) {
    if (button.dataset.deleteId === dataset.id) button.disabled = true;
  }
  $("#library-status").textContent = "";
  try {
    const response = await window.portalLoading.fetch(`/api/datasets/${dataset.id}`, {
      method: "DELETE",
    });
    // Another tab may already have deleted it; synchronize the visible library.
    if (!response.ok && response.status !== 404)
      throw new Error(`HTTP ${response.status}`);
    datasets = datasets.filter((item) => item.id !== dataset.id);
    renderLibrary();
    if ($("#dataset-dialog").dataset.datasetId === dataset.id)
      $("#dataset-dialog").close();
    if (
      $("#validation-result .validation-box")?.dataset.savedDatasetId ===
      dataset.id
    )
      invalidate();
  } catch {
    $("#library-status").textContent =
      `Could not delete “${dataset.name}”. Check the server connection and try again.`;
  } finally {
    deleting.delete(dataset.id);
    for (const button of document.querySelectorAll("[data-delete-id]")) {
      if (button.dataset.deleteId === dataset.id) button.disabled = false;
    }
  }
}

function renderLibrary() {
  const total = datasets.reduce((sum, dataset) => sum + dataset.row_count, 0);
  $("#dataset-count").textContent = fmt.format(datasets.length);
  $("#nav-count").textContent = datasets.length;
  $("#bar-count").textContent = fmt.format(total);
  const library = $("#library");
  library.replaceChildren();
  if (!datasets.length) {
    const empty = node("div", "empty-state");
    empty.append(
      node("strong", "", "No saved datasets"),
      node("p", "", "Add a CSV or Sierra SCID file to get started."),
    );
    library.append(empty);
    return;
  }
  const wrap = node("div", "table-scroll");
  wrap.tabIndex = 0;
  wrap.setAttribute("role", "region");
  wrap.setAttribute("aria-label", "Saved dataset table");
  const table = node("table", "library-table");
  const head = node("thead");
  const header = node("tr");
  for (const title of [
    "Dataset",
    "Rows",
    "Date range · UTC",
    "Spacing",
    "Status",
    "CSV",
    "Actions",
  ]) {
    const th = node("th", "", title);
    th.scope = "col";
    header.append(th);
  }
  head.append(header);
  const body = node("tbody");
  for (const dataset of datasets) {
    const tr = node("tr");
    const title = node("td");
    const open = node("button", "dataset-link", dataset.name);
    open.type = "button";
    open.addEventListener("click", () => showDetails(dataset));
    title.append(
      open,
      node(
        "span",
        "dataset-sub",
        [dataset.symbol, dataset.tick_data?.original_filename || dataset.filename].filter(Boolean).join(" · "),
      ),
    );
    if(dataset.tick_data) title.append(node("span","dataset-sub",`${fmt.format(dataset.tick_data.records)} ordered trades · completed-minute order flow`));
    title.append(node("span", "dataset-sub", dataset.instrument_settings
      ? `Tick ${dataset.instrument_settings.tick_size} · Point value ${dataset.instrument_settings.point_value}`
      : "Instrument settings needed for backtests"));
    const range = node("td", "", dataset.start.slice(0, 10));
    range.append(node("span", "dataset-sub", `to ${dataset.end.slice(0, 10)}`));
    const status = node("td");
    status.append(node("span", "pill success", "✓ Validated"));
    const downloadCell = node("td");
    const download = node("a", "row-download", "↓");
    download.href = `/api/datasets/${dataset.id}/csv`;
    download.setAttribute("aria-label", `Download ${dataset.name}`);
    downloadCell.append(download);
    if(dataset.tick_data){
      downloadCell.classList.add("tick-source-downloads");download.className="";download.textContent="Minute CSV ↓";
      const flow=node("a","","Flow CSV");flow.href=`/api/datasets/${dataset.id}/ticks/flow`;downloadCell.append(flow);
      const sources=node("details");sources.append(node("summary","",`Trade sources (${dataset.tick_data.sources.length})`));
      for(let i=0;i<dataset.tick_data.sources.length;i++){
        const raw=node("a","",`SCID ${i+1} ↓`);raw.href=`/api/datasets/${dataset.id}/ticks/source/${i}`;sources.append(raw);
      }
      downloadCell.append(sources);
    }
    const actions = node("td");
    const edit = node("button", "button secondary", "Edit defaults");
    edit.type = "button";
    edit.setAttribute("aria-label", `Edit defaults for ${dataset.name}`);
    edit.addEventListener("click", () => {
      showDetails(dataset);
      $("#detail-tick_size").focus();
    });
    const actionButtons = node("div", "dataset-row-actions");
    actionButtons.append(edit, deleteButton(dataset));
    actions.append(actionButtons);
    tr.append(
      title,
      node("td", "", fmt.format(dataset.row_count)),
      range,
      node("td", "", spacing(dataset)),
      status,
      downloadCell,
      actions,
    );
    body.append(tr);
  }
  table.append(head, body);
  wrap.append(table);
  library.append(node('p','table-scroll-hint','Scroll across for dates, downloads and dataset actions.'), wrap);
}

async function loadLibrary() {
    const finishSectionLoading=window.portalLoading.begin($("#library-status"),{label:'Loading datasets…'});
    try {
  try {
    const response = await window.portalLoading.fetch("/api/datasets");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    datasets = await response.json();
    $("#library-status").textContent = "";
    renderLibrary();
  } catch {
    const retry = node("button", "button secondary", "Retry");
    retry.type = "button";
    retry.onclick = loadLibrary;
    $("#library-status").replaceChildren("Could not load saved datasets. ", retry);
  }
    } finally { finishSectionLoading(); }
}

function showDetails(dataset) {
  $("#dataset-dialog").dataset.datasetId = dataset.id;
  $("#detail-title").textContent = dataset.name;
  const content = $("#detail-content");
  content.replaceChildren();
  const grid = node("dl", "metadata-grid");
  const fields = [
    ["Symbol", dataset.symbol || "Not specified"],
    ["Bars", fmt.format(dataset.row_count)],
    ...(dataset.tick_data ? [["Execution source", `${fmt.format(dataset.tick_data.records)} ordered trades`], ["Trade classification", dataset.tick_data.flow_classification ? `${dataset.tick_data.flow_classification.classified_pct}% volume classified at bid/ask` : "Preserved from contract sources"], ["Decision clock", "Completed one-minute bars and trade flow; trade sequence resolves fills"]] : []),
    ["Observed spacing", spacing(dataset)],
    ["Start · UTC", date(dataset.start)],
    ["End · UTC", date(dataset.end)],
    ["Source timezone", dataset.source_timezone],
    ["Original file", dataset.tick_data?.original_filename || dataset.filename],
    ["File size", bytes(dataset.tick_data?.raw_bytes || dataset.bytes)],
    ["Saved · UTC", date(dataset.created_at)],
  ];
  for (const [key, value] of fields) {
    const pair = node("div");
    pair.append(node("dt", "", key), node("dd", "", value));
    grid.append(pair);
  }
  content.append(grid);
  const settingsForm = node("form", "instrument-settings-form");
  settingsForm.id = "dataset-instrument-form";
  settingsForm.append(node("h3", "", "Default instrument settings"), node("p", "field-help",
    "Edit the dataset's default tick size and monetary point value here. Future backtests start with these defaults and allow per-run overrides. Point value is money per 1.0 price point, per contract. Completed reports keep their original settings."));
  const instrumentFields = node("div", "fields");
  const inputs = [];
  for (const [key, title] of [["tick_size", "Tick size"], ["point_value", "Monetary point value"]]) {
    const label = node("label", "", title);
    const input = node("input");
    input.id = `detail-${key}`;
    input.type = "text";
    input.inputMode = "decimal";
    input.maxLength = 128;
    input.required = true;
    input.value = dataset.instrument_settings?.[key] || "";
    input.addEventListener("input", () => inputs.forEach((field) => field.setCustomValidity("")));
    inputs.push(input);
    label.append(input);
    instrumentFields.append(label);
  }
  const save = node("button", "button primary", "Save instrument settings");
  save.type = "submit";
  const status = node("p", "field-help");
  status.id = "instrument-save-status";
  status.setAttribute("role", "status");
  settingsForm.append(instrumentFields, save, status);
  settingsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    checkInstrumentInputs(...inputs, true);
    if (!settingsForm.reportValidity()) return;
    save.disabled = true;
    inputs.forEach((input) => input.disabled = true);
    status.textContent = "Saving instrument settings…";
    try {
      const response = await window.portalLoading.fetch(`/api/datasets/${dataset.id}/instrument-settings`, {
        method: "PATCH", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tick_size: inputs[0].value.trim(), point_value: inputs[1].value.trim() }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Could not save instrument settings.");
      dataset.instrument_settings = result.instrument_settings;
      status.textContent = "Instrument settings saved. Future backtests will use these values.";
      await loadLibrary();
    } catch (error) {
      status.textContent = error.message || "Could not save instrument settings. Check the server connection.";
    } finally {
      save.disabled = false;
      inputs.forEach((input) => input.disabled = false);
    }
  });
  content.append(settingsForm);
  window.researchReservations.configure(content, dataset);
  warnings(content, dataset);
  const checksum = node("div", "checksum", "Original CSV · SHA-256");
  checksum.append(node("code", "", dataset.sha256));
  content.append(
    checksum,
    node(
      "p",
      "small muted",
      dataset.disclosure === "metadata_only" || dataset.disclosure === "protected_final_sessions" ? "Price rows are hidden. Downloading the original CSV records price access; active final-session reservations block ordinary access." : `First ${dataset.preview.length} rows. ${dataset.columns.includes("Date") ? "Date and Time match the source; computed datetime is UTC." : "Timestamps shown in UTC."} CSV downloads preserve the original bytes.`,
    ),
    previewTable(dataset),
  );
  const actions = node("div", "dialog-actions");
  const download = node("a", "button primary", "Download original CSV ↓");
  download.href = `/api/datasets/${dataset.id}/csv`;
  actions.append(deleteButton(dataset), download);
  content.append(actions);
  $("#dataset-dialog").showModal();
}

function checkInstrumentInputs(tick, point, required = false) {
  const needed = required || tick.value.trim() !== "" || point.value.trim() !== "";
  for (const input of [tick, point]) {
    const value = input.value.trim();
    const valid = /^[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,4})?$/.test(value)
      && /[1-9]/.test(value.split(/[eE]/)[0]);
    input.setCustomValidity(needed && !valid ? "Enter a positive decimal number for both instrument settings." : "");
  }
}

for (const selector of ["#dataset-tick-size", "#dataset-point-value"])
  $(selector).addEventListener("input", () => {
    $("#dataset-tick-size").setCustomValidity("");
    $("#dataset-point-value").setCustomValidity("");
  });

$("#csv-file").addEventListener("change", (event) =>
  pickFile(event.target.files[0]),
);
for (const selector of ["#dataset-name", "#symbol"])
  $(selector).addEventListener("input", invalidate);
$("#source-timezone").addEventListener("change", invalidate);
$("#dataset-metadata-only").addEventListener("change", invalidate);
const dropzone = $("#dropzone");
for (const type of ["dragenter", "dragover"])
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    if (!busy) dropzone.classList.add("dragover");
  });
for (const type of ["dragleave", "drop"])
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragover");
  });
dropzone.addEventListener("drop", (event) => {
  if (busy) return;
  if (event.dataTransfer.files.length !== 1) {
    showError({ detail: "Choose one CSV at a time." });
    return;
  }
  pickFile(event.dataTransfer.files[0]);
});
$("#dataset-add").addEventListener("click", () => {
  const heading = $("#upload-heading");
  heading.focus({preventScroll: true});
  heading.scrollIntoView({block: "start"});
});

$("#upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  checkInstrumentInputs($("#dataset-tick-size"), $("#dataset-point-value"));
  if (!$("#upload-form").reportValidity()) return;
  if (busy || !selectedFile) return;
  invalidate();
  if (!tickMode() && selectedFile.size > MAX_BYTES) {
    showError({ detail: "The CSV exceeds the 1 GB limit." });
    return;
  }
  const current = generation;
  setBusy(true, "Validating…");
  try {
    if (tickMode()) {
      const result = await upload("/api/datasets/ticks");
      if (current !== generation) return;
      const imported=resultBox("saved","Trade tick dataset imported");
      imported.append(node("p","",`Imported ${result.name}: ${fmt.format(result.tick_data.records)} trades → ${fmt.format(result.row_count)} completed minutes. Ordered trade execution and completed-minute order flow are available in Campaigns.`));
      await loadLibrary();
      $("#form-hint").textContent="Tick source checked and saved. Select it when creating a campaign backtest.";
      return;
    }
    const result = await upload("/api/datasets/validate");
    if (current !== generation) return;
    validated = result;
    showValidation(result);
    $("#form-hint").textContent = "All rows checked. Review and save below.";
  } catch (error) {
    if (current === generation) showError(error);
  } finally {
    setBusy(false);
  }
});
$("#close-dialog").addEventListener("click", () =>
  $("#dataset-dialog").close(),
);
$("#dataset-dialog").addEventListener("click", (event) => {
  const rect = event.currentTarget.getBoundingClientRect();
  if (
    event.target === event.currentTarget &&
    (event.clientX < rect.left ||
      event.clientX > rect.right ||
      event.clientY < rect.top ||
      event.clientY > rect.bottom)
  )
    event.currentTarget.close();
});
async function loadTimezones() {
  try {
    const response = await window.portalLoading.fetch("/api/timezones");
    if (!response.ok) return;
    const timezones = await response.json();
    const select = $("#source-timezone");
    const common = new Set(
      Array.from(select.options, (option) => option.value),
    );
    const group = node("optgroup");
    group.label = "Other timezones";
    for (const timezone of timezones) {
      if (common.has(timezone)) continue;
      const option = node("option", "", timezone);
      option.value = timezone;
      group.append(option);
    }
    select.append(group);
  } catch {
    // The common timezone choices remain usable if this request fails.
  }
}

loadTimezones();
loadLibrary();

const originalFormatPanel=$(".format-panel").innerHTML;
$("#dataset-format").addEventListener("change", () => {
  $(".format-panel").innerHTML=tickMode()?'<h2>Trade tick requirements</h2><a class="workflow-inline-link" href="/api/datasets/ticks/example">Download example CSV</a><p class="small muted">Sierra SCID v1: individual records, Last trade prices, integer UTC microseconds. Or trade CSV with these exact columns:</p><p><code>timestamp<br>price<br>volume<br>bid_volume<br>ask_volume</code></p><p class="small muted">Unknown volume is retained. Original ordering is preserved when timestamps tie. No sorting, missing-tick filling, order-book depth or queue reconstruction.</p><p class="small muted">Strategies see completed-minute OHLCV, delta, trade VWAP and record-size summaries. Stops and targets follow the recorded trades.</p>':originalFormatPanel;
  invalidate();
  $("#tick-format-help").hidden=!tickMode();
  if(tickMode()) $("#source-timezone").value="UTC";
  for(const id of ["#symbol","#dataset-tick-size","#dataset-point-value"]) $(id).required=tickMode();
  $("#validate-button").textContent=tickMode()?"Import trade ticks →":"Validate CSV →";
  $("#file-hint").textContent=tickMode()?"SCID or trade CSV · streamed import; original trades retained":"UTF-8 OHLCV CSV · Up to 1 GB";
});
