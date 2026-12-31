"use strict";
(() => {
  const host = document.querySelector("#fixed-sessions");
  const base = "/api/research-sessions";
  const $ = selector => host.querySelector(selector);
  const element = (tag, text) => Object.assign(document.createElement(tag), {textContent: text});
  const link = (name, href) => Object.assign(element("a", name), {href});
  const stamp = utc => new Date(utc).toLocaleString(undefined, {timeZoneName: "short"});
  let version = 0, timer, pendingStudy;
  const events = window.researchEvents;

  async function api(path, body, raw=false) {
    const response = await fetch(base + path, body ? {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
    } : {cache: "no-store"});
    if (raw && response.ok) return response.text();
    const data = await response.json();
    if (!response.ok) throw Error(Array.isArray(data.detail)
      ? data.detail.map(x => x.loc.slice(1).join(" ") + " — " + x.msg).join(". ") : data.detail);
    return data;
  }

  function form({datasets,codex_approval,discovery,studies}) {
    const field = (label, name, value, type="number") =>
      `<label>${label}<input required type="${type}" name="${name}" value="${value}"></label>`;
    const group = (name, content) => `<fieldset><legend>${name}</legend>${content}</fieldset>`;
    const panel = document.createElement("form");
    panel.className = "panel";
    panel.innerHTML = `<h2>Research session</h2>
      <p>Synthetic MNQ · development only. The portal continues running after you close this tab.</p>
      <label>Session type<select name="mode">
        <option value="fixed">Fixed grid</option><option value="adaptive">Adaptive planner</option>
        <option value="discovery">Sourced hypotheses</option>
        <option value="study">Event study</option>
      </select></label>
      ${group("Mandate", field("Research question","purpose","Check the six green-bar configurations","text")+
        '<label>Source<select name="dataset" required></select></label>')}
      ${group("Source dates · Chicago", field("Development start","is_start","2026-01-05","date")+
        field("Development end","is_end","2026-01-06","date")+field("Held out from","oos_start","2026-01-07","date")+
        field("Held out through","oos_end","2026-01-07","date"))}
      <fieldset id="planner-controls" hidden disabled>
        <legend>Approved planner actions</legend>
        <label>Planner<select name="adapter"><option value="scripted">Scripted · offline</option></select></label>
        ${field("Proposal limit","calls",3)}${field("Repairs per action","repairs",1)}
        <div class="planner-strategies">
          <label><input type="checkbox" name="strategies" value="consecutive_green_hold" checked>Consecutive green bars</label>
          <label><input type="checkbox" name="strategies" value="vwap_pullback_adx" checked>VWAP pullback ADX</label>
        </div>
        <p id="planner-explanation"></p>
      </fieldset>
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
    const note = element("p","");
    panel.append(note);
    const discoveryBox = window.researchDiscovery.controls(panel,discovery);
    const study = events.controls(panel,studies);
    function sources(list) {
      select.replaceChildren();
      list.forEach(d => select.add(new Option(d.name+" · "+d.bars+" bars", d.id)));
      note.textContent = "";
      if (!list.length) {
        select.add(new Option("Import a synthetic fixture first", ""));
        note.textContent = "Import the reviewed "+(!study.box.hidden ? "synthetic event fixture" : discoveryBox.hidden ? "SYNTHETIC MNQ CSV" : "SYNTHETIC-OPEN.csv")+" in Datasets, then return here.";
      }
    }
    sources(datasets);
    const preview = $("#session-preview"), start = $("button.primary");
    const fields = panel.elements;
    const fixed = fields.gMin.closest("fieldset");
    const planner = $("#planner-controls");
    const codex = new Option("Codex · ChatGPT","codex");
    codex.disabled = !codex_approval;
    fields.adapter.add(codex);
    function explain() {
      if (!discoveryBox.hidden && fields.adapter.value==="scripted") {
        $("#planner-explanation").textContent="Offline control · propose the first untried reversal. The question stays local.";
        return;
      }
      $("#planner-explanation").textContent = fields.adapter.value === "scripted"
        ? "Offline policy, no model calls. Compare strategies after a positive result, otherwise check another setting. The research question is a local label." +
          (codex_approval ? "" : " To enable Codex, configure ALPHAQUEST_CODEX_CLI on the pilot server.")
        : "Uses the server’s ChatGPT sign-in. Each proposal uses Codex allowance. AlphaQuest pauses if included usage is unavailable or low. No API key fallback. Check account-level credits and billing settings before starting.";
    }
    fields.adapter.onchange = explain;
    fields.mode.onchange = () => {
      const discover = fields.mode.value === "discovery";
      const measuring = fields.mode.value === "study";
      const studyChanged = study.box.hidden === measuring;
      if (!measuring) {
        for (const key of ["trigger","latest","primary"]) fields[key].disabled=false;
      }
      study.box.disabled = study.box.hidden = !measuring;
      for (const key of ["capital","executions"]) fields[key].closest("label").hidden=measuring;
      if (!measuring) {
        select.disabled=false;
        pendingStudy=null;
      }
      const adaptive = fields.mode.value !== "fixed";
      fixed.disabled = fixed.hidden = adaptive;
      planner.disabled = planner.hidden = !adaptive || measuring;
      const changed = discoveryBox.hidden === discover;
      discoveryBox.disabled = discoveryBox.hidden = !discover;
      if (changed || studyChanged) sources(measuring ? studies : discover ? discovery.datasets : datasets);
      $(".planner-strategies").hidden=discover;
      fields.executions.value = discover ? 2 : adaptive ? 4 : 6;
      if (changed || studyChanged) {
        fields.calls.value = discover ? 1 : 3;
        fields.repairs.value = discover ? 0 : 1;
        fields.workers.value = 1;
      }
      for(const key of ["calls","repairs","workers","executions","is_start","is_end","oos_start","oos_end"]) {
        fields[key].readOnly=discover || measuring;
        if ((discover || studyChanged) && fields[key].type==="date") fields[key].value=fields[key].defaultValue;
      }
      study.sync();
      const titles = {fixed:"Check the six green-bar configurations",adaptive:"Compare development results after costs",
        discovery:"Opening-range continuation after a VWAP pullback",study:"Does the opening signal improve on matched opportunities?"};
      if (Object.values(titles).includes(fields.purpose.value)) {
        fields.purpose.value = titles[fields.mode.value];
      }
      explain();
    };
    let generation = 0;
    panel.oninput = () => {generation++; start.hidden = true; preview.replaceChildren();};
    if (pendingStudy) {
      fields.mode.value="study";
      fields.mode.onchange();
      events.configure(fields,pendingStudy);
      note.textContent="Linked to "+pendingStudy.item.revision+" · change session type to detach.";
    }
    panel.onsubmit = async event => {
      event.preventDefault();
      panel.oninput();
      const current = generation;
      const values = Object.fromEntries(new FormData(panel));
      const axis = (start, end) => ({start:+start, end:+end, step:+start === +end ? 0 : 1});
      const {is_start,is_end,oos_start,oos_end} = values;
      let mandate = {version:"fixed-is-v1", purpose: values.purpose, grid: {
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
      if (values.mode==="study") {
        mandate=events.mandate(fields,pendingStudy);
      } else if (values.mode !== "fixed") {
        mandate.version = "adaptive-is-v1";
        mandate.grid.strategy_id = "planner";
        mandate.grid.parameter_ranges = {};
        mandate.planner = {adapter:values.adapter, strategies:new FormData(panel).getAll("strategies"),
          max_calls:+values.calls, repairs:+values.repairs};
        if (values.adapter === "codex") mandate.planner.approval = codex_approval;
        if (values.mode==="discovery") window.researchDiscovery.configure(panel,discovery,mandate);
      }
      try {
        const response=await api("/preview",mandate);
        const {preview_sha256, budget:b, plan, menu, axes, planner_policy:policy, discovery:d} = response;
        if (current !== generation) return;
        preview.textContent = `${b.executions} runs · ${plan.is_bars} development bars · ${b.workers} ${b.workers === 1 ? "worker" : "workers"} · ${(b.reserved_bytes/1048576).toFixed(2)} MiB reserved · $${b.external_usd} external spend. No stress, OOS or prop runs.`;
        if (menu) {
          preview.textContent = `Up to ${b.executions} runs in ${b.executions/2} grids · ${plan.is_bars} development bars · ${(b.reserved_bytes/1048576).toFixed(2)} MiB reserved · ${policy.grant ? "ChatGPT allowance" : "offline"}`;
          if (d) preview.textContent = `${d.match ? "No duplicate trials" : "One grid · 2 trials"} · ${plan.is_bars} development bars · ${(b.reserved_bytes/1048576).toFixed(2)} MiB reserved · ${policy.grant ? "ChatGPT allowance" : "offline"}`;
          preview.append(element("p",d ? policy.model+" · one rival proposal, no repairs. No OOS, prop or stress runs." :
            `${policy.model} · at most ${policy.max_calls} proposals including repairs. No OOS, prop or stress runs.`));
          for (const [code,label] of Object.entries(menu)) preview.append(element("div",code+" · "+label));
          const options = document.createElement("details");
          options.append(element("summary","Inspect all approved parameters"),element("pre",JSON.stringify(axes,null,2)));
          preview.append(options);
          if (d) window.researchDiscovery.preview(preview,d);
          if (policy.grant) {
            preview.append(element("p",d ?
              "Codex receives the public rule, scoped aliases, revision, approved evidence categories, past reversal rules, net USD, trade counts, claim codes and remaining quota. Documents, names and raw prices stay local." :
              "Codex receives option descriptions, random scope, revision, development bar count, net USD, trade counts, claims, remaining trials and correction codes. Raw prices and operator text stay local."));
            const policyView = element("details","");
            policyView.append(element("summary","Codex permissions and limits"),element("pre",JSON.stringify(policy.grant,null,2)));
            preview.append(policyView);
          }
        }
        if (response.study) events.preview(preview,response);
        const body = {mandate, preview_sha256, request_id:crypto.randomUUID(), confirmed_executions:b.executions};
        start.hidden = false;
        start.onclick = async () => {
          start.disabled = true;
          try { const item = await api("",body); pendingStudy=null; location.hash = "#research/"+item.id; }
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
      element("strong",s.action==="research_program" ? "Autonomous program · "+s.status : s.action==="market_research" ? "Market research · "+s.status :
        s.night ? "Overnight research · "+s.status : s.validation ? "Statistical validation · "+s.status : s.recipe ? "Generated strategy · "+s.status : s.study ? "Event study · "+s.status : s.discovery && s.status==="complete" && s.discovery.match ?
        "Complete · prior evidence reused · no duplicate trials" : `${s.status} · ${s.completed_trials} / ${s.budget.executions} trials`),
      element("p",`${s.dataset_name} · ${s.plan.is_start} to ${s.plan.is_end} · ${s.plan.is_bars} ${s.validation?"synthetic bank":"development"} bars`),
      element("p",`Started ${stamp(s.created_at_utc)} · cutoff ${stamp(s.cutoff_utc)} · deadline ${stamp(s.deadline_utc)}`));
    if (s.children) {
      panel.append(element("h3",s.planner_policy.model+" · decision trace"));
      for (const x of s.exchanges) {
        const proposal = x.proposal;
        const message = proposal && s.discovery ? [proposal.trigger,proposal.latest,proposal.horizon+" min",proposal.mechanism].join(" · ").replaceAll("_"," ") : proposal
          ? [proposal.reason, s.menu[proposal.option] || proposal.action, proposal.claims.join(", ")].filter(Boolean).join(" · ")
          : x.outcome.replaceAll("_"," ");
        panel.append(element("p",`${x.attempt}. ${message}`));
      }
      for (const c of s.children) panel.append(link("Open "+c.option+" grid","#backtests/batches/"+c.job_id));
      if (s.planner_policy.adapter === "codex") {
        const turns = s.exchanges.filter(x=>x.turn_requested);
        const tokens = turns.map(x=>x.tokens?.totalTokens);
        panel.append(element("p",`ChatGPT sign-in · ${turns.length} Codex turn${turns.length===1?"":"s"} requested · ${tokens.length && tokens.every(Number.isInteger) ? tokens.reduce((n,v)=>n+v,0)+" reported tokens" : "usage unavailable"} · no API fallback`));
        if (s.usage?.codex_turns_unknown) panel.append(element("p","Usage is unknown for one or more turns. Interrupted turns are never retried automatically."));
      } else panel.append(element("p",`${s.wallet.calls} proposal${s.wallet.calls===1?"":"s"} · $${s.wallet.spent/1e9} spent · $${s.wallet.reserved/1e9} reserved · $${s.wallet.uncertain/1e9} uncertain`));
    }
    if (s.job_id) panel.append(link("Open backtest batch","#backtests/batches/"+s.job_id));
    if (["queued","running","draining"].includes(s.status)) {
      const remaining = Math.max(0, Math.ceil((Date.parse(s.cutoff_utc)-Date.now())/1000));
      const state = s.stop_reason ? "Draining active work" : s.waiting_for_workers ? "Waiting for shared workers" :
        s.night ? (s.action==="research_program"?"Program · ":s.action==="market_research" ? "Market research · " : "Overnight · ")+(s.stages.find(x=>!s.records[x]) || "Publishing").replaceAll("_"," ") :
        s.validation ? (s.dispatches.outer ? "Replaying frozen choices" : "Checking training windows") :
        s.recipe ? "Checking generated strategy" :
        s.study ? (s.status==="queued" ? "Queued study" : "Measuring development events") :
        s.status === "queued" ? "Waiting for the backtest queue" : "Running the development grid";
      const stage = s.quota_pause && !s.stop_reason ? `Paused · ${s.quota_pause.reason.replaceAll("_"," ")} · checking again at ${stamp(s.quota_pause.retry_at_utc)}` :
        s.step==="planning" && !s.stop_reason ? "Checking the next decision" : state;
      const dispatched = s.night ? Object.keys(s.records).length + Number(!!s.pending) : s.validation ? Object.values(s.dispatches).reduce((a,b)=>a+b,0) : (s.children?.length || 0)*2 + Object.keys(s.dispatches).length;
      panel.append(element("p", `${stage} · ${remaining}s to cutoff · ${dispatched} dispatched · ${(s.budget.reserved_bytes/1048576).toFixed(2)} MiB reserved`));
      if (s.night) {
        if (s.night.qualification) panel.append(element("p",(s.pending?.completed||0)+" of "+s.budget.paths+
          (s.night.qualification.calibration?" synthetic markets":" randomized searches")+" complete"));
        else if (s.night.audit) panel.append(element("p",(s.pending?.completed||0)+" of "+s.mandate.null_runs+" randomized searches complete"));
        if (s.budget.calls) panel.append(element("p",s.turns.length+" of "+s.budget.calls+" Codex requests reserved"));
        for (const name of s.stages) {
          const row=s.records[name];
          if (!row) break;
          const label=name.replaceAll("_"," ")+" · "+row.result.replaceAll("_"," ");
          panel.append(row.child ? link(label,"#research/"+row.child) : element("p",label));
        }
      }
      const stop = element("button",s.stop_reason ? "Stopping…" : "Stop session");
      stop.className = "button secondary";
      stop.disabled = !!s.stop_reason;
      stop.onclick = async () => {
        stop.disabled = true;
        try {
          // A child may settle between the last poll and the operator's click.
          for (let attempt=0;attempt<3;attempt++) {
            const latest=s.night ? await api(path) : s;
            if (latest.request_sha256!==s.request_sha256 || latest.generation!==s.generation)
              throw Error("Session restarted. Review before stopping.");
            try {
              await api(path+"/stop",{revision:latest.revision});
              break;
            } catch (error) {
              if (!s.night || attempt===2 || error.message!=="Session changed. Refresh before stopping.") throw error;
            }
          }
        } catch (error) {
          stop.disabled=false;
          panel.append(element("p",error.message));
        }
      };
      panel.append(stop);
      timer = setTimeout(() => detail(sid,current).catch(error => panel.append(element("p",error.message))), 750);
      return;
    }
    if (s.reason !== "complete") panel.append(element("p","Session ended · "+s.reason.replaceAll("_"," ")));
    const expense = s.planner_policy?.adapter === "codex" || s.mandate.planner==="codex" ? "ChatGPT usage applies" : `$${s.usage.external_usd} external spend`;
    panel.append(element("p",s.report_error || `${s.usage.verified} verified · ${s.usage.uncertain} uncertain · ${s.usage.released} unused · ${expense}`));
    if (!s.checks) return;
    const report = await api(path+"/report");
    if (current !== version) return;
    if (s.night) {
      if (s.action==="research_program") return window.researchProgram.report(panel,{...report,session:s},base+path,(body,raw)=>api(path+"/advisor",body,raw));
      const settings=await api("/settings");
      const viewer=s.action==="market_research" ? window.researchMarket : window.researchNight;
      if (current===version) viewer.report(panel,report,base+path,settings.enabled);
      return;
    }
    if (s.status === "complete" && !s.market_batch) window.researchEconomics(panel,s,path,api);
    if (s.validation) return window.researchValidation.report(panel,report,base+path);
    if (s.recipe) return window.researchRecipes.report(panel,report,base+path);
    if (s.study) return events.report(panel,report,base+path,api);
    if (s.discovery) {
      let links = {};
      if ((s.decisions || []).some(d=>d.action==="investigate")) {
        try { links=await api(path+"/studies"); }
        catch { panel.append(element("p","Related studies unavailable.")); }
      }
      window.researchDiscovery.report(panel,report,base+path,links,item=>{
        pendingStudy={item,session:s};
        location.hash="#research";
      });
    }
    panel.append(element("p",report.conclusion));
    const table = document.createElement("table");
    table.innerHTML = "<thead><tr><th>Trial</th><th>Green bars</th><th>Hold (min)</th><th>Trades</th><th>Net USD</th></tr></thead>";
    if (s.market_batch) {
      panel.append(link("Open parent market research","#research/"+s.parent_night));
      table.innerHTML = "<thead><tr><th>Trial</th><th>Grid</th><th>Parameter</th><th>Trades</th><th>Net USD</th></tr></thead>";
    }
    if (report.review) {
      table.innerHTML = "<thead><tr><th>Claim</th><th>Grid</th><th>Configuration</th><th>Trades</th><th>Net USD</th></tr></thead>";
      const contrary = report.review.contrary.join(", ") || "none";
      if (report.trials.length || !s.discovery) panel.append(element("p","No trades or nonpositive net USD · "+contrary+". "+report.review.next_step));
    }
    const body = table.createTBody();
    for (const t of report.trials) {
      const row = body.insertRow();
      row.insertCell().append(link(t.claim || String(t.trial),"#backtests/report/"+t.run_id));
      const p = t.parameters;
      const config = t.strategy === "vwap_pullback_adx" ? `Retest ${p.retest_mode}, target swing ${p.target_swing_len}`
        : `${p.green_bar_count} green bars, hold ${p.hold_minutes} min`;
      const values = s.market_batch ? [s.market_batch.replaceAll("_"," "),p.hold_minutes!==undefined ?
        "Hold "+p.hold_minutes+" min" : s.market_batch.startsWith("pivot") ?
        "Target "+p.bo_target_mult+" ATR" : p.take_profit_rr!==undefined ?
        "Target "+p.take_profit_rr+"R" : p.mo_trigger===undefined ?
        "Target swing "+p.target_swing_len : "Trigger "+p.mo_trigger] : t.claim ? [t.option,config] : [p.green_bar_count,p.hold_minutes];
      for (const value of [...values,t.trades,t.net_usd]) {
        row.insertCell().textContent = value;
      }
    }
    const scroll = document.createElement("div");
    scroll.style.overflowX = "auto";
    scroll.append(table);
    if (report.trials.length || !s.discovery) panel.append(scroll);
    for (const kind of ["csv","json","zip"]) panel.append(link("Download "+kind.toUpperCase(),base+path+"/downloads/"+kind));
    if (s.children) {
      const replay = element("button","Replay decisions offline");
      replay.className = "button secondary";
      const output = element("p","");
      output.setAttribute("role","status");
      replay.onclick = async () => {
        try {
          const result = await api(path+"/replay",{});
          const count = result.decisions.filter(d=>d.replayed).length;
          output.textContent = `${count} decision${count===1?"":"s"} reproduced · 0 provider calls · $0.00`;
        } catch (error) { output.textContent = error.message; }
      };
      panel.append(replay,output);
    }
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
      if (settings.enabled) {
        form(settings);
        window.researchNight.controls(host,settings,api);
        window.researchMarket.controls(host,settings,api);
        window.researchValidation.controls(host,settings.banks,api);
      }
      else host.append(element("p","Research sessions are disabled. Saved sessions remain readable."));
      window.researchProgram.planningResult(host,api);
      window.researchProgram.planningStudy(host,api);
      window.researchProgram.blindStudy(host,api);
      window.researchProgram.advisorStudy(host,api);
      if (!history.total) return;
      const list = document.createElement("section");
      list.className = "panel";
      list.append(element("h2","Saved sessions"));
      history.items.forEach(s => list.append(link(`${stamp(s.created_at_utc)} · ${(s.action||"grid").replaceAll("_"," ")} · ${s.mandate.purpose} · ${s.status}`,"#research/"+s.id)));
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
