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
  const comparisonNames={baseline:"Current",longer:"Longer history",expanded:"Opening rules",within:"Within band"};
  const suspensionLabels={baseline:"Current",longer:"Longer",within:"Opening rules",combined:"Combined",suspended:"With suspension"};
  const resilienceLabels={...suspensionLabels,combined:"Combined",suspended:"Monthly pause",recovery:"Recovery"};
  const resilienceTitle={discovery:"Discovery under changing conditions",recovery:"Recovery after a pause"};
  const studyLabels=g=>g.stage?{...resilienceLabels,fixed:"Fixed ranges",combined:g.adaptive?"Unpaused":"Learned ranges",
    legacy:"Earlier recovery",recovery:"Training monitor"}:resilienceLabels;
  const studyTitle=g=>g.stage?(g.adaptive?"Training-based pauses and restarts":"Training-only opening ranges")+
    (g.stage==="study"?" · initial study":" · independent confirmation")+(g.version==="evidence-horizon-v1"?" · 44 months":""):resilienceTitle[g.experiment];
  function resiliencePreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan,g=n.qualification.generator;
    const labels=studyLabels(g),kind=g.experiment,rehearsal=g.bank==="rehearsal";
    host.replaceChildren(el("h3",studyTitle(g)),
      el("strong",b.paired_markets.toLocaleString()+" generated markets · "+b.paths.toLocaleString()+
        " comparisons · "+b.executions.toLocaleString()+" evaluations maximum"),
      el("p","Shared daily shocks within this study. No historical data, holdout or model requests."),
      grid(["Approach","Training months","Proposals per fit","Pause rule"],g.arms.map(a=>[
        labels[a],g.training[a],g.proposals[a],a==="suspended"?"Until next fit":a==="legacy"?"Three paper trades":a==="recovery"?(g.stage?"Training losses and mean":"Monitor skipped trades"):"None"])),
      el("p",g.signal));
    if (g.stage) {
      host.append(el("p","Use only earlier training prices to set the range. Reserve two prior months for validation. The adjustment counts "+
        n.qualification.history.trials.toLocaleString()+" variations including the reference. Opening half-widths in ticks are "+g.widths.join(", ")+"."));
    }
    if (kind==="discovery") {
      host.append(el("p","Test persistent signals, higher volatility and reversed opening bands. Then shift the true boundaries while keeping the search fixed. Require at least 50% capture and 80% correct entries on shifted bands with positive stressed net."));
    } else {
      host.append(el("p",g.adaptive?g.adaptive.pause+" "+g.adaptive.restart:"Pause when the last six completed trades total "+money(g.monitor.threshold_cents/100)+
        " or less after stress. "+g.monitor.recovery),
        el("p","Compare persistent signals, two March expiry dates and a February interruption. Require at least 20% fewer trades after expiry and retain 75% of any monthly pause savings."));
    }
    host.append(el("p",rehearsal?"Rehearsal only. The verdict is always inconclusive.":"99 paired seeds. Every check must pass for review. This cannot enable automated decisions."),
      el("small",m.duration_seconds+" seconds including publication · Policy "+n.policy_sha256.slice(0,16)),
      more("Inspect the frozen protocol and limits",plan));
    start.textContent=rehearsal?"Start "+kind+" rehearsal":"Start 99-seed "+kind+" study";
    if (g.stage) start.textContent=(rehearsal?"Start rehearsal":"Start 99-seed "+g.stage)+" · "+kind;
    host.append(start);
  }

  function resilienceReport(host,p,a,scope) {
    const g=p.generator,r=a.review,sc=r.scenarios,view=el("div"),n=p.repetitions;
    const labels=studyLabels(g),discovery=g.experiment==="discovery",cases=g.case_order.slice(1);
    const mean=cents=>money(cents/(100*n));
    const ratio=(x,y)=>y>0?percent(x/y):"—";
    const label=k=>{
      if (k==="noise") return "Noise";
      const c=g.scenarios[k],side=c.side==="long"?"Long":"Short";
      if (c.expires) return side+" · "+(c.widths?"band":"all")+" · Mar "+Number(c.expires.slice(-2));
      const kind=k.split("_")[1];
      return side+" · "+({moderate:"+4 ticks",strong:"+10 ticks",volatile:"volatile +4",conditional:"band +10",
        shifted:"shifted +10",interrupted:"interruption"})[kind];
    };
    const status=k=>{
      const span=el("span",n===1?"Rehearsal":r.checks[k]?"Met":"Missed");
      if (n>1) span.className=r.checks[k]?"check-met":"check-missed";
      return span;
    };
    view.className="diagnosis-report suspension-report";
    host.append(view);
    if (g.stage) view.append(el("p","The selector uses two prior validation months and a "+p.history.trials.toLocaleString()+
      "-variation adjustment. The longer training period is "+g.training.combined+" months. Opening half-widths in ticks are "+g.widths.join(", ")+". Each result covers this evaluation alone. No model access or release."));
    view.append(el("h3",n===1?"Rehearsal · one seed":Object.values(r.checks).filter(Boolean).length+
        " of "+Object.keys(r.checks).length+" predeclared checks met"),
      el("p","Synthetic only · "+n+(n===1?" seed":" seeds")+" per condition. Dollar amounts are mean stressed net per path including cash. Counts cover all paths. Cash earns $0."),
      grid(["Noise",...g.arms.map(a=>labels[a]),"Upper bound ≤ 5%"],[
        ["Any trade",...g.arms.map(a=>sc.noise[a].acted.count+" / "+n),status("noise")],
        ["95% upper bound",...g.arms.map(a=>percent(sc.noise[a].acted.high)),""]]));
    if (discovery) {
      view.append(el("h3","Does the combined search still detect the signal?"),
        el("p",(g.stage?"Opening rules use 11 months. Other searches use "+g.training.combined+". The learned search compares both sides of each training boundary with at least two distinct widths per side.":
          "Current and Opening rules use 11 months. Longer and Combined use 23. The two searches with opening rules split at four ticks of half-width.")+" Clean paths capture the right side on time, earn positive stressed net on captures and overall, and avoid inactive or mistimed entries."),
        grid(["Signal",...g.arms.map(a=>labels[a]),g.stage?"Learned lower 95%":"Combined lower 95%","Minimum","Check"],
          cases.filter(k=>!k.endsWith("_shifted")).map(k=>[label(k),...g.arms.map(a=>sc[k][a].clean.count+" / "+n),
            percent(sc[k].combined.clean.low),g.scenarios[k].volatile||g.scenarios[k].widths?"50%":"80%",status(k)])),
        el("p","On aligned bands the combined search must also beat both individual changes. Long uses narrow openings and short uses wide openings."),
        grid(["Aligned signal","Gain vs longer","Gain vs opening rules","Check"],cases.filter(k=>k.endsWith("_conditional")).map(k=>{
          const x=sc[k],gain=a=>x.combined.clean.count-x[a].clean.count;
          return [label(k),gain("longer"),gain("within"),status(k+"_gain")];
        })),
        el("h3","What happens when the true range shifts?"),
        el("p","Only widths 1–2 for long and "+g.scenarios.short_shifted.widths.join("–")+" for short now carry drift. Require ≥50% capture, ≥80% correct entries and positive net. Staying in cash cannot pass."),
        grid(["Signal","Captures / possible","Capture","Correct entries","Inactive entries","Net","Check"],
          cases.filter(k=>k.endsWith("_shifted")).map(k=>{
            const x=sc[k].combined;
            return [label(k),x.captures+" / "+x.opportunities,ratio(x.captures,x.opportunities),ratio(x.captures,x.trades),x.inactive,mean(x.net),status(k)];
          })));
    } else {
      view.append(el("h3","Does recovery preserve savings after expiry?"),
        el("p","All approaches use identical monthly selections. Compare recovery with no pause. Retain ≥95% of earlier captures, cut later trades by ≥20%, improve later net and keep ≥75% of positive monthly pause savings without reducing full net."),
        grid(["Signal ends","Later trades","Fewer","Saved after expiry","Savings kept","Earlier captures kept","Full net change","Check"],
          cases.filter(k=>g.scenarios[k].expires).map(k=>{
            const {combined:c,suspended:s,recovery:x}=sc[k];
            return [label(k),c.post_trades+" → "+x.post_trades,ratio(c.post_trades-x.post_trades,c.post_trades),
              mean(x.post_net-c.post_net),ratio(x.post_net-c.post_net,s.post_net-c.post_net),
              ratio(x.captures,c.captures),mean(x.net-c.net),status(k)];
          })),
        el("h3","How much did pausing cost while the signal persisted?"),
        el("p","Retain ≥95% of captures and net with at most five lost clean detections. At +4 ticks also skip fewer trades and earn more than the monthly pause."),
        grid(["Signal","Captures kept","Net kept","Clean lost","Retention","Skips · monthly → recovery","Net vs monthly","Restart"],
          cases.filter(k=>k.endsWith("_moderate")||k.endsWith("_conditional")).map(k=>{
            const {combined:c,suspended:s,recovery:x}=sc[k];
            return [label(k),ratio(x.captures,c.captures),ratio(x.net,c.net),r.pairs[k].combined.losses,status(k),
              s.skipped+" → "+x.skipped,mean(x.net-s.net),k.endsWith("_moderate")?status(k+"_restart"):"—"];
          })),
        el("h3","Did trading resume after the interruption?"),
        el("p","The signal disappears February 1–14. Require savings in the gap against no pause, then more February captures and higher full net than the monthly pause."),
        grid(["Signal","Gap savings","Restored captures · monthly → recovery","Net vs monthly","Check"],
          cases.filter(k=>g.scenarios[k].gap).map(k=>{
            const {combined:c,suspended:s,recovery:x}=sc[k];
            return [label(k),mean(x.gap_net-c.gap_net),s.restored+" → "+x.restored,mean(x.net-s.net),status(k)];
          })));
    }
    if (g.adaptive) {
      view.append(el("h3","When did trading stop and what did restarts change?"),
        el("p","Alert delay counts opportunities from expiry through the first alert in each alerted month. The denominator includes every exposed month across seeds. Extra entries and net compare with staying paused after the same first alert."),
        grid(["Signal ends","Months alerted / exposed","Mean delay","Restarts","Extra later entries","Later net from restarts"],
          cases.filter(k=>g.scenarios[k].expires).map(k=>{
            const x=sc[k].recovery;
            return [label(k),x.months_alerted+" / "+x.months_exposed,x.months_alerted?(x.delay_sum/x.months_alerted).toFixed(2):"—",
              x.restarts_after,x.extra_post_trades,mean(x.extra_post_net)];
          })));
    }
    const choice=el("label","Inspect "+g.experiment+" decisions "),select=el("select"),detail=el("div");
    choice.append(select);
    for (const k of g.case_order) select.add(new Option(label(k),k));
    select.value=discovery?"long_shifted":"long_all_01";
    detail.setAttribute("aria-live","polite");
    const months=new Map(scope.months.slice(-4).map(m=>[m,scope.sessions.filter(day=>day.startsWith(m)).slice(1)]));
    function traceFor(d,event,original) {
      const trace=el("details");
      trace.className="suspension-trace";
      trace.append(el("summary","View trades"));
      trace.ontoggle=()=>{
        if (!trace.open||trace.querySelector("table")) return;
        const days=months.get(d.month),executed=new Set(d.fills.map(f=>f[0]));
        const first=g.adaptive?0:d.fills.filter(f=>f[0]<=event.index).slice(-g.monitor.trades)[0][0];
        const entries=g.adaptive?original.fills:original.fills.filter(f=>f[0]>=first&&(!event.restart||days[f[0]]<=event.restart));
        if (g.adaptive) trace.append(el("p","Monthly loss limit "+money(d.params.limit/100)+" · Training mean "+
          money(d.params.net/d.params.count/100)+" per executed trade."));
        trace.append(grid(["Date","Decision","Scheduled","Booked"],entries.map(f=>{
          const day=days[f[0]],kept=executed.has(f[0]),net=money(f[5]/100);
          const marks=d.events.flatMap(e=>[e.restart===day?"Restart":"",e.day===day?"Pause after fill":"",
            e.confirmation===day?"Confirmed on paper":""].filter(Boolean));
          const action=marks.join(" · ")||(kept?"Executed":"Paper only");
          return [day,action,net,kept?net:"—"];
        })));
      };
      return trace;
    }
    const render=()=>{
      const k=select.value,x=sc[k],target=g.arms.at(-1);
      detail.replaceChildren(grid(["Approach","Entries","Net",...(discovery?
        ["08:38 captures","08:41 captures","Inactive early / late","Mistimed"]:
        ["Alerts","Confirmed","Restarted","Skipped","Post-expiry net"])],g.arms.map(arm=>{
          const y=x[arm];
          return [labels[arm],y.trades,mean(y.net),...(discovery?
            [y.early,y.late,y.early_inactive+" / "+y.late_inactive,y.mistimed]:
            [y.alerts,y.confirmations,y.restarts,y.skipped,g.scenarios[k].expires?mean(y.post_net):"—"])];
        })),grid([labels[target]+" against","Higher net","Lower net","Same net","Clean gained","Clean lost"],
          g.arms.slice(0,-1).map(arm=>{
            const y=r.pairs[k][arm];
            return [labels[arm],y.improved,y.worse,y.unchanged,y.gains,y.losses];
          })));
      if (discovery&&g.stage) {
        const counts=new Map();
        for (const row of a.calibration) if (row.case===k&&row.arm==="combined") {
          for (const d of row.decisions.slice(0,-1)) {
            const name=d.selected||"Cash";
            counts.set(name,1+(counts.get(name)||0));
          }
        }
        detail.append(el("p","Each monthly selection uses training prices and a validation veto. The cutoff is the high minus the low in ticks across six completed opening minutes."),
          grid(["Frozen rule","Opening span","Months selected"],Array.from(counts,([name,count])=>{
            const band=name.match(/^(low|high)([0-9]+)-/);
            return [name,band?(band[1]==="low"?"≤ ":"> ")+band[2]+" ticks":name==="Cash"?"—":"All",count];
          })));
      }
      if (discovery) return;
      const events=[];
      const originals=new Map(a.calibration.filter(row=>row.case===k&&row.arm==="combined").map(row=>[row.seed,row.decisions]));
      for (const row of a.calibration) {
        if (row.case!==k||row.arm!=="recovery") continue;
        for (const d of row.decisions) for (const event of d.events||[]) {
          const original=originals.get(row.seed).find(choice=>choice.month===d.month);
          events.push([row.seed,d.selected,event.day,money(event.loss_cents/100),event.confirmation||"—",event.restart||"—",traceFor(d,event,original)]);
        }
      }
      detail.append(el("p",(g.adaptive?g.adaptive.pause+" "+g.adaptive.restart:
        "Keep the triggering trade when the last six total "+money(g.monitor.threshold_cents/100)+" or less. "+g.monitor.recovery)+
        " Skipped outcomes never enter net. A confirmation on the last opportunity cannot restart that month."),
        events.length?grid(["Seed","Frozen rule","Alert date",g.adaptive?"Drawdown":"Six trades","Confirmation","Actual restart","Schedule"],events):el("p","No recovery alerts in this condition."));
    };
    select.onchange=render;
    render();
    view.append(el("h3","Paired outcomes"),choice,detail,el("p","Wilson bounds apply to individual rates. The conditions share shocks, so the checks are dependent."),
      more("Review all paired results",r));
  }

  function suspensionPreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan,g=n.qualification.generator,monitor=g.monitor;
    const rehearsal=g.bank==="rehearsal";
    host.replaceChildren(el("h3","Combined rules and early suspension"),
      el("strong",b.paired_markets.toLocaleString()+" generated markets · "+b.paths.toLocaleString()+
        " comparisons · "+b.executions.toLocaleString()+" evaluations maximum"),
      el("p","Every approach sees the same openings and price shocks. No historical data, holdout or model requests."),
      grid(["Approach","Training months","Proposals per fit","Opening rules","Pause on losses"],g.arms.map(a=>[
        suspensionLabels[a],g.training[a],g.proposals[a],g.proposals[a]>10?"Yes":"No",a==="suspended"?"Yes":"No"])),
      el("p","After "+monitor.trades+" completed trades, pause if their total under stressed costs is "+
        money(monitor.threshold_cents/100)+" or lower. Recheck after every trade using the latest six. Keep the triggering trade. Skip later entries until the next monthly fit."),
      el("p","Compare clean detection, premature stops and losses after expiry. Signals can end at the start of a month or halfway through it."),
      el("p",rehearsal?"Separate rehearsal only. It always returns an inconclusive verdict.":
        "Require at least 20% fewer trades after expiry and better net after expiry in each case. Also check earlier captures, full net, noise and persistent signals."),
      el("small",m.duration_seconds+" seconds including publication · Policy "+n.policy_sha256.slice(0,16)),
      more("Inspect the frozen protocol and limits",plan));
    start.textContent=rehearsal?"Start suspension rehearsal":"Start 99-seed suspension study";
    host.append(start);
  }

  function suspensionReport(host,p,assessment,scope) {
    const view=el("div"),r=assessment.review,g=p.generator,t=g.targets,sc=r.scenarios;
    const rehearsal=g.bank==="rehearsal",cases=g.case_order,arms=g.arms;
    view.className="diagnosis-report suspension-report";
    host.append(view);
    const label=k=>{
      if (k==="noise") return "Noise · any trade";
      const c=g.scenarios[k];
      const what=c.regime?c.regime+" only":"+"+(c.drift-5)+(c.drift===6?" tick":" ticks");
      return (c.side==="long"?"Long":"Short")+" · "+what+(c.expires?" expires "+c.expires:"");
    };
    const result=key=>{
      const tag=el("span",rehearsal?"Rehearsal":r.checks[key]?"Met":"Missed");
      if (!rehearsal) tag.className=r.checks[key]?"check-met":"check-missed";
      return tag;
    };
    const rate=(n,d)=>d>0?percent(n/d):"—";
    const mean=x=>money(x/(100*p.repetitions));
    const expired=cases.filter(k=>g.scenarios[k].expires);
    const persistent=cases.filter(k=>k!=="noise"&&!g.scenarios[k].expires&&!k.endsWith("_weak"));
    const heading=rehearsal?"Rehearsal · one independent seed":Object.values(r.checks).filter(Boolean).length+
      " of "+Object.keys(r.checks).length+" predeclared checks met";
    view.append(el("h3",heading),
      el("p","Combined uses 23 months of training and conditional opening rules. Suspension keeps the same monthly decisions and pauses after the last six trades total "+
        money(g.monitor.threshold_cents/100)+" or less under stress. Each new monthly fit resets the monitor."),
      el("h3","Did suspension limit losses after expiry?"),
      el("p","Each date is the first day without drift. Amounts are averages across all paths, including those in cash. Positive changes favor suspension."),
      grid(["Signal and expiry","Trades · combined → suspended","Fewer trades","Post-expiry net saved","Full net change","Captures retained","Check"],
        expired.map(k=>{
          const {combined:c,suspended:s}=sc[k],pair=r.pairs[k];
          return [label(k),c.post_trades+" → "+s.post_trades,rate(c.post_trades-s.post_trades,c.post_trades),
            mean(pair.post_savings),mean(pair.net_change),rate(s.captures,c.captures),result(k)];
        })),
      el("p","Require at least "+percent(t.minimum_reduction)+" fewer post-expiry trades, improved post-expiry net, no decline in full net and "+
        percent(t.retention)+" earlier captures retained."),
      el("h3","What did early stops cost while the signal persisted?"),
      grid(["Persistent signal","Paths paused early","Skipped trades","Captures retained","Net retained","Clean detections lost","Check"],
        persistent.map(k=>{
          const {combined:c,suspended:s}=sc[k],pair=r.pairs[k];
          return [label(k),pair.premature_paths+" / "+p.repetitions,pair.skipped_before,rate(s.captures,c.captures),
            rate(s.net,c.net),pair.losses,result(k+"_retention")];
        })),
      el("p","A premature stop skips a scheduled trade before expiry. Retain at least "+percent(t.retention)+
        " of aggregate captures and stressed net. Lose at most "+t.max_lost+" clean detections per condition."),
      el("h3","Clean detections by approach"),
      el("p","A clean path captures the correct side at 08:38, has positive stressed net on captures and overall, and avoids inactive or mistimed entries before expiry. Noise counts any trade."),
      grid(["Signal",...arms.map(a=>suspensionLabels[a])],cases.map(k=>[label(k),...arms.map(a=>{
        const x=k==="noise"?sc[k][a].acted:sc[k][a].clean;
        if (k==="noise") return x.count+" / "+x.total;
        const box=el("div"),bar=el("meter");
        box.className="detection-rate";
        bar.max=x.total;
        bar.value=x.count;
        bar.setAttribute("aria-label",x.count+" of "+x.total+" clean detections");
        box.append(bar,el("span",x.count+" / "+x.total));
        return box;
      })])),
      el("p","Current and opening rules train for 11 months. Longer uses 23 months without the added rules. The weak +1 tick cases are descriptive."),
      el("h3","Detection and noise checks"),
      grid(["Condition","Measured","Target","Check"],[
        ["Noise · highest upper bound",percent(Math.max(...arms.map(a=>sc.noise[a].acted.high))),"≤ "+percent(t.maximum_noise),result("noise")],
        ...persistent.map(k=>[label(k),percent(Math.min(sc[k].combined.clean.low,sc[k].suspended.clean.low)),
          "≥ "+percent(g.scenarios[k].regime?t.minimum_conditional:t.minimum_persistent),result(k+"_detection")]),
        ...["long","short"].map(side=>{
          const x=sc[side+"_conditional"];
          return [side+" · combined vs single changes",x.combined.clean.count+" clean","> "+Math.max(x.longer.clean.count,x.within.clean.count),result(side+"_gain")];
        })]),
      el("p","Detection uses the lower of the two individual 95% Wilson lower bounds for combined and suspended. Combined must also beat both single changes on conditional signals."));
    const select=el("select"),choice=el("label","Inspect suspension decisions "),detail=el("div");
    for (const k of cases) select.add(new Option(label(k),k));
    select.value="long_temporary";
    choice.append(select);
    detail.setAttribute("aria-live","polite");
    function show() {
      const k=select.value,pair=r.pairs[k];
      const events=[];
      const reference=new Map(assessment.calibration.filter(row=>row.case===k&&row.arm==="combined").map(row=>[row.seed,row]));
      for (const row of assessment.calibration) {
        if (row.arm!=="suspended"||row.case!==k) continue;
        for (const d of row.decisions) if (d.trigger) {
          const month=reference.get(row.seed).decisions.find(x=>x.month===d.month);
          const days=scope.sessions.filter(day=>day.startsWith(d.month)).slice(1);
          const count=d.fills.length,omitted=month.fills.length-count;
          const trace=el("details");
          trace.className="suspension-trace";
          trace.append(el("summary",omitted+" skipped"));
          trace.ontoggle=()=>{
            if (!trace.open||trace.querySelector("table")) return;
            const fills=month.fills.slice(count-g.monitor.trades);
            trace.append(grid(["Session","Action","Stress without pause","Stress with pause"],
              fills.map(([index,,,,,net],i)=>{
                const kept=i<g.monitor.trades;
                return [days[index],kept?(i===g.monitor.trades-1?"Trigger · kept":"Kept"):"Skipped",money(net/100),kept?money(net/100):"—"];
              })));
          };
          events.push([row.seed,d.trigger.day,d.selected,money(d.trigger.loss_cents/100),trace]);
        }
      }
      detail.replaceChildren(el("p","Full stressed net improved in "+pair.improved+" paths, declined in "+pair.worse+
          " and was unchanged in "+pair.unchanged+". Alerts fired "+pair.alerts+" times. "+pair.skipped+" entries were skipped, including "+
          pair.skipped_before+" before expiry."),
        grid(["Approach","Captures","Trades","Mean stressed net","Mean post-expiry net"],arms.map(a=>{
          const x=sc[k][a];
          return [suspensionLabels[a],x.opportunities?x.captures+" / "+x.opportunities:"—",x.trades,mean(x.net),g.scenarios[k].expires?mean(x.post_net):"—"];
        })));
      if (events.length) detail.append(el("p","Expand an alert to compare the last six completed trades and any later opportunities that month. Skipped outcomes belong only to the unpaused comparison."),
        grid(["Seed","Alert date","Frozen rule","Last six trades","Trade details"],events));
      else detail.append(el("p","No alerts in this condition."));
    }
    select.onchange=show;
    show();
    view.append(el("h3","Monthly suspension record"),choice,detail,more("Review all paired results",r));
  }

  function diagnosisPreview(host,plan,start) {
    const {budget:b,night:n,mandate:m}=plan,p=n.qualification,g=p.generator;
    const rehearsal=g.bank==="rehearsal";
    host.replaceChildren(el("h3","Why signals are missed"),
      el("strong",b.paired_markets.toLocaleString()+" generated markets · "+b.paths.toLocaleString()+
        " comparisons · "+b.executions.toLocaleString()+" evaluations maximum"),
      el("p","Test the same daily shocks under four approaches. No market file, holdout or model requests. The historical selector stays unchanged."),
      grid(["Approach","Training","Variations per fit","Regime coverage"],g.arms.map(a=>[
        comparisonNames[a],g.training[a]+" months",3*g.proposals[a],
        a==="within"?"Within each added rule’s opening band":"All training days"])),
      el("p","Both expanded searches add wide and narrow opening rules for each direction. All four use the same "+
        p.history.trials.toLocaleString()+"-test adjustment, one validation month, four test months and a final refit."),
      el("p","Eleven conditions per seed include noise, +1, +4 and +10 expected ticks after stress, openings with a signal only in one band and signals that expire."),
      el("p",rehearsal?"This separate rehearsal has no rate verdict.":
        "Check noise and strong signals across all four approaches. Measure paired gains at +4 and in conditional cases, conditional detection bounds and trading after expiry. All checks must pass."),
      el("small",m.duration_seconds+" seconds including publication · Policy "+n.policy_sha256.slice(0,16)),
      more("Inspect the frozen cases, rules and review limits",plan));
    start.textContent=rehearsal?"Start diagnosis rehearsal":"Start 99-seed diagnosis";
    host.append(start);
  }

  function diagnosisReport(host,p,r) {
    const view=el("div");
    view.className="diagnosis-report";
    host.append(view);
    const g=p.generator,sc=r.scenarios,t=g.targets,rehearsal=g.bank==="rehearsal";
    const labels={weak:"+1 tick",moderate:"+4 ticks",strong:"+10 ticks",
      conditional:"Conditional",temporary:"Expires"};
    const label=k=>{
      if (k==="noise") return "Noise · any trade";
      const [side,kind]=k.split("_"),c=g.scenarios[k];
      return (side==="long"?"Long":"Short")+" · "+labels[kind]+(c.regime?" ("+c.regime+")":c.expires?" "+c.expires:"");
    };
    const ratio=x=>x.count+" / "+x.total;
    const names=g.arms.map(a=>comparisonNames[a]);
    const gauge=x=>{
      const box=el("div"),bar=el("meter");
      box.className="detection-rate";
      bar.max=x.total;
      bar.value=x.count;
      bar.setAttribute("aria-label",ratio(x)+" clean detections");
      box.append(bar,el("span",ratio(x)));
      return box;
    };
    const condition=el("select"),choice=el("label","Inspect a signal "),details=el("div");
    for (const key of g.case_order.filter(k=>k!=="noise")) condition.add(new Option(label(key),key));
    condition.value="long_conditional";
    choice.append(condition);
    details.setAttribute("aria-live","polite");
    const reasons={adjusted:"Adjusted evidence",coverage:"Regime coverage",sample:"Minimum samples",cost:"Severe costs",
      regime_loss:"Regime loss",training:"Training net",validation:"Validation net",risk:"Drawdown",
      stability:"Stability",concentration:"Concentration",neighbors:"Neighboring horizons",duplicate:"Duplicate"};
    function explain() {
      const k=condition.value,group=sc[k];
      const blockers=Object.keys(reasons).filter(key=>g.arms.some(a=>group[a].overlap[key]));
      const selected=g.scenarios[k];
      const context=selected.regime?
        "The signal only occurs on "+selected.regime+" openings. Check whether any proposal traded exactly those days.":
        selected.expires?"The signal expires in "+selected.expires+". The counts below cover earlier months.":
        "Expected ticks per on-time trade are "+(selected.drift-5)+" after stress and "+(selected.drift-7)+" after severe costs.";
      details.replaceChildren(el("p",context),grid(["Approach","No match","Blocked","Outranked","Selected","Clean rate · 95% interval"],
        g.arms.map(a=>{
          const x=group[a],s=x.status;
          return [comparisonNames[a],s.absent||0,s.blocked||0,s.outranked||0,s.selected||0,
            rehearsal?"Rehearsal":percent(x.clean.low)+" – "+percent(x.clean.high)];
        })),
        el("p","Counts cover monthly decisions while the signal was active. An exact match trades the right side at 08:38 on all active training days and stays out on other days."));
      if (blockers.length) details.append(
        grid(["Blocking check",...names],blockers.map(key=>[reasons[key],...g.arms.map(a=>
          (group[a].overlap[key]||0)+" / "+(group[a].alone[key]||0))])),
        el("p","Each cell shows blocked months with this reason / months where it was the only reason for at least one match. Reasons can overlap."));
      else details.append(el("p","No matching proposal was blocked in this case."));
      details.append(grid(["Approach","Captures / opportunities","Inactive trades","Mean stressed net"],
        g.arms.map(a=>{
          const x=group[a];
          return [comparisonNames[a],x.captures+" / "+x.opportunities,x.inactive,money(x.net/(100*p.repetitions))];
        })),grid(["Compared with","New clean detections","Lost clean detections"],
        Object.entries(r.pairs[k]).map(([pair,v])=>[pair.split("_").map(a=>comparisonNames[a]).join(" vs "),v.gains,v.losses])));
    }
    condition.onchange=explain;
    explain();
    const check=(key,title,limit)=>[title,limit,rehearsal?"Rehearsal":r.checks[key]?"Met":"Missed"];
    const limits=[check("noise","Noise trading","All upper bounds ≤ "+percent(t.maximum_noise))];
    for (const side of ["long","short"]) {
      const name=side==="long"?"Long · ":"Short · ";
      limits.push(check(side+"_strong",name+"+10 ticks","All lower bounds ≥ "+percent(t.minimum_strong)),
        check(side+"_longer",name+"+4 ticks","Longer history gains more than it loses vs current"),
        check(side+"_gains",name+"conditional gains","Within band gains more than it loses vs current and opening rules"),
        check(side+"_conditional",name+"conditional detection","Within band lower bound ≥ "+percent(t.minimum_conditional)),
        check(side+"_expiry",name+"after expiry","Within band must keep trades at or below current and net at or above current"));
    }
    view.append(el("p",rehearsal?"Rehearsal only. Use the separate study for rates.":
        "Each seed pairs four searches on identical markets. The comparisons describe these generated conditions only."),
      el("h3","Clean detections by market"),
      el("p","Longer history increases training from 11 to 23 months. The opening rules add wide and narrow ranges for both directions. The last approach checks regime coverage inside each added rule’s range."),
      el("p","A clean detection captures the signal at 08:38, earns positive stressed net on captures and overall, and avoids other entries before expiry. The noise row counts any trade. Cash scores zero throughout."),
      grid(["Condition",...names],g.case_order.map(k=>[label(k),...g.arms.map(a=>k==="noise"?ratio(sc[k][a].acted):gauge(sc[k][a].clean))])),
      el("p",rehearsal?"Use the full bank to check the noise limit.":"Highest 95% upper bound on noise trading across the four approaches is "+
        percent(Math.max(...g.arms.map(a=>sc.noise[a].acted.high)))+"."),
      el("h3","Where did the signal get lost?"),choice,details,
      el("h3","After expiry"),
      grid(["Signal","Approach","Trades","Mean net per path","Refits to cash · counts"],
        ["long_temporary","short_temporary"].flatMap(k=>g.arms.map(a=>{
          const x=sc[k][a];
          const delay=Object.entries(x.delays).map(([d,n])=>(d==="censored"?"Still invested":d+" refit"+(d==="1"?"":"s"))+" · "+n);
          return [label(k),comparisonNames[a],x.post_trades,money(x.post_net/(100*p.repetitions)),delay.join(", ")||"No captures"];
        }))),
      el("p","Delay starts at the first expired month. Only paths with earlier captures count. The final refit is included."),
      el("h3","Predeclared checks"),grid(["Check","Requirement","Result"],limits),
      el("p","Intervals use individual 95% Wilson bounds across seeds. Paired counts describe gains and losses without a significance test."),
      more("Inspect all saved counts, intervals and comparisons",r));
  }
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
    if (["research-resilience-v1","research-boundaries-v1","research-horizon-v1"].includes(m.version)) return resiliencePreview(host,plan,start);
    if (m.version==="research-suspension-v1") return suspensionPreview(host,plan,start);
    if (m.version==="research-diagnosis-v1") return diagnosisPreview(host,plan,start);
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
  function advisor(view,s,request) {
    const box=el("article"), content=el("div"), preview=el("button","Preview local evidence");
    box.className="qualification-advisor";
    content.setAttribute("aria-live","polite");
    preview.className="button";
    box.append(el("h3","Read-only advisor"),
      el("p","Explain the saved decision using verified totals. Runs locally without a model request. No new search, rule changes or final access."),
      preview,content);
    view.append(box);
    function show(receipt,rawReceipt) {
      const claims=receipt.summary.claims;
      const explanation=el("div");
      explanation.append(el("strong","Verified locally · "+claims.review.verdict+" · Final fit in "+
        (claims.choice.final==="cash"?"cash":"a development rule")));
      function item(statement) {
        const row=el("div"), refs=Object.fromEntries(statement.claims.map(id=>[id,claims[id]]));
        row.append(el("p",statement.text),more("Evidence · "+statement.claims.join(" + "),refs));
        return row;
      }
      const groups=el("div");
      groups.className="advisor-groups";
      for (const [kind,title] of [["decision","Why this decision"],["failure","Failed checks"],["gap","Missing evidence"]]) {
        const part=el("div");
        part.append(el("h4",title));
        const rows=receipt.statements.filter(x=>x.kind===kind);
        if (!rows.length) part.append(el("p","None recorded."));
        for (const row of rows) {
          const card=item(row);
          if (row.finding===receipt.highlight) card.className="advisor-highlight";
          part.append(card);
        }
        groups.append(part);
      }
      const save=el("button","Download verified explanation");
      save.className="button";
      save.onclick=()=>{
        const url=URL.createObjectURL(new Blob([rawReceipt],{type:"application/json"}));
        const a=link("",url);
        a.download="advisor-"+receipt.summary_sha256.slice(0,12)+".json";
        a.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
      };
      explanation.append(groups,el("p","These findings describe development evidence only. The saved decision stands."),
        save,more("Approved claims and verification record",receipt));
      content.replaceChildren(explanation);
    }
    function reset(message) {
      content.replaceChildren(el("p",message));
      preview.disabled=false;
      preview.hidden=false;
    }
    preview.onclick=async()=>{
      preview.disabled=true;
      content.replaceChildren(el("p","Checking the report and frozen decisions…"));
      try {
        const {summary,summary_sha256}=await request();
        if (summary.report_sha256!==s.checks["report.json"]) throw Error("The report changed. Reopen this session.");
        const c=summary.claims, approve=el("button","Approve and explain locally"), cancel=el("button","Cancel");
        approve.className="button primary";
        cancel.className="button";
        cancel.onclick=()=>reset("Summary closed without approval.");
        const raw=more("Exact local summary · "+summary_sha256.slice(0,16),summary);
        const limits=c.limits, screen=c.screen, controls=c.controls;
        const facts=grid(["Evidence","Saved totals"],[
          ["Final fit",c.choice.final==="cash"?"Cash":"Development rule"],
          ["Final variations",screen.qualified+" qualified · "+screen.rejected+" rejected · "+
            screen.inconclusive+" inconclusive · "+screen.further+" for further research"],
          ["Repeated tests",c.robustness.trials.toLocaleString("en-US")+" trials counted · "+
            c.robustness.weak+" weak after adjustment · "+c.robustness.slippage+" nonpositive with extra slippage"],
          ["Stressed net",money(c.stress.net_cents/100)],
          ["Monthly coverage",c.months.invested+" invested · minimum "+limits.minimum_invested+
            " invested and "+limits.minimum_outer_months+" tested"],
          ["Controls",Object.keys(controls.tails).length+" of "+limits.required_controls.length+
            " families · "+controls.paths_each+" paths each · minimum "+limits.minimum_controls],
          ["Upper tails",Object.entries(controls.tails).map(([k,v])=>k+" "+v.toFixed(3)).join(" · ")+
            " · limit "+limits.upper_tail.toFixed(3)],
          ...(c.paired?[["Matched comparison",c.ties.equal+" search ties · fixed-exposure median "+
            money(c.paired.median_cents/100)+" · tail "+c.paired.tail.toFixed(3)]]:[])
        ]);
        preview.hidden=true;
        content.replaceChildren(el("strong",c.review.verdict+" · "+c.months.cash+" of "+c.months.tested+
          " test months in cash · "+c.stress.trades+" trades"),
          el("p","Review the aggregate claims below. Approval covers only this summary and sends nothing outside AlphaQuest."),
          facts,raw,approve,cancel);
        approve.onclick=async()=>{
          content.replaceChildren(el("p","Rechecking the seal and citations…"));
          try {
            // Preserve the server's exact JSON numbers for checksum verification.
            const rawReceipt=await request({approve_local:true,summary_sha256},true);
            const receipt=JSON.parse(rawReceipt);
            if (receipt.summary_sha256!==summary_sha256) throw Error("Evidence changed. Preview it again.");
            show(receipt,rawReceipt);
          } catch (e) { reset(e.message); }
        };
      } catch (e) { reset(e.message); }
    };
  }
  function qualificationReport(view,s,base,requestAdvisor) {
    const n=s.night,p=n.qualification,a=s.records.assessment;
    const resilience=["research-resilience-v1","research-boundaries-v1","research-horizon-v1"].includes(s.mandate.version);
    const suspension=s.mandate.version==="research-suspension-v1";
    const diagnosis=s.mandate.version==="research-diagnosis-v1";
    const power=s.mandate.version==="research-power-v1";
    view.append(el("h2",resilience?studyTitle(p.generator)+" · results":suspension?"Early suspension results":diagnosis?"Missed signal results":power?"Detection power results":p.calibration?"Synthetic calibration results":"Qualification against cash"),
      link("Program ZIP",base+"/downloads/zip"),link("Results CSV",base+"/downloads/csv"),link("Full report",base+"/downloads/json"),
      el("p",p.version+" · Policy "+n.policy_sha256.slice(0,16)),more("Frozen policy",p));
    if (!a?.review) {
      view.append(el("p",a?.reason||s.reason||"Incomplete evidence"));
      return;
    }
    const r=a.review;
    view.append(el("strong",r.verdict),el("p",p.limitations));
    if (p.calibration) {
      if (resilience) return resilienceReport(view,p,a,n.scope);
      if (suspension) return suspensionReport(view,p,a,n.scope);
      if (diagnosis) return diagnosisReport(view,p,r);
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
    if (s.status==="complete" && p.version==="offline-qualification-v1" && !n.final &&
        s.plan.role==="development_only" && s.mandate.development_only && !s.mandate.reservation_id) {
      const ready=link("Download readiness JSON",base+"/readiness");
      ready.download="readiness.json";
      view.append(ready);
      advisor(view,s,requestAdvisor);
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
  function report(panel,r,base,requestAdvisor) {
    const view=el("div"),s=r.session,n=s.night,a=s.records.assessment;
    view.id="program-report";
    panel.append(view);
    if (n.qualification) return qualificationReport(view,s,base,requestAdvisor);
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
  function advisorStudy(host,api) {
    const box=el("details"), body=el("div");
    box.className="panel advisor-study";
    box.append(el("summary","Synthetic advisor evaluation · Priority 6.2"),body);
    host.append(box);
    box.ontoggle=async()=>{
      if (!box.open || body.childElementCount) return;
      body.append(el("p","Verifying the saved responses…"));
      try {
        const {receipt,examples}=await api("/advisor-study");
        const {evaluation:e,attempts,approval}=receipt, t=e.totals;
        const path="/api/research-sessions/advisor-study?download=";
        const titles={cash_benchmark:"Did not beat cash",matched_ties:"Matched ties",coverage:"Too few months",
          tail_timing:"Timing control failed",exposure:"Tested exposure",no_final_rule:"No final rule",
          sensitivity:"Sensitivity",control_coverage:"Missing controls",fixed_exposure:"Fixed exposure failed"};
        const label=x=>titles[x]||x?.replaceAll("_"," ")||"Unavailable";
        const lead=x=>x ? (x.priority?"✓ ":"✗ ")+label(x.finding) : "Unavailable";
        const rows=Object.entries(e.cases).map(([id,c])=>{
          const example=examples[id], evidence=el("details");
          evidence.append(el("summary",id+" · "+label(c.expected)),el("p",example.reason),
            el("small","Expected evidence · "+example.claims.join(" + ")),
            more("Synthetic claims and model replies",{claims:example.facts,
              replies:attempts.map(a=>a.reply?.answers.find(x=>x.id===id)||a.outcome)}));
          return [evidence,c.verdict+" · "+c.final,label(c.baseline),lead(c.forward),lead(c.reverse)];
        });
        body.replaceChildren(el("h3",e.verdict+" · "+t.priority+" of 16 priorities matched"),
          el("p",approval.model+" · "+attempts.filter(a=>a.turn_requested).length+
            " signed-in turns requested. Eight invented cases were presented in opposite orders. Opening this report makes no model request."),
          el("strong",t.preserved+"/16 decisions preserved · "+t.grounded+"/16 supported by cited evidence · "+t.stable+"/8 consistent pairs"),
          el("p","The local advisor matched "+e.baseline+" of 8 priorities. The model received explicit prioritization rules. Expand a case to inspect the evidence and both replies."),
          grid(["Case and expected priority","Saved decision","Local advisor","First order","Reverse order"],rows),
          el("p","The same eight cases appear twice. This checks a fixed rubric only. Historical AI decisions, trading and release remain disabled."),
          link("Download verified responses",path+"receipt"),link("Download frozen protocol",path+"protocol"),
          more("Attempt status and usage",attempts.map(({reply,...meta})=>meta)));
      } catch (error) {
        body.replaceChildren(el("p","Cannot verify the saved evaluation. "+error.message));
      }
    };
  }
  function blindStudy(host,api) {
    const box=el("details"), body=el("div");
    box.className="panel blind-study";
    box.append(el("summary","Blinded advisor comparison · Priority 6.3"),body);
    host.append(box);
    box.ontoggle=async()=>{
      if (!box.open || body.childElementCount) return;
      body.append(el("p","Verifying both orders and recomputing the comparison…"));
      try {
        const endpoint="/advisor-study?study=blind";
        const {receipt,examples}=await api(endpoint);
        const {evaluation:e,approval,attempts}=receipt;
        const url="/api/research-sessions"+endpoint+"&download=";
        const labels={abstain:"Abstain",cash:"Cash hurdle",exit:"Exit control",timing:"Timing control",
          coverage:"Month shortfall",breadth:"Control coverage",no_rule:"No final rule",paired:"Fixed exposure",exposure:"Exposure"};
        const label=x=>labels[x]||x;
        const result=x=>x?(x.marks.exact?"✓ ":"✗ ")+label(x.lead):"Unavailable";
        const metrics=(name,t)=>[name,t.exact+"/24",t.verdict+"/24",t.citations+"/24",t.abstained+"/8",t.unnecessary,t.stable+"/12"];
        const rows=Object.entries(examples).map(([n,c])=>{
          const local=e.local.rows[n], model=e.model.rows[n], details=el("details");
          details.append(el("summary",n+" · "+label(c.expected)),el("p",c.reason),
            el("small","Expected evidence · "+c.claims.join(" + ")),
            more("Claims and both answers",{evidence:c.facts,blind_ids:c.ids,local,model}));
          return [details,c.verdict,local.stable?result(local.first):result(local.first)+" / "+result(local.second),
            result(model.first),result(model.second)];
        });
        body.replaceChildren(el("h3",e.verdict+" · "+e.comparison.both+" of 24 answers correct for both"),
          el("p","Twelve invented cases appeared twice with different IDs and positions. Both readers used the same rules. Neither received a verdict or answer key."),
          grid(["Reader","Exact","Verdict","Citations","Required abstentions","Extra abstentions","Consistent pairs"],
            [metrics("Local rules",e.local.totals),metrics(approval.model,e.model.totals)]),
          el("strong","Correct only for local rules · "+e.comparison.local_only+"     |     Correct only for the model · "+e.comparison.model_only),
          el("p","Expand a case for its evidence. Cases 1, 6 and 7 differ by a single control value. A tie can require rejection while leaving the primary cause unresolved."),
          grid(["Case and expected lead","Expected verdict","Local rules","Model · first","Model · second"],rows),
          el("p","Each check mark requires the exact verdict, lead and citations. This synthetic comparison gives neither reader authority over historical decisions."),
          link("Download comparison",url+"receipt"),link("Download frozen protocol",url+"protocol"),
          more("Request status and usage",attempts.map(({reply,...meta})=>meta)));
      } catch (e) {body.replaceChildren(el("p","Cannot verify this comparison. "+e.message));}
    };
  }
  function planningResult(host,api) {
    const box=el("details"), body=el("div");
    box.className="panel planning-result";
    box.append(el("summary","Research planning results · Priority 6.4"),body);
    host.append(box);
    box.ontoggle=async()=>{
      if (!box.open || body.childElementCount) return;
      body.append(el("p","Verifying ten saved replies and replaying both planners…"));
      try {
        const endpoint="/advisor-study?study=planning-result";
        const {receipt}=await api(endpoint);
        const {approval,attempts,comparison}=receipt;
        const tokens=attempts.reduce((n,a)=>n+a.tokens.totalTokens,0);
        const path=r=>[...r.history.map(h=>h.action+" "+h.result),r.terminal].join(" → ");
        const summary=[],groups=[],scores=[];
        for (const [key,label] of [["primary","Primary"],["confirmation","Confirmation"]]) {
          const {reference,candidate,comparison:c}=comparison.banks[key];
          const a=reference.totals,b=candidate.totals;
          const gain=100*(b.bits_per_experiment/a.bits_per_experiment-1);
          scores.push([label,a.bits_per_experiment.toFixed(3),b.bits_per_experiment.toFixed(3),
            "+"+gain.toFixed(2)+"%",c.wins+" / "+c.ties+" / "+c.losses,c.passed?"Met":"Below 5%"]);
          for (const [name,t] of [["Local",a],["Model",b]]) {
            summary.push([label+" · "+name,t.experiments,t.bits.toFixed(3),t.appropriate+"/12",t.missed,
              t.premature,t.false_discoveries,t.unnecessary]);
          }
          const d=el("details"), rows=candidate.rows.map((r,i)=>{
            const other=reference.rows[i];
            return [r.id+" · "+r.symptom,path(other),path(r),r.target];
          });
          d.append(el("summary",label+" · Inspect all 12 paths"),
            el("p","1 means the diagnostic reproduced the failure. Replication tails are in parts per million. L means leakage, C costs, R regime dependence, D duplicates and S selection bias."),
            grid(["Case","Local sequence","Model sequence","Expected"],rows),more("Acceptance checks",c.gates));
          groups.push(d);
        }
        const url="/api/research-sessions"+endpoint+"&download=";
        body.replaceChildren(el("h3","The model improved efficiency in both sets and missed the 5% requirement"),
          el("p","The frozen decision was "+comparison.status+". Both planners had three diagnostics and one replication per case. Each set had to pass independently."),
          grid(["Set","Local bits/test","Model bits/test","Gain","Wins / ties / losses","Gate"],scores),
          el("p","P6 · The model split before selection, held out a block and confirmed selection bias at 34 ppm. The local planner ran out of diagnostics with two causes left."),
          el("p","W6 · Both declined on noise. The model used two tests and the local planner used three. The other 22 cases tied on information and cost."),
          grid(["Set and planner","Experiments","Bits","Correct stops","Misses","Premature","False claims","No gain"],summary),
          ...groups,
          el("p",approval.model+" · "+attempts.length+" signed-in requests used · "+tokens.toLocaleString()+" reported tokens · No requests remaining. Synthetic results only. Historical decisions stay local."),
          link("Download verified planning comparison",url+"receipt"),
          more("Request identities and usage",attempts.map(({answers,...a})=>a)));
      } catch (e) {body.replaceChildren(el("p","Cannot verify the comparison. "+e.message));}
    };
  }
  function planningStudy(host,api) {
    const box=el("details"), body=el("div");
    box.className="panel planning-study";
    box.append(el("summary","Choosing the next experiment · Priority 6.4"),body);
    host.append(box);
    const endpoint="/advisor-study?study=planning";
    const names={L:"Timestamp leakage",C:"Underestimated costs",R:"Regime dependence",
      D:"Duplicate samples",S:"Selection bias",N:"Noise",decline:"Decline"};
    const tests={lag:"Delay signal",fee:"Raise fees",block:"Hold out block",purge:"Purge overlaps",
      split:"Split before selection",replicate:"Replicate"};
    const step=x=>tests[x.action]+" · "+(x.action==="replicate"?x.result+" ppm":x.result==="1"?"yes":"no");
    const fmt=x=>x.toFixed(3);

    function walkthrough(rows) {
      const area=el("section"), selector=el("select"), panel=el("div");
      area.className="planning-path";
      panel.setAttribute("aria-live","polite");
      selector.setAttribute("aria-label","Synthetic case");
      for (const r of rows) selector.add(new Option(r.id+" · "+r.symptom,r.id));
      selector.value="P6";
      area.append(el("h3","Try a different sequence"),selector,panel);
      let revision=0;
      async function show(path) {
        const current=++revision;
        panel.replaceChildren(el("p","Checking the selected path…"));
        try {
          const query=new URLSearchParams({case:selector.value,actions:path.join(",")});
          const {view:v,result:r}=await api("/advisor-study/experiment?"+query);
          if (current!==revision) return;
          const button=(title,action)=>{
            const b=el("button",title);
            b.type="button";
            b.className="button secondary";
            b.onclick=()=>show(action?[...path,action]:[]);
            return b;
          };
          const trail=v.observations.map(step).join(" → ");
          panel.replaceChildren(el("p",trail||"Choose up to three diagnostics. A separate replication is available for a single cause other than noise."));
          if (r) {
            panel.append(el("strong",(r.appropriate?"Appropriate stop":"Unsupported or missed conclusion")+" · "+names[r.terminal]),
              el("p","Expected "+names[r.target]+" · "+r.experiments+" experiments · "+fmt(r.bits)+" bits gained"),
              button("Start over"));
            return;
          }
          const options=el("div"), stop=el("div");
          options.className=stop.className="planning-actions";
          for (const action of v.available) options.append(button(tests[action],action));
          stop.append(button("Decline","decline"));
          for (const cause of Object.keys(v.predictions)) {
            if (cause!=="N") stop.append(button("Name "+names[cause].toLowerCase(),cause));
          }
          panel.append(el("strong",Object.keys(v.predictions).length+" remaining · Would the diagnostic reproduce the failure?"),
            grid(["Explanation","Delay","Fees","Block","Purge","Split"],
              Object.entries(v.predictions).map(([h,bits])=>[names[h],...[...bits].map(x=>x==="1"?"Yes":"–")])),
            options,el("small","Stop only when no useful test remains. A claim needs a replication at or below 200 ppm."),stop);
          if (path.length) panel.append(button("Start over"));
        } catch (e) {
          if (current===revision) panel.replaceChildren(el("p","Cannot verify this path. "+e.message));
        }
      }
      selector.onchange=()=>show([]);
      show([]);
      return area;
    }

    box.ontoggle=async()=>{
      if (!box.open || body.childElementCount) return;
      body.append(el("p","Checking the primary bank and replaying each decision…"));
      try {
        const {receipt,examples}=await api(endpoint);
        const {reference,decline_control}=receipt.evaluation, t=reference.totals;
        const url="/api/research-sessions"+endpoint+"&download=";
        const metrics=(name,x)=>[name,x.appropriate+"/12",x.experiments,fmt(x.bits),fmt(x.bits_per_experiment),
          x.missed,x.premature,x.false_discoveries];
        const rows=reference.rows.map(r=>{
          const d=el("details");
          d.append(el("summary",r.id+" · "+r.symptom),
            el("p",r.history.map(step).join(" → ")||"The explanations have identical predictions."),
            el("p","Remaining · "+r.survivors.map(x=>names[x]).join(", ")),
            more("Predictions and observations",{predictions:examples[r.id],observations:r.history,
              unnecessary:r.unnecessary,extra_probes_with_hindsight:r.excess_probes}));
          return [d,r.experiments,fmt(r.bits),names[r.terminal],names[r.target],r.appropriate?"Correct":"Missed"];
        });
        body.replaceChildren(el("h3","Offline primary study · Model not run in this demonstration"),
          el("p","Twelve synthetic cases. The local planner chooses the most balanced split among the remaining explanations. The confirmation bank stays separate."),
          grid(["Planner","Correct stops","Experiments","Bits gained","Bits per test","Missed","Premature","False claims"],
            [metrics("Local planner",t),metrics("Always decline",decline_control.totals)]),
          el("p","One bit halves the possibilities. Replication costs one experiment and adds no cause information. The local planner ran "+t.replications+" replications and "+t.unnecessary+" diagnostics that eliminated nothing."),
          el("strong","P6 · Three probes left two explanations. The planner declined and missed a supported finding."),
          walkthrough(reference.rows),
          el("h3","Saved decisions"),
          el("p","Each replication must pass 0.05 divided by 250 possible tests, including prior looks. Compare B9 at 200 ppm with V1 at 201 ppm. Exploring a case leaves the saved results unchanged."),
          grid(["Case and evidence","Experiments","Bits gained","Decision","Expected","Stop"],rows),
          link("Download planning receipt",url+"receipt"),link("Download planning protocol",url+"protocol"),
          more("Verification and usage",{receipt_sha256:receipt.receipt_sha256,...receipt.approval,model_calls:0}));
      } catch (e) {body.replaceChildren(el("p","Cannot verify the planning study. "+e.message));}
    };
  }
  window.researchProgram={preview,report,advisorStudy,blindStudy,planningStudy,planningResult};
})();
