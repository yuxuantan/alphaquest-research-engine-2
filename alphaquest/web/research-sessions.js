"use strict";
(() => {
  const host = document.querySelector("#fixed-sessions");
  const base = "/api/research-sessions";
  const $ = selector => host.querySelector(selector);
  const element = (tag, text) => Object.assign(document.createElement(tag), {textContent: text});
  const link = (name, href) => Object.assign(element("a", name), {href});
  const stamp = utc => new Date(utc).toLocaleString(undefined, {timeZoneName: "short"});
  let version = 0, timer;

  async function api(path, body) {
    const response = await fetch(base + path, body ? {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
    } : {cache: "no-store"});
    const data = await response.json();
    if (!response.ok) throw Error(Array.isArray(data.detail)
      ? data.detail.map(x => x.loc.slice(1).join(" ") + " — " + x.msg).join(". ") : data.detail);
    return data;
  }

  function form(datasets) {
    const field = (label, name, value, type="number") =>
      `<label>${label}<input required type="${type}" name="${name}" value="${value}"></label>`;
    const group = (name, content) => `<fieldset><legend>${name}</legend>${content}</fieldset>`;
    const panel = document.createElement("form");
    panel.className = "panel";
    panel.innerHTML = `<h2>Fixed research session</h2>
      <p>Offline · synthetic MNQ · development only. The portal continues running after you close this tab.</p>
      ${group("Mandate", field("Research question","purpose","Check the six green-bar configurations","text")+
        '<label>Source<select name="dataset" required></select></label>')}
      ${group("Source dates · Chicago", field("Development start","is_start","2026-01-05","date")+
        field("Development end","is_end","2026-01-06","date")+field("Held out from","oos_start","2026-01-07","date")+
        field("Held out through","oos_end","2026-01-07","date"))}
      ${group("Consecutive green bars · one contract · step 1",field("Minimum bars","gMin",2)+field("Maximum bars","gMax",3)+
        field("Min hold (min)","hMin",2)+field("Max hold (min)","hMax",4))}
      ${group("Execution", field("Initial capital (USD)","capital","50000","text")+field("Slippage (ticks)","slippage",0)+
        field("Commission (USD / side)","commission","0.50","text"))}
      ${group("Limits",field("Execution cap","executions",6)+field("Workers","workers",1)+
        field("Duration (s)","duration_seconds",180)+field("Report reserve (s)","reserve_seconds",15)+
        field("MiB per worker","worker_memory_mib",1024)+field("Artifact MiB","storage_mib",64))}
      <button class="button secondary">Preview plan</button>
      <div aria-live="polite" id="session-preview"></div>
      <button type="button" class="button primary" hidden>Start session</button>`;
    host.append(panel);
    const select = panel.elements.dataset;
    datasets.forEach(d => select.add(new Option(d.name+" · "+d.bars+" bars", d.id)));
    if (!datasets.length) {
      select.add(new Option("Import a synthetic fixture first", ""));
      panel.append(element("p","Import the reviewed SYNTHETIC MNQ CSV in Datasets, then return here."));
    }
    const preview = $("#session-preview"), start = $("button.primary");
    let generation = 0;
    panel.oninput = () => {generation++; start.hidden = true; preview.replaceChildren();};
    panel.onsubmit = async event => {
      event.preventDefault();
      panel.oninput();
      const current = generation;
      const values = Object.fromEntries(new FormData(panel));
      const axis = (start, end) => ({start:+start, end:+end, step:+start === +end ? 0 : 1});
      const {is_start,is_end,oos_start,oos_end} = values;
      const mandate = {version:"fixed-is-v1", purpose: values.purpose, grid: {
        dataset_id:values.dataset, strategy_id:"consecutive_green_hold", method:"exhaustive", workers:+values.workers,
        automatic_prop:false, prepare_data:false, reuse_results:false,
        sample_split:{mode:"dates", is_start,is_end,oos_start,oos_end},
        execution_settings:{initial_capital:values.capital, slippage_ticks:+values.slippage,
                            commission_per_contract_per_side:values.commission},
        parameter_ranges:{green_bar_count:axis(values.gMin,values.gMax), hold_minutes:axis(values.hMin,values.hMax),
                          contracts:axis(1,1)}
      }};
      for (const key of ["executions","duration_seconds","reserve_seconds","worker_memory_mib","storage_mib"]) {
        mandate[key] = Number(values[key]);
      }
      try {
        const {preview_sha256, budget:b, plan} = await api("/preview",mandate);
        if (current !== generation) return;
        preview.textContent = `${b.executions} runs · ${plan.is_bars} development bars · ${b.workers} ${b.workers === 1 ? "worker" : "workers"} · ${(b.reserved_bytes/1048576).toFixed(2)} MiB reserved · $${b.external_usd} external spend. No stress, OOS or prop runs.`;
        const body = {mandate, preview_sha256, request_id:crypto.randomUUID(), confirmed_executions:b.executions};
        start.hidden = false;
        start.onclick = async () => {
          start.disabled = true;
          try { const item = await api("",body); location.hash = "#research/"+item.id; }
          catch (error) { preview.textContent = error.message; }
          finally { start.disabled = false; }
        };
      } catch (error) { if (current === generation) preview.textContent = error.message; }
    };
  }

  async function detail(sid, current) {
    const path = "/"+sid;
    const s = await api(path);
    if (current !== version) return;
    host.hidden = false;
    const panel = document.createElement("section");
    panel.className = "panel";
    host.replaceChildren(panel);
    panel.append(link("← Research sessions","#research"), element("h2",s.mandate.purpose),
      element("strong",`${s.status} · ${s.completed_trials} / ${s.budget.executions} trials`),
      element("p",`${s.dataset_name} · ${s.plan.is_start} to ${s.plan.is_end} · ${s.plan.is_bars} development bars`),
      element("p",`Started ${stamp(s.created_at_utc)} · cutoff ${stamp(s.cutoff_utc)} · deadline ${stamp(s.deadline_utc)}`),
      link("Open backtest batch","#backtests/batches/"+s.job_id));
    if (["queued","running","draining"].includes(s.status)) {
      const remaining = Math.max(0, Math.ceil((Date.parse(s.cutoff_utc)-Date.now())/1000));
      const state = s.stop_reason ? "Draining active trials" : s.waiting_for_workers ? "Waiting for shared workers" :
        s.status === "queued" ? "Waiting for the backtest queue" : "Running the development grid";
      panel.append(element("p", `${state} · ${remaining}s to cutoff · ${Object.keys(s.dispatches).length} dispatched · ${(s.budget.reserved_bytes/1048576).toFixed(2)} MiB reserved · $0.00 external spend`));
      const stop = element("button",s.stop_reason ? "Stopping…" : "Stop session");
      stop.className = "button secondary";
      stop.disabled = !!s.stop_reason;
      stop.onclick = async () => {
        stop.disabled = true;
        try { await api(path+"/stop",{revision:s.revision}); }
        catch (error) {panel.append(element("p",error.message));}
      };
      panel.append(stop);
      timer = setTimeout(() => detail(sid,current).catch(error => panel.append(element("p",error.message))), 750);
      return;
    }
    if (s.reason !== "complete") panel.append(element("p",s.reason));
    panel.append(element("p",s.report_error || `${s.usage.verified} verified · ${s.usage.uncertain} uncertain · ${s.usage.released} unused · $${s.usage.external_usd} external spend`));
    if (!s.checks) return;
    const report = await api(path+"/report");
    panel.append(element("p",report.conclusion));
    const table = document.createElement("table");
    table.innerHTML = "<thead><tr><th>Trial</th><th>Green bars</th><th>Hold (min)</th><th>Trades</th><th>Net USD</th></tr></thead>";
    const body = table.createTBody();
    for (const t of report.trials) {
      const row = body.insertRow();
      row.insertCell().append(link(String(t.trial),"#backtests/report/"+t.run_id));
      for (const value of [t.parameters.green_bar_count,t.parameters.hold_minutes,t.trades,t.net_usd]) {
        row.insertCell().textContent = value;
      }
    }
    const scroll = document.createElement("div");
    scroll.style.overflowX = "auto";
    scroll.append(table);
    panel.append(scroll);
    for (const kind of ["csv","json","zip"]) panel.append(link("Download "+kind.toUpperCase(),base+path+"/downloads/"+kind));
    const ledger = document.createElement("details");
    ledger.append(element("summary","Frozen plan, budget and event ledger"), element("pre",JSON.stringify(s,null,2)));
    panel.append(ledger);
  }

  async function route(offset=0) {
    const current = ++version;
    clearTimeout(timer);
    const match = location.hash.match(/^#research(?:\/([a-f0-9]{32}))?$/);
    if (!match) return;
    host.replaceChildren();
    try {
      if (match[1]) return await detail(match[1], current);
      const [settings, history] = await Promise.all([api("/settings"),api("?offset="+offset)]);
      if (version !== current) return;
      host.hidden = !settings.enabled && !history.total;
      host.nextElementSibling.hidden = !host.hidden;
      if (settings.enabled) form(settings.datasets);
      else host.append(element("p","Fixed research is disabled. Saved sessions remain readable."));
      if (!history.total) return;
      const list = document.createElement("section");
      list.className = "panel";
      list.append(element("h2","Saved sessions"));
      history.items.forEach(s => list.append(link(`${stamp(s.created_at_utc)} · ${s.mandate.purpose} · ${s.status}`,"#research/"+s.id)));
      for (const [text,delta] of [["Previous",-10],["Next",10]]) {
        if (offset+delta < 0 || offset+delta >= history.total) continue;
        const button = element("button",text);
        button.className = "button secondary";
        button.onclick = () => route(offset+delta);
        list.append(button);
      }
      host.append(list);
    } catch (error) {
      if (version === current) {host.hidden = false;host.append(element("p",error.message));}
    }
  }
  window.addEventListener("hashchange",() => route());
  route();
})();
