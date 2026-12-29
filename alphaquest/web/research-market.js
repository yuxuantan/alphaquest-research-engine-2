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

  function controls(host,settings,api) {
    const box=el("details");
    box.className="panel";
    box.id="market-search";
    box.append(el("summary","Market research · NQ and MNQ"),
      el("p","Compare VWAP reclaim with Twin momentum. Import only six consecutive Chicago session months of development bars, up to 300,000 rows. Keep evaluation and protected periods out of the file."));
    host.prepend(box);
    if (!settings.market.length) {
      box.append(link("Import a development extract","#datasets"));
      return;
    }
    const form=el("form");
    form.innerHTML=`
      <label>Objective<input name="purpose" required maxlength="240" value="Compare reclaim and momentum under higher costs"></label>
      <fieldset><legend>Local development · no model requests</legend>
        <label>History<select name="source" required></select></label>
        <label>First session month<input type="month" name="first" required></label>
        <label>Minimum receipts · USD<input name="minimum" type="number" min="1" max="1000000" required value="2000"></label>
        <label>Time limit · seconds<input name="seconds" type="number" min="300" max="28800" required value="3600"></label>
      </fieldset>
      <label class="ack"><input type="checkbox" name="development" required> I authorize the entire file for local development and confirm it excludes protected or withheld dates.</label>
      <button class="button secondary" type="submit">Preview market search</button>`;
    const f=form.elements;
    for (const d of settings.market) f.source.add(new Option(d.symbol+" · "+d.name+" · "+d.bars+" bars",d.id));
    const dates=()=>{ f.first.value=settings.market[f.source.selectedIndex].first; };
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
      const mandate={version:"market-development-v1",dataset_id:f.source.value,first_month:f.first.value,
        purpose:f.purpose.value,development_only:f.development.checked,minimum_receipts_usd:+f.minimum.value,
        duration_seconds:+f.seconds.value};
      output.replaceChildren(el("p","Checking source bytes, access and session coverage…"));
      try {
        const preview=await api("/preview",mandate);
        if (current!==revision) return;
        const {night:n,budget:b}=preview;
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
      return (family==="vwap"?"VWAP swing ":"Momentum ")+n.families[family].values[i-1];
    };
    view.append(el("h2",r.review.headline),
      el("strong",r.review.shortlist.length ? r.review.shortlist.map(name).join(" · ") :
        n.scope.symbol+" · "+n.scope.sessions.length+" observed sessions · "+s.usage.verified+" verified executions"),
      el("p",r.conclusion),link("Download morning ZIP",base+"/downloads/zip"),
      link("Decision CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"));
    if (order.length) {
      view.append(el("h3","Frozen development order"),
        el("p","Early window "+n.scope.months[0]+" to "+n.scope.months[3]+" · late review "+n.scope.months[4]+" to "+n.scope.months[5]+". Stress doubles slippage to two ticks per fill. Open a configuration to inspect the base backtest."));
      const scroll=el("div"),table=el("table");
      scroll.append(table);
      const header=table.createTHead().insertRow();
      for (const h of ["Rank","Configuration","Early trades","Early net","Early stress","Holm p","Late stress","Acquisition","Mean receipts"]) header.append(el("th",h));
      const body=table.createTBody();
      const blockers=el("ul");
      for (const x of order) {
        const k=x.member,phases=rows[k]?.phases,late=rows.stability?.late?.[k];
        const tr=body.insertRow();
        for (const v of [x.rank,link(name(k),"#backtests/report/"+x.early.base.run_id),x.early.base.trades,
          money(x.early.base.net),money(x.early.stress.net),x.holm.toFixed(3),money(late?.stress.net),
          money(phases?.evaluation_is?.cost_per_funded),money(phases?.funded_is?.expected_funded_cash_payouts_within_horizon)]) tr.insertCell().append(v);
        const why=[...r.review.decisions.find(d=>d.member===k).blockers];
        if (phases?.evaluation_is?.reason==="zero_observed_passes") why.push("no Evaluation passes observed");
        const li=el("li");
        li.append(el("b",name(k)+" · "),why.join(", ")||"Exploratory review only");
        blockers.append(li);
      }
      view.append(scroll,el("p","Holm adjusts six early block sign tests. Dependence limits interpretation. Account estimates use the whole development file and fixed 3 MNQ. Minimum receipts "+money(s.mandate.minimum_receipts_usd)+". A dash means no resolved estimate."),
        el("h3","Selection review"),blockers);
    }
    const p=rows.stability?.portfolio;
    if (p) {
      view.append(el("h3","Diversification · fixed centers"),el("p",n.policy.comparison),
        el("p","Daily realized correlation "+(p.correlation==null?"undefined":p.correlation.toFixed(3))+
          " · simultaneous exposure "+(p.overlap_seconds/60).toFixed(1)+" minutes · "+p.sessions+" sessions"),
        el("p","VWAP only · "+money(p.baseline.net)+" net · "+money(p.baseline.drawdown)+" drawdown · "+p.baseline.loss_days+" losing days"),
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
