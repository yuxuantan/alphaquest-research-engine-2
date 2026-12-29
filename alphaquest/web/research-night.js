"use strict";
(() => {
  const node = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});
  const link = (label,href) => Object.assign(node("a",label),{href});
  const button = (label,primary=false) => Object.assign(node("button",label),{
    className:"button "+(primary?"primary":"secondary"),type:"button"});
  const money = x => x==null ? "unresolved" : Number(x).toLocaleString("en-US",{style:"currency",currency:"USD"});
  function details(label,data) {
    const box = node("details","");
    box.append(node("summary",label),node("pre",JSON.stringify(data,null,2)));
    return box;
  }

  function controls(host,settings,api) {
    const box = node("details","");
    box.id = "overnight";
    box.className = "panel";
    box.append(node("summary","Overnight research · synthetic opening study"));
    host.prepend(box);
    box.ontoggle = async () => {
      if (!box.open || box.querySelector("form")) return;
      const form = node("form","");
      box.append(form);
      form.innerHTML = `
        <p>Compare an opening break with a reversal. Measure both before testing one recipe per advancing trigger. Only a positive continuation can enter exploratory account estimates.</p>
        <label>Research purpose<input required maxlength="240" name="purpose" value="Compare synthetic opening controls"></label>
        <fieldset><legend>Development only</legend>
          <label>Reviewed history<select required name="dataset"></select></label>
          <label>Rival trigger<select name="rival"><option value="inside_range">Inside range</option><option value="below_vwap">Below VWAP</option></select></label>
          <label>Planner<select name="planner"><option value="offline">Offline · one tick</option></select></label>
          <label>Window in seconds<input required name="duration" type="number" min="90" max="28800" value="28800"></label>
          <label>Minimum mean receipts · USD<input required name="minimum" type="number" min="1" max="1000000" value="2000"></label>
        </fieldset>
        <p>Stops after exhausting the approved work. One-time eight-hour launches also record a portal heartbeat through the window. Reserves 15 seconds for reporting. Leave the portal service running. The browser can close.</p>
        <fieldset><legend>Independent controls · optional</legend>
          <label>Fixed validation bank<select name="bank"><option value="">None</option></select></label>
          <label>Qualified addition<select name="candidate"><option value="">None</option></select></label>
          <label>Portfolio baseline<select name="baseline"><option value="">None</option></select></label>
        </fieldset>
        <p>These controls use separate evidence. Campaign results cannot qualify the generated rule.</p>
        <label>Start policy<select name="mode"><option value="once">Once</option><option value="calendar">Recurring · offline only</option></select></label>
        <div hidden class="calendar"><fieldset disabled><legend>Local dates · inclusive</legend>
          <label>IANA zone<input required name="zone" value="America/Chicago"></label>
          <label>Start time<input required name="local_time" type="time"></label>
          <label>First date<input required name="first_date" type="date"></label>
          <label>Last date<input required name="expires" type="date"></label>
          <label>Maximum starts<input required name="starts" type="number" min="1" max="31" value="1"></label>
        </fieldset><fieldset disabled><legend>Rolling seven-day limits</legend>
          <label>Executions<input required type="number" name="weekly_executions" min="1" value="2"></label>
          <label>Account work units<input required type="number" name="weekly_work" min="1" value="148"></label>
          <label>Storage · MiB<input required type="number" name="weekly_mib" min="1" value="96"></label>
        </fieldset></div>`;
      const f = form.elements;
      const preview = button("Preview overnight plan");
      preview.type="submit";
      const result = node("div","");
      const scheduled = node("div","");
      const calendar = form.querySelector(".calendar");
      form.append(preview,result);
      box.append(scheduled);
      let serial=0;
      function reset() {
        serial++;
        result.replaceChildren();
        calendar.hidden=f.mode.value==="once";
        for (const group of calendar.querySelectorAll("fieldset")) group.disabled=calendar.hidden;
      }
      form.oninput=reset;
      async function history() {
        const rows=await api("/recurrence");
        scheduled.replaceChildren();
        for (const r of rows) {
          scheduled.append(details((r.enabled?"Enabled":"Inactive")+" · "+r.calendar.local_time+" "+r.calendar.zone+" · "+r.revision.slice(0,8),r));
          if (r.enabled) {
            const revoke=button("Revoke future starts");
            revoke.onclick=async () => {
              try { await api("/recurrence/"+r.revision+"/revoke",{}); await history(); }
              catch(e) {scheduled.append(node("p",e.message));}
            };
            scheduled.append(revoke);
          }
        }
      }
      let options;
      preview.disabled=true;
      form.onsubmit=async event => {
        event.preventDefault();
        reset();
        const current=serial;
        if (!options) return;
        const scheduled=!calendar.hidden;
        const signed=f.planner.value==="codex";
        const mandate={version:"overnight-v1",purpose:f.purpose.value,dataset_id:f.dataset.value,
          planner:f.planner.value,approval:signed?options.approval:null,rival:f.rival.value,
          duration_seconds:+f.duration.value,minimum_receipts_usd:+f.minimum.value,
          validation_id:f.bank.value||null,candidate:options.candidates[f.candidate.value]?.selection,
          baseline:options.candidates[f.baseline.value]?.selection};
        const input=scheduled ? {mandate,zone:f.zone.value,first_date:f.first_date.value,
          local_time:f.local_time.value,expires:f.expires.value,starts:+f.starts.value,
          weekly_executions:+f.weekly_executions.value,weekly_work:+f.weekly_work.value,weekly_mib:+f.weekly_mib.value} : mandate;
        const path=scheduled?"/recurrence":"";
        try {
          const response=await api(path+"/preview",input);
          if (current!==serial) return;
          const {budget:b,night}=scheduled?response.plan:response;
          const id=crypto.randomUUID();
          const body={preview_sha256:response.preview_sha256,confirmed_executions:b.executions,
            ...scheduled?{revision:id.replaceAll("-",""),calendar:input,confirmed_work:b.prop_executions}:{request_id:id,mandate}};
          const confirm=button(scheduled?"Enable recurring starts":signed?"Authorize up to two Codex requests and start":"Start overnight research",true);
          result.append(node("h3","Maximum per launch"),node("strong",[
            b.studies+" studies",b.executions+" strategy executions",b.prop_executions+" account work units",
            b.reserved_bytes/1048576+" MiB",b.calls+" Codex requests"].join(" · ")),
            node("p","Apex 50K EOD · 3 MNQ · 16 IS paths per phase · 30 Funded days · "+money(mandate.minimum_receipts_usd)+" minimum mean receipts. "+night.limitations));
          if (signed) result.append(node("p","ChatGPT sign-in · "+options.grant.model+". Send paired synthetic study means and counts for a stop design, then trade count, net, losses and drawdown for a separate critique. Codex usage applies. No external search or API fallback."));
          if (scheduled) result.append(node("p",response.policy));
          result.append(details("Review exact inputs, limits and transfers",response),confirm);
          confirm.onclick=async () => {
            if (current!==serial) return;
            confirm.disabled=true;
            try {
              const item=await api(path,body);
              if (!scheduled) location.hash="#research/"+item.id;
              else {reset();await history();}
            } catch (e) {result.append(node("p",e.message));confirm.disabled=false;}
          };
        } catch(e) { if (current===serial) result.append(node("p",e.message)); }
      };
      try {
        await history();
        options=await api("/night-options");
        for (const d of settings.studies) f.dataset.add(new Option(d.name,d.id));
        for (const d of settings.banks) f.bank.add(new Option(d.name,d.id));
        if (options.approval) f.planner.add(new Option("Codex · ChatGPT","codex"));
        options.candidates.forEach((item,i)=>{
          const label="Candidate "+item.selection.candidate+" · "+item.label.split(" · ").at(-1)+" · "+item.label.split(" · ")[0];
          for (const select of [f.candidate,f.baseline]) select.add(new Option(label,String(i)));
        });
        if (!settings.studies.length) result.append(node("p","Import a reviewed synthetic opening history to start."));
        else preview.disabled=false;
      } catch(e) {result.append(node("p",e.message));}
    };
  }

  function report(panel,r,base,enabled) {
    const s=r.session,u=s.usage;
    const view=node("div","");
    view.id="morning";
    panel.append(view);
    view.append(node("h2",r.review.headline),node("p",r.conclusion),
      link("Download morning ZIP",base+"/downloads/zip"),link("Branch CSV",base+"/downloads/csv"),
      link("Report JSON",base+"/downloads/json"));
    const table=node("table","");
    const row=(tag,...values)=>{
      const tr=node("tr","");
      for (const v of values) {
        const cell=node(tag,"");
        cell.append(v);
        tr.append(cell);
      }
      table.append(tr);
    };
    row("th","Stage","Result","Evidence","Source");
    for (const stage of s.stages) {
      const x=s.records[stage];
      if (!x) {row("td",stage,"Unfinished","No conclusion","—");continue;}
      const p=x.phases;
      const ev=x.trades!=null ? x.trades+" trades · "+money(x.net_usd)+" net · "+x.losses+" losses" :
        x.projection ? x.projection.pairs+" pairs · "+x.reason.replaceAll("_"," ") :
        x.validation ? "Net "+money(x.validation.net)+" · stress "+money(x.validation.stress) :
        x.incremental_usd ? "Fresh OOS "+money(x.incremental_usd.oos)+" · combined "+money(x.incremental_usd.combined) :
        p?.funded_oos ? ["Evaluation","Funded"].map(k=>k+" OOS "+(p[k.toLowerCase()+"_oos"]?.verdict||"unresolved")).join(" · ") :
        p?.funded_is ? "Acquisition "+money(p.evaluation_is?.cost_per_funded)+" · received "+money(p.funded_is.expected_funded_cash_payouts_within_horizon)+" · pending "+money(p.funded_is.expected_pending_cash) :
        x.proposal?.stop_ticks ? x.proposal.stop_ticks+(x.proposal.stop_ticks===1?" tick · ":" ticks · ")+x.proposal.rationale.replaceAll("_"," ") :
        x.proposal?.decision ? [x.proposal.decision,x.proposal.concern].filter(Boolean).join(" · ").replaceAll("_"," ") : x.reason || "See ledger";
      row("td",stage.replaceAll("_"," "),x.result.replaceAll("_"," "),ev,x.child ? link(x.reuse?"Reused":"Open","#research/"+x.child) :
          x.economic_id && enabled ? link("Economics JSON","/api/research-sessions/"+x.source+"/economics/"+x.economic_id+"?download=true") :
          x.proofs?.length ? "See downloads" : "—");
    }
    const scroll=node("div","");
    scroll.append(table);
    view.append(scroll,node("h3","Review before advancing"),
      node("p","Generated rule · minimum mean receipts "+money(s.mandate.minimum_receipts_usd)+". "+r.review.isolation));
    const list=node("ul","");
    for (const concern of r.review.contrary) list.append(node("li",concern));
    view.append(list,node("p",r.review.next_step),
      node("p",[u.elapsed_seconds.toFixed(1)+"s elapsed",u.reused+" reused",u.economic_units_reserved+" account units reserved",
        u.calls+" Codex reservations",u.reported_tokens+" reported tokens",u.unknown_turns+" unknown"].join(" · ")),
      details("Frozen plan, decisions, sources and charges",r));
    const proofs=node("details","");
    proofs.append(node("summary","Original phase and portfolio downloads"));
    for (const [key,record] of Object.entries(s.records)) {
      for (const proof of record.proofs||[]) proofs.append(link(key+" · "+proof.model+" · "+proof.id.slice(0,8),proof.download));
    }
    if (proofs.children.length>1) view.append(proofs);
  }
  window.researchNight={controls,report};
})();
