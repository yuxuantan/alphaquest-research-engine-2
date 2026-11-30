"use strict";

(() => {
  const get = (selector) => document.querySelector(selector);
  const node = (tag, text, cls) => {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  };
  const label = (name) => name.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
  const metricLabel = (name) => name === 'historical_net' ? 'Apex historical net /slot'
    : name === 'lucid_historical_net' ? 'Lucid historical net / slot'
    : name === 'max_drawdown_duration_seconds' ? 'Max drawdown duration · trading days' : label(name);
  const sortKey = (name) => name === 'max_drawdown_duration_seconds' ? 'max_drawdown_duration_trading_days' : name;
  const slotNet = (value, slots) => value == null || !Number.isInteger(slots) || slots <= 0 ? 'N/A'
    : new Intl.NumberFormat('en-US', {style:'currency',currency:'USD',maximumFractionDigits:0}).format(Number(value) / slots);
  const drafts = new Map();
  let strategy;
  let combinationCount = 0n;
  let jobId = null;
  let sort = "trial", direction = "asc", offset = 0, total = 0;
  let version = 0, timer;
  let resumeBusy = false;
  let deleteBusy = false;
  let cancelBusy = false;
  let lucidBusy = false;
  let workerState = "idle", workerValue = "";
  const workerHelp = get("#optimization-workers-help").textContent;
  const pageSize = () => jobId ? 50 : 25;
  const campaignRoute = job => job.research?.workflow_phase==='is_broad'&&job.research.workflow_id
    ? `#campaigns/workflows/${job.research.workflow_id}/is_broad?job=${job.id}`
    : job.research?.workflow_phase==='is_narrow'&&job.research.workflow_id
    ? `#campaigns/workflows/${job.research.workflow_id}/is_narrow?broad_trial=${job.research.broad_trial}`
    : job.research?.workflow_phase==='oos'&&job.research.workflow_id
    ? `#campaigns/workflows/${job.research.workflow_id}/oos?job=${job.id}` : null;
  const resultScroll = get("#optimization-results-scroll");
  const frozenColumns = new window.OptimizationColumns(get("#optimization-results"), resultScroll, get("#optimization-freeze"));
  const pinHeaders = () => frozenColumns.layout();
  function settings(config) {
    if (!Number.isInteger(config?.max_workers) || config.max_workers < 1 || config.max_workers > 8
        || !Number.isInteger(config.default_workers) || config.default_workers < 1 || config.default_workers > config.max_workers) {
      throw new Error("The server returned invalid worker options.");
    }
    const select = get("#optimization-workers");
    const previous = select.value || workerValue;
    select.replaceChildren();
    for (let workers = 1; workers <= config.max_workers; workers++) {
      select.add(new Option(`${workers}${workers === 1 ? " · serial" : " processes"}${workers === config.default_workers ? " · default" : ""}`, String(workers)));
    }
    select.value = previous && Number(previous) <= config.max_workers ? previous : String(config.default_workers);
  }
  async function loadSettings() {
    if (workerState === "loading") return;
    const select = get("#optimization-workers");
    workerValue = select.value || workerValue;
    workerState = "loading";
    select.replaceChildren(new Option("Loading worker options…", ""));
    get("#optimization-workers-help").textContent = "Loading available worker counts…";
    const finishSectionLoading=window.portalLoading.begin(get("#optimization-workers-help"));
    try {
    get("#optimization-workers-retry").hidden = true;
    window.dispatchEvent(new Event("optimization-workers-changed"));
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await window.portalLoading.fetch("/api/backtests/settings", {cache: "no-store", signal: controller.signal});
      if ([404, 422].includes(response.status)) throw new Error("This server needs to be restarted to load parallel optimization support. Restart the backend, then retry.");
      if (!response.ok) throw new Error(`Could not load worker options (HTTP ${response.status}). Retry worker options.`);
      settings(await response.json());
      workerState = "ready";
      get("#optimization-workers-help").textContent = workerHelp;
    } catch (error) {
      workerState = "error";
      select.replaceChildren(new Option("Worker options unavailable", ""));
      get("#optimization-workers-help").textContent = error.name === "AbortError"
        ? "Loading worker options timed out. Retry worker options."
        : error instanceof SyntaxError ? "The server returned unreadable worker options. Retry worker options."
        : error instanceof TypeError ? "Could not connect to load worker options. Retry worker options." : error.message;
      get("#optimization-workers-retry").hidden = false;
    } finally {
      clearTimeout(timeout);
      window.dispatchEvent(new Event("optimization-workers-changed"));
    }
    } finally { finishSectionLoading(); }
  }
  async function read(url, options = {}) {
    const response = await window.portalLoading.fetch(url, { cache: "no-store", ...options });
    const result = await response.json();
    if (!response.ok) throw result;
    return result;
  }
  function errorMessage(error) {
    return typeof error.detail === "string" ? error.detail : Array.isArray(error.detail)
      ? error.detail.map((item) => `${item.loc?.join(" / ")}: ${item.msg}`).join("; ") : error.message || "Request failed. Check the server connection.";
  }
  function cancellationButton(button, job) {
    button.hidden = !["queued", "running"].includes(job.status);
    button.disabled = cancelBusy || deleteBusy || resumeBusy || !!job.stop_requested_at_utc;
    button.dataset.cancelActivity = job.id;
    button.textContent = job.stop_requested_at_utc ? "Stop requested" : job.status === "queued" ? "Cancel queued activity" : "Stop running backtest";
    button.setAttribute("aria-label", `${job.status === "queued" ? "Cancel queued activity" : "Stop running backtest"} ${job.id}`);
    button.onclick = () => cancelActivity(job);
  }
  async function cancelActivity(job) {
    if (cancelBusy || deleteBusy || resumeBusy) return;
    if (!window.confirm(job.status === "queued" ? "Cancel this queued backtest activity?\n\nIt will not start. Saved reports, datasets and other activities are kept." : "Stop this running backtest at the next checkpoint?\n\nCompleted trials remain available. You can resume unfinished trials later.")) return;
    cancelBusy = true;
    ++version;
    clearTimeout(timer);
    const notice = get("#optimization-cancel-status");
    notice.hidden = false;
    notice.textContent = job.status === "queued" ? "Cancelling queued activity…" : "Requesting a stop at the next checkpoint…";
    document.querySelectorAll('[data-cancel-activity], [data-delete-activity], #optimization-delete, #optimization-resume').forEach(button => { button.disabled = true; });
    try {
      const stopped = await read(`/api/backtests/batches/${job.id}/cancel`, {method: "POST"});
      notice.textContent = stopped.status === "cancelled" ? "Activity stopped. Saved reports, datasets and other activities are kept." : "Stop requested. Active trials will stop at a checkpoint; completed reports are kept.";
    } catch (error) {
      notice.textContent = `Could not cancel activity: ${errorMessage(error)}`;
    } finally {
      cancelBusy = false;
      if (!get("#optimization-panel").hidden) await refresh();
    }
  }
  function deletionButton(button, job) {
    const active = ["queued", "running"].includes(job.status);
    button.textContent = job.status === "deleting" ? "Retry Delete activity and reports" : "Delete activity and reports";
    button.disabled = deleteBusy || resumeBusy || cancelBusy || active;
    button.title = active ? "Wait for this activity to finish before deleting." : "";
    button.setAttribute("aria-label", `Delete activity and reports ${job.id}`);
    button.onclick = () => deleteActivity(job);
  }
  async function deleteActivity(job) {
    if (deleteBusy || resumeBusy || cancelBusy) return;
    if (!window.confirm(`Delete this backtest activity and all of its saved backtest reports (${job.completed_trials} saved trials)?\n\nThis includes every results page. Reports shared with other activities, datasets and saved prop analyses are kept. This cannot be undone.`)) return;
    deleteBusy = true;
    ++version;
    clearTimeout(timer);
    const notice = get("#optimization-delete-status");
    notice.hidden = false;
    notice.textContent = "Deleting activity and reports…";
    get("#optimization-delete").disabled = true;
    get("#optimization-resume").disabled = true;
    get("#optimization-results").querySelectorAll("button[data-delete-activity]").forEach((button) => { button.disabled = true; });
    try {
      const result = await read(`/api/backtests/batches/${job.id}`, {method: "DELETE"});
      notice.textContent = `Backtest activity deleted · ${result.deleted_reports} saved reports deleted.${result.shared_reports_kept ? ` ${result.shared_reports_kept} reports shared with other activities kept.` : ""}`;
      if (jobId === job.id) location.hash = "#backtests/batches";
    } catch (error) {
      notice.textContent = `Could not delete activity: ${errorMessage(error)}`;
    } finally {
      deleteBusy = false;
      if (!get("#optimization-panel").hidden) await refresh();
    }
  }
  function remember() {
    if (!strategy) return;
    const values = {};
    for (const row of get("#optimization-ranges").rows) {
      values[row.dataset.parameter] = Object.fromEntries(Array.from(row.querySelectorAll("input,select"), (input) => [input.dataset.range, input.value]));
    }
    drafts.set(strategy.id, values);
  }
  function decimal(value) {
    const text = value.trim();
    const match = text.match(/^([+-]?)(\d+(?:\.\d*)?|\.\d+)(?:[eE]([+-]?\d+))?$/);
    if (!match || text.length > 128) throw new Error("Enter a finite decimal number.");
    const digits = match[2].replace(".", "");
    const exponent = Number(match[3] || 0) - (match[2].split(".")[1]?.length || 0);
    const significant = digits.replace(/^0+/, "");
    const adjusted = significant ? exponent + significant.length - 1 : exponent;
    if (!Number.isSafeInteger(exponent) || exponent < -100 || Math.abs(adjusted) > 100) throw new Error("Use decimals within 100 decimal places/orders of magnitude.");
    return { coefficient: BigInt((match[1] === "-" ? "-" : "") + digits), exponent };
  }
  function scaled(values) {
    const exponent = Math.min(...values.map((value) => value.exponent));
    return values.map((value) => value.coefficient * 10n ** BigInt(value.exponent - exponent));
  }
  function safeInteger(text) {
    const value = decimal(text);
    const divisor = value.exponent < 0 ? 10n ** BigInt(-value.exponent) : 1n;
    if (value.coefficient % divisor !== 0n) return false;
    const integer = value.exponent < 0 ? value.coefficient / divisor : value.coefficient * 10n ** BigInt(value.exponent);
    return integer >= -9007199254740991n && integer <= 9007199254740991n;
  }
  function rowCount(row, parameter, resetStep = false) {
    const input = (part) => row.querySelector(`[data-range="${part}"]`);
    const step = input("step");
    for (const part of ["start", "end", "step"]) input(part).setCustomValidity("");
    try {
      const boolean = parameter.type === "bool";
      const [a, b] = boolean ? [input("start").value, input("end").value]
        : scaled([decimal(input("start").value), decimal(input("end").value)]);
      if (a === b) {
        step.value = "0";
        step.readOnly = true;
      } else {
        step.readOnly = false;
        if (resetStep && (step.value.trim() === "" || /^0(?:\.0*)?$/.test(step.value.trim()))) step.value = "1";
      }
      let count;
      if (boolean) {
        if (step.value !== (a === b ? "0" : "1")) throw new Error("Boolean step must be 0 for a fixed value or 1 for both values.");
        count = a === b ? 1n : 2n;
      } else {
        const [start, end, increment] = scaled([decimal(input("start").value), decimal(input("end").value), decimal(step.value)]);
        if (start > end) throw new Error("Start must be less than or equal to end.");
        if (["int", "integer"].includes(parameter.type) && [input("start"), input("end"), step].some((field) => !safeInteger(field.value))) throw new Error("Enter whole numbers within the supported integer range.");
        if (start !== end && increment <= 0n) throw new Error("Step must be greater than zero when endpoints differ.");
        count = start === end ? 1n : (end - start) / increment + 1n;
      }
      input("step_count").value = String(count);
      return count;
    } catch (error) {
      input("step_count").value = "";
      (step.readOnly ? input("start") : step).setCustomValidity(error.message);
      return null;
    }
  }
  function count() {
    combinationCount = 0n;
    if (!strategy) return;
    const counts = Array.from(get("#optimization-ranges").rows, (row, index) => rowCount(row, strategy.parameters[index]));
    if (counts.some((value) => value === null)) {
      get("#optimization-count").textContent = "Total combinations: fix invalid ranges or steps to calculate the backtest count.";
      return;
    }
    const combinations = counts.reduce((a, b) => a * b, 1n);
    combinationCount = combinations;
    const factors = counts.filter((value) => value > 1n);
    get("#optimization-count").textContent = `Total combinations: ${(factors.length ? factors : [1n]).join(" × ")} = ${combinations.toLocaleString("en-US")} ${combinations === 1n ? "backtest" : "backtests"}${combinations > 10000n ? " · exceeds the 10,000 limit" : ""}`;
  }
  function configure(next) {
    remember();
    strategy = next;
    get("#optimization-ranges").replaceChildren();
    if (!strategy) {
      combinationCount = 0n;
      return;
    }
    for (const parameter of strategy.parameters) {
      const row = node("tr");
      row.dataset.parameter = parameter.name;
      const title = node("th", label(parameter.name));
      title.scope = "row";
      row.append(title);
      const helpId=window.strategyParameterHelp.attach(title,strategy.id,parameter,'optimization-parameter-help');
      for (const part of ["start", "end", "step", "step_count"]) {
        const cell = node("td");
        const input = node(parameter.type === "bool" && ["start", "end"].includes(part) ? "select" : "input");
        const saved = drafts.get(strategy.id)?.[parameter.name]?.[part];
        if (input.tagName === "SELECT") {
          input.add(new Option("False", "false"));
          input.add(new Option("True", "true"));
        } else if (part === "step_count") {
          input.type = "text";
          input.readOnly = true;
          input.title = "Calculated automatically from start, end and step.";
        } else {
          // Preserve entered digits: number inputs can round on blur before
          // validation/submission, changing an intended integer increment.
          input.type = "text";
          input.inputMode = parameter.type === "Decimal" ? "decimal" : "numeric";
          input.maxLength = 128;
          if (part === "step") { input.min = "0"; input.step = parameter.type === "Decimal" ? "any" : "1"; }
          else if (["int", "integer"].includes(parameter.type)) {
            input.step = "1";
            input.max = String(parameter.maximum ?? Number.MAX_SAFE_INTEGER);
            if (parameter.minimum !== undefined) input.min = String(parameter.minimum);
          }
          if (parameter.type === "Decimal") { input.inputMode = "decimal"; input.maxLength = 128; }
        }
        input.value = saved ?? String(part === "step" ? 0 : part === "step_count" ? 1 : parameter.default);
        input.required = true;
        input.dataset.range = part;
        input.setAttribute("aria-label", `${label(parameter.name)} ${part === "step_count" ? "step count" : part}`);
        if(part!=='step_count')window.strategyParameterHelp.describeInput(input,helpId);
        input.addEventListener("input", () => { rowCount(row, parameter, part === "start" || part === "end"); count(); get("#backtest-error").hidden = true; });
        cell.append(input);
        row.append(cell);
      }
      rowCount(row, parameter, true);
      get("#optimization-ranges").append(row);
    }
    count();
  }
  function convert(parameter, value) {
    return parameter.type === "bool" ? value === "true"
      : ["int", "integer"].includes(parameter.type) ? Number(value) : value.trim();
  }
  function fixedParameters() {
    if (!strategy) return null;
    const rows = Array.from(get("#optimization-ranges").rows);
    const counts = rows.map((row, index) => rowCount(row, strategy.parameters[index]));
    if (counts.some((value) => value !== 1n)) return null;
    // A one-combination grid uses the normal backtest execution/progress path.
    // No separate mode or parameter draft can diverge from the grid.
    return Object.fromEntries(rows.map((row, index) => {
      const parameter = strategy.parameters[index];
      return [parameter.name, convert(parameter, row.querySelector('[data-range="start"]').value)];
    }));
  }
  async function start(payload) {
    if (workerState !== "ready") throw new Error("Load worker options successfully before starting optimization. Use Retry worker options.");
    remember();
    const parameter_ranges = {};
    for (const parameter of strategy.parameters) {
      const spec = drafts.get(strategy.id)[parameter.name];
      parameter_ranges[parameter.name] = { start: convert(parameter, spec.start), end: convert(parameter, spec.end), step: parameter.type === "Decimal" ? spec.step.trim() : Number(spec.step) };
    }
    const { strategy_parameters, ...settings } = payload;
    let job;
    try {
      job = await read("/api/backtests", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...settings, method: "exhaustive", parameter_ranges, workers: Number(get("#optimization-workers").value), reuse_results: get("#optimization-reuse").checked,
          automatic_prop: get("#optimization-automatic-prop").checked }) });
    } catch (error) {
      if (error instanceof TypeError || error instanceof SyntaxError) throw new Error("Completion is unconfirmed. Check optimization history before starting another job; the request was not retried.");
      throw error;
    }
    location.hash = `#backtests/batches/${job.id}`;
  }
  function pagination() {
    get("#optimization-page").textContent = total ? `${offset + 1}–${Math.min(total, offset + pageSize())} of ${total}` : "No saved results yet";
    get("#optimization-previous").disabled = offset === 0;
    get("#optimization-next").disabled = offset + pageSize() >= total;
  }
  function results(job, page) {
    const profile = job.default_prop_profile;
    const apexSlots = Number(profile?.settings?.SLOTS);
    const lucidSlots = Number(profile?.companions?.find((item) => item.settings?.ACCOUNT_TYPE === 'LucidFlex')?.settings?.SLOTS);
    const table = get("#optimization-results");
    const header = node("tr");
    const varying = new Set(Object.keys(job.axes).filter((name) => job.axes[name].length > 1).map((name) => `param.${name}`));
    const legend = get("#optimization-parameter-legend");
    legend.hidden = false;
    legend.textContent = varying.size
      ? `Highlighted columns vary across trials: ${Array.from(varying, (key) => label(key.slice(6))).join(", ")}. The default view shows varied parameters and all metrics. Use Columns to show, freeze or reorder columns.`
      : "All strategy parameters are fixed for this run and hidden by default. All metrics are shown; use Columns to show parameters.";
    const parameters = Object.keys(job.axes).map((name) => [`param.${name}`, label(name)]);
    const columns = [...parameters.filter(([key]) => varying.has(key)), ["trial", "Trial"],
      ...(job.metric_columns.includes("historical_net") ? [["historical_net", metricLabel('historical_net')]] : []),
      ...parameters.filter(([key]) => !varying.has(key)),
      ...job.metric_columns.filter((name) => name !== "historical_net").map((name) => [name, metricLabel(name)]), ["run_id", "Backtest report"]];
    for (const [key, title] of columns) {
      const th = node("th");
      th.scope = "col";
      th.dataset.column = key;
      th.setAttribute("aria-sort", sort === sortKey(key) ? direction === "asc" ? "ascending" : "descending" : "none");
      const button = node("button", `${title}${sort === sortKey(key) ? direction === "asc" ? " ↑" : " ↓" : " ↕"}`);
      button.type = "button";
      if (varying.has(key)) {
        th.classList.add("optimization-varying-parameter");
        th.title = `${job.axes[key.slice(6)].length} values in this optimization grid`;
      }
      button.onclick = () => { const chosen=sortKey(key);direction = sort === chosen && direction === "asc" ? "desc" : "asc"; sort = chosen; offset = 0; refresh(); };
      th.append(button);
      header.append(th);
    }
    table.tHead.replaceChildren(header);
    table.tBodies[0].replaceChildren();
    for (const row of page.items) {
      const tr = node("tr");
      for (const [key] of columns) {
        const td = node("td");
        td.dataset.column = key;
        if (varying.has(key)) td.classList.add("optimization-varying-parameter");
        if(key==='lucid_historical_net'){
          td.classList.add('optimization-prop-result');
          const item=row.prop_companions?.[0];
          const value=slotNet(row.metrics.lucid_historical_net,lucidSlots);
          if(item&&item.status==='complete'){const a=node('a',value);a.href=`#backtests/prop/job/${item.id}`;td.append(a);}
          else td.append(node('span',value),...(item?.status==='deleted'?[node('small','Prop report deleted','field-help')]:[]));
          if(row.lucid_refresh&&['queued','running','incompatible','error'].includes(item?.status)){td.append(node('small',['queued','running'].includes(item.status)?'Lucid analysis pending':item.status==='incompatible'?'Lucid source check rejected':'Lucid analysis failed','field-help'));}
          if(item?.reason||(['queued','running'].includes(item?.status)&&item?.progress))td.append(node('small',item.reason||item.progress,'field-help'));
          if(item?.model_version)td.title=item.model_version;
        } else if (key === "historical_net" && row.prop_report_deleted) {
          td.append(node("span", slotNet(row.metrics.historical_net,apexSlots)), node("small", "Prop report deleted", "field-help"));
        } else if (key === "historical_net" && row.prop_analysis) {
          td.classList.add("optimization-prop-result");
          const item=row.prop_analysis,value=slotNet(row.metrics.historical_net,apexSlots);
          if(item.id&&item.status==='complete'){
            const link=node('a',value);link.href=`#backtests/prop/job/${item.id}`;
            link.setAttribute('aria-label',`Apex historical net per slot ${value}; open default prop analysis`);td.append(link);
          }else td.append(node('span',value));
          if(row.apex_refresh&&['queued','running','incompatible','error'].includes(item.status))td.append(node('small',['queued','running'].includes(item.status)?'Apex analysis pending':item.status==='incompatible'?'Apex source check rejected':'Apex analysis failed','field-help'));
          if(item.reason||(['queued','running'].includes(item.status)&&item.progress))td.append(node('small',item.reason||item.progress,'field-help'));
          if(item.model_version)td.title=item.model_version;
        } else if (key === "run_id") {
          if (row.backtest_deleted) {
            td.append(node("span", "Backtest deleted", "muted"), node("small", row.run_id, "field-help"));
          } else {
            const link = node("a", row.run_id);
            link.href = `#backtests/report/${row.run_id}`;
            td.append(link);
          }
          if (row.execution?.reused) td.append(node("small", "Reused saved trial", "field-help"));
        } else if (key === 'historical_net') {
          td.textContent = slotNet(row.metrics.historical_net,apexSlots);
        } else if (key === 'max_drawdown_duration_seconds') {
          const days=row.display_metrics?.max_drawdown_duration_trading_days;
          td.textContent=days==null?'N/A':String(days);
          td.title='Elapsed weekday trading days from equity peak to recovery or period end; weekends excluded, same-session drawdowns are 0 days.';
        } else {
          const value = key === "trial" ? row.trial : key.startsWith("param.") ? row.parameters[key.slice(6)] : row.metrics[key];
          td.textContent = value == null ? "N/A" : ['win_rate_pct','max_drawdown_pct'].includes(key) ? Number(value).toFixed(2) : String(value);
        }
        if(['historical_net','lucid_historical_net'].includes(key)){
          const slots=key==='historical_net'?apexSlots:lucidSlots;
          td.title=[td.title,Number.isInteger(slots)&&slots>0?`USD per slot; saved analysis total divided by ${slots} slots.`:'Saved account slot count unavailable.'].filter(Boolean).join(' · ');
        }
        tr.append(td);
      }
      table.tBodies[0].append(tr);
    }
    frozenColumns.configure(job.strategy.id, columns, columns.filter(([key]) => !key.startsWith('param.') || varying.has(key)).map(([key]) => key));
    get("#optimization-sort-note").hidden = false;
    get("#optimization-sort-note").textContent = `Sorted by ${columns.find(([key]) => sortKey(key) === sort)?.[1] || sort} · ${direction === "asc" ? "ascending" : "descending"}.`;
    const download = get("#optimization-download");
    download.href = `/api/backtests/batches/${job.id}/exports/results?${new URLSearchParams({sort, direction,prop_revision:page.prop_revision||0})}`;
    const originalDownload=get('#optimization-original-download');
    originalDownload.href=`/api/backtests/batches/${job.id}/exports/results?${new URLSearchParams({sort,direction,prop_revision:0})}`;
    originalDownload.hidden=!(page.prop_revision>0);
    download.hidden = false;
    total = page.total;
    pagination();
    pinHeaders();
  }
  async function refresh() {
    clearTimeout(timer);
    const current = ++version;
    try {
      if (!jobId) {
        get("#optimization-parameter-legend").hidden = true;
        const history = await read(`/api/backtests/batches?${new URLSearchParams({offset, limit: 25})}`);
        if (current !== version) return;
        if (offset && !history.items.length && history.total) {
          offset = Math.floor((history.total - 1) / 25) * 25;
          return refresh();
        }
        if (!history.total) offset = 0;
        get("#optimization-title").textContent = "Backtest activity";
        get("#optimization-context").textContent = "Reopen running jobs and durable results.";
        get("#optimization-status").textContent = history.total ? "Select a job to inspect its grid and results." : "No backtest batches yet. Use New backtest to run a parameter sweep.";
        const table = get("#optimization-results");
        const header = node("tr");
        for (const title of ["Created · UTC", "Strategy", "Status", "Completed trials", "Actions"]) header.append(node("th", title));
        table.tHead.replaceChildren(header);
        table.tBodies[0].replaceChildren();
        for (const job of history.items) {
          const row = node("tr"), cell = node("td"), link = node("a", job.created_at_utc);
          link.href = campaignRoute(job) || `#backtests/batches/${job.id}`;
          cell.append(link);
          row.append(cell, node("td", strategyDisplayName(job.strategy.id, label(job.strategy.id))), node("td", job.status), node("td", `${job.completed_trials} / ${job.total_trials}`));
          const actions = node("td"), button = node("button", "Delete activity and reports", "button danger");
          button.type = "button";
          button.dataset.deleteActivity = job.id;
          deletionButton(button, job);
          const cancel = node("button", "Cancel queued activity", "button secondary");
          cancel.type = "button";
          cancellationButton(cancel, job);
          actions.append(cancel, button);
          row.append(actions);
          table.tBodies[0].append(row);
        }
        total = history.total;
        pagination();
        pinHeaders();
        if (history.items.some((job) => ["queued", "running"].includes(job.status))) timer = setTimeout(refresh, 1500);
        return;
      }
      const job = await read(`/api/backtests/batches/${jobId}`);
      if (current !== version) return;
      if (campaignRoute(job)) {
        location.replace(campaignRoute(job));
        return;
      }
      const [page, lucid, prop] = await Promise.all([
        read(`/api/backtests/batches/${jobId}/results?${new URLSearchParams({sort, direction, offset, limit: 50})}`),
        read(`/api/backtests/batches/${jobId}/lucid-refresh`),
        read(`/api/backtests/batches/${jobId}/prop-refresh`),
      ]);
      if (current !== version) return;
      cancellationButton(get("#optimization-cancel"), job);
      const deleteButton = get("#optimization-delete");
      deleteButton.hidden = false;
      deletionButton(deleteButton, job);
      const hasLucid=job.default_prop_profile?.companions?.some(p=>p.settings?.ACCOUNT_TYPE==='LucidFlex');
      get('#optimization-lucid-refresh').hidden=!job.default_prop_profile;
      get('#optimization-lucid-run').hidden=!hasLucid;
      get('#optimization-prop-run').disabled=lucidBusy||['queued','running','deleting'].includes(job.status);
      get('#optimization-prop-run').textContent=lucidBusy?'Checking sources and queueing prop analyses…':'Refresh all unavailable prop results';
      get('#optimization-prop-status').textContent=Object.entries(prop.accounts).map(([name,s])=>`${name==='apex'?'Apex':'Lucid'}: ${s.available} / ${s.total} available · ${s.pending} pending · ${s.unavailable} unavailable${s.failed?` · ${s.failed} failed`:''}`).join(' | ');
      get('#optimization-lucid-run').disabled=lucidBusy||['queued','running','deleting'].includes(job.status);
      get('#optimization-lucid-run').textContent=lucidBusy?'Checking sources and queueing Lucid…':'Refresh unavailable Lucid results';
      get('#optimization-lucid-status').textContent=`${lucid.available} / ${lucid.total} Lucid values available · ${lucid.refreshed} updated · ${lucid.pending} pending · ${lucid.unavailable} unavailable${lucid.failed?` · ${lucid.failed} failed`:''}. Original backtests, reports and trial snapshots are preserved.`;
      get("#optimization-title").textContent = "Backtest batch results";
      const profile = job.default_prop_profile?.settings;
      const research=job.research;
      get("#optimization-context").textContent = `${research?`IS only · ${research.plan.is_start} → ${research.plan.is_end} · OOS held out: ${research.plan.oos_start} → ${research.plan.oos_end}. Open an individual IS report to select its parameters for a manual OOS test. `:'Legacy job · no declared holdout. '}${job.dataset.name} · ${strategyDisplayName(job.strategy.id, label(job.strategy.id))} · ${job.id}${profile ? ` · Historical net: Apex 50K EOD, ${profile.SLOTS} slots, $${profile.EVAL_PRICE} evaluation + $${profile.ACTIVATION_FEE} activation, selected period only. Native close-only excursion fallback.` : ""}`;
      const execution = `${job.worker_count || 1} ${job.worker_count > 1 ? "worker processes" : "worker · serial"}${job.elapsed_seconds == null ? "" : ` · ${job.elapsed_seconds.toFixed(1)}s elapsed`}${job.engine_identity ? ` · ${job.reused_trials || 0} reused · ${job.completed_trials - (job.reused_trials || 0)} computed` : ""}`;
      const activeTrials = job.active_trials?.length ? ` · active trials ${job.active_trials.map((trial) => `${trial.trial} (${trial.stage?.startsWith("prop_simulation:") ? trial.stage.slice("prop_simulation: ".length) : `${trial.bars_processed}/${trial.total_bars} bars`})`).join(", ")}` : "";
      get("#optimization-status").textContent = `${job.status.toUpperCase()}${job.cancellation_reason ? " · " + job.cancellation_reason : ""}${job.prop_error_trials ? ` · ${job.prop_error_trials} prop calculation errors` : ""} · ${job.completed_trials} / ${job.total_trials} trials saved · ${execution} · ${job.stage.replaceAll("_", " ")}${job.status === "running" ? activeTrials : ""}${job.error ? ` · ${job.error}` : ""}. Click any column heading to sort ascending or descending. ${profile ? "Historical net uses USD per slot after acquisition fees; backtest monetary metrics use CU;" : "Monetary metrics use CU;"} drawdown duration uses weekday trading days. CSV retains raw account totals and duration seconds. N/A sorts last. Completed trials remain available if a job fails or is interrupted.`;
      const resume = get("#optimization-resume");
      resume.hidden = !["failed", "interrupted"].includes(job.status) && !(job.status === "cancelled" && job.stop_requested_at_utc);
      resume.disabled = resumeBusy || deleteBusy || cancelBusy;
      resume.textContent = job.completed_trials < job.total_trials
        ? `Resume remaining ${job.total_trials - job.completed_trials} trials` : "Finalize saved results";
      get("#optimization-provenance").hidden = false;
      get("#optimization-settings-used").textContent = JSON.stringify({request: job.request, default_prop_profile: job.default_prop_profile, worker_count: job.worker_count || 1, engine_identity: job.engine_identity, prepared_data: job.prepared_data, cached_feature_series: job.cached_feature_series, preparation_seconds: job.preparation_seconds, temporary_bytes: job.temporary_bytes, reused_trials: job.reused_trials || 0, report_detail: job.report_detail || "Legacy job; see each backtest report for retained detail", axes: job.axes, dataset: job.dataset, strategy: job.strategy, execution_settings: job.execution_settings, previous_attempts: job.previous_attempts || [], cancelled_at_utc: job.cancelled_at_utc, cancellation_reason: job.cancellation_reason}, null, 2);
      results(job, page);
      if (["queued", "running"].includes(job.status)||prop.pending) timer = setTimeout(refresh, 1500);
    } catch (error) {
      if (current !== version) return;
      get("#optimization-status").textContent = `Could not refresh: ${errorMessage(error)}. Saved results below may be stale. Retrying…`;
      timer = setTimeout(refresh, 3000);
    }
  }
  function navigate() {
    ++version;
    clearTimeout(timer);
    const match=location.hash.match(/^#backtests\/batches(?:\/([0-9a-f]{32}))?$/) || location.hash.match(/^#optimizations(?:\/([0-9a-f]{32}))?$/);
    const active=Boolean(match);
    get("#optimization-panel").hidden = !active;
    frozenColumns.clear();
    get("#optimization-sort-note").hidden = true;
    get('#optimization-lucid-refresh').hidden=true;
    if (!active) return;
    jobId = match?.[1] || null;
    offset = 0; sort = "trial"; direction = "asc";
    get("#optimization-provenance").hidden = true;
    get("#optimization-download").hidden = true;
    get("#optimization-delete").hidden = true;
    get("#optimization-cancel").hidden = true;
    get("#optimization-cancel-status").hidden = true;
    get("#optimization-resume").hidden = true;
    get("#optimization-resume-error").hidden = true;
    get("#optimization-status").replaceChildren(window.portalLoading.message("Loading results…"));
    get("#optimization-results").tHead.replaceChildren();
    get("#optimization-results").tBodies[0].replaceChildren();
    get("#optimization-parameter-legend").hidden = true;
    refresh();
  }
  get("#optimization-previous").onclick = () => { offset = Math.max(0, offset - pageSize()); refresh(); };
  get("#optimization-next").onclick = () => { offset += pageSize(); refresh(); };
  get("#optimization-workers-retry").onclick = () => { void loadSettings(); };
  get('#optimization-lucid-run').onclick=async()=>{
    if(lucidBusy||!jobId)return;
    const id=jobId;lucidBusy=true;
    get('#optimization-lucid-run').disabled=true;
    get('#optimization-lucid-error').hidden=true;
    get('#optimization-lucid-status').textContent='Checking saved sources and looking for matching Lucid reports…';
    try{
      await read(`/api/backtests/batches/${id}/lucid-refresh`,{method:'POST'});
    }catch(error){
      if(jobId===id){get('#optimization-lucid-error').textContent=errorMessage(error);get('#optimization-lucid-error').hidden=false;}
    }finally{
      lucidBusy=false;
      if(jobId===id&&!get('#optimization-panel').hidden)await refresh();
    }
  };
  get('#optimization-prop-run').onclick=async()=>{
    if(lucidBusy||!jobId)return;
    const id=jobId;lucidBusy=true;
    get('#optimization-prop-run').disabled=true;
    get('#optimization-lucid-run').disabled=true;
    get('#optimization-lucid-error').hidden=true;
    get('#optimization-prop-status').textContent='Checking saved Apex and Lucid sources and looking for verified reports…';
    try{await read(`/api/backtests/batches/${id}/prop-refresh`,{method:'POST'});}
    catch(error){if(jobId===id){get('#optimization-lucid-error').textContent=errorMessage(error);get('#optimization-lucid-error').hidden=false;}}
    finally{lucidBusy=false;if(jobId===id&&!get('#optimization-panel').hidden)await refresh();}
  };
  get("#optimization-resume").onclick = async () => {
    if (resumeBusy || deleteBusy || cancelBusy || !jobId) return;
    const id = jobId;
    resumeBusy = true;
    get("#optimization-resume").disabled = true;
    get("#optimization-resume-error").hidden = true;
    try {
      await read(`/api/backtests/batches/${id}/resume`, {method: "POST"});
      if (jobId === id) await refresh();
    } catch (error) {
      if (jobId === id) {
        get("#optimization-resume-error").textContent = `Could not resume: ${errorMessage(error)}`;
        get("#optimization-resume-error").hidden = false;
      }
    } finally {
      resumeBusy = false;
      get("#optimization-resume").disabled = false;
    }
  };
  window.optimizations = { configure, fixedParameters, start, loadSettings,
    multipleConfigurations: () => combinationCount > 1n, workersReady: () => workerState === "ready" };
  window.addEventListener("hashchange", navigate);
  navigate();
})();
