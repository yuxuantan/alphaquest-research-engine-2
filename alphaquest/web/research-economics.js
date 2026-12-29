"use strict";
window.researchEconomics = (host,session,path,api) => {
  const root=path+"/economics", base="/api/research-sessions"+root;
  const node=(tag,text="")=>Object.assign(document.createElement(tag),{textContent:text});
  const link=(label,href)=>Object.assign(node("a",label),{href});
  const usd=n=>n==null?"—":Number(n).toLocaleString("en-US",{style:"currency",currency:"USD"});
  const pct=n=>n==null?"—":n>0 && n<.0001?"<0.01%":n<1 && n>.9999?">99.99%":(100*n).toFixed(2)+"%";
  const area=node("details"), status=node("p"), form=node("form"), history=node("div"), review=node("section"), preview=node("div");
  area.id="economics"; review.className="report"; history.className="economic-actions";
  status.role="status";
  host.append(area);
  area.append(node("summary","Economic feasibility · operator only"),node("p","Synthetic research · closed session. Human review required. Results stay outside discovery."),
    history,review,form,status,preview);
  function button(label,action) {
    const b=node("button",label);
    b.type="button"; b.className="button secondary";
    b.onclick=async()=>{ b.disabled=true;status.textContent="";
      try { await action(); } catch(e){status.textContent=e.message;} finally {b.disabled=false;}
    };
    return b;
  }
  function details(label,value) {
    const box=node("details");
    box.append(node("summary",label),node("pre",JSON.stringify(value,null,2)));
    return box;
  }
  function grid(parent,head,rows) {
    const wrap=node("div"), table=node("table");
    wrap.className="scroll";
    [head,...rows].forEach((row,i)=>{
      const tr=node("tr");
      row.forEach(value=>tr.append(node(i?"td":"th",value??"—")));
      table.append(tr);
    });
    wrap.append(table);parent.append(wrap);
  }
  function downloads(proof){
    review.append(link("Phase report", "#backtests/prop/job/"+proof.id),link("Report JSON",proof.report),link("Evidence ZIP",proof.download));
  }
  function phase(name,role,study){
    const evaluation=name==="evaluation", rows=study.candidates;
    review.append(node("h4",(evaluation?"Evaluation":"Funded")+" · "+(role==="is"?"independent IS":"frozen OOS")));
    for(const r of rows){
      const comparison=r.prop_qualification?.account_comparison;
      if(!comparison?.oos?.length)continue;
      review.append(node("p",r.configuration.micros+" MNQ · frozen comparison · "+comparison.oos[0].paths.toLocaleString()+" paths per history and deadline. Intervals show simulation precision."));
      grid(review,evaluation?["History","Days","Funded by deadline","Mean fees","Capped wait"]:
        ["History","Days","Zero receipts","Mean received","95% interval"],
        ["is","oos"].flatMap(k=>comparison[k].map(x=>[k.toUpperCase(),x.horizon_calendar_days,...(evaluation?
          [pct(x.funded_probability.mean),usd(x.fees_spent.mean),x.capped_wait.mean.toFixed(2)]:
          [pct(x.zero_receipts.mean),usd(x.received_cash.mean),x.received_cash.interval?.map(usd).join(" – ")])])));
    }
    review.append(node("p","Ordinary estimates · "+rows[0].configuration.simulation.simulations.toLocaleString()+" paths per policy"));
    grid(review,evaluation?["Policy","Pass","Mean cost","Mean days","Mandate"]:["Policy","Paid","Mean received","Pending","Breach","Mandate"],
      rows.map(r=>{
        const m=r.metrics||{},s=r.configuration.sizing?.policy;
        let label=s?.kind==="percentage_risk"?s.risk_percent+"%":r.configuration.micros+" MNQ";
        if(role==="is")label+=evaluation?(r.pareto_member?" · frontier":""):(r.rank?" · rank "+r.rank:"");
        return [label,...(evaluation?[pct(m.pass_probability),usd(m.cost_per_funded),m.expected_calendar_days_to_funded?.toFixed(2)]:
          [pct(m.probability_first_payout),usd(m.expected_funded_cash_payouts_within_horizon),usd(m.expected_pending_cash),pct(m.account_breach_probability)]), r.assessment];
      }));
    for(const message of new Set(rows.map(r=>r.explanation)))review.append(node("p",message));
    for(const r of rows){
      const q=r.prop_qualification;
      if(q)review.append(node("strong","Historical assessment · "+q.status+" · forward "+(q.forward_execution?.status||"unverified")),
        ...q.findings.filter(f=>f.state!=="PASS").map(f=>node("p",f.summary+" "+(f.next_step||""))));
      const counts=r.quantity_summary;
      if(counts)review.append(node("p",r.configuration.micros+" MNQ · "+counts.admitted_entries+" entries · "+counts.skipped_entries+" skips · "+
        (counts.account_limit_exit_count||0)+" limit exits · "+(counts.risk_budget_override_count||0)+" overrides"));
    }
    if(study.probability_order)review.append(node("p","Rank uses mean receipts. Paid shows the share with at least one receipt."));
    downloads(study.proof);
    review.append(details("Frontier or ranking, paths, assumptions and precision",study));
  }
  function portfolio(report){
    const c=report.contribution;
    const cards=node("div");cards.className="amounts";
    for(const [label,value] of [["IS increment",c.is.incremental_usd],["Fresh OOS",c.oos.incremental_usd],
        ["Continuing OOS",c.combined.incremental_oos_usd],["Stitched total",c.combined.incremental_usd]]){
      const card=node("div",label);card.append(node("b",usd(value)));cards.append(card);
    }
    review.append(cards,node("p","Observed cash only · one shared account. The first strategy has tie priority. Receipts never expand the monthly cap."));
    review.append(node("p",report.coverage.missing_holding_minutes.toLocaleString()+" missing holding minutes across "+report.coverage.affected_sessions+" sessions. Inspect source coverage before interpretation."));
    for(const [name,r] of [["IS",c.is],["Fresh OOS",c.oos],["Stitched history",c.combined]]){
      review.append(node("h4",name+" · "+r.first+" to "+r.last));
      grid(review,["Plan","Received","Fees","Net","Pending","Cash DD","Conflicts"],Object.entries(r.plans).map(([key,v])=>
        [key,usd(v.cash.received_trader_cash),usd(v.cash.paid_fees),usd(v.cash.net_cash),usd(v.cash.pending_receipts),usd(v.cash_drawdown),v.counts.shared_signal_conflicts]));
      review.append(node("p",r.displaced_baseline_fills+" displaced baseline fills · "+(r.plans.addition.trades_by_member["1"]||0)+" fills for the addition"));
    }
    const x=c.execution;
    review.append(node("h4","Saved and native · "+x.status),node("p",x.reason||x.interpretation));
    if(x.native)grid(review,["Fresh Funded IS","Signals","Entries","Contracts","Trading P&L","Received"],
      ["saved","native"].map(k=>[k,x[k].opportunities,x[k].admissions,x[k].contracts,usd(x[k].trading_profit),usd(x[k].cash_received)]));
    review.append(node("p",report.plans_tested+" IS plans tested. "+report.limits),
       link("Portfolio evidence ZIP",report.proof.download),details("Allocations, fees, traces and source coverage",report));
  }
  const titles={generated:"Exploratory IS",qualified:"Qualified campaign",contribution:"Portfolio contribution"};
  let generation=0;
  async function show(key){
    const turn=++generation;
    const report=await api(root+"/"+key);
    if(turn!==generation || !area.isConnected)return;
    const m=report.mandate;
    review.replaceChildren(node("h3",titles[m.route]+" · "+report.status),node("p",m.relationship||m.source.qualification));
    if(m.source?.statistical_evidence?.monte_carlo)review.append(link("Campaign Monte Carlo ZIP",m.source.statistical_evidence.monte_carlo));
    if(m.source)review.append(node("strong",m.source.strategy_id+" · "+m.source.dataset.name),node("br"),
      link("Open IS backtest","#backtests/report/"+m.source.source_backtest_id));
    if(report.open)review.append(link("Open Prop Sim",report.open));
    review.append(link("Download economic report",base+"/"+key+"?download=true"));
    if(report.contribution)portfolio(report);
    for(const [name,block] of Object.entries(report.phases)){
      for(const role of ["is","oos"])if(block[role])phase(name,role,block[role]);
      if(block.stage.stage!=="complete")review.append(node("p",name+" · "+(block.stage.error||block.job?.error||block.stage.stage)));
    }
    if(report.execution)review.append(node("p","Native comparison unavailable · "+report.execution.reason));
    if(report.job?.error)review.append(node("p",report.job.error));
    review.append(node("p",report.limitations.join(" ")),details("Sources, costs, prior access and work authorization",m));
    if(["running","queued"].includes(report.status)){
      review.append(button("Request stop",async()=>{await api(root+"/"+key+"/stop",{});await show(key);}));
      setTimeout(()=>{if(turn===generation && area.open && area.isConnected)show(key).catch(e=>status.textContent=e.message);},3500);
    }
    if(["error","cancelled"].includes(report.status))review.append(button("Review retry",()=>check(m.proposal)));
  }
  async function list(){
    const items=await api(root);
    history.replaceChildren(...items.map(m=>button(titles[m.route]+" · "+m.id.slice(0,8),()=>show(m.id))));
  }
  async function check(proposal){
    preview.replaceChildren();
    const p=await api(root+"/preview",proposal);
    const box=node("div");box.className="study-result";
    box.append(node("strong","Source checked · "+p.jobs+" jobs · up to "+p.maximum_work.toLocaleString()+" work units"),
      node("p",p.relationship||p.source.qualification),node("p",p.disclosure));
    if(p.phases)grid(box,["Phase","IS sizes","Max frozen","Work ceiling"],Object.entries(p.phases).map(([k,v])=>[k,v.is_members,v.maximum_frozen,v.maximum_work]));
    box.append(details("Inspect source, sizing, dates and all work",p));
    preview.append(box,button("Authorize and run",async()=>{
      const saved=await api(root,{proposal,preview_sha256:p.preview_sha256,confirmed_work:p.maximum_work});
      preview.replaceChildren();await list();await show(saved.id);review.scrollIntoView({block:"start"});
    }));
  }
  const input=(label,name,value,type="number")=>`<label>${label}<input name="${name}" type="${type}" value="${value}"></label>`;
  form.innerHTML=`<h3>New assessment</h3><fieldset><label>Evidence route<select name="route">
    <option value="generated">Generated · IS only</option><option value="qualified">Qualified · IS and OOS</option>
    <option value="contribution">Shared portfolio</option></select></label>
    <label>Profile<select name="profile"><option value="apex-50k-eod">Apex 50K EOD</option><option value="lucidflex-50k">LucidFlex 50K</option></select></label>
    ${input("Evaluation fee USD","fee","49","text")}${input("Activation USD","activation","129","text")}
    ${input("MNQ per side USD","commission","0.50","text")}${input("Receipt lag · days","lag",2)}</fieldset>
    <fieldset id="economic-sources"><label>Candidate<select name="candidate"></select></label><label>Baseline<select name="baseline"></select></label></fieldset>
    <fieldset id="economic-phases"><legend>Separate fixed searches · saved v2 skip · five-weekday blocks</legend>
    ${input("Evaluation from","emin",3)}${input("Evaluation to","emax",4)}${input("Funded from","fmin",3)}${input("Funded to","fmax",4)}
    ${input("IS paths per size","paths",16)}${input("Start","start","2026-01-05","date")}${input("Funded days","days",30)}
    ${input("Maximum cost USD (optional)","cost","")}${input("Maximum days (optional)","time","")}${input("Minimum receipts USD (optional)","minimum","")}</fieldset>
    <fieldset id="economic-mix"><legend>One shared account · baseline alone, then equal shares · no purchases as control</legend>
    ${input("Monthly fee cap USD","cap","100","text")}${input("Total MNQ each phase","size",4)}
    ${input("IS from","first","2025-07-01","date")}${input("OOS through","last","2025-08-29","date")}</fieldset>`;
  const f=form.elements;
  let choices=[];
  const sourceLink=node("span");
  const save=button("Save generated IS source",async()=>{
    const s=await api(root+"/source",{});
    sourceLink.replaceChildren(link("Open generated backtest","#backtests/report/"+s.source_backtest_id));
    status.textContent=s.qualification;
  });
  form.append(save,sourceLink,button("Check economic sources",async()=>{
    const route=f.route.value, mix=route==="contribution";
    const configuration={request_id:crypto.randomUUID().replaceAll("-",""),profile_id:f.profile.value,
      evaluation_price:f.fee.value,activation_fee:f.activation.value,commission_per_mnq_side:f.commission.value,receipt_delay_calendar_days:+f.lag.value};
    const proposal={route,configuration};
    if(route!=="generated"){
      if(!choices.length)throw Error("Select a qualified synthetic campaign.");
      configuration.selections=(mix?[f.baseline,f.candidate]:[f.candidate]).map(el=>choices[+el.value].selection);
    }
    if(mix){
      const policy={kind:"fixed_contracts",contracts:+f.size.value,maximum_contracts:40};
      Object.assign(configuration,{contribution:true,placements:["shared"],maximum_accounts:1,monthly_cap:f.cap.value,
        evaluation_policy:policy,funded_policy:policy,is_start:f.first.value,oos_end:f.last.value});
    }else{
      const handling={account_limit_action:"skip"};
      Object.assign(configuration,{evaluation_minimum_micros:+f.emin.value,evaluation_maximum_micros:+f.emax.value,
        funded_minimum_micros:+f.fmin.value,funded_maximum_micros:+f.fmax.value,evaluation_trade_handling:handling,
        funded_trade_handling:handling,simulations:+f.paths.value,seed:42,start_date:f.start.value,funded_horizon_calendar_days:+f.days.value});
      Object.assign(proposal,{minimum_receipts_usd:+f.minimum.value||null,maximum_acquisition_usd:+f.cost.value||null,maximum_days:+f.time.value||null});
    }
    await check(proposal);
  }));
  form.onsubmit=e=>e.preventDefault();
  form.oninput=()=>{preview.replaceChildren();status.textContent="";};
  f.profile.onchange=()=>{const lucid=f.profile.value==="lucidflex-50k";f.fee.value=lucid?"80.50":"49";f.activation.value=lucid?"0":"129";};
  function mode(){
    const generated=f.route.value==="generated", mix=f.route.value==="contribution";
    save.hidden=sourceLink.hidden=!generated;
    form.querySelector("#economic-sources").hidden=generated;
    f.baseline.parentElement.hidden=!mix;
    form.querySelector("#economic-mix").hidden=!mix;
    form.querySelector("#economic-phases").hidden=mix;
    if(!generated && !choices.length)api(root+"/options").then(items=>{
      choices=items;
      for(const el of [f.candidate,f.baseline])el.replaceChildren(...items.map((s,i)=>new Option(s.label,i)));
      if(items.length>1)f.candidate.value="1";
      if(!items.length)status.textContent="No approved qualified campaign in this root.";
    }).catch(e=>status.textContent=e.message);
  }
  f.route.onchange=mode;
  if(!session.recipe)f.route.value="qualified";
  area.ontoggle=()=>{if(area.open){mode();list().catch(e=>status.textContent=e.message);}};
};
