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

  function calibration(box,api,kind="calibration") {
    const [title,description,purpose,preview]={
      calibration:["Calibrate safeguards","Run the same monthly selection on six generated markets. No saved prices, holdout or model requests. The one-repeat check tests the workflow. Only 99 repeats can support a calibration verdict.","Synthetic safeguard calibration","Preview synthetic calibration"],
      power:["Detection power","Measure detection, false positives and trading after expiry. The full study uses 99 paired seeds. Both options use generated data only.","Synthetic detection power","Preview detection power"],
      diagnosis:["Missed signals","Compare training history, new opening rules and regime coverage to identify why a signal was missed.","Synthetic missed signals","Preview missed signals"],
      boundaries:["Training-only opening ranges","Learn boundaries from earlier prices and compare them with fixed opening rules.","Synthetic discovery","Preview learned ranges"],
      monitoring:["Training-based pauses and restarts","Distinguish late alerts from costly restarts while keeping the monthly choice fixed.","Synthetic recovery","Preview loss monitoring"],
      discovery:["Discovery under changing conditions","Test signal timing, volatility and opening ranges with four frozen searches.","Synthetic discovery","Preview discovery"],
      recovery:["Recovery after a pause","Compare monthly pauses with a restart based on completed paper trades.","Synthetic recovery","Preview recovery"],
      suspension:["Early suspension","Test longer training with conditional rules. Compare losses avoided after expiry with profitable trades missed by pausing too early.","Synthetic early suspension","Preview early suspension"]
    }[kind];
    const panel=el("details"),form=el("form"),output=el("div");
    panel.className=kind==="calibration"?kind:kind+"-study";
    panel.append(el("summary",title+" · synthetic only"),el("p",description));
    form.innerHTML=`
      <fieldset><legend>Known conditions</legend>
        <label>Repetitions per condition<select name="repeats"><option>1</option><option>5</option><option>19</option><option>99</option></select></label>
        <label>Time limit · seconds<input name="duration" type="number" min="300" max="28800" required value="3600"></label>
      </fieldset>
      <button type="submit" class="button secondary">Preview synthetic calibration</button>`;
    const experiment=({boundaries:"discovery",monitoring:"recovery"})[kind];
    if (experiment) {
      const label=el("label","Evaluation ");
      const stage=el("select");
      stage.name="stage";
      stage.add(new Option("Initial study","study"));
      stage.add(new Option("Independent confirmation","confirmation"));
      label.append(stage);
      const horizon=el("label","Long training period ");
      const months=el("select");
      months.name="months";
      months.add(new Option("44 months · extended","44"));
      months.add(new Option("22 months · earlier study","22"));
      horizon.append(months);
      form.querySelector("fieldset").prepend(horizon,label);
      form.elements.duration.value="7200";
    }
    if (kind!=="calibration") {
      form.elements.repeats.replaceChildren(new Option("Rehearsal · one seed","1"),new Option("Full study · 99 seeds","99"));
    }
    form.querySelector("button").textContent=preview;
    output.setAttribute("aria-live","polite");
    let version=0;
    form.oninput=()=>{version++;output.replaceChildren();};
    form.onsubmit=async event=>{
      event.preventDefault();
      const current=++version,fields=form.elements;
      output.textContent="Checking the synthetic protocol…";
      try {
        const study=kind==="discovery"||kind==="recovery";
        const data=await api("/preview",{version:experiment?(fields.months.value==="44"?"research-horizon-v1":"research-boundaries-v1"):study?"research-resilience-v1":"research-"+kind+"-v1",
          ...(experiment?{experiment,stage:fields.stage.value}:study?{experiment:kind}:{}),
          purpose,
          repeats:+fields.repeats.value,duration_seconds:+fields.duration.value});
        if (current===version) window.researchProgram.preview(output,data,api,()=>current===version);
      } catch(error) {if (current===version) output.textContent=error.message;}
    };
    panel.append(form,output);
    box.append(panel);
  }
  function handoff(box,settings,api,apply) {
    const panel=el("details"), form=el("form"), result=el("div");
    panel.className="research-handoff";
    panel.append(el("summary","Check a transferred research library"),
      el("p","Select the same development CSV imported in Datasets. Use trusted local exports from the original qualification. This checks the file and prior grids before merging. It cannot verify permissions in another library."));
    form.innerHTML=`
      <label>Imported development file<select name="dataset" required></select></label>
      <label>Original report JSON<input type="file" name="reportFile" accept=".json" required></label>
      <label>Readiness JSON<input type="file" name="readyFile" accept=".json" required></label>
      <label>Inventory immediately after the run<input type="file" name="previousFile" accept=".json" required></label>
      <label class="ack"><input type="checkbox" name="consent" required>I authorize local checks of this development-only file and confirm it excludes withheld dates.</label>
      <button class="button secondary" type="submit">Check transfer</button>`;
    const fields=form.elements;
    for (const d of settings.market) fields.dataset.add(new Option(d.symbol+" · "+d.name,d.id));
    result.setAttribute("aria-live","polite");
    panel.append(form,result);
    box.append(panel);
    let revision=0;
    form.oninput=()=>{ revision++; result.replaceChildren(); };
    form.onsubmit=async event=>{
      event.preventDefault();
      const current=++revision;
      result.textContent="Checking report, inventory and development source…";
      try {
        const [report,ready,inventory]=await Promise.all([fields.reportFile,fields.readyFile,fields.previousFile]
          .map(field=>field.files[0].text()));
        if (revision!==current) return;
        const request={dataset_id:fields.dataset.value,development_only:fields.consent.checked,report,
          readiness:JSON.parse(ready),inventory:JSON.parse(inventory)};
        const checked=await api("/inventory/handoff",request);
        if (revision!==current) return;
        const r=checked.review, s=r.source;
        const status=el("p",r.added+" new grids · "+r.total+" total after merge · "+r.variations+" variations. No research started.");
        const download=el("button","Download transfer check");
        download.className="button secondary";
        download.onclick=()=>{
          const url=URL.createObjectURL(new Blob([JSON.stringify(checked,null,2)],{type:"application/json"}));
          const a=link("Save",url);
          a.download="research-transfer.json";
          a.click();
          setTimeout(()=>URL.revokeObjectURL(url),1000);
        };
        result.replaceChildren(el("h3","Development file and prior grids match"),
          el("p",s.label+" · "+s.symbol+" · "+s.timezone+" · "+s.first+" to "+s.last+
            " · "+s.sessions.toLocaleString()+" sessions · "+s.bars.toLocaleString()+" bars"),
          el("p",r.earlier+" earlier grids and "+r.reference_grids+" from the supplied qualification. Only the inventory persists on merge. Keep the original exports."),
          details("Source identity and reconciliation",checked),download,status);
        const merge=el("button","Merge checked inventory");
        merge.className="button primary";
        const offer=()=>{
          if (!r.proposal) return;
          const use=el("button","Fill rolling research settings");
          use.className="button secondary";
          result.append(el("p","Optional development plan · "+r.proposal.first_month+" to "+r.proposal.last_month+
            ". Twelve training months and twelve reviews. All six controls at 999 paths each. Preview the work separately."),use);
          use.onclick=()=>apply(r.dataset_id,r.proposal);
        };
        if (!r.added) return offer();
        result.append(merge);
        merge.onclick=async()=>{
          merge.disabled=true;
          try {
            const receipt=await api("/inventory/handoff",{...request,merge_review_sha256:checked.review_sha256});
            if (current!==revision) return;
            merge.remove();
            status.textContent=receipt.merged.added+" grids merged · "+receipt.merged.total+" total. No research started.";
            offer();
          } catch(e) {status.textContent=e.message+" Check the transfer again.";}
        };
      } catch(e) {if (revision===current) result.textContent=e.message;}
    };
  }

  function controls(host,settings,api) {
    const box=el("details");
    box.className="panel";
    box.id="market-search";
    box.append(el("summary","Market research · NQ and MNQ"),
      el("p","Use a development-only file of one-minute bars (up to 4 million rows and 384 MiB). Select 6–120 Chicago session months. Keep protected dates out of the entire file."));
    host.prepend(box);
    const memory=el("details"),save=link("Export inventory","/api/research-sessions/inventory");
    save.download="research-inventory.json";
    const file=el("input"),merge=el("button","Merge authorized inventory"),note=el("p");
    file.type="file";
    file.accept=".json";
    merge.className="button secondary";
    const inspect=el("button","Review previous attempts"),entries=el("div");
    inspect.className="button secondary";
    entries.className="inventory-entries";
    inspect.onclick=async()=>{
      inspect.disabled=true;
      try {
        const {rows}=await api("/inventory");
        entries.replaceChildren(el("p",rows.length+" grids · Each grid contains three variations. Outcomes refer to the center during training."));
        if (!rows.length) return;
        const table=el("table"),head=table.createTHead().insertRow(),tbody=table.createTBody();
        for (const name of ["Source","Dates","Family","Fit","Training","Rule","Related group","Daily matches","Session"]) head.append(el("th",name));
        const matches=new Map();
        for (const r of rows) for (const [i,path] of r.paths.entries()) if (path) {
          if (!matches.has(path)) matches.set(path,new Set());
          matches.get(path).add(r.variants[i]);
        }
        entries.append(table);
        const more=el("button","Show more attempts");
        let cursor=0;
        more.onclick=()=>{
          for (const r of rows.slice(cursor,cursor+100)) {
            const tr=tbody.insertRow();
            const shared=r.paths.filter(path=>path && matches.get(path).size>1);
            for (const text of [r.symbol+" "+r.source.slice(0,8),r.first+" – "+r.last,r.family,r.fit+1,
              r.outcome,r.rule.slice(0,10),r.group.slice(0,10),shared.map(x=>x.slice(0,8)).join(" · ")||"—",r.session.slice(0,10)])
              tr.insertCell().textContent=text;
          }
          cursor+=100;
          more.hidden=cursor>=rows.length;
        };
        entries.append(more);
        more.click();
      } catch(e) {entries.textContent=e.message;}
      finally {inspect.disabled=false;}
    };
    merge.onclick=async()=>{
      try {
        if (!file.files.length) throw Error("Select an inventory file.");
        const payload=JSON.parse(await file.files[0].text());
        if (!payload?.rows) throw Error("Select an exported research inventory.");
        const result=await api("/inventory",payload);
        entries.replaceChildren();
        note.textContent=result.added+" new attempts · "+result.total+" total. Preview again.";
      } catch(e) {note.textContent=e.message;}
    };
    memory.append(el("summary","Research memory across libraries"),
      el("p","Only transfer authorized development summaries. Includes dates, source and rule hashes, session IDs and outcome categories. Imported attempts persist and count against future searches."),inspect,entries,save,file,merge,note);
    box.append(memory);
    calibration(box,api,"boundaries");
    calibration(box,api,"monitoring");
    calibration(box,api);
    calibration(box,api,"power");
    calibration(box,api,"diagnosis");
    calibration(box,api,"suspension");
    calibration(box,api,"discovery");
    calibration(box,api,"recovery");
    if (!settings.market.length) {
      box.append(el("p","Moving an existing qualification here? Import the original development CSV first. Then return to check the report, readiness and inventory before merging research memory."),
        link("Import a development extract","#datasets"));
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
        <label class="history-field">History<select name="source" required></select></label>
        <label>First session month<input type="month" name="first" required></label>
        <label>Train through<input type="month" name="train" required></label>
        <label>Last session month<input type="month" name="last" required></label>
        <label>Minimum receipts · USD<input name="minimum" type="number" min="1" max="1000000" required value="2000"></label>
        <label>Time limit · seconds<input name="seconds" type="number" min="300" max="28800" required value="3600"></label>
        <p class="window-summary" aria-live="polite"></p>
      </fieldset>
      <fieldset class="program-settings" hidden disabled><legend>Program limits</legend>
        <label>Strategy discovery<select name="discovery"><option value="catalogue">Existing catalogue · 20 designs</option><option value="compose">Compose new rules · offline</option><option value="nested">Nested discovery · safeguards</option><option value="qualified">Qualification against cash</option></select></label>
        <label hidden>Randomized searches<select name="nulls"><option>19</option><option>99</option><option>999</option></select></label>
        <label hidden>Control method<select name="methodSet">
          <option value="all">All six controls</option><option value="reflection">Minute reflection</option>
          <option value="blocks">Block resampling</option><option value="timing">Random timing</option>
          <option value="direction">Random direction</option><option value="exit">Random exit</option>
          <option value="matched">Matched exposure</option></select></label>
        <label hidden>Optional final reservation ID<input name="reservation" pattern="[0-9a-f]{32}" placeholder="Separate later file only"></label>
        <p class="sequence-help" hidden>Combine consecutive candle, volume and range conditions. Test a breakout and a failed breakout each round. Only earlier training results can guide the next rules.</p>
        <label>Monthly training window<select name="walk"><option value="expanding">Expanding · all prior months</option><option value="rolling">Rolling · fixed training length</option></select></label>
        <label>Maximum rounds<select name="rounds"><option>1</option><option selected>2</option><option>3</option><option>4</option><option value="10">10 · all remaining pairs (offline, 8 hours with observation)</option></select></label>
        <label>Training drawdown cap · USD<input type="number" name="limit" min="1" max="1000000" value="15000" required></label>
        <label>Planner<select name="planner"><option value="offline">Offline</option><option value="codex" disabled>Codex · synthetic only</option></select></label>
        <label>Observe portal<select name="observe"><option value="0">Off</option><option value="30">30-second rehearsal</option><option value="28800">8-hour observation</option></select></label>
      </fieldset>
      <label class="ack"><input type="checkbox" name="development" required> I authorize the entire file for local development and confirm it excludes protected or withheld dates.</label>
      <button class="button secondary" type="submit">Preview market search</button>`;
    const f=form.elements;
    const purposes=["Compare reclaim and momentum under higher costs","Explore untried VWAP touches and opening breakouts","Discover and compare untried strategies across rounds"];
    const cashPurpose="Compare monthly strategy decisions with cash and randomized searches";
    const limits=form.querySelector(".program-settings");

    function adjust() {
      const program=f.mode.value==="research-program-v1";
      limits.hidden=limits.disabled=!program;
      const qualified=program && f.discovery.value==="qualified";
      if (qualified && f.purpose.value===purposes[2]) f.purpose.value=cashPurpose;
      if (!qualified && f.purpose.value===cashPurpose) f.purpose.value=purposes[f.mode.selectedIndex];
      const nested=qualified || program && f.discovery.value==="nested";
      f.methodSet.disabled=f.methodSet.parentElement.hidden=!qualified;
      f.rounds.disabled=f.rounds.parentElement.hidden=qualified;
      if (qualified) f.rounds.value="2";
      f.nulls.options[2].disabled=!qualified;
      if (!qualified && f.nulls.value==="999") f.nulls.value="19";
      const compose=nested || program && f.discovery.value==="compose";
      f.nulls.disabled=f.nulls.parentElement.hidden=!nested;
      f.reservation.disabled=f.reservation.parentElement.hidden=!nested ||
        qualified && (f.methodSet.value!=="all" || f.nulls.value!=="999" || monthIndex(f.last.value)-monthIndex(f.train.value)<6);
      for (const input of [f.observe,f.minimum]) input.disabled=input.parentElement.hidden=nested;
      if (nested) f.observe.value="0";
      limits.querySelector(".sequence-help").hidden=!compose || qualified;
      const available=program && !compose && settings.program_approval && settings.market[f.source.selectedIndex]?.synthetic_program;
      f.planner.options[1].disabled=!available;
      if (!available) f.planner.value="offline";
      const signed=f.planner.value==="codex";
      for (const option of f.rounds.options) option.disabled=compose && +option.value>4 || signed && +option.value>2;
      if (compose && +f.rounds.value>4) { f.rounds.value="2"; f.observe.value="0"; }
      if (signed && +f.rounds.value>2) f.rounds.value="2";
      if (program && f.rounds.value==="10") {
        f.seconds.value="28800";
        f.observe.value="28800";
      }
      form.querySelector("legend").textContent=signed?"Synthetic development · ChatGPT sign-in":"Local development · no model requests";
    }
    f.discovery.onchange=f.methodSet.onchange=f.nulls.onchange=adjust;
    f.rounds.onchange=adjust;
    f.planner.onchange=adjust;
    f.mode.onchange=()=>{
      if (purposes.includes(f.purpose.value)) f.purpose.value=purposes[f.mode.selectedIndex];
      adjust();
      form.querySelector(".market-description").textContent=!limits.hidden ?
        "Choose a discovery method and budget. Each monthly fit uses earlier training data to generate rules." : f.mode.selectedIndex ?
        "Generate two designs using the saved history in this library. Each launch needs a new preview." :
        "Repeat the original fixed comparison. This mode can rerun previously tested grids.";
    };
    for (const d of settings.market) f.source.add(new Option(d.symbol+" · "+d.name+" · "+d.bars+" bars",d.id));
    const monthIndex=value=>{
      if (!/^\d{4}-\d{2}$/.test(value)) return NaN;
      return Number(value.slice(0,4))*12+Number(value.slice(5))-1;
    };
    f.mode.onchange();
    const monthName=i=>Math.floor(i/12)+"-"+String(i%12+1).padStart(2,"0");
    function summary() {
      const first=monthIndex(f.first.value),last=monthIndex(f.last.value),end=monthIndex(f.train.value);
      const count=last-first+1,training=end-first+1,later=last-end;
      const valid=count>=6 && count<=120 && training>=4 && later>=2;
      const message="Choose 6–120 months with at least four training and two review months.";
      f.train.setCustomValidity(valid?"":message);
      const method=limits.disabled?"later review months":(f.walk.value==="rolling"?
        "monthly reviews using the previous "+training+" months":"monthly reviews with expanding training");
      form.querySelector(".window-summary").textContent=valid?
        training+" months for discovery · "+later+" "+method+". Review starts "+monthName(end+1)+".":message;
    }
    const dates=()=>{
      const d=settings.market[f.source.selectedIndex];
      for (const input of [f.first,f.train,f.last]) { input.min=d.first; input.max=d.last; }
      const start=monthIndex(d.first),count=Math.min(120,monthIndex(d.last)-start+1);
      f.first.value=d.first;
      f.last.value=monthName(start+count-1);
      f.train.value=monthName(start+Math.max(4,Math.floor(count*2/3))-1);
      adjust();
      summary();
    };
    form.addEventListener("input",summary);
    f.last.oninput=f.train.oninput=adjust;
    form.addEventListener("change",summary);
    f.source.onchange=dates;
    dates();
    const output=el("div");
    output.setAttribute("aria-live","polite");
    handoff(box,settings,api,(id,p)=>{
      f.source.value=id;
      dates();
      f.mode.value="research-program-v1";
      f.discovery.value="qualified";
      f.first.value=p.first_month;
      f.train.value=p.training_end_month;
      f.last.value=p.last_month;
      f.purpose.value=p.purpose;
      f.walk.value=p.walk_forward;
      f.limit.value=p.drawdown_limit_usd;
      f.methodSet.value=p.controls;
      f.nulls.value=p.null_runs;
      f.seconds.value=p.duration_seconds;
      f.minimum.value=2000;
      f.reservation.value="";
      f.development.checked=false;
      f.mode.onchange();
      form.dispatchEvent(new Event("input"));
      form.scrollIntoView({block:"start"});
    });
    box.append(form,output);
    let revision=0;
    form.oninput=()=>{revision++;output.replaceChildren();};
    form.onsubmit=async event=>{
      event.preventDefault();
      const current=++revision;
      const mandate={version:f.mode.value,dataset_id:f.source.value,first_month:f.first.value,
        last_month:f.last.value,training_end_month:f.train.value,
        purpose:f.purpose.value,development_only:f.development.checked,minimum_receipts_usd:+f.minimum.value,
        duration_seconds:+f.seconds.value};
      if (!limits.hidden) Object.assign(mandate,{discovery:f.discovery.value,walk_forward:f.walk.value,rounds:+f.rounds.value,drawdown_limit_usd:+f.limit.value,
        observe_seconds:+f.observe.value,planner:f.planner.value,approval:f.planner.value==="codex"?settings.program_approval:null});
      if (!f.nulls.disabled) Object.assign(mandate,{null_runs:+f.nulls.value,
        reservation_id:f.reservation.disabled?null:f.reservation.value.trim()||null});
      if (!f.methodSet.disabled) mandate.controls=f.methodSet.value;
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
          el("p","Ranking through "+n.scope.training_end_month+". Later results can reject an early choice. "+n.policy.scope),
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
      for (const f of Object.values(n.families)) {
        view.append(el("p",f.label+" · "+f.axis.replaceAll("_"," ")+" · "+f.values.join(" / ")));
        if (f.trigger) view.append(el("p",f.trigger+" "+f.contrary));
      }
    } else if (n.memory) view.append(discovery(n,s.status));
    if (order.length) {
      view.append(el("h3","Frozen development order"),
        el("p","Early window "+n.scope.months[0]+" to "+n.scope.months[(n.scope.training_months||4)-1]+" · late review "+n.scope.months[n.scope.training_months||4]+" to "+n.scope.months.at(-1)+". Stress doubles slippage to two ticks per fill. Open a configuration to inspect the base backtest."));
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
      view.append(scroll,el("p",adjustment+" Account estimates use the selected development window and fixed 3 MNQ. Minimum receipts "+money(s.mandate.minimum_receipts_usd)+". A dash means no resolved estimate."),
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
