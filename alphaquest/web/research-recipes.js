"use strict";
window.researchRecipes = (() => {
  const node = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});
  const link = (name,href) => Object.assign(node("a",name),{href});
  const amount = x => Number(x).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:4});
  function expand(label,value) {
    const d=document.createElement("details");
    d.append(node("summary",label),node("pre",JSON.stringify(value,null,2)));
    return d;
  }
  function explain(host,s) {
    const r=s.recipe;
    for (const p of r.proposals) {
      const text=p.reason || "One MNQ · next open · immediate protection · "+p.parameters.hold_minutes+" min maximum.";
      host.append(node("p","Revision "+p.revision+" · "+p.outcome+" · "+text));
    }
    if (r.definition) {
      const p=r.definition.strategy.parameters;
      host.append(node("p",s.study.rule.condition+" by "+p.latest+" Chicago. Stop "+p.stop_ticks+
        " tick(s) beyond signal extreme. "+(p.target_ticks?"Target "+p.target_ticks+" ticks from fill.":"No target.")+
        " Flatten by 09:25 or earlier calendar cutoff. Cancel gaps at or beyond the stop."),
        expand("Inspect definition, identity and sizing limits",r.definition));
    }
  }
  function controls(host,s,api) {
    const area=document.createElement("details");
    area.id="recipe-controls";
    area.innerHTML=`<summary>Generate a research strategy</summary>
      <p>Offline planner · synthetic development only. An advancing study through 09:25 is required. Runs use all development sessions, including control days.</p>
      <fieldset>
        <label>Last signal<select name="submission"><option value="inherited">Use study deadline</option><option value="by_0910">By 09:10</option></select></label>
        <label>Stop buffer in ticks<select name="stop_ticks"><option>1</option><option>2</option><option>3</option><option>4</option></select></label>
        <label>Target in ticks<select name="target_ticks"><option value="0">Off</option><option>4</option><option>8</option><option>12</option></select></label>
        <label>Size request<select name="sizing"><option value="one_mnq">One MNQ</option><option value="percentage_risk">Percentage risk · unsupported</option></select></label>
        <label hidden>On rejection<select name="repair"><option value="no">Stop</option><option value="yes">Propose one MNQ revision</option></select></label>
      </fieldset>
      <button type="button" class="button secondary">Preview strategy</button><div id="recipe-preview"></div>`;
    host.append(area);
    const get=name=>area.querySelector('[name="'+name+'"]');
    const output=area.querySelector("#recipe-preview");
    let revision=0;
    area.onchange=()=>{
      revision++;
      output.replaceChildren();
      get("repair").parentElement.hidden=get("sizing").value==="one_mnq";
    };
    area.querySelector("button").onclick=async()=>{
      const token=++revision;
      const mandate={version:"recipe-is-v1",study_id:s.id,dataset_id:s.mandate.dataset_id,
        purpose:"Generated strategy · "+s.study.rule.condition,submission:get("submission").value,
        stop_ticks:+get("stop_ticks").value,target_ticks:+get("target_ticks").value,sizing:get("sizing").value,
        repair:get("sizing").value==="percentage_risk" && get("repair").value==="yes",
        duration_seconds:180,reserve_seconds:15,worker_memory_mib:1024,storage_mib:64};
      output.replaceChildren(node("p","Verifying study and source…"));
      try {
        const p=await api("/preview",mandate);
        if(token!==revision) return;
        output.replaceChildren(node("h3",p.reuse?"Verified prior strategy":p.budget.executions?"One exploratory native backtest":"No backtest proposed"));
        explain(output,p);
        output.append(node("p","Commission USD "+s.study.costs.commission+" and "+s.study.costs.slippage_ticks+
          " slippage ticks per side · 180 s including 15 s reserve · 16 MiB reserved · 0 model calls."),
          expand("Source, proposal history and budget",p));
        const start=node("button",p.budget.executions?"Run exploratory backtest":p.reuse?"Record reuse":"Save decision");
        start.className="button primary";
        const body={request_id:crypto.randomUUID(),mandate,preview_sha256:p.preview_sha256,confirmed_executions:p.budget.executions};
        start.onclick=async()=>{
          start.disabled=true;
          try { const item=await api("",body); location.hash="#research/"+item.id; }
          catch(e) { output.append(node("p",e.message)); start.disabled=false; }
        };
        output.append(start);
      } catch(e) { if(token===revision) output.replaceChildren(node("p",e.message)); }
    };
  }
  function grid(host,headings,values) {
    const table=document.createElement("table");
    const header=table.createTHead().insertRow();
    headings.forEach(label=>header.append(node("th",label)));
    const rows=table.createTBody();
    for (const fields of values) {
      const row=rows.insertRow();
      for (const field of fields) row.insertCell().textContent=field;
    }
    const wrap=document.createElement("div");
    wrap.style.overflowX="auto";
    wrap.append(table);
    host.append(wrap);
  }
  const zone={timeZone:"America/Chicago"};
  const day=at=>new Date(at).toLocaleDateString("en-US",zone);
  const minute=at=>new Date(at).toLocaleTimeString("en-US",{...zone,hourCycle:"h23",hour:"2-digit",minute:"2-digit"});
  function report(host,data,path) {
    const {session:s,summary:r}=data;
    host.append(link("Open source study","#research/"+s.recipe.parent.id),node("p",data.conclusion));
    if (data.original && s.status==="complete") host.append(link("Open verified original","#research/"+data.original.id));
    if (r) {
      const box=node("div","");
      box.className="study-result";
      box.append(node("strong",r.trades_taken+" trades · USD "+amount(r.total_net_pnl)+" net"),
        node("p",r.winning_trades+" wins · "+r.losing_trades+" losses · gross USD "+amount(r.total_gross_pnl)+
          " after slippage · commissions USD "+amount(r.total_commissions)+" · ending equity USD "+amount(r.final_equity)),
        node("p","Modeled OHLC fills on all development days. Overlapping research evidence. No independent validation."));
      host.append(box);
    }
    explain(host,s);
    if (r) {
      host.append(node("h3","Modeled fills · Chicago bar labels"),
        node("p","Entry uses the opening price of the next minute. Times label the end of each bar."));
      grid(host,["Date","Side","In","Fill","Out","Fill","Exit","Net USD"],r.fills.map(t=>[
        day(t.entry_time_utc),t.side,minute(t.entry_time_utc),t.entry_fill_price,minute(t.exit_time_utc),
        t.exit_fill_price,t.exit_reason.replaceAll("_"," "),amount(t.net_pnl)]));
      const decisions=node("details","");
      decisions.append(node("summary","Signal decisions · Chicago time"));
      grid(decisions,["Date","Time","Action","Close","Stop"],r.submissions.map(e=>[
        day(e.at),minute(e.at),e.action.replaceAll("_"," "),e.close??"—",e.stop??"—"]));
      host.append(decisions,link("Signal trace CSV",path+"/downloads/trace"),link("Trades CSV",path+"/downloads/trades"),
        link("Equity CSV",path+"/downloads/equity"),expand("Native reconciliation and outcomes",r));
    }
    host.append(expand("Study, proposals, costs and ledger",{session:s,ledger:data.ledger}),
      link("Download JSON",path+"/downloads/json"),link("Download ZIP",path+"/downloads/zip"));
  }
  return {controls,report};
})();
