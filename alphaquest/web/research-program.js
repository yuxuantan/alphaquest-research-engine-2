"use strict";
(() => {
  const el=(tag,text="")=>Object.assign(document.createElement(tag),{textContent:text});
  const link=(label,href)=>Object.assign(el("a",label),{href});
  const money=value=>value==null?"—":Number(value).toLocaleString("en-US",{style:"currency",currency:"USD"});
  function more(title,value) {
    const d=el("details");
    d.append(el("summary",title),el("pre",JSON.stringify(value,null,2)));
    return d;
  }
  function recipes(n,choice) {
    const article=el("article");
    for (const [family,i] of Object.entries(choice.choices)) {
      const rule=n.catalogue[family][i];
      article.append(el("strong",rule.label),el("p",rule.thesis+" "+rule.contrary),
        el("p",rule.axis.replaceAll("_"," ")+" · "+rule.values.join(" / ")));
    }
    article.append(el("p",[...new Set(choice.reasons)].join(" ")));
    return article;
  }
  function preview(host,plan,api,current) {
    const {budget:b,night:n,mandate:m}=plan;
    const start=el("button",n.transfer?"Authorize "+b.calls+" Codex turns and "+b.executions+" executions":"Authorize "+b.executions+" executions and start");
    start.className="button primary";
    host.replaceChildren(el("h3",n.rounds+" round"+(n.rounds===1?"":"s")+" · "+n.scope.symbol+" · "+n.scope.sessions.length+" sessions"),
      el("strong",b.executions+" executions · "+b.prop_executions+" maximum account work units"),
      el("p",n.prior.length+" previous grids · "+n.comparisons+" pairs counted for multiple testing. Up to two untried families per round. Only early results guide new designs."),
      el("p","One contract at "+money(n.costs.commission_per_contract_per_side)+" per side. One tick per fill and two under stress. Fixed 3 MNQ Apex estimates use 16 paths per phase. Minimum mean receipts "+money(m.minimum_receipts_usd)+"."),
      el("p","Fit four contracts or cash on stressed training results with a "+money(m.drawdown_limit_usd)+" drawdown cap. Review the final two months separately. "+n.limitations),
      el("p",b.workers+" workers · "+Math.ceil(b.reserved_bytes/1048576)+" MiB reserved · "+m.duration_seconds+" seconds including "+m.reserve_seconds+" for publication. Keep the portal running."));
    if (m.observe_seconds) host.append(el("p","Record a portal heartbeat for "+m.observe_seconds+" seconds, including after work finishes. No recurring starts."));
    if (n.first) host.append(el("h4","First comparison"),recipes(n,n.first));
    else host.append(el("p","ChatGPT sign-in · "+b.calls+" maximum requests. Only synthetic rules and early outcome categories are sent. No tools, API fallback or retries."),
      more("Inspect the first transfer and response schema",{input:n.initial_context,transfer:n.transfer}));
    host.append(more("All permitted rule combinations, costs and limits",plan),start);
    const body={request_id:crypto.randomUUID(),mandate:m,preview_sha256:plan.preview_sha256,confirmed_executions:b.executions};
    start.onclick=async()=>{
      if (!current()) return;
      start.disabled=true;
      try { location.hash="#research/"+(await api("",body)).id; }
      catch (e) {host.append(el("p",e.message));start.disabled=false;}
    };
  }
  const weights=w=>Object.entries(w).map(([k,n])=>n+" × "+k).join(" + ")||"Cash";
  function report(panel,r,base) {
    const view=el("div"),s=r.session,n=s.night,a=s.records.assessment;
    view.id="program-report";
    panel.append(view);
    view.append(el("h2",r.review.headline),el("strong",r.funnel.rounds+" of "+n.rounds+" rounds complete · "+n.prior.length+" prior grids · "+s.usage.economic_units_reserved+" account work units reserved"),
      el("p",n.limitations),link("Program ZIP",base+"/downloads/zip"),link("Decision CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"));
    if (a?.ranking) {
      view.append(el("h3","Candidate review"),el("p",a.method));
      const scroll=el("div"),table=el("table");
      scroll.className="program-scroll";
      scroll.append(table);
      const head=table.createTHead().insertRow();
      for (const h of ["Member","Design","Early stress","Adjusted p","Later stress","Acquisition","Receipts","Findings"]) head.append(el("th",h));
      const body=table.createTBody();
      for (const x of a.ranking) {
        const row=body.insertRow();
        let findings=x.blockers[0]||"Exploratory review";
        if (x.blockers.length>1) {
          const d=el("details"),list=el("ul");
          for (const reason of x.blockers) list.append(el("li",reason));
          d.append(el("summary",findings+" +"+(x.blockers.length-1)),list);
          findings=d;
        }
        for (const v of [link(x.id,"#backtests/report/"+x.run),x.label+" · "+x.value,money(x.early),x.adjusted.toFixed(4),money(x.later),
          money(x.acquisition),money(x.receipts),findings]) row.insertCell().append(v);
      }
      view.append(scroll,el("h3","Walk-forward allocation"),el("strong","Later windows · "+money(a.allocation_net.base)+" base · "+money(a.allocation_net.stress)+" stress"),
        el("p","Training drawdown cap "+money(s.mandate.drawdown_limit_usd)+". Results book cash to exit dates. Portfolio exposure and losses can exceed training limits."));
      const folds=el("div");
      folds.className="program-rounds";
      for (const f of a.folds) {
        const box=el("article");
        const choices=el("details"),list=el("ul");
        choices.append(el("summary","Compare "+f.plan.candidates.length+" training allocations"),list);
        for (const option of f.plan.candidates) {
          const label=option.accepted?"Eligible":"Rejected";
          list.append(el("li",weights(option.weights)+" · "+label+" · "+money(option.train.net)+" stressed net · "+money(option.train.drawdown)+" drawdown"));
        }
        box.append(el("h4",f.month+" · "+weights(f.plan.selected)),el("p","Train through "+f.plan.train_last+". Exclude "+f.embargo+". Assess "+f.test_sessions+" sessions."),
          el("p","Stress · "+money(f.outcomes.selected.stress.net)+" net · "+money(f.outcomes.selected.stress.drawdown)+" drawdown"),
          el("p","Single or cash · "+money(f.outcomes.single.stress.net)+" · Best training pair · "+money(f.outcomes.pair?.stress.net)),
          el("p",f.concerns.join(" ")),choices,more("Frozen plan and individual measurements",f));
        folds.append(box);
      }
      view.append(folds);
    }
    const rounds=el("div");
    rounds.className="program-rounds";
    view.append(el("h3","Round evidence"),rounds);
    for (let i=1;i<=n.rounds;i++) {
      const choice=s.records["design_"+i],row=s.records["round_"+i];
      if (!choice) break;
      const card=choice.choices?recipes(n,choice):el("article");
      card.prepend(el("h4","Round "+i+" · "+(row?.result||choice.result)));
      if (row?.child) card.append(link("Open round "+i,"#research/"+row.child));
      if (choice.reason||row?.reason && row.reason!=="complete") card.append(el("p",choice.reason||row.reason));
      rounds.append(card);
    }
    if (a?.reason) view.append(el("p",a.reason));
    const check=el("button","Verify evidence and readiness"),status=el("div");
    check.className="button secondary";
    status.setAttribute("aria-live","polite");
    check.onclick=async()=>{
      check.disabled=true;
      status.replaceChildren(el("p","Verifying report seals, trials and phase archives…"));
      try {
        const response=await fetch(base+"/readiness",{cache:"no-store"});
        const data=await response.json();
        if (!response.ok) throw Error(data.detail);
        const o=data.observation;
        status.replaceChildren(el("h4","Evidence "+data.integrity+" · release pending"),
          el("p",data.grids+" grids · "+data.verified+" executions · "+data.phases+" phase reports · "+(data.reconciled?"usage reconciled":"usage discrepancy")),
          el("p",o?"Observation "+o.status+" · "+Math.floor(o.elapsed)+" / "+o.duration+" seconds":"Observation off"),
          el("p",data.blockers.join(" ")),more("Readiness record",data));
      } catch (e) { status.replaceChildren(el("p","Verification failed. "+e.message)); }
      finally {check.disabled=false;}
    };
    view.append(el("h3","Operational review"),check,status,more("Full mandate, transfers and ledger",r));
  }
  window.researchProgram={preview,report};
})();
