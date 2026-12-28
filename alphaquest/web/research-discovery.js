"use strict";
window.researchDiscovery = (() => {
  const node = (tag, text) => Object.assign(document.createElement(tag), {textContent:text});
  const words = value => value.replaceAll("_"," ");
  const detail = (label, data) => {
    const container = document.createElement("details");
    container.append(node("summary",label),node("pre",JSON.stringify(data,null,2)));
    return container;
  };
  function controls(panel, settings) {
    const box = document.createElement("fieldset");
    box.id = "discovery";
    box.innerHTML = `<legend>Opening-range research · MNQ</legend>
      <label>Continuation rule<select name="anchor">
        <option value="V1">VWAP touch</option><option value="V2">Close through VWAP and reclaim</option>
      </select></label>
      <div><strong>One new investigation</strong>
        <p>Compare target strengths 4 and 5 with flat cash. The planner proposes a competing short reversal. Reversals remain untested.</p></div>
      <div class="notes"><strong>Approve local references</strong>
        <p>These synthetic notes describe hypotheses. Verification checks the original and its date. External discovery is disabled.</p></div>
      <div class="comparisons"><strong>Optional timing comparisons</strong>
        <p>Short on a later close back inside the range. Hold five minutes. Design only.</p>
        <label><input type="checkbox" name="timing" value="09:10">By 09:10</label>
        <label><input type="checkbox" name="timing" value="09:15">By 09:15</label>
      </div>`;
    const notes = box.querySelector(".notes");
    settings.references.forEach((ref,i) => {
      const label = document.createElement("label");
      const input = Object.assign(document.createElement("input"),{type:"checkbox",name:"reference",value:String(i)});
      label.append(input, ref.original?.claim || "Unverified lead · original unavailable");
      notes.append(label,detail("Inspect "+ref.locator,ref));
    });
    box.hidden = box.disabled = true;
    panel.querySelector("#planner-controls").before(box);
    return box;
  }
  function configure(panel, settings, mandate) {
    const values = new FormData(panel);
    mandate.option = values.get("anchor");
    mandate.references = values.getAll("reference").map(i => {
      const {locator,sha256} = settings.references[i];
      return {locator,sha256};
    });
    mandate.alternatives = values.getAll("timing").map(latest => ({
      trigger:"inside_range", latest, horizon:"5", mechanism:"trapped_buyers"
    }));
    mandate.version = "discovery-is-v1";
    mandate.planner.strategies = ["vwap_pullback_adx"];
    if (mandate.planner.adapter==="codex") mandate.planner.approval = settings.approval;
  }
  function preview(host, d) {
    const prior = d.history;
    host.append(node("h3",d.anchor.question),node("p",d.anchor.rejection),
      node("strong",d.match ? "Verified match · reuse the original result without a new run"
        : "New comparison · two development trials"),
      node("p","Earlier sessions "+prior.revisions+" · Prior investigations "+prior.investigations+
        " · One new investigation allowed · Four candidates maximum"),
      detail("Thesis, sources and eligible prior evidence",d));
  }
  function priorWork(host, records) {
    if (!records.length) return;
    const panel = document.createElement("details");
    const search = Object.assign(document.createElement("input"), {
      type:"search", placeholder:"Family, strategy, condition or result"
    });
    search.setAttribute("aria-label","Filter prior investigations");
    const results = document.createElement("div");
    const refresh = () => {
      const terms = search.value.toLowerCase().trim().split(/\s+/);
      results.replaceChildren();
      for (const item of records) {
        const rule = item.rule;
        const text = [rule.family,rule.strategy,rule.condition,rule.direction,rule.latest,
          rule.horizon,item.result].map(words).join(" · ");
        if (!terms.every(term => text.toLowerCase().includes(words(term)))) continue;
        results.append(Object.assign(node("a",text),{href:"#research/"+item.session}));
      }
      if (!results.childElementCount) results.append(node("p","No matching development investigations."));
    };
    search.oninput=refresh;
    refresh();
    panel.append(node("summary","Search prior investigations with the same development inputs"),search,results);
    host.append(panel);
  }
  function report(host, data, path, links, study) {
    const s = data.session, d = s.discovery, funnel = data.funnel;
    const title = node("h3","Opening range · revision "+d.family_revision);
    host.append(title,node("strong",funnel.proposed+" hypotheses · "+funnel.reuse+" reused · "+
      s.usage.verified+" new trials · "+funnel.investigate+" awaiting study"));
    const list = document.createElement("div");
    list.className="thesis-list";
    for (const item of s.decisions || []) {
      const card=document.createElement("article");
      card.append(node("strong",item.rank+". "+words(item.action)+" · "+words(item.result)),
        node("h4",item.question), node("p",item.mechanism+" "+item.counterargument),
        node("p",[item.rule.horizon,words(item.coverage),words(item.quality),item.cost].join(" · ")));
      if (item.retirement) card.append(node("p",item.retirement));
      if (item.action==="investigate" && links[item.revision]) {
        const open=node("button","Preview event study");
        open.className="button secondary";
        open.onclick=()=>study(item);
        card.append(open);
        for (const prior of links[item.revision]) {
          card.append(Object.assign(node("a","Measured later · "+words(prior.projection.result)),{href:"#research/"+prior.id}));
        }
      }
      if (item.evidence_session) {
        card.append(Object.assign(node("a","Open original evidence"),{href:"#research/"+item.evidence_session}));
      }
      card.append(detail("Rule, parent and decision",item));
      list.append(card);
    }
    host.append(list,node("p","Priority reflects feasibility, coverage, effort and source quality. A direct note describes the direction only. Specific rules are hypotheses."));
    priorWork(host,d.history.prior);
    const refs=new Map([...d.history.sources,...d.sources].map(ref=>[ref.locator,ref]));
    for (const ref of refs.values()) {
      const text=ref.original ? words(ref.original.position)+" · "+ref.original.claim :
        "Unverified · "+words(ref.reason);
      host.append(detail(text,ref));
    }
    if (d.match) {
      host.append(node("h3","Reused development claims"));
      for (const r of d.match.claims) {
        host.append(Object.assign(node("a",r.claim+" · "+r.trades+(r.trades===1 ? " trade" : " trades")+" · USD "+r.net_usd),
          {href:"#backtests/report/"+r.run_id}));
      }
    }
    host.append(Object.assign(node("a","Download hypotheses CSV"),{href:path+"/downloads/hypotheses"}));
  }
  return {controls,configure,preview,report};
})();
