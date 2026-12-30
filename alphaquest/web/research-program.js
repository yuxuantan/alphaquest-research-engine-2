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
    for (const [index,[family,i]] of Object.entries(choice.choices).entries()) {
      const rule=choice.rules?.[family]||n.catalogue[family][i];
      if (rule.trigger) {
        const card=el("section");
        card.className="sequence-rule";
        card.append(el("strong",rule.label),el("p",rule.trigger),el("p",rule.thesis),
          el("p",rule.contrary),el("small","Hold "+rule.values.join(" / ")+" minutes"));
        const source=choice.parents?.[family];
        if (source) {
          const reference=el("p");
          reference.append(link("Earlier round","#research/"+source.session),
            " · "+source.label+" · "+source.trades+" training trades · "+money(source.stressed_net)+" stressed net");
          card.append(reference);
        }
        card.append(el("p",choice.reasons[index]));
        article.append(card);
        continue;
      }
      article.append(el("strong",rule.label),el("p",rule.thesis+" "+rule.contrary),
        el("p",rule.axis.replaceAll("_"," ")+" · "+rule.values.join(" / ")));
    }
    if (!choice.rules) article.append(el("p",[...new Set(choice.reasons)].join(" ")));
    return article;
  }
  function windowText(scope) {
    const m=scope.months,k=scope.training_months||4;
    return "Development "+scope.sessions[0]+" to "+scope.sessions.at(-1)+
      (scope.selected_bars?" · "+scope.selected_bars.toLocaleString("en-US")+" bars":"")+
      ". Discovery through "+m[k-1]+". "+(m.length-k)+" monthly reviews from "+m[k]+" to "+m.at(-1)+
      " · "+(scope.walk_forward==="rolling"?"rolling "+k+" months":"expanding training")+
      ". The first session of each review month is excluded. Each month must be positive under both costs.";
  }
  function synthesis(host,n) {
    const policy=n.synthesis;
    if (!policy) return;
    const info=el("section");
    info.className="sequence-summary";
    info.append(el("h4","Composed rules · offline"),el("p",policy.setup+" "+policy.feedback),
      el("p",policy.entry+" "+policy.exit));
    host.append(info);
  }
  function inventory(host,n) {
    const r=n.registry;
    if (!r) return;
    host.append(el("h4","Research memory"),el("p",r.attempts+" earlier grids · "+r.variations+" variations · "+r.unique+
      " distinct rules · "+r.sources+" files · "+r.overlapping+" overlapping date ranges · "+r.failures+" sparse or nonpositive · "+r.incomplete+" incomplete."),
      el("p",r.similar.length+" related rule groups · "+r.identical_daily.length+" groups of variations with identical nonzero daily training P&L."),
      el("small","Date overlap is conservative. Imported summaries are operator supplied. Other windows cannot supply training outcomes."));
  }
  function auditPreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan, s=n.scope;
    host.replaceChildren(el("h3","Nested discovery · "+s.symbol+" · "+(b.fits-1)+" monthly reviews from "+s.months[s.training_months]+" to "+s.months.at(-1)),
      el("p",s.sessions[0]+" to "+s.sessions.at(-1)+" · "+s.walk_forward+" · "+s.training_months+" initial months including validation. One additional final fit."),
      el("strong",m.rounds+" rounds per fit · "+b.hypotheses_per_fit+" hypotheses · "+b.variations_per_fit+" holding variations · "+m.null_runs+" randomized paths"),
      el("p","Up to "+b.executions+" evaluations across all fits and paths. Each variation has a training and validation evaluation. Each invested monthly decision gets two cost checks. "+m.duration_seconds+" seconds including publication. Partial runs have no statistical conclusion."),
      el("p",n.audit.inner+" Training drawdown cap "+money(m.drawdown_limit_usd)+". One contract, one tick per fill and two under stress, "+money(s.symbol==="NQ"?2.50:0.50)+" per side. No account simulation."),
      el("p","Each fit starts from scratch. Research memory counts toward the Sharpe adjustment only. "+n.audit.randomization+" "+n.audit.sensitivity),
      el("p",n.final?"Reserved final file · "+n.final.first+" to "+n.final.last+". Starting binds this reservation. Reading it requires separate approval.":"No final file attached. This run cannot assess a holdout."));
    inventory(host,n);
    synthesis(host,n);
    start.textContent="Authorize up to "+b.executions+" evaluations";
    host.append(more("Inspect frozen procedure and budget",plan),start);
  }
  function sequenceLabel(rule,policy) {
    if (!rule) return "Cash";
    const suffix=rule.design%10;
    const steps=String(Math.floor(rule.design/10)).split("").map(d=>policy.operators[Number(d)-1]);
    return rule.family+" · "+(suffix%2?"short":"long")+" · "+policy.ranges[Math.floor(suffix/2)]+
      " min range · "+steps.join(" → ")+" · hold "+rule.hold+" min";
  }
  function auditReport(view,s,base) {
    const a=s.records.assessment,o=a?.observed;
    view.append(el("h2",o?"Nested discovery review":"Incomplete discovery audit"),
      link("Program ZIP",base+"/downloads/zip"),link("Path comparison CSV",base+"/downloads/csv"),
      link("Full report",base+"/downloads/json"));
    inventory(view,s.night);
    if (!o) {
      view.append(el("p",a?.reason||s.reason));
      return;
    }
    const last=o.fits.at(-1), p=a.comparison.outer_stress;
    const display=x=>x.value==null?"Inconclusive · "+x.reason:(x.value*100).toFixed(1)+"%";
    view.append(el("h3","Monthly decisions · one contract"),el("strong",money(o.base.net/100)+" base · "+money(o.stress.net/100)+" stress · "+o.cash_months+" cash months"),
      el("p",p.at_least+" of "+a.nulls.length+" randomized searches matched or beat the stressed total. Plus-one tail fraction "+p.plus_one.toFixed(3)+". "+s.night.limitations),
      el("p",a.nulls.filter(row=>row.passing>0).length+" of "+a.nulls.length+
        " randomized searches also found at least one eligible variation in their final fit. The strongest randomized outer result was "+
        money(Math.max(...a.nulls.map(row=>row.stress.net))/100)+"."),
      el("p","Candidate verdicts apply to individual variations. The program verdict also considers monthly results and control searches."),
      el("p","Deflated Sharpe probability · "+display(o.dsr)+" · "+o.dsr.trials+" counted variations"),
      el("p","Probability of backtest overfitting · "+display(o.pbo)+" · "+o.equivalent_paths.length+" groups with identical nonzero daily training results."),
      el("p",s.night.audit.sensitivity),more("Null paths, best validation and passing counts · cents",{comparison:a.comparison,paths:a.nulls}),
      more("Sharpe moments, block splits and equivalent paths",{dsr:o.dsr,pbo:o.pbo,equivalent:o.equivalent_paths}));
    const table=el("table"),scroll=el("div");
    scroll.className="program-scroll";
    scroll.append(table);
    const head=table.createTHead().insertRow();
    for (const name of ["Training","Validation","Test","Frozen rule","Passes","Stress"]) head.append(el("th",name));
    const body=table.createTBody();
    for (const f of o.fits) {
      const row=body.insertRow();
      const rule=f.selected;
      for (const value of [f.first+" – "+f.last,f.validation_month,f.outer?.month||"Final fit",
        sequenceLabel(rule,s.night.synthesis),f.passing,f.outer?money(f.outer.stress.net/100):"—"])
        row.insertCell().textContent=value;
    }
    view.append(scroll,more("Frozen decisions, rejections and daily results · cents",o.fits));
    if (!s.night.final || !last.selected) {
      view.append(el("p",s.night.final?"Final fit chose cash. No final data read.":"No final reservation. Development results only."));
      return;
    }
    finalAction(view,s,base,last);
  }
  function finalAction(view,s,base,last) {
    const final=s.night.final;
    const button=el("button","Authorize one final assessment");
    button.className="button secondary";
    button.disabled=true;
    const status=el("div");
    view.append(el("h3","Protected final assessment"),el("p",final.first+" to "+final.last+
      " · This consumes the reservation for the frozen decision. No reselection or repeat."),button,status);
    async function read(submit) {
      button.disabled=true;
      try {
        const response=await fetch(base+"/final",submit?{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({seal:s.checks["report.json"],freeze:last.freeze,authorize_once:true})}:{cache:"no-store"});
        const data=await response.json();
        if (!response.ok) throw Error(data.detail);
        if (data) status.replaceChildren(el("p",money(data.base.net/100)+" base · "+money(data.stress.net/100)+" stress · assessment only"),more("Final evidence · cents",data));
        else button.disabled=false;
      } catch(e) {status.textContent=e.message;}
    }
    button.onclick=()=>read(true);
    read(false);
  }
  function grid(headers,rows) {
    const scroll=el("div"),table=el("table"),head=table.createTHead().insertRow();
    scroll.className="program-scroll";
    for (const label of headers) head.append(el("th",label));
    const body=table.createTBody();
    for (const cells of rows) {
      const tr=body.insertRow();
      for (const cell of cells) {
        const td=tr.insertCell();
        if (cell instanceof Node) td.append(cell);
        else td.textContent=cell;
      }
    }
    scroll.append(table);
    return scroll;
  }
  const percent=value=>value==null?"Inconclusive":(100*value).toFixed(1)+"%";
  function powerPreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan,p=n.qualification,g=p.generator;
    host.replaceChildren(el("h3","Synthetic detection power"),
      el("strong",b.paths.toLocaleString()+" generated markets · "+b.executions.toLocaleString()+
        " evaluations maximum · "+m.duration_seconds+" seconds including publication"),
      el("p","Test the unchanged selector against an always-cash baseline. Each seed pairs the same opening ranges and shocks across 13 conditions. No market file, final assessment or model requests."),
      grid(["Test","Long continuation","Short reversion"],[
        ["No signal","Shared noise control","Shared noise control"],
        ["Persistent edge after stress","+1, +3, +5, +9 ticks","+1, +3, +5, +9 ticks"],
        ["Conditional edge","Wide openings","Narrow openings"],
        ["Edge expires","February 2023","March 2023"]]),
      el("p","One NQ contract. Eleven months of training, one month of validation, four monthly decisions and a final refit. Each path tests "+
        p.history.planned+" variations using the fixed "+p.history.trials.toLocaleString()+"-test adjustment from D31."),
      el("p",g.detection+" Cash scores zero. The weakest signal has an expected one-tick profit after stress and a one-tick loss at the severe cost setting."),
      el("p",g.bank==="rehearsal"?"This one-seed rehearsal is separate from the study. Its verdict will be inconclusive.":
        "Require a noise trading upper bound of at most "+percent(g.targets.maximum_noise)+
        ", strong detection lower bounds of at least "+percent(g.targets.minimum_strong)+
        " and weak detection lower bounds above the noise upper bound for both sides. Use individual 95% Wilson intervals."),
      el("small",g.version+" · Policy "+n.policy_sha256.slice(0,16)),
      more("Inspect the frozen signal law, criteria and budget",plan));
    start.textContent=g.bank==="rehearsal"?"Start power rehearsal":"Start 99-seed power study";
    host.append(start);
  }

  function powerReport(view,p,review) {
    const g=p.generator,sc=review.scenarios,t=g.targets;
    const enough=p.repetitions>=t.minimum_repeats;
    const ratio=x=>x.count+" / "+x.total;
    const interval=x=>percent(x.low)+" – "+percent(x.high);
    const outcome=key=>enough?(review.checks[key]?"Met":"Missed"):"Rehearsal";
    const ticks=d=>"+"+(d-5)+(d===6?" tick":" ticks");
    const label=name=>{
      const c=g.scenarios[name];
      if (!c.side) return "Noise";
      const side=c.side==="long"?"Long":"Short";
      if (c.regime) return side+" · "+c.regime+" only";
      if (c.expires) return side+" · expires "+c.expires;
      return side+" · "+ticks(c.drift);
    };
    const gauge=x=>{
      const box=el("div"),bar=el("meter");
      box.className="detection-rate";
      bar.max=x.total;
      bar.value=x.count;
      bar.setAttribute("aria-label","Detected in "+ratio(x)+" markets");
      box.append(bar,el("span",ratio(x)));
      return box;
    };
    view.append(el("p",enough?"The same shocks are shared across conditions within each seed. Intervals describe only these generated markets.":
        "One rehearsal seed. Use the separate study for rates and confidence intervals."),
      el("h3","How often did the selector detect a signal?"),
      el("p","Expected ticks per on-time trade after stressed costs. "+g.detection),
      grid(["Net edge","Long detected","95% interval","Short detected","95% interval"],[6,8,10,14].map(drift=>{
        const left=sc["long_"+drift].detection,right=sc["short_"+drift].detection;
        return [ticks(drift),gauge(left),interval(left),gauge(right),interval(right)];
      })),
      el("p","Noise triggered trades in "+ratio(sc.noise.traded)+" markets. Always holding cash scores "+
        money(review.baseline.net)+" with zero false positives and zero detections."),
      el("h3","Predeclared checks"),
      grid(["Check","Measured bound","Requirement","Result"],[
        ["Noise · any trade",percent(sc.noise.traded.high),"Upper ≤ "+percent(t.maximum_noise),outcome("noise")],
        ...["long","short"].flatMap(side=>[
          [label(side+"_6"),percent(sc[side+"_6"].detection.low),"Lower > "+percent(sc.noise.traded.high),outcome(side+"_weak")],
          [label(side+"_14"),percent(sc[side+"_14"].detection.low),"Lower ≥ "+percent(t.minimum_strong),outcome(side+"_strong")]])]),
      el("h3","After the signal expires"),
      grid(["Scenario","Trades after expiry","Mean net after expiry","Refits until cash · counts"],["long_temporary","short_temporary"].map(name=>{
        const x=sc[name];
        const delays=Object.entries(x.delays).map(([d,n])=>(d==="censored"?"Still invested":d+" refit"+(d==="1"?"":"s"))+" · "+n);
        return [label(name),x.post_trades,money(x.post_net/(100*p.repetitions)),delays.join(", ")||"No captures"];
      })),
      el("p","Delay starts at the first expired month and includes the final refit. Only runs with an earlier capture count. Zero means the first expired month was already in cash."),
      el("h3","Coverage and costs"),
      grid(["Scenario","Traded","Detected","Missed","Captures / opportunities","Inactive trades","Mean stressed net"],
        g.case_order.map(name=>{
          const x=sc[name];
          return [label(name),ratio(x.traded),x.opportunities?ratio(x.detection):"—",x.opportunities?x.missed:"—",
            x.opportunities?x.captures+" / "+x.opportunities:"—",x.inactive,money(x.net/(100*p.repetitions))];
        })),
      el("p","Inactive trades include every entry on a day without the planted signal. Mean net includes those trades and cash months across the full four-month test."),
      el("h3","Training checks on the planted mechanism"),
      el("p","Each seed has four monthly training decisions. These counts use the five-minute long impulse or short reversion. The two checks can overlap. The selector also considers other rules."),
      grid(["Scenario","Positive under severe costs","Cleared both adjusted tests"],g.case_order.filter(k=>sc[k].anchor_fits).map(name=>{
        const x=sc[name];
        return [label(name),x.severe_positive+" / "+x.anchor_fits,x.adjusted_positive+" / "+x.anchor_fits];
      })),
      el("p","The full report contains each seed, frozen decision, fill and outcome. JSON and CSV monetary fields use cents except net_usd."));
  }
  function qualificationPreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan,p=n.qualification,k=p.screen;
    if (m.version==="research-power-v1") return powerPreview(host,plan,start);
    host.replaceChildren(el("h3",p.calibration?"Synthetic calibration":"Qualification against cash · "+p.symbol),
      el("strong",b.paths.toLocaleString()+" "+(p.calibration?"generated markets":"control searches")+" · "+
        b.executions.toLocaleString()+" evaluations maximum · "+m.duration_seconds+" seconds including publication"));
    if (p.calibration) {
      host.append(el("p","Synthetic NQ · six months · two monthly tests and one final fit. Repetitions per condition · "+p.repetitions+"."),
        grid(["Condition","Known behavior"],Object.entries(p.generator.scenarios)));
    } else {
      const scope=n.scope;
      host.append(el("p",scope.sessions[0]+" to "+scope.sessions.at(-1)+" · "+scope.walk_forward+" · "+
        (b.fits-1)+" monthly tests plus a final fit. One contract at "+money(p.costs.commission/100)+" per side. One tick per fill and two under stress."),
        grid(["Control","Procedure · "+p.repetitions+" paths each"],Object.entries(p.control_methods)),
        el("p","Final review requires "+p.acceptance.minimum_outer_months+" monthly tests, at least "+p.acceptance.minimum_invested+
          " invested months, a qualifying final fit, positive stressed net and all six controls at "+p.acceptance.minimum_controls+
          " paths each. Lower levels remain diagnostic. A deadline can end a large run before it completes."),
        el("p",n.final?"Starting binds the final reservation "+n.final.first+" to "+n.final.last+". A separate approval is required to read it.":"Development only. No final file attached."));
      inventory(host,n);
    }
    host.append(el("h4","When cash wins"),
      el("p","Each fit tests six initial mechanisms, two refinements and two challenges at three horizons. Validation can eliminate a candidate. Training evidence determines its rank."),
      el("p","Require "+k.minimum_training+" training trades, "+k.minimum_validation+" validation trades, at least "+k.minimum_blocks+
        " blocks, and a positive lower bound after counting "+p.history.trials+" variations. Training and validation drawdown cap "+money(k.drawdown_cents/100)+
        ". Stay in cash if no distinct candidate clears the cost, stability and concentration checks."),
      more("Mechanisms and input requirements",{available:p.families,unavailable:p.disabled}),
      el("small",p.version+" · Policy "+n.policy_sha256.slice(0,16)+" · No live approval"),
      more("Review complete policy, budget and evidence requirements",plan));
    start.textContent=p.calibration?"Start synthetic calibration":"Authorize up to "+b.executions+" qualification evaluations";
    host.append(start);
  }
  function qualificationReport(view,s,base) {
    const n=s.night,p=n.qualification,a=s.records.assessment;
    const power=s.mandate.version==="research-power-v1";
    view.append(el("h2",power?"Detection power results":p.calibration?"Synthetic calibration results":"Qualification against cash"),
      link("Program ZIP",base+"/downloads/zip"),link("Results CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"),
      el("p",p.version+" · Policy "+n.policy_sha256.slice(0,16)),more("Frozen policy",p));
    if (!a?.review) {
      view.append(el("p",a?.reason||s.reason||"Incomplete evidence"));
      return;
    }
    const r=a.review;
    view.append(el("strong",r.verdict),el("p",p.limitations));
    if (p.calibration) {
      if (power) return powerReport(view,p,r);
      const target=p.generator.targets;
      const enough=p.repetitions>=target.minimum_repeats;
      const upper="Upper ≤ "+percent(target.maximum_false_positive);
      const lower="Lower ≥ "+percent(target.minimum_strong_recovery);
      const check=key=>enough?(r.checks[key]?"Met":"Missed"):"Insufficient runs";
      const ratio=x=>x.count+" / "+x.total;
      const interval=x=>percent(x.low)+" – "+percent(x.high);
      view.append(el("p",p.repetitions+(p.repetitions===1?" repetition":" repetitions")+" per condition. "+(p.repetitions<p.generator.targets.minimum_repeats?
        "Too few repetitions for a rate decision.":"Review the interval checks against the frozen limits.")),
        grid(["Condition","Traded","Positive net","Detected","Missed","Signal captures","Off signal","Final cash"],
          Object.entries(r.scenarios).map(([name,v])=>[name,ratio(v.acted),ratio(v.positive),
            v.opportunities?ratio(v.detection):"—",v.opportunities?v.missed:"—",v.opportunities?v.captures+" / "+v.opportunities:"—",v.off_signal,ratio(v.final_cash)])),
        el("p","Detection requires an entry on a planted opportunity and positive outer stressed net. Traded counts any invested month. Off signal counts entries at the planted time on days without the continuation. A noise or cost trade counts as a false positive."),
        el("h3","Calibration intervals"),
        grid(["Check","95% interval","Target","Result"],[
          ["Noise · traded",interval(r.scenarios.noise.acted),upper,check("noise")],
          ["Cost erasure · traded",interval(r.scenarios.cost.acted),upper,check("cost")],
          ["Persistent signal · detected",interval(r.scenarios.strong.detection),lower,check("recovery")],
          ["Persistent signal · detected and retained",interval(r.scenarios.strong.sustained),lower,check("sustained")],
          ["Captured before decay and ended in cash",interval(r.scenarios.temporary.recovered_then_cash),"Lower ≥ "+percent(target.minimum_decay_abstention),check("decay")]]),
        el("p","The final fit follows the last test month. A shift to cash can still come after losses in that month. Weak and conditional results are diagnostic."),
        more("Per-seed outcomes and decision evidence · cents",a.calibration));
      return;
    }
    const o=a.observed,latest=o.fits.at(-1);
    view.append(el("p",r.reasons.join(" · ")),el("h3","Frozen monthly decisions"),
      el("strong",money(o.stress.net/100)+" stressed · "+money(o.base.net/100)+" base · "+o.cash_months+" cash months"),
      grid(["Test","Frozen decision","Eligible","Trades","Stress"],o.fits.map(f=>[f.outer?.month||"Final fit",
        f.selected?f.selected.label+" · hold "+f.selected.hold+" min":"Cash",f.passing,f.outer?.stress.trades??"—",f.outer?money(f.outer.stress.net/100):"—"])),
      el("h3","Randomized search comparisons"),
      grid(["Method","Median stress","Median cash months","At least observed","Tail fraction"],Object.entries(a.comparisons).map(([name,c])=>
        [name,money(c.median_stress/100),c.median_cash,c.outer_stress.at_least+" / "+p.repetitions,c.outer_stress.plus_one.toFixed(3)])));
    const paired=a.comparisons.matched?.paired;
    if (paired) view.append(el("p","Same traded sessions · median "+money(paired.median/100)+" · tail fraction "+paired.plus_one.toFixed(3)));
    view.append(el("h3","Final training review"),
      el("p","Deflated Sharpe probability "+percent(o.dsr.value)+" · backtest overfitting estimate "+percent(o.pbo.value)+". Overlapping tests and correlated rules limit both estimates."),
      grid(["Mechanism","Hold","Stressed training","Validation","Verdict","Findings"],latest.candidates.map(c=>[c.label,c.hold,
        money(c.training.net/100),money(c.validation.net/100),c.verdict,c.reasons.join(" · ")||"Cleared the training and validation screen"])),
      more("All frozen decisions, similarity and evidence · cents",o.fits),more("Controls and matched exposure · cents",a.comparisons));
    inventory(view,n);
    if (n.final && r.verdict==="QUALIFIED FOR REVIEW" && latest.selected) finalAction(view,s,base,latest);
    else view.append(el("p",n.final?"Final access blocked by the procedure verdict.":"No final reservation attached."));
  }
  function preview(host,plan,api,current) {
    const {budget:b,night:n,mandate:m}=plan;
    const start=el("button",n.transfer?"Authorize "+b.calls+" Codex turns and "+b.executions+" executions":"Authorize "+b.executions+" executions and start");
    start.className="button primary";
    if (n.qualification) qualificationPreview(host,plan,start);
    else if (n.audit) auditPreview(host,plan,start);
    else {
      host.replaceChildren(el("h3",n.rounds+" round"+(n.rounds===1?"":"s")+" · "+n.scope.symbol+" · "+n.scope.sessions.length+" sessions"),
        el("p",windowText(n.scope)),
        el("strong",b.executions+" executions · "+b.prop_executions+" maximum account work units"),
        el("p",n.prior.length+" previous grids · "+n.comparisons+(n.comparisons===1?" pair":" pairs")+" counted for multiple testing. Up to two untried families per round. Only early results guide new designs."),
        el("p","One contract at "+money(n.costs.commission_per_contract_per_side)+" per side. One tick per fill and two under stress. Fixed 3 MNQ Apex estimates use 16 paths per phase. Minimum mean receipts "+money(m.minimum_receipts_usd)+"."),
        el("p","Fit four contracts or cash on stressed training results with a "+money(m.drawdown_limit_usd)+" drawdown cap. "+n.limitations),
        el("p",b.workers+" workers · "+Math.ceil(b.reserved_bytes/1048576)+" MiB reserved · "+m.duration_seconds+" seconds including "+m.reserve_seconds+" for publication. Keep the portal running."));
      if (m.observe_seconds) host.append(el("p","Record a portal heartbeat for "+m.observe_seconds+" seconds, including after work finishes. No recurring starts."));
      inventory(host,n);
      synthesis(host,n);
      if (n.first) host.append(el("h4","First comparison"),recipes(n,n.first));
      else host.append(el("p","ChatGPT sign-in · "+b.calls+" maximum requests. Only synthetic rules and early outcome categories are sent. No tools, API fallback or retries."),
        more("Inspect the first transfer and response schema",{input:n.initial_context,transfer:n.transfer}));
      host.append(more(n.synthesis?"Generation policy, costs and limits":"All permitted rule combinations, costs and limits",plan),start);
    }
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
    if (n.qualification) return qualificationReport(view,s,base);
    if (n.audit) return auditReport(view,s,base);
    view.append(el("h2",r.review.headline),el("strong",r.funnel.rounds+" of "+n.rounds+" rounds complete · "+n.prior.length+" prior grids · "+s.usage.economic_units_reserved+" account work units reserved"),
      el("p",windowText(n.scope)),el("p",n.limitations),link("Program ZIP",base+"/downloads/zip"),link("Decision CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"));
    inventory(view,n);
    synthesis(view,n);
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
        box.append(el("h4",f.month+" · "+weights(f.plan.selected)),el("p","Train "+f.plan.train_first+" through "+f.plan.train_last+". Exclude "+f.embargo+". Assess "+f.test_sessions+" sessions."),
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
