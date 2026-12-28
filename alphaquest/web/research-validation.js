"use strict";
window.researchValidation=(()=>{
  const node=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
  const link=(text,href)=>Object.assign(node("a",text),{href});
  function details(title,value) {
    const open=node("details","");
    open.append(node("summary",title),node("pre",JSON.stringify(value,null,2)));
    return open;
  }
  function controls(host,banks,api) {
    const panel=node("section","");
    panel.id="fixed-validation";
    panel.className="panel";
    panel.innerHTML=`<h2>Statistical validation</h2>
      <p>Evaluate a fixed opening strategy family on disjoint synthetic sessions. Only the operator sees outcomes. No automated discovery, final access or campaign approvals.</p>
      <label>Validation bank<select name="bank"></select></label>
      <button class="button secondary">Preview validation</button><div class="validation-preview"></div>
      <details><summary>Review a synthetic campaign</summary>
        <p>Compare existing IS screens by contract count. Review OOS and Monte Carlo separately for the actual confirmed family.</p>
        <label>Workflow ID<input type="text" maxlength="36"></label>
        <button class="button secondary" data-review="development">Review IS choices</button>
        <button class="button secondary" data-review="assessment">Review frozen assessment</button>
        <div class="campaign-review"></div></details>`;
    host.append(panel);
    const select=panel.querySelector("select"),preview=panel.querySelector("button");
    const output=panel.querySelector(".validation-preview");
    for (const bank of banks) select.add(new Option(bank.name,bank.id));
    if(!banks.length) {
      select.add(new Option("Import a reviewed synthetic validation bank first",""));
      preview.disabled=select.disabled=true;
    }
    const workflow=panel.querySelector("input");
    const review=panel.querySelector(".campaign-review");
    let check=0;
    workflow.oninput=()=>{check++;review.replaceChildren();};
    for(const button of panel.querySelectorAll("[data-review]")) button.onclick=async()=>{
      const token=++check;
      const id=workflow.value.trim(),kind=button.dataset.review;
      if(!/^[0-9a-f]{32}$/i.test(id.replaceAll("-",""))) {
        review.textContent="Enter the workflow ID from the campaign URL.";
        return;
      }
      const path="/campaign-review/"+id+"/"+kind;
      review.textContent="Checking the saved reports…";
      try {
        const r=await api(path);
        if(token!==check)return;
        review.replaceChildren(node("p",r.note));
        if(r.branches) {
          review.append(node("strong",r.attempted+" historical trial slots · "+(r.complete?"all branches available":"incomplete")));
          for (const b of r.branches) {
            const label=b.stage+" "+(b.broad_trial||"");
            if(b.blocked) review.append(node("p",label+" · "+b.blocked.replaceAll("_"," ")));
            for (const [size,g] of Object.entries(b.by_contracts||{})) {
              const chosen=g.rows.filter(x=>x.reason==="selected").map(x=>x.attempt);
              review.append(node("p",label+" · size "+size+" · "+g.distinct_eligible+" eligible · selected trials "+(chosen.join(", ")||"none")));
            }
          }
        } else {
          review.append(node("strong",r.members.length+" frozen members · "+r.members.filter(x=>x.qualifies).length+
            " passed OOS · "+(r.monte_carlo?r.monte_carlo.members.length+" MC checks":"no compatible saved MC")));
        }
        review.append(details("Review evidence",r),Object.assign(link("Download review JSON","/api/research-sessions"+path),{download:kind+".json"}));
      } catch(e) { if(token===check)review.textContent=e.message; }
    };
    let revision=0;
    select.onchange=()=>{revision++;output.replaceChildren();};
    preview.onclick=async()=>{
      const token=++revision;
      const mandate={version:"fixed-validation-v1",dataset_id:select.value,purpose:"Fixed opening family · chronological validation",
        duration_seconds:240,reserve_seconds:20,worker_memory_mib:1024,storage_mib:64};
      output.textContent="Checking dates and access…";
      try {
        const p=await api("/preview",mandate);
        if(token!==revision)return;
        const v=p.validation,b=p.budget;
        output.replaceChildren(node("h3",v.folds.length+" disjoint folds · up to "+b.executions+" native replays"),
          node("p","One MNQ · five minutes · stop buffers 1, 2 and 3 ticks. Fixed one-tick reference. USD 0.50 per side and one extra tick per fill under stress."),
          node("p","Each block uses four fit days, four inner checks and four outer days. One purge day and one embargo day precede each evaluation. Start cold and finish flat."),
          node("p",v.training+" "+v.abstention),node("p",b.training+" inner replays · up to "+b.outer_max+
            " outer · one worker · 240 s including 20 s reserve · 32 MiB reserved · zero model requests."),
          details("Inspect frozen terms, source and windows",p));
        const run=node("button","Confirm up to "+b.executions+" replays");
        run.className="button primary";
        const body={mandate,preview_sha256:p.preview_sha256,request_id:crypto.randomUUID(),confirmed_executions:b.executions};
        run.onclick=async()=>{
          run.disabled=true;
          try { const item=await api("",body); location.hash="#research/"+item.id; }
          catch(e) {output.append(node("p",e.message));run.disabled=false;}
        };
        output.append(run);
      } catch(e) {if(token===revision)output.textContent=e.message;}
    };
  }
  function report(host,data,path) {
    const s=data.session,r=data.summary;
    host.append(node("p",data.conclusion));
    if(r) {
      const frozen=data.ledger.find(x=>x.event==="selection_sealed");
      const box=node("div","");
      box.className="study-result";
      box.append(node("strong",r.selected+" of "+r.folds+" folds selected a candidate"),
        node("p",r.counts.native+" native replays · worst active fold USD "+(r.worst_active??"unavailable")+
          " · fixed reference USD "+r.reference+" total · selected procedure USD "+r.net+" total."),
        node("p",r.uncertainty));
      host.append(box,node("h3","Operator assessment · outer results in USD"));
      const table=node("table","");
      const header=table.createTHead().insertRow();
      for (const h of ["Fold","Test start","Stop ticks","Decision","Net","Stress","Reference","Difference"]) header.append(node("th",h));
      const rows=table.createTBody();
      for (const o of r.outcomes) {
        const tr=rows.insertRow();
        for (const x of [o.fold,s.validation.folds[o.fold-1].test.first_session,o.selected||"—",o.status,o.net,o.stress,o.reference,o.difference])
          tr.insertCell().textContent=x;
      }
      const wrap=node("div","");
      wrap.style.overflowX="auto";wrap.append(table);
      host.append(wrap,node("p","Cash is zero when selection abstains. The reference still runs. No test result changes a selection."),
        details("Frozen decisions, alternatives and neighbor checks",frozen.decisions),
        details("Selection frequency, costs and stability",r),
        link("Outcomes CSV",path+"/downloads/outcomes"),link("Executions CSV",path+"/downloads/executions"));
    }
    host.append(details("Procedure and action history",data),link("Download JSON",path+"/downloads/json"),
      link("Download ZIP",path+"/downloads/zip"));
  }
  return {controls,report};
})();
