"use strict";
window.researchEvents = (() => {
  const node = (tag,text) => Object.assign(document.createElement(tag),{textContent:text});
  const link = (name,href) => Object.assign(node("a",name),{href});
  function expand(label, value) {
    const details = document.createElement("details");
    details.append(node("summary",label),node("pre",JSON.stringify(value,null,2)));
    return details;
  }
  function controls(panel, sources) {
    const box = document.createElement("fieldset");
    box.id = "study-design";
    box.hidden = box.disabled = true;
    box.innerHTML = `<legend>Event study · after an upside opening break</legend>
      <label>Condition<select name="trigger">
        <option value="below_vwap">Short · later close below VWAP</option>
        <option value="inside_range">Short · later close inside range</option>
        <option value="continuation">Long · next close still above range</option>
      </select></label>
      <label>Latest close<select name="latest"><option>09:10</option><option selected>09:15</option><option>09:20</option></select></label>
      <label>Primary minutes<select name="primary"><option>3</option><option selected>5</option><option>10</option></select></label>
      <label>Measurement through<input type="time" name="endpoint" min="09:03" max="09:25" value="09:25" required></label>
      <p>Chicago closes · one MNQ · next open to horizon close. First signal per candidate session. Compare against flat cash and earlier matched controls. Offline only.</p>`;
    panel.querySelector("#planner-controls").before(box);
    const f = panel.elements;
    function sync() {
      const source = sources.find(d=>d.id===f.dataset.value);
      if (box.hidden || !source) return;
      const dates = source.dates;
      f.is_start.value=dates[0]; f.is_end.value=dates.at(-2);
      f.oos_start.value=f.oos_end.value=dates.at(-1);
    }
    f.dataset.addEventListener("change",sync);
    return {box,sync};
  }
  function configure(fields, pending) {
    if (!pending) return;
    const {item,session} = pending;
    fields.dataset.value=session.mandate.grid.dataset_id;
    fields.dataset.dispatchEvent(new Event("change"));
    fields.trigger.value=item.rule.condition==="Later close below VWAP"?"below_vwap":"inside_range";
    fields.latest.value=item.rule.latest;
    fields.primary.value=item.rule.horizon.split(" ")[0];
    fields.commission.value=item.costs.commission_per_contract_per_side;
    fields.slippage.value=item.costs.slippage_ticks;
    fields.purpose.value=item.question;
    for (const name of ["trigger","latest","primary","dataset"]) fields[name].disabled=true;
  }
  function mandate(f, pending) {
    const value = key=>f[key].value;
    const m = {version:"event-study-is-v1",purpose:value("purpose"),dataset_id:value("dataset"),
      clock:"America/Chicago",benchmark:"paired",trigger:value("trigger"),latest:value("latest"),
      primary:+value("primary"),endpoint:value("endpoint"),commission:value("commission"),
      slippage_ticks:+value("slippage"),parent:pending?.item.revision || null};
    for (const key of ["duration_seconds","reserve_seconds","worker_memory_mib","storage_mib"]) m[key]=+value(key);
    return m;
  }
  const number = x=>x==null?"—":Number(x).toLocaleString("en-US",{maximumFractionDigits:4});
  function preview(host, p) {
    const {study:s,budget:b,plan, reuse} = p;
    host.replaceChildren(node("strong",reuse ? "Verified measurement · reopen without recomputing" : "One development study · zero backtests"),
      node("p",s.rule.condition+" by "+s.rule.latest+" · "+s.primary+" min primary · 3, 5 and 10 min measured through "+s.endpoint+"."),
      node("p",plan.is_bars+" development bars · up to "+b.max_candidates+" events · "+number(s.costs.points)+" points round trip · 12 MiB reserved · no model requests."),
      node("p","Exploratory review requires four blocks, at least three complete pairs each, full pairing and stable positive net, advantage and stressed net."),
      expand("Frozen design, source sessions and limits",{parent:p.parent,study:s,budget:b}));
    if (reuse) host.append(link("Open original study","#research/"+reuse.id));
    else if (p.previous_design) host.append(link("Changed inputs · compare prior study","#research/"+p.previous_design.id));
  }
  function table(host, title, rows) {
    const wrap=document.createElement("div");
    wrap.style.overflowX="auto";
    const grid=document.createElement("table");
    grid.innerHTML="<thead><tr><th>Group</th><th>Labels</th><th>Pairs</th><th>Net</th><th>Paired net</th><th>Control</th><th>Difference</th><th>Stressed</th></tr></thead>";
    const body=grid.createTBody();
    for (const [label,r] of rows) {
      const line=body.insertRow();
      for (const value of [label,r.labels,r.pairs,...["net","paired_net","control_net","difference","stressed"].map(k=>number(r[k].mean))]) {
        line.insertCell().textContent=value;
      }
    }
    wrap.append(grid);
    host.append(node("h3",title),wrap);
  }
  function report(host, data, path, api) {
    const s=data.session, design=s.study, summary=data.summary;
    if (s.parent) host.append(link("Open parent hypothesis","#research/"+s.parent.revision.split("/")[0]));
    if (s.previous_design && !s.reuse) host.append(link("Open previous design","#research/"+s.previous_design.id));
    host.append(node("h3",design.rule.condition+" by "+design.rule.latest+" Chicago"),
      node("p",design.primary+" min primary · "+design.rule.direction+" · "+number(design.costs.points)+" points round trip · ends by "+design.endpoint));
    if (data.original && s.status==="complete") {
      host.append(node("strong","Verified reuse · "+data.original.projection.result),
        link("Open original study","#research/"+data.original.id));
    } else if (summary) {
      const p=summary.primary;
      const action={advance:"Review this lead before exploring a protected strategy.",
        rejected:"Retain the rejection. Skip an identical repeat.",
        inconclusive:summary.reason.includes("sensitive") ? "Review sensitivity before proposing a different test." :
          "Check missing observations and matched coverage. No additional data access is authorized."};
      const finding=node("div","");
      finding.className="study-result";
      const reasons={
        insufficient_complete_pairs:"Requires four blocks with at least three complete pairs per block and no missing primary pairs.",
        no_eligible_event:"No eligible event was observed.",
        cost_sensitive:"One extra tick per side removes the positive net result in at least one comparison.",
        block_sensitive:"The result is sensitive to which block is included.",
        no_matched_advantage:"The event failed to beat its matched controls, even when each block was omitted in turn.",
        nonpositive_after_costs:"The event failed to beat flat cash after costs, even when each block was omitted in turn.",
        exploratory_review_only:"Net, matched advantage and stressed net remained positive after each block omission."
      };
      finding.append(node("strong",summary.result==="advance"?"Advance to exploratory review":summary.result.toUpperCase()),
        node("p",reasons[summary.reason]+" "+action[summary.result]));
      host.append(finding,
        node("p",summary.coverage.raw_candidate_triggers+" raw triggers · "+p.events+" first events · "+p.labels+" labels · "+p.pairs+" pairs"),
        node("p","Net USD "+number(p.net_usd.total)+" total · "+number(p.net.mean)+" points per event · "+number(p.difference.mean)+" vs control · "+number(p.break_even_points)+" points break-even cost."),
        node("p","Positive moves after costs "+(p.net.positive??0)+" of "+p.labels+" · median "+number(p.net.median)+" points · stress adds one tick per side."),
        node("p",summary.limits));
      window.researchRecipes.controls(host,s,api);
      const missed=Object.entries(p.pair_exclusions).map(([k,n])=>n+" "+k.replaceAll("_"," "));
      if (missed.length) host.append(node("p","Missing comparisons · "+missed.join(" · ")));
      const horizons=Object.entries(summary.horizons);
      table(host,"Mean points by horizon",horizons.map(([h,v])=>[h+" min"+(+h===design.primary?" · primary":""),v.all_events]));
      const groups=node("details","");
      groups.append(node("summary","Common sample, regimes and stability"));
      table(groups,"Same complete pairs",horizons.map(([h,v])=>[h+" min",v.common_pairs]));
      for (const [key,label] of [["time_band","Signal time · through"],["regime","Opening width · narrow through eight ticks"],["block","Chronological block"]]) {
        table(groups,label,Object.entries(summary.groups[key]));
      }
      table(groups,"Omitted block",Object.entries(summary.omitted_blocks));
      host.append(groups,expand("Primary exclusions and distributions",p),
        expand("Methods, contrary evidence and diagnostics",{study:design,summary,offline:data.local_projection}));
      for (const [kind,title] of [["csv","Events"],["matches","Matches"],["exclusions","Exclusions"],["sessions","Sessions"]]) {
        host.append(link(title+" CSV",path+"/downloads/"+kind));
      }
    } else host.append(node("p","No scientific verdict."));
    host.append(node("p",data.conclusion),link("Download JSON",path+"/downloads/json"),link("Download ZIP",path+"/downloads/zip"),
      expand("Frozen plan, usage and ledger",{session:s,ledger:data.ledger}));
  }
  return {controls,configure,mandate,preview,report};
})();
