"use strict";
(() => {
  const el = (tag,text="") => Object.assign(document.createElement(tag),{textContent:text});
  const link = (text,href) => Object.assign(el("a",text),{href});
  const money = x => x==null?"—":Number(x).toLocaleString("en-US",{style:"currency",currency:"USD"});
  function details(label,value) {
    const box=el("details");
    box.append(el("summary",label),el("pre",JSON.stringify(value,null,2)));
    return box;
  }

  function discovery(n,status) {
    const memory=n.memory;
    const heading=status==="complete"?"Tested hypotheses":status?"Approved hypotheses":"Proposed hypotheses";
    const section=el("section");
    section.className="market-discovery";
    section.append(el("h3",memory.exhausted?"No untried pair remains":heading));
    const pair=el("div");
    pair.className="market-pair";
    for (const decision of memory.decisions) {
      const rule=n.families[decision.family];
      if (!rule) continue;
      const card=el("article");
      const axis=decision.family==="vwap"?"Target swing · ":"Target in units of risk · ";
      card.append(el("strong",rule.label),el("p",rule.thesis),el("p",rule.contrary),
        el("b",axis+rule.values.join(" / ")),el("p",decision.reason));
      pair.append(card);
    }
    section.append(pair);
    if (memory.exhausted) section.append(el("p","No work will be scheduled. Review the earlier results below."));
    const count=memory.decisions.flatMap(d=>d.candidates).filter(c=>c.disposition==="attempted").length;
    const total=memory.decisions.reduce((sum,d)=>sum+d.candidates.length,0);
    section.append(el("h4","Research memory · "+count+" of "+total+" designs "+(status?"attempted before this run":"already attempted")),el("p",memory.evidence));
    const prior=el("details");
    prior.append(el("summary","Designs and prior evidence ("+memory.prior.length+" prior grids)"));
    for (const row of memory.prior) {
      const line=el("p"),e=row.early;
      line.append(link(row.label,"#research/"+row.session),
        (row.same_engine?"":"Earlier engine · ")+(e.trades==null?"Incomplete evidence":
          e.trades+" early trades at minimum · "+money(e.stressed_net)+" stressed · "+(e.reasons.join(", ")||"passed early checks")));
      prior.append(line);
    }
    const list=el("ul");
    for (const d of memory.decisions) for (const rule of d.candidates)
      list.append(el("li",rule.label+" · "+(status && rule.disposition==="proposed"?"selected for this run":rule.disposition)));
    prior.append(list);
    section.append(prior);
    return section;
  }

  function controls(host,settings,api) {
    const box=el("details");
    box.className="panel";
    box.id="market-search";
    box.append(el("summary","Market research · NQ and MNQ"),
      el("p","Import only six consecutive Chicago session months of one-minute development bars, up to 300,000 rows. Keep evaluation and protected periods out of the file."));
    host.prepend(box);
    if (!settings.market.length) {
      box.append(link("Import a development extract","#datasets"));
      return;
    }
    const form=el("form");
    form.innerHTML=`
      <label>Search<select name="mode">
        <option value="market-development-v1">Fixed comparison · VWAP reclaim and Twin momentum</option>
        <option value="market-discovery-v1">Discover new hypotheses · VWAP touch and opening breakout</option>
        <option value="research-program-v1">Autonomous program · multiple rounds and walk-forward review</option>
      </select></label>
      <p class="market-description"></p>
      <label>Objective<input name="purpose" required maxlength="240" value="Compare reclaim and momentum under higher costs"></label>
      <fieldset><legend>Local development · no model requests</legend>
        <label>History<select name="source" required></select></label>
        <label>First session month<input type="month" name="first" required></label>
        <label>Minimum receipts · USD<input name="minimum" type="number" min="1" max="1000000" required value="2000"></label>
        <label>Time limit · seconds<input name="seconds" type="number" min="300" max="28800" required value="3600"></label>
      </fieldset>
      <fieldset class="program-settings" hidden disabled><legend>Program limits</legend>
        <label>Maximum rounds<select name="rounds"><option>1</option><option selected>2</option><option>3</option><option>4</option><option value="10">10 · all remaining pairs (offline, 8 hours with observation)</option></select></label>
        <label>Training drawdown cap · USD<input type="number" name="limit" min="1" max="1000000" value="15000" required></label>
        <label>Planner<select name="planner"><option value="offline">Offline</option><option value="codex" disabled>Codex · synthetic only</option></select></label>
        <label>Observe portal<select name="observe"><option value="0">Off</option><option value="30">30-second rehearsal</option><option value="28800">8-hour observation</option></select></label>
      </fieldset>
      <label class="ack"><input type="checkbox" name="development" required> I authorize the entire file for local development and confirm it excludes protected or withheld dates.</label>
      <button class="button secondary" type="submit">Preview market search</button>`;
    const f=form.elements;
    const purposes=["Compare reclaim and momentum under higher costs","Explore untried VWAP touches and opening breakouts","Discover and compare untried strategies across rounds"];
    const limits=form.querySelector(".program-settings");
    function adjust() {
      const program=f.mode.value==="research-program-v1";
      limits.hidden=limits.disabled=!program;
      const available=program && settings.program_approval && settings.market[f.source.selectedIndex]?.synthetic_program;
      f.planner.options[1].disabled=!available;
      if (!available) f.planner.value="offline";
      const signed=f.planner.value==="codex";
      for (const option of f.rounds.options) option.disabled=signed && +option.value>2;
      if (signed && +f.rounds.value>2) f.rounds.value="2";
      if (program && f.rounds.value==="10") {
        f.seconds.value="28800";
        f.observe.value="28800";
      }
      form.querySelector("legend").textContent=signed?"Synthetic development · ChatGPT sign-in":"Local development · no model requests";
    }
    f.rounds.onchange=adjust;
    f.planner.onchange=adjust;
    f.mode.onchange=()=>{
      if (purposes.includes(f.purpose.value)) f.purpose.value=purposes[f.mode.selectedIndex];
      adjust();
      form.querySelector(".market-description").textContent=!limits.hidden ?
        "Choose one budget for the entire program. Each round tests two untried designs. Later months and account results stay out of generation." : f.mode.selectedIndex ?
        "Generate two designs using the saved history in this library. Each launch needs a new preview." :
        "Repeat the original fixed comparison. This mode can rerun previously tested grids.";
    };
    f.mode.onchange();
    for (const d of settings.market) f.source.add(new Option(d.symbol+" · "+d.name+" · "+d.bars+" bars",d.id));
    const dates=()=>{ f.first.value=settings.market[f.source.selectedIndex].first; adjust(); };
    f.source.onchange=dates;
    dates();
    const output=el("div");
    output.setAttribute("aria-live","polite");
    box.append(form,output);
    let revision=0;
    form.oninput=()=>{revision++;output.replaceChildren();};
    form.onsubmit=async event=>{
      event.preventDefault();
      const current=++revision;
      const mandate={version:f.mode.value,dataset_id:f.source.value,first_month:f.first.value,
        purpose:f.purpose.value,development_only:f.development.checked,minimum_receipts_usd:+f.minimum.value,
        duration_seconds:+f.seconds.value};
      if (!limits.hidden) Object.assign(mandate,{rounds:+f.rounds.value,drawdown_limit_usd:+f.limit.value,
        observe_seconds:+f.observe.value,planner:f.planner.value,approval:f.planner.value==="codex"?settings.program_approval:null});
      output.replaceChildren(el("p","Checking source bytes, access and session coverage…"));
      try {
        const preview=await api("/preview",mandate);
        if (current!==revision) return;
        const {night:n,budget:b}=preview;
        if (n.catalogue) return window.researchProgram.preview(output,preview,api,()=>current===revision);
        if (n.memory?.exhausted) {
          output.replaceChildren(discovery(n));
          return;
        }
        const costs=n.branches[0].costs;
        const start=el("button","Authorize 12 executions and start");
        start.className="button primary";
        const body={request_id:crypto.randomUUID(),mandate,preview_sha256:preview.preview_sha256,confirmed_executions:b.executions};
        output.replaceChildren(el("h3",n.scope.symbol+" · "+n.scope.sessions.length+" observed sessions"),
          el("strong","6 configurations × 2 fill assumptions · "+b.prop_executions+" maximum account work units"),
          el("p","First four months determine rank. The final two can reject an early choice. "+n.policy.scope),
          el("p","One "+n.scope.symbol+" · "+money(costs.commission_per_contract_per_side)+" per side · one tick per fill, two under stress. Apex 50K EOD estimates use 3 MNQ at $0.50 per side and 16 paths per phase. Minimum mean receipts "+money(mandate.minimum_receipts_usd)+"."),
          el("p",b.workers+" workers · "+Math.ceil(b.reserved_bytes/1048576)+" MiB reserved · 30 seconds for publication. Keep the portal service running."),
          details("Inspect every parameter, assumption and limit",preview),start);
        if (n.memory) {
          output.prepend(discovery(n));
          start.before(el("p",n.policy.admission));
        }
        start.onclick=async()=>{
          if (current!==revision) return;
          start.disabled=true;
          try {
            const s=await api("",body);
            location.hash="#research/"+s.id;
          } catch (error) {output.append(el("p",error.message));start.disabled=false;}
        };
      } catch (error) {if (current===revision) output.replaceChildren(el("p",error.message));}
    };
  }

  function report(panel,r,base,enabled) {
    const s=r.session,rows=s.records,n=s.night,order=rows.ranking?.order||[];
    const view=el("div");
    view.id="morning";
    panel.append(view);
    const name=k=>{
      const [family,i]=k.split("_");
      const value=n.families[family].values[i-1];
      if (n.version==="program-round-v1") return family+" · "+value;
      return family==="orb"?"Breakout "+value+"R":(family==="vwap"?"VWAP swing ":"Momentum ")+value;
    };
    view.append(el("h2",r.review.headline),
      el("strong",r.review.shortlist.length ? r.review.shortlist.map(name).join(" · ") :
        n.scope.symbol+" · "+n.scope.sessions.length+" observed sessions · "+s.usage.verified+" verified executions"),
      el("p",r.conclusion),link("Download morning ZIP",base+"/downloads/zip"),
      link("Decision CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"));
    if (n.version==="program-round-v1") {
      view.append(link("Open parent program","#research/"+s.parent_night));
      for (const f of Object.values(n.families)) view.append(el("p",f.label+" · "+f.axis.replaceAll("_"," ")+" · "+f.values.join(" / ")));
    } else if (n.memory) view.append(discovery(n,s.status));
    if (order.length) {
      view.append(el("h3","Frozen development order"),
        el("p","Early window "+n.scope.months[0]+" to "+n.scope.months[3]+" · late review "+n.scope.months[4]+" to "+n.scope.months[5]+". Stress doubles slippage to two ticks per fill. Open a configuration to inspect the base backtest."));
      const scroll=el("div"),table=el("table");
      scroll.append(table);
      const header=table.createTHead().insertRow();
      for (const h of ["Rank","Configuration","Early trades","Early net","Early stress",n.memory?"Adjusted p":"Holm p","Late stress","Acquisition","Mean receipts"]) header.append(el("th",h));
      const body=table.createTBody();
      const blockers=el("ul");
      for (const x of order) {
        const k=x.member,phases=rows[k]?.phases,late=rows.stability?.late?.[k];
        const tr=body.insertRow();
        for (const v of [x.rank,link(name(k),"#backtests/report/"+x.early.base.run_id),x.early.base.trades,
          money(x.early.base.net),money(x.early.stress.net),(x.adjusted??x.holm).toFixed(3),money(late?.stress.net),
          money(phases?.evaluation_is?.cost_per_funded),money(phases?.funded_is?.expected_funded_cash_payouts_within_horizon)]) tr.insertCell().append(v);
        const why=[...r.review.decisions.find(d=>d.member===k).blockers];
        if (phases?.evaluation_is?.reason==="zero_observed_passes") why.push("no Evaluation passes observed");
        const li=el("li");
        li.append(el("b",name(k)+" · "),why.join(", ")||"Exploratory review only");
        blockers.append(li);
      }
      const adjustment=n.memory?.adjustment||"Holm adjusts six early block sign tests. Dependence limits interpretation.";
      view.append(scroll,el("p",adjustment+" Account estimates use the whole development file and fixed 3 MNQ. Minimum receipts "+money(s.mandate.minimum_receipts_usd)+". A dash means no resolved estimate."),
        el("h3","Selection review"),blockers);
    }
    const p=rows.stability?.portfolio;
    if (p) {
      view.append(el("h3","Diversification · fixed centers"),el("p",n.policy.comparison),
        el("p","Daily realized correlation "+(p.correlation==null?"undefined":p.correlation.toFixed(3))+
          " · simultaneous exposure "+(p.overlap_seconds/60).toFixed(1)+" minutes · "+p.sessions+" sessions"),
        el("p",n.branches[0].stage+" only · "+money(p.baseline.net)+" net · "+money(p.baseline.drawdown)+" drawdown · "+p.baseline.loss_days+" losing days"),
        el("p","Combined · "+money(p.mixed.net)+" net · "+money(p.mixed.drawdown)+" drawdown · "+p.mixed.loss_days+" losing days"));
    }
    for (const k of s.stages) {
      const x=rows[k];
      if (!x || ["unavailable","interrupted"].includes(x.result))
        view.append(el("p",k.replaceAll("_"," ")+" · "+(x?.reason||"Unfinished")));
    }
    view.append(el("p",r.review.next_step));
    const sources=el("details");
    sources.append(el("summary","Backtest grids and independent account evidence"));
    for (const [k,x] of Object.entries(rows)) {
      if (x.child) sources.append(link(k.replaceAll("_"," "),"#research/"+x.child));
      if (x.economic_id) {
        const line=el("div");
        line.append(el("b",name(k)+" · "));
        if (enabled) line.append(link("Economics JSON","/api/research-sessions/"+x.source+"/economics/"+x.economic_id+"?download=true"));
        x.proofs.forEach(p=>line.append(link(p.model.startsWith("evaluation-")?"Evaluation ZIP":"Funded ZIP",p.download)));
        sources.append(line);
      }
    }
    view.append(sources,details("Rules, daily cash, source identity and ledger",r));
  }
  window.researchMarket={controls,report};
})();
