/* Existing portal report → configuration → durable local report; historical notebook reports remain readable. */
(() => {
  const $ = s => document.querySelector(s);
  const deletingReports=new Set();
  let sourceId, checked = false, busy = false, token = 0, holdoutSource=false,nativeRiskSource=false,externalSource=false,commissionDefault='',modelProfiles=[];
  let phaseSources=[],sourceOffset=0;
  let sourceRecord=null,observedWindow=null;
  const cashFields={'prop-monthly-cap':'MONTHLY_CAP','prop-budget-timezone':'BUDGET_TIMEZONE','prop-start-date':'START_DATE','prop-horizon-end':'HORIZON_END','prop-receipt-days':'PAYOUT_RECEIPT_DAYS','prop-payout-assumption':'PAYOUT_TIMING_ASSUMPTION','prop-deadline-days':'ACTIVATION_DEADLINE_DAYS','prop-payment-days':'ACTIVATION_PAYMENT_DELAY_DAYS','prop-activation-assumption':'ACTIVATION_TIMING_ASSUMPTION','prop-fee-note':'FEE_OVERRIDE_NOTE'};
  const el = (tag, text, cls) => {const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const display = v => v === null || v === undefined ? 'Unavailable' : typeof v === 'number' ? String(v) : String(v);
  async function read(url, options) {const r=await window.portalLoading.fetch(url,options);const j=await r.json();if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:JSON.stringify(j.detail));return j;}
  const post = (url, data) => read(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  function details(parent,title,data) {const d=el('details');d.append(el('summary',title),el('pre',JSON.stringify(data,null,2)));parent.append(d);}
  function table(parent,rows,columns) {
    if(!rows.length){parent.append(el('p','No observations available.'));return;}
    const wrap=el('div',undefined,'prop-scroll'),t=el('table',undefined,'prop-table'),head=el('tr'),body=el('tbody');
    columns=columns||Object.keys(rows[0]).filter(k=>!Array.isArray(rows[0][k])&&typeof rows[0][k]!=='object');
    columns.forEach(k=>head.append(el('th',k)));t.append(head,body);
    rows.forEach(r=>{const tr=el('tr');columns.forEach(k=>tr.append(el('td',display(r[k]))));body.append(tr);});wrap.append(t);parent.append(wrap);return t;
  }
  function metrics(parent,data) {table(parent,Object.entries(data).filter(([,v])=>!Array.isArray(v)&& (v===null||typeof v!=='object')).map(([metric,value])=>({metric,value})));}
  function section(title) {const n=el('section',undefined,'panel prop-panel');n.append(el('h2',title));$('#prop-report-content').append(n);return n;}
  const svgNode = (tag,attrs) => {const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);return n;};
  function chart(parent,title,series,labels=[]) {
    parent.append(el('h3',title));const svg=svgNode('svg',{viewBox:'0 0 1000 280',role:'img','aria-label':title,class:'prop-chart'});
    const vals=series.flatMap(s=>s.values).filter(v=>v!==null&&Number.isFinite(v));
    if(!vals.length){parent.append(el('p','No observations available.'));return;}
    const low=Math.min(0,...vals),high=Math.max(1,...vals),maxLength=Math.max(...series.map(s=>s.values.length));
    const colors=['var(--success)','var(--danger)','var(--info)','var(--warning)','#bf9bef'];
    series.forEach((s,i)=>{let d='';let connected=false;s.values.forEach((v,j)=>{if(v===null){connected=false;return;}d+=`${connected?'L':'M'}${50+j*900/Math.max(1,maxLength-1)},${230-(v-low)*200/(high-low)} `;connected=true;});svg.append(svgNode('path',{d,fill:'none',stroke:s.color||colors[i%colors.length],'stroke-width':series.length>30?'.7':'2',opacity:series.length>30?'.35':'1'}));});
    [[50,18,display(high)],[50,250,display(low)],[100,275,labels[0]||'First observation'],[730,275,labels.at(-1)||'Last observation']].forEach(([x,y,t])=>{const n=svgNode('text',{x,y,'font-size':12,fill:'var(--ink)'});n.textContent=t;svg.append(n);});parent.append(svg);
    parent.append(el('p',series.length<=10?series.map((s,i)=>`${s.name} (${colors[i%colors.length]})`).join(' · '):`${series.length} retained paths; green=pass, red=drawdown, gray=deadline. Sample is stated below.`));
  }
  function bars(parent,title,values,labels) {
    parent.append(el('h3',title));const svg=svgNode('svg',{viewBox:'0 0 1000 280',role:'img','aria-label':title,class:'prop-chart'});
    const high=Math.max(1,...values);values.forEach((v,i)=>{const x=40+i*920/values.length,w=Math.min(100,800/values.length),height=v*200/high;svg.append(svgNode('rect',{x,y:230-height,width:w,height,fill:['var(--success)','var(--danger)','var(--warning)','var(--muted)'][i%4]}));const text=svgNode('text',{x,y:252,'font-size':13});text.textContent=labels[i]+' '+v;svg.append(text);});parent.append(svg);
  }
  function histogram(parent,title,h) {if(!h)return;chart(parent,title,[{name:'frequency',values:h.counts}],h.edges.map(String));details(parent,`${title}: inspect bins`,h);}
  function payload() {
    const method=$('#prop-method').value;
    if(!['annualized','budgeted_lifecycle'].includes(method))throw formError('prop-method','Choose an available analysis method.');
    let settings;
    try{settings=JSON.parse($('#prop-overrides').value||'{}');if(!settings||Array.isArray(settings)||typeof settings!=='object')throw Error();}
    catch{throw formError('prop-overrides','Additional model overrides must be a valid JSON object.');}
    if($('#prop-method').value==='budgeted_lifecycle')validateCashForm();
    Object.assign(settings,{EVAL_PRICE:$('#prop-eval-fee').value,ACTIVATION_FEE:$('#prop-activation').value,
      BLOCK_DAYS:$('#prop-block').value,SLOTS:$('#prop-slots').value,MAX_TOTAL_NQ:$('#prop-max-nq').value,
      OUT_OF_SAMPLE_FROM:$('#prop-holdout').value,COMMISSION_MODE:$('#prop-commission-mode').value,
      SOURCE_INSTRUMENT:$('#prop-source-instrument').value,COMMISSION_BROKER:$('#prop-commission-broker').value,
      COMMISSION_PER_SIDE:['Rithmic','Lucid'].includes($('#prop-commission-broker').value)&&$('#prop-commission-side').value===commissionDefault?'':$('#prop-commission-side').value});
    const model=modelProfiles[Number($('#prop-model').value)];
    if(model)Object.assign(settings,{PROP_FIRM:model.settings.PROP_FIRM,ACCOUNT_TYPE:model.settings.ACCOUNT_TYPE,DAILY_LOSS_LIMIT:$('#prop-dll').value});
    const result={source_backtest_id:sourceId,trade_file:holdoutSource||externalSource?'':$('#prop-trade-file').value||(nativeRiskSource?'':null),export_timezone:$('#prop-export-timezone').value,settings};
    if($('#prop-method').value!=='annualized'){
      Object.assign(settings,{ANALYSIS_MODE:$('#prop-method').value,EVALUATION_MICROS:$('#prop-evaluation-micros').value,FUNDED_MICROS:$('#prop-funded-micros').value,ACTIVATION_WAIT_WEEKDAYS:$('#prop-activation-wait').value});
      Object.assign(result,{funded_source_backtest_id:$('#prop-funded-source').value||sourceId,funded_trade_file:$('#prop-funded-file').value,funded_export_timezone:$('#prop-funded-zone').value});
    }else for(const key of ['ANALYSIS_MODE','EVALUATION_MICROS','FUNDED_MICROS','ACTIVATION_WAIT_WEEKDAYS'])delete settings[key];
    for(const [field,key] of Object.entries(cashFields)){if(settings.ANALYSIS_MODE==='budgeted_lifecycle')settings[key]=$('#'+field).value;else delete settings[key];}
    if(settings.ANALYSIS_MODE==='budgeted_lifecycle'){settings.SLOTS='1';settings.OUT_OF_SAMPLE_FROM='';}
    return result;
  }
  function drawSources(){
    const selected=$('#prop-funded-source').value,query=$('#prop-source-search').value.toLowerCase();
    $('#prop-funded-source').replaceChildren(new Option('Same as evaluation source',''));
    for(const r of phaseSources){const text=`${r.run_metadata.strategy.id} · ${r.run_metadata.dataset.name} · ${r.run_metadata.research?.phase||'legacy'} · ${JSON.stringify(r.run_metadata.strategy.parameters)} · ${r.id}`;
      if(r.id!==sourceId&&(!query||text.toLowerCase().includes(query)||r.id===selected))$('#prop-funded-source').add(new Option(text,r.id));}
    $('#prop-funded-source').value=selected;
  }
  async function loadSources(){
    const t=token,data=await read(`/api/backtests?offset=${sourceOffset}&limit=100`);if(t!==token)return;
    sourceOffset+=data.items.length;for(const r of data.items)if(!phaseSources.some(s=>s.id===r.id))phaseSources.push(r);
    drawSources();$('#prop-load-sources').hidden=sourceOffset>=data.total;
  }
  $('#prop-source-search').addEventListener('input',drawSources);
  $('#prop-load-sources').addEventListener('click',()=>loadSources().catch(e=>$('#prop-status').textContent=e.message));
  function formError(field,message){const error=Error(message);error.field=field;return error;}
  function validateCashForm(){
    for(const [field,label] of [['prop-monthly-cap','Enter your monthly fee cap.'],['prop-start-date','Choose a start date or use the shared observed period.'],['prop-horizon-end','Choose an inclusive horizon end or use the shared observed period.'],['prop-payout-preset','Choose a payout receipt modeling assumption.'],['prop-activation-preset','Choose an activation timing modeling assumption.']]){
      if(!$('#'+field).value.trim())throw formError(field,label);
    }
    for(const [field,label] of [['prop-receipt-days','Enter the calendar-day receipt delay.'],['prop-payout-assumption','Describe when trader cash is received; label unverified timing as a modeling assumption.'],['prop-deadline-days','Enter the activation deadline in calendar days.'],['prop-payment-days','Enter the activation payment delay in calendar days.'],['prop-activation-assumption','Describe the modeled activation deadline and payment timing.']]){
      if(!$('#'+field).value.trim())throw formError(field,label);
    }
  }
  function showFormError(error){
    $('#prop-status').textContent=error.message;
    const notice=el('p',error.message,'prop-form-error');notice.setAttribute('role','alert');$('#prop-check-output').replaceChildren(notice);
    const field=error.field||Object.entries(cashFields).find(([,key])=>error.message.includes(key))?.[0];
    if(field){const input=$('#'+field);for(let p=input.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;input.setAttribute('aria-invalid','true');input.focus();}
  }
  function timingChoices(){
    $('#prop-payout-custom').hidden=$('#prop-payout-preset').value!=='custom';
    $('#prop-activation-custom').hidden=$('#prop-activation-preset').value!=='custom';
    $('#prop-payout-preset-help').textContent=['','custom'].includes($('#prop-payout-preset').value)?'':$('#prop-payout-assumption').value;
    $('#prop-activation-preset-help').textContent=$('#prop-activation-preset').value==='immediate7'?$('#prop-activation-assumption').value:'';
  }
  $('#prop-payout-preset').addEventListener('change',()=>{
    const days=$('#prop-payout-preset').value;
    if(['0','5','30'].includes(days)){
      $('#prop-receipt-days').value=days;
      $('#prop-payout-assumption').value=`Unverified modeling assumption: trader receipt ${days} calendar days after request at the same budget-local wall time, including payment after account closure. No bank settlement is confirmed.`;
    }
    timingChoices();invalidate();
  });
  $('#prop-activation-preset').addEventListener('change',()=>{
    if($('#prop-activation-preset').value==='immediate7'){
      $('#prop-deadline-days').value='7';$('#prop-payment-days').value='0';
      $('#prop-activation-assumption').value='Unverified modeling assumption: pay at modeled eligibility; unpaid activation expires at the inclusive deadline 7 calendar days later. This is not verified provider approval or deadline policy.';
    }
    timingChoices();invalidate();
  });
  function sourceSession(value,first){
    const parts=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'America/Chicago',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',hourCycle:'h23'}).formatToParts(new Date(value)).map(p=>[p.type,p.value]));
    const date=new Date(`${parts.year}-${parts.month}-${parts.day}T00:00:00Z`);
    if(Number(parts.hour)>=17)date.setUTCDate(date.getUTCDate()+1);
    while([0,6].includes(date.getUTCDay()))date.setUTCDate(date.getUTCDate()+(first?1:-1));
    return date.toISOString().slice(0,10);
  }
  function updateObservedWindow(){
    const funded=phaseSources.find(s=>s.id===$('#prop-funded-source').value)||sourceRecord;
    observedWindow=null;
    if(sourceRecord&&funded){
      const start=[sourceRecord.period_start_utc,funded.period_start_utc].sort((a,b)=>new Date(a)-new Date(b)).at(-1),end=[sourceRecord.period_end_utc,funded.period_end_utc].sort((a,b)=>new Date(a)-new Date(b))[0];
      if(start&&end&&new Date(start)<new Date(end)){
        const first=sourceSession(start,true),last=sourceSession(end,false);
        if(first<=last&&(new Date(last)-new Date(first))/86400000<=7300)observedWindow={first,last};
      }
    }
    $('#prop-observed-window').textContent=observedWindow?`Shared observed session dates: ${observedWindow.first} → ${observedWindow.last}. Use the full period below, or choose dates within it.`:'Select compatible saved sources, then choose a horizon of at most 7,300 days within their shared observed window.';
    $('#prop-use-observed').disabled=busy||!observedWindow;
  }
  $('#prop-funded-source').addEventListener('change',updateObservedWindow);
  $('#prop-use-observed').addEventListener('click',()=>{
    if(!observedWindow)return;
    $('#prop-start-date').value=observedWindow.first;$('#prop-horizon-end').value=observedWindow.last;invalidate();
  });
  function purchaseHelp(){
    const evaluation=Number($('#prop-eval-fee').value),activation=Number($('#prop-activation').value),cap=$('#prop-monthly-cap').value;
    $('#prop-purchase-help').textContent=$('#prop-method').value==='budgeted_lifecycle'?`Each purchase needs $${(evaluation+activation).toFixed(2)} of allowance: $${evaluation.toFixed(2)} paid for evaluation and $${activation.toFixed(2)} reserved for activation.${cap!==''&&Number(cap)<evaluation+activation?' This monthly cap will block new purchases.':''}`:'These prices are saved with the analysis; they are not a live provider-price quote.';
  }
  function showMethodFields(){
    const cash=$('#prop-method').value==='budgeted_lifecycle';$('#prop-phase-fields').hidden=!cash;$('#prop-cash-fields').hidden=!cash;
    for(const id of ['prop-block','prop-holdout','prop-slots'])$('#'+id).closest('label').hidden=cash;
    $('#prop-fee-fields').hidden=false;$('#prop-activation-wait').closest('label').hidden=!cash;$('#prop-fee-note-label').hidden=!cash;
    $('#prop-method-help').textContent=cash?'Replay one initially unfunded slot with exact monthly fee spending and separately dated trader receipts.':'Choose evaluation and funded sizes using the existing annualized model, with the last 30% of source history held out internally.';
    if(externalSource)$('#prop-method-help').textContent='This form runs the legacy annualized analysis. Eligible imported IS sources can also use the independent sizing study controls above, including explicit sizing policies. Source checks retain declared sessions, actual costs and observed risk limitations.';
    timingChoices();updateObservedWindow();purchaseHelp();
  }
  $('#prop-method').addEventListener('change',()=>{if($('#prop-method').value!=='annualized')$('#prop-holdout').value='';showMethodFields();invalidate();});
  function setBusy(v){busy=v;$('#prop-check').disabled=v;$('#prop-run').disabled=v||!checked;$('#prop-form').querySelectorAll('input,select,textarea').forEach(n=>n.disabled=v);$('#prop-method option[value="budgeted_lifecycle"]').disabled=externalSource;$('#prop-use-observed').disabled=v||!observedWindow;}
  function applyModel(){
    const p=modelProfiles[Number($('#prop-model').value)];if(!p)return;
    const s=p.settings,lucid=s.PROP_FIRM==='Lucid';
    $('#prop-eval-fee').value=s.EVAL_PRICE;$('#prop-activation').value=s.ACTIVATION_FEE;
    $('#prop-slots').value=s.SLOTS;$('#prop-slots').max=lucid?'5':'20';$('#prop-dll').value=s.DAILY_LOSS_LIMIT;
    $('#prop-dll option[value="off"]').disabled=!lucid;
    $('#prop-commission-broker').value=s.COMMISSION_BROKER;commissionDefault=p.commissions.rates.MNQ;$('#prop-commission-side').value=commissionDefault;
    $('#prop-model-help').textContent=lucid?'LucidFlex 50K · $80.50 evaluation default · no activation fee · standard 40% evaluation consistency · five sim-funded payouts, 90% trader share. DLL-on requests stop the session at the first eligible observed trade close. No live-account returns are simulated.':'Apex 50K EOD · existing model, $49 evaluation and $129 activation defaults.';
    $('#prop-model-help').textContent+=' Annualized mode chooses sizes together for training net per slot. Budgeted cash mode uses your fixed phase targets below.';
    $('#prop-commission-help').textContent=`${p.commissions.broker} defaults: NQ $${p.commissions.rates.NQ} per side; MNQ $${commissionDefault} per side. Source commission is replaced once when instrument identity is known; slippage is retained.`;
    $('#prop-commission-source').href=p.commissions.source_url;$('#prop-commission-source').textContent=p.commissions.broker+' commission schedule';
    purchaseHelp();invalidate();
  }
  $('#prop-model').addEventListener('change',applyModel);
  function invalidate(){checked=false;$('#prop-check-output').replaceChildren();$('#prop-run').disabled=true;$('#prop-form').querySelectorAll('[aria-invalid]').forEach(n=>n.removeAttribute('aria-invalid'));$('#prop-status').textContent='Settings changed. Check source costs and filtering before running.';}
  $('#prop-form').addEventListener('input',()=>{purchaseHelp();invalidate();});
  function renderSourceCheck(data){
    const p=$('#prop-check-output'),source=data.source,risk=source.excursion_input;
    p.replaceChildren(el('h3','Source check passed'));
    p.append(el('p',`${data.matched_trades} trades checked · source net P&L $${source.reconciliation.source_totals.net_pnl}.`));
    if(source.backtest.run_metadata.source?.kind==='external_trade_export')p.append(el('p',`${risk.ordered_mark_count} observed ordered marks across ${risk.matched_trades} trades. ${source.excursion_provenance}`));
    else p.append(el('p',`Captured OHLC risk: ${risk.native_ohlc_count||0} trades; measured MAE: ${risk.measured_mae_count}.`));
    const commission=source.commission_simulation;
    p.append(el('p',commission.applied?`${commission.broker} · ${commission.source_instrument} source → MNQ orders · $${commission.per_side} per side, $${commission.round_turn} round turn. Source commission replaced once; slippage retained.`:commission.explanation));
    if(source.phase_sources){
      p.append(el('h3','Both phase sources checked'));
      for(const [phase,snap] of Object.entries(source.phase_sources)){
        p.append(el('p',`${phase==='evaluation'?'Evaluation':'Funded'}: ${snap.backtest.run_metadata.strategy.id} · ${snap.reconciliation.source_count} trades · risk coverage checked for ${snap.phase_suitability.risk_covered_trades} trades.`));
        details(p,phase+' saved source, strategy, risk and costs',snap);
      }
      p.append(el('p',`Shared observed session dates: ${source.phase_checks.first_session} → ${source.phase_checks.last_session}.`));
      details(p,'Common research window and activation clock',source.phase_checks);
    }
    details(p,'Cost reconciliation, excluded trades and provenance',source);
    details(p,'Every resolved setting and override origin',data);
    p.append(el('p','Ready to run. Results and downloads will be saved with these settings.'));
  }
  $('#prop-check').addEventListener('click',async()=>{
    try{
      setBusy(true);const request=payload();$('#prop-status').textContent='Checking saved source identity, trading risk and costs…';
      const data=await post('/api/prop-analyses/check',request);checked=true;renderSourceCheck(data);
      $('#prop-status').textContent='Source check passed. Ready to run locally.';
    }catch(e){checked=false;setBusy(false);showFormError(e);}
    finally{setBusy(false);}
  });
  $('#prop-form').addEventListener('submit',async e=>{e.preventDefault();if(busy||!checked)return;try{setBusy(true);const job=await post('/api/prop-analyses',payload());location.hash=`#backtests/prop/job/${job.id}`;}catch(e){$('#prop-status').textContent=e.message;setBusy(false);}});
  async function configure(id,t,previousId,workspaceOptions={}) {
    $('#prop-heading-title').textContent='Configure prop analysis';$('#prop-heading-note').textContent='Choose assumptions, check the source, then run locally.';
    sourceId=id;checked=false;$('#prop-config').hidden=true;$('#prop-report').hidden=true;$('#prop-status').textContent='Loading source and matching exports…';
    const finishSectionLoading=window.portalLoading.begin($('#prop-status'));
    try {
    const [data,defaults,previous]=await Promise.all([read(`/api/prop-analyses/sources/${id}?discover_exports=false`),read('/api/prop-analyses/defaults'),previousId?read(`/api/prop-analyses/${previousId}/downloads/report.json`):null]);if(t!==token)return;
    if(previous&&previous.source?.backtest?.id!==id)throw Error('The saved analysis belongs to a different source backtest.');
    holdoutSource=data.source.run_metadata.research?.phase==='oos';nativeRiskSource=!!data.source.intratrade_risk;externalSource=data.source.run_metadata.source?.kind==='external_trade_export';
    sourceRecord=data.source;
    let legacyLoaded=false;
    const loadLegacy=async()=>{if(!legacyLoaded){await loadSources();legacyLoaded=true;updateObservedWindow();}};
    $('#prop-back').href=`#backtests/report/${id}`;$('#prop-source').textContent=`${externalSource?'Imported external trades · ':''}${strategyDisplayName(data.source.run_metadata.strategy.id)} · ${data.source.run_metadata.dataset.name} · ${data.source.summary.trades_taken} saved trades · ${id}`;
    $('#prop-form').reset();$('#prop-form').querySelectorAll('.prop-advanced').forEach(d=>d.open=false);$('#prop-overrides').value='{}';showMethodFields();
    $('#prop-method option[value="budgeted_lifecycle"]').disabled=externalSource;
    phaseSources=[];sourceOffset=0;if(previous)await loadLegacy();if(t!==token)return;updateObservedWindow();
    modelProfiles=defaults.profiles||[];
    $('#prop-trade-file').value=!externalSource&&!holdoutSource&&!nativeRiskSource&&data.matched_exports?.length===1?data.matched_exports[0].path:'';
    for(const key of ['prop-trade-file','prop-export-timezone'])$('#'+key).closest('label').hidden=externalSource;
    $('#prop-source-export-heading').hidden=externalSource;
    $('#prop-eval-fee').value=defaults.defaults.EVAL_PRICE;$('#prop-activation').value=defaults.defaults.ACTIVATION_FEE;
    $('#prop-block').value=defaults.defaults.BLOCK_DAYS;$('#prop-slots').value=defaults.defaults.SLOTS;
    $('#prop-max-nq').value=defaults.defaults.MAX_TOTAL_NQ;$('#prop-holdout').value='';
    commissionDefault=defaults.commissions.rates.MNQ;$('#prop-commission-side').value=commissionDefault;
    $('#prop-commission-help').textContent=`Rithmic defaults: NQ $${defaults.commissions.rates.NQ} per side; MNQ $${commissionDefault} per side ($${(2*Number(commissionDefault)).toFixed(2)} round turn). ${data.commission_source_instrument?'Detected source: '+data.commission_source_instrument+'.':'Source symbol is unidentified. Select NQ or MNQ to apply instrument commission; automatic mode otherwise retains scaled source costs.'}`;
    $('#prop-model-help').textContent='Apex 50K EOD · Choose LucidFlex 50K for its separate saved analysis and rule set.';
    $('#prop-commission-source').href=defaults.commissions.source_url;$('#prop-commission-source').textContent='Apex Rithmic commission schedule';
    const automatic=data.source.run_metadata.automatic_prop_analysis,labels=new Map(automatic?[automatic,...(automatic.companions||[])].map(a=>[a.id,a.label||'Apex 50K EOD']):[]);
    $('#prop-saved').replaceChildren();for(const a of data.analyses){const row=el('div',undefined,'strategy-saved-prop-row'),link=el('a',`${labels.get(a.id)||'Saved analysis'} · ${a.created} · ${a.status} · ${a.id}`);link.href=`#backtests/prop/job/${a.id}`;const remove=el('button','Delete','button danger');remove.type='button';remove.disabled=['queued','running'].includes(a.status);remove.setAttribute('aria-label',`Delete prop report ${a.id}`);remove.onclick=()=>deleteProp(a.id,row);row.append(link,remove);$('#prop-saved').append(row);}
    $('#prop-check-output').replaceChildren();$('#prop-defaults').textContent=JSON.stringify(defaults.defaults,null,2);$('#prop-status').textContent=holdoutSource?'OOS source · This period was manually executed from a completed IS report. Check the source to reopen a saved analysis or run with new prop settings.':'Choose a goal to see the applicable assumptions and source checks.';$('#prop-config').hidden=false;setBusy(false);
    if(externalSource)$('#prop-status').textContent='Imported source · Research phase and coverage come from the exporter declaration. Check the preserved trade identity, costs, risk coverage and supported model before running.';
    if(previous){
      const settings={...previous.settings},retiredLifecycle=settings.ANALYSIS_MODE==='dated_lifecycle';
      if(retiredLifecycle)settings.ANALYSIS_MODE='budgeted_lifecycle';
      const index=modelProfiles.findIndex(p=>p.settings.ACCOUNT_TYPE===settings.ACCOUNT_TYPE);
      if(index<0)throw Error('The saved account model is unavailable.');
      $('#prop-model').value=String(index);applyModel();
      $('#prop-overrides').value=JSON.stringify(settings,null,2);
      for(const [field,key] of Object.entries({'prop-eval-fee':'EVAL_PRICE','prop-activation':'ACTIVATION_FEE','prop-block':'BLOCK_DAYS','prop-slots':'SLOTS','prop-max-nq':'MAX_TOTAL_NQ','prop-holdout':'OUT_OF_SAMPLE_FROM','prop-dll':'DAILY_LOSS_LIMIT','prop-commission-mode':'COMMISSION_MODE','prop-source-instrument':'SOURCE_INSTRUMENT','prop-commission-broker':'COMMISSION_BROKER'})){
        const input=$('#'+field),value=settings[key];
        if(input.tagName==='SELECT'&&![...input.options].some(o=>o.value===value))input.add(new Option(value,value));
        input.value=value;
      }
      $('#prop-commission-side').value=settings.COMMISSION_PER_SIDE||commissionDefault;
      $('#prop-trade-file').value=previous.source.excursion_input?.path||'';
      $('#prop-export-timezone').value=previous.source.excursion_input?.export_timezone||'America/Chicago';
      if(settings.ANALYSIS_MODE==='budgeted_lifecycle'){
        $('#prop-method').value=settings.ANALYSIS_MODE;showMethodFields();
        for(const [field,key] of Object.entries(cashFields)){
          const input=$('#'+field),value=settings[key]||(field==='prop-budget-timezone'?'America/Chicago':'');
          if(input.tagName==='SELECT'&&![...input.options].some(o=>o.value===value))input.add(new Option(value,value));
          input.value=value;
        }
        const funded=previous.source.phase_sources.funded;
        if(!phaseSources.some(s=>s.id===funded.backtest.id))phaseSources.push(funded.backtest);drawSources();
        $('#prop-funded-source').value=funded.backtest.id===id?'':funded.backtest.id;
        $('#prop-evaluation-micros').value=settings.EVALUATION_MICROS;$('#prop-funded-micros').value=settings.FUNDED_MICROS;
        $('#prop-activation-wait').value=settings.ACTIVATION_WAIT_WEEKDAYS;
        $('#prop-funded-file').value=funded.excursion_input.path||'';$('#prop-funded-zone').value=funded.excursion_input.export_timezone;
        if(!retiredLifecycle){$('#prop-payout-preset').value='custom';$('#prop-activation-preset').value='custom';}
        timingChoices();updateObservedWindow();purchaseHelp();
      }
      $('#prop-status').textContent=retiredLifecycle?'Saved phase sources and sizes copied to Budgeted cash ledger. Set the monthly fee cap, dates and timing assumptions, then check source.':'Saved account settings copied. Check the same source, then run a new analysis with the current model. The earlier report is preserved.';
    }
    await window.propSetup.mount({source:data.source,isCurrent:()=>t===token,initialGoal:previous?($('#prop-method').value==='budgeted_lifecycle'?'budget':'legacy'):(workspaceOptions.draftId||workspaceOptions.researchId?'research':null),initializers:{
      research:()=>window.robustResearch.configure(data.source,workspaceOptions),
      compare:()=>window.phaseCampaigns.configure(data.source,{isCurrent:()=>t===token}),
      inspect:()=>window.nativeReplay.configure(data.source,defaults.native_phase_replay),
      legacy:loadLegacy,budget:loadLegacy,pair:()=>window.pairComparison.configure(data.source,defaults.predefined_lifecycle_comparison),
    }});
    } finally { finishSectionLoading(); }
  }
  function render(r) {
    $('#prop-delete').hidden=false;$('#prop-delete').disabled=deletingReports.has(r.id);$('#prop-delete').onclick=()=>deleteProp(r.id);
    $('#prop-heading-title').textContent='Prop analysis';$('#prop-heading-note').textContent='Saved analysis report';$('#prop-report-content').className='';
    if(r.format_version===3){if(r.calculations.analysis_mode==='budgeted_lifecycle')renderCash(r);else if(r.calculations.analysis_mode==='dated_lifecycle')renderPhases(r);else renderNative(r);return;}
    if(r.format_version===2){renderExternalHistory(r);return;}
    $('#prop-config').hidden=true;$('#prop-report').hidden=false;$('#prop-report-content').replaceChildren();$('#prop-back').href=`#backtests/report/${r.source.backtest.id}`;
    $('#prop-status').textContent=`Saved analysis ${r.id} · ${r.created_at_utc} · increment ${r.increment}. Reload reads saved results.`;
    const links=$('#prop-downloads');links.replaceChildren();for(const kind of ['report.json','trades.csv','daily.csv','analysis.zip']){const a=el('a',kind+' ↓','button secondary');a.href=`/api/prop-analyses/${r.id}/downloads/${kind}`;links.append(a);}
    let notice=section('Historical notebook report');notice.append(el('p','This saved report uses the previous notebook model. New prop analyses use AlphaQuest local calculations and can reproduce its reports.'));const rerun=el('a','Configure a local analysis','button primary');rerun.href=`#backtests/prop/new/${r.source.backtest.id}`;notice.append(rerun);
    let p=section('Source, costs and trade statistics');metrics(p,r.statistics);metrics(p,r.engine);details(p,'Source cost arithmetic and filtering',r.source);details(p,'Bootstrap confidence intervals',r.statistics);
    p=section('Source net equity on notebook $100,000 base');if(r.source_equity){chart(p,'Source cumulative net equity',[{name:'net equity',values:r.source_equity.equity}],r.source_equity.dates);metrics(p,r.source_equity);}
    p=section('Evaluation Monte Carlo');metrics(p,r.evaluation);details(p,'Pass probability interval and full metrics',r.evaluation);table(p,r.evaluation_probabilities||['passed','fail_dd','fail_daily','fail_time'].map(outcome=>({outcome,count:r.evaluation[outcome]})),r.evaluation_probabilities?['outcome','count','probability','ci']:undefined);if(r.charts.evaluation_outcomes)bars(p,'Evaluation outcomes',r.charts.evaluation_outcomes.counts,r.charts.evaluation_outcomes.labels);histogram(p,'Days to pass',r.charts.days_to_pass);histogram(p,'Maximum drawdown',r.charts.drawdown);
    p=section('Saved equity path samples');chart(p,'Evaluation profit paths',r.paths.equity.map((values,i)=>({values,color:{pass:'var(--success)',fail_dd:'var(--danger)',fail_time:'var(--muted)'}[r.paths.outcomes[i]]})));metrics(p,{sample:r.paths.sample,seed:r.paths.seed,retained_paths:r.paths.equity.length});details(p,'Inspect saved path values and outcomes',r.paths);
    p=section('Weekday dataset');metrics(p,r.daily_summary||{weekdays:r.daily.length,zero_trade_weekdays:r.daily.filter(d=>d.n_trades===0).length});table(p,r.daily.slice(0,20));p.append(el('p','First 20 weekdays; complete grid and ordered trades are in CSV downloads.'));
    if(r.sizing){p=section('Evaluation sizing and staged sizing');table(p,r.sizing.sweep);metrics(p,r.sizing.selected);metrics(p,r.sizing.validation);table(p,r.sizing.staged);details(p,'Sample switching and staged comparison',r.sizing);p.append(el('p','Staged sizing uses the validation sample and omits DLL. Notebook CI tie language and selection behavior are preserved.'));chart(p,'Evaluation pass rate by size',[{name:'train pass rate',values:r.sizing.sweep.map(v=>v.pr)}],r.sizing.sweep.map(v=>String(v.nc)));p=section('Repeated attempts');table(p,r.attempts.independent);table(p,r.attempts.correlated);details(p,'Attempt assumptions and budget',r.attempts);}
    if(r.funded){p=section('Funded first payout');metrics(p,r.funded.detail);bars(p,'Funded outcomes',['qualified','blown','closed_inactive','timeout'].map(k=>r.funded.detail[k]),['payout','blown','inactive','horizon']);table(p,r.funded.sweep);details(p,'Selected funded size and full saved metrics',r.funded);chart(p,'Expected first payout by size',[{name:'expected payout',values:r.funded.sweep.map(v=>v.expected_payout)},{name:'net EV',values:r.funded.sweep.map(v=>v.net_ev)}],r.funded.sweep.map(v=>String(v.n_contracts)));histogram(p,'First payout distribution',r.charts.first_payout);histogram(p,'Time to qualify',r.charts.qualifying_days);p.append(el('p','Selection uses the holdout again. If no size meets the blown ceiling, the notebook selects from all sizes. Horizon outcomes are still-open simulations.'));}
    if(r.lifetime){p=section('Lifetime extraction and account survival');metrics(p,r.lifetime.selected);table(p,r.lifetime.sweep);chart(p,'Lifetime extraction by size',[{name:'mean extraction',values:r.lifetime.sweep.map(v=>v.expected_total)},{name:'median extraction',values:r.lifetime.sweep.map(v=>v.median_total)}],r.lifetime.sweep.map(v=>String(v.n_contracts)));bars(p,'Lifetime account outcomes',Object.values(r.lifetime.selected.outcome_ct),Object.keys(r.lifetime.selected.outcome_ct));histogram(p,'Lifetime extraction',r.charts.lifetime_total);histogram(p,'Payout counts',r.charts.payout_count);histogram(p,'Account lifetimes',r.charts.account_lifetimes);details(p,'Lifetime distributions and horizon disclosure',r.lifetime);p=section('Sizing funnel and economics');table(p,r.economics.funnel);metrics(p,r.economics);details(p,'Acquisition formula and recommendation',r.economics);p=section('Block-length robustness');table(p,r.robustness);}
    p=section('Versioned model assumptions and reproducibility');p.append(el('p','Analytical notebook model; no current provider-rule certification. Fractional minis and micro equivalents are scaling labels. Known behavior: holdout reused for downstream selections; staged DLL omitted; daily evaluation differs; exact-DLL clipping; weekday/inactivity approximations; selection fallbacks; acquisition and repeated-attempt shortcuts. Missing excursions are never measured MAE.'));
    details(p,'All resolved settings, literal notebook defaults and override origins',{settings:r.settings,literal_defaults:r.literal_notebook_defaults,origins:r.setting_origins,rules:r.rules});details(p,'Hashes, runtime and seed streams',{model:r.model_version,notebook:r.notebook_sha256,input:r.input_sha256,runtime:r.runtime,seeds:r.seed_streams,commit:r.application_commit,implementation:r.implementation_sha256,samples:r.samples});
  }
  function nativeFrame(r) {
    $('#prop-config').hidden=true;$('#prop-report').hidden=false;$('#prop-report-content').replaceChildren();$('#prop-report-content').className='';
    $('#prop-back').href=`#backtests/report/${r.source.backtest.id}`;
    const links=$('#prop-downloads');links.replaceChildren();
    for(const kind of ['report.json','trades.csv','analysis.zip']){const a=el('a',kind+' ↓','button secondary');a.href=`/api/prop-analyses/${r.id}/downloads/${kind}`;links.append(a);}
  }
  function renderExternalHistory(r) {
    nativeFrame(r);$('#prop-status').textContent=`Historical analysis ${r.id}`;
    const p=section('Historical external-engine report');
    p.append(el('p','This report was created by the retired external-engine integration. Its saved downloads are preserved. Run a new local analysis to see AlphaQuest calculations.'));
    const a=el('a','Configure a local analysis','button primary');a.href=`#backtests/prop/new/${r.source.backtest.id}`;p.append(a);
  }
  // Presentation only: every statistic below comes from the saved local report.
  const available = v => v !== null && v !== undefined && v !== '' && Number.isFinite(Number(v));
  const number = (v,digits=0) => available(v) ? Number(v).toLocaleString('en-US',{maximumFractionDigits:digits}) : 'Unavailable';
  const money = (v,digits=2) => available(v) ? Number(v).toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:digits,maximumFractionDigits:digits}) : 'Unavailable';
  const percent = v => available(v) ? Number(v).toLocaleString('en-US',{style:'percent',minimumFractionDigits:1,maximumFractionDigits:1}) : 'Unavailable';
  const days = v => available(v) ? `${number(v,1)} trading days` : 'Not reached';
  const dateRange = range => (range||[]).join(' → ');
  function reportBlock(parent,title,caption,cls='') {
    const block=el('section',undefined,`prop-insight-block ${cls}`);block.append(el('h2',title));
    if(caption)block.append(el('p',caption,'prop-explainer'));
    parent.append(block);return block;
  }
  function facts(parent,items,cls='') {
    const list=el('dl',undefined,`prop-facts ${cls}`);
    for(const [label,value,note] of items){const item=el('div');item.append(el('dt',label),el('dd',value));if(note)item.append(el('p',note));list.append(item);}
    parent.append(list);return list;
  }
  function metricCard(parent,label,value,note,exact,tone='') {
    const card=el('div',undefined,`prop-metric ${tone}`),metric=el('strong',value);
    if(exact!==undefined&&exact!==null)metric.title=`Saved value: ${exact}`;
    card.append(el('span',label,'prop-metric-label'),metric,el('p',note));parent.append(card);
  }
  function probabilityRows(parent,rows) {
    const list=el('div',undefined,'prop-probabilities');
    for(const [label,value,tone] of rows){
      const row=el('div',undefined,`prop-probability ${tone||''}`),heading=el('div');
      heading.append(el('span',label),el('strong',percent(value)));row.append(heading);
      if(available(value)){const meter=el('meter');meter.min=0;meter.max=1;meter.value=value;meter.setAttribute('aria-label',label);meter.setAttribute('aria-valuetext',percent(value));row.append(meter);}
      list.append(row);
    }
    parent.append(list);
  }
  function readableTable(parent,rows,columns,{caption,selected}={}) {
    const wrap=el('div',undefined,'prop-readable-scroll');wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label',caption||'Results table');
    const t=el('table',undefined,'prop-readable-table');
    const cap=el('caption',caption,'prop-visually-hidden');t.append(cap);
    const thead=el('thead'),head=el('tr'),body=el('tbody');
    for(const column of columns){const th=el('th',column.label);th.scope='col';if(column.numeric)th.className='prop-numeric';head.append(th);}
    thead.append(head);t.append(thead,body);
    for(const row of rows){
      const tr=el('tr');if(selected?.(row)){tr.className='prop-selected-row';tr.setAttribute('aria-label',`Selected size: ${row.micros} MNQ`);}
      columns.forEach((column,index)=>{
        const cell=el(index===0?'th':'td');if(index===0)cell.scope='row';if(column.numeric)cell.className='prop-numeric';
        const v=row[column.key];cell.append(column.render?column.render(v,row):el('span',column.format?column.format(v):display(v)));
        if(typeof v==='number')cell.title=`Saved value: ${v}`;
        if(column.tone&&available(v)&&v<0)cell.classList.add('prop-negative');tr.append(cell);
      });body.append(tr);
    }
    wrap.append(t);parent.append(el('p','Scroll the table sideways to see all columns.','prop-table-hint'),wrap);return t;
  }
  function explanation(parent,title,text) {
    const d=el('details',undefined,'prop-help');d.append(el('summary',title),el('p',text));parent.append(d);return d;
  }
  function renderCash(r) {
    nativeFrame(r);$('#prop-heading-title').textContent='Budgeted cash ledger';
    $('#prop-heading-note').textContent=`${r.settings.ACCOUNT_TYPE} 50K · one initially unfunded slot · ${r.settings.START_DATE} → ${r.settings.HORIZON_END} · ${r.settings.BUDGET_TIMEZONE}`;
    $('#prop-status').textContent=`Saved analysis ${r.id} · ${r.calculations.outcome}`;
    const rerun=el('a','Configure new analysis','button secondary');rerun.href=`#backtests/prop/new/${r.source.backtest.id}/from/${r.id}`;$('#prop-downloads').append(rerun);
    const c=r.calculations;
    let p=section('Trader cash within the horizon');const t=c.cash_totals;
    facts(p,[['Net cash within horizon',money(t.net_cash_within_horizon)],['Received trader payouts',money(t.received_trader_payouts)],['Paid evaluation fees',money(t.paid_evaluation_fees)],['Paid activation fees',money(t.paid_activation_fees)],['Total paid fees',money(t.total_paid_fees)],['Payout / evaluation-fee multiple',t.payout_evaluation_fee_multiple===null?'Unavailable':number(t.payout_evaluation_fee_multiple,4)+'×'],['Pending modeled trader receipts',money(t.pending_trader_receipts)],['Current month remaining allowance',money(t.remaining_allowance)],['Reserved activation allowance',money(t.reserved_allowance)],['Pending passed-account activation fees',money(t.pending_activation_obligations)],['Potential evaluation activation fees',money(t.potential_evaluation_activation)]]);
    p.append(el('p','Net cash = received trader payouts − paid evaluation fees − paid activation fees. Payout/evaluation-fee multiple divides aggregate received payouts by aggregate paid evaluation fees; zero paid evaluation fees is unavailable. Pending receipts and reservations are shown separately.'));
    p=section('Monthly spending and expiring allowance');table(p,c.monthly_ledger);
    p=section('Dated cash and acquisition ledger');
    for(const [name,label] of [['cash_ledger.csv','Download cash ledger (CSV)'],['monthly_ledger.csv','Download monthly ledger (CSV)'],['cash_ledger.json','Download cash ledger (JSON)'],['monthly_ledger.json','Download monthly ledger (JSON)']]){const a=el('a',label,'button secondary');a.href=`/api/prop-analyses/${r.id}/files/${name}`;p.append(a);}
    const d=el('details');d.append(el('summary',`Inspect ${c.cash_ledger.length} ledger rows`));p.append(d);table(d,c.cash_ledger,['timestamp_budget','account','event','paid_fee','trader_receipt','cash_delta','reservation_delta','paid_this_month','remaining_allowance','reserved_allowance','reason']);
    p=section('Accounts and pending obligations');table(p,c.accounts,['account','purchased_at','passed_on','eligible_at','activation_deadline','activated_at','funded_start','outcome','closed_at']);table(p,c.pending_receipts);details(p,'All modeled payout requests, deductions and receipts',c.payout_settlements);
    p=section('Fixed phase sources and trading trace');
    for(const [phase,source] of Object.entries(r.source.phase_sources)){const a=el('a',`${phase}: ${source.backtest.run_metadata.strategy.id} · ${source.backtest.id}`);a.href=`#backtests/report/${source.backtest.id}`;p.append(a);details(p,phase+' saved parameters, identity, risk and costs',source);}
    details(p,'Phase metrics',c.phase_metrics);details(p,'Dated trading transitions',c.trace);
    p=section('Saved assumptions and downloads');for(const note of c.assumptions)p.append(el('p',note));details(p,'Budget boundaries and policy',c.budget_contract);details(p,'Firm trading rules',c.rules);details(p,'Settings and model identity',{settings:r.settings,model:r.model_version,implementation:r.implementation_sha256});
    for(const name of Object.keys(r.files).sort()){const a=el('a',name+' ↓','prop-file-link');a.href=`/api/prop-analyses/${r.id}/files/${name}`;p.append(a,el('br'));}window.scrollTo(0,0);
  }
  function renderPhases(r) {
    nativeFrame(r);$('#prop-heading-title').textContent='Dated phase lifecycle';
    $('#prop-heading-note').textContent=`${r.settings.ACCOUNT_TYPE} 50K · fixed evaluation and funded sources`;
    $('#prop-status').textContent=`Saved analysis ${r.id} · ${r.calculations.outcome}`;
    const rerun=el('a','Configure budgeted analysis','button secondary');rerun.href=`#backtests/prop/new/${r.source.backtest.id}/from/${r.id}`;$('#prop-downloads').append(rerun);
    const c=r.calculations;
    const outcomes={passed:'Passed',funded_open:'Funded account open at end of data',funded_payout_limit:'Funded payout limit reached',account_breach:'Account breached',evaluation_expired:'Evaluation expired',inactivity_expired:'Closed for inactivity',evaluation_unresolved:'Evaluation unresolved at end of data',activation_pending:'Activation pending at end of data',not_started:'Not started'};
    [...$('#prop-downloads').children].slice(0,3).forEach((a,i)=>a.textContent=['Report data (JSON) ↓','Evaluation trades (CSV) ↓','All results (ZIP) ↓'][i]);
    let p=section('Evaluation → activation → funded trading');
    p.append(el('p',`Observed common window ${c.source_checks.first_session} → ${c.source_checks.last_session}. ${outcomes[c.outcome]||c.outcome}. One evaluation and its subsequent funded account.`));
    facts(p,[['Evaluation fixed size',`${r.settings.EVALUATION_MICROS} MNQ`],['Funded fixed target',`${r.settings.FUNDED_MICROS} MNQ`],['Activation eligible session',c.activation.eligible_session||'Not reached'],['Funded starts',c.activation.funded_start_session||'Not reached']]);
    for(const [phase,m] of Object.entries(c.phase_metrics)){
      p=section(phase==='evaluation'?'Evaluation phase metrics':'Funded phase metrics');
      facts(p,[['Outcome',outcomes[m.outcome]||m.outcome],['Sessions',number(m.sessions)],['Trades used',number(m.trades_consumed)],['Daily stops',number(m.daily_stops)],['Account breaches',number(m.account_breaches)],
        ...(phase==='evaluation'?[['Passed on',m.pass_date||'Not reached']]:[['Started on',m.start_date||'Not reached'],['Modeled trader payouts',money(m.trader_payouts)],['Gross account withdrawals',money(m.gross_withdrawals)]])]);
      const source=r.source.phase_sources[phase],link=el('a',`${source.backtest.run_metadata.strategy.id} · source backtest ${source.backtest.id}`);link.href=`#backtests/report/${source.backtest.id}`;p.append(link);
      details(p,'Saved strategy, parameters and source checks',source);
    }
    p=section('Dated transition trace');
    for(const [name,label] of [['transition_trace.csv','Download transition trace (CSV)'],['transition_trace.json','Download transition trace (JSON)']]){const a=el('a',label,'button secondary');a.href=`/api/prop-analyses/${r.id}/files/${name}`;p.append(a);}
    const trace=el('details');trace.append(el('summary',`Inspect ${c.trace.length} dated observations`));p.append(trace);table(trace,c.trace,['date','phase','event','source_id','target_micros','effective_micros','trades_consumed','first_limit_hit','equity','trader_payout']);
    p=section('Model assumptions and downloads');for(const note of c.assumptions)p.append(el('p',note));
    details(p,'Common windows and calendar checks',c.source_checks);details(p,'Account rules',c.rules);details(p,'Settings and version',{settings:r.settings,model:r.model_version,implementation:r.implementation_sha256});
    for(const name of Object.keys(r.files).sort()){const a=el('a',name+' ↓','prop-file-link');a.href=`/api/prop-analyses/${r.id}/files/${name}`;p.append(a,el('br'));}
    window.scrollTo(0,0);
  }
  function renderNative(r) {
    const lucid=r.settings.ACCOUNT_TYPE==='LucidFlex',payoutLimit=lucid?5:6;
    nativeFrame(r);
    $('#prop-heading-title').textContent='Funded simulation';document.title='Funded simulation · AlphaQuest';
    $('#prop-heading-note').textContent=(lucid?'LucidFlex 50K':'Apex 50K EOD')+' · Legacy business-level joint sizing · AlphaQuest local model';
    const created=new Date(r.created_at_utc);
    $('#prop-status').textContent=`Saved ${Number.isNaN(created.getTime())?r.created_at_utc:created.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})}`;
    const downloadNames=['Report data (JSON)','Source trades (CSV)','Download all results (ZIP)'];
    [...$('#prop-downloads').children].forEach((link,i)=>{link.textContent=downloadNames[i];if(i===2)link.className='button primary';});
    const rerun=el('a','Configure new analysis','button secondary');rerun.href=`#backtests/prop/new/${r.source.backtest.id}/from/${r.id}`;$('#prop-downloads').append(rerun);
    const root=$('#prop-report-content'),c=r.calculations,e=c.evaluation,f=c.funded,s=f?.selected,source=r.source;
    const external=source.backtest.run_metadata.source?.kind==='external_trade_export';
    root.className='prop-insight-report';
    const context=el('div',undefined,'prop-report-context');
    const sourceLink=el('a',`Strategy: ${strategyDisplayName(source.backtest.run_metadata.strategy.id, source.backtest.run_metadata.strategy.id.replaceAll('_',' '))}`);sourceLink.href=`#backtests/report/${source.backtest.id}`;context.append(sourceLink);
    context.append(el('span',`${number(source.reconciliation.source_count)} source trades`),el('span',`Holdout: ${dateRange(c.samples.validation)}`),el('span',`${number(e.simulations)} evaluation paths`));root.append(context);
    if(source.backtest.run_metadata.source?.kind==='external_trade_export'||source.excursion_input.native_ohlc_count){root.append(el('p',source.excursion_provenance,'prop-assumption-note'));}else if(source.excursion_input.measured_mae_count<source.reconciliation.source_count){root.append(el('p',`Excursion coverage: ${number(source.excursion_input.measured_mae_count)} of ${number(source.reconciliation.source_count)} trades have measured MAE. Remaining trades use a close-only fallback, which may understate intratrade risk.`,'prop-assumption-note'));}
    if(!['alphaquest-apex50k-eod-v6-acquisition-bounds','alphaquest-lucidflex50k-eod-v4-acquisition-bounds'].includes(r.model_version))root.append(el('p',`Saved earlier model: ${r.model_version}. Its results are preserved. Use Configure new analysis to copy its account settings and calculate with the current model.`, 'prop-assumption-note'));
    if(lucid){root.append(el('p',`LucidFlex standard 40% evaluation consistency; funded payouts are trader receipts after the 90/10 split. Evaluation has no provider deadline; this report uses a ${number(e.horizon_weekdays||2000)}-session computational limit per attempt.${e.initial_horizon_weekdays<e.horizon_weekdays?` Open paths continue beyond ${number(e.initial_horizon_weekdays)} sessions with their existing account and sampling state.`:''} The sim-funded model stops after five payouts and excludes discretionary early live transitions.`,'prop-assumption-note'));if(r.settings.DAILY_LOSS_LIMIT==='on')root.append(el('p','DLL-on models a fixed $1,200 daily stop in both phases. Holding this amount fixed above the trail is an assumption: the official Flex help pages do not specify that adjustment. See Source & model.','prop-assumption-note'));}
    const commission=source.commission_simulation;
    if(commission)root.append(el('p',commission.applied?`${commission.broker} · MNQ commission $${commission.per_side} per contract per side ($${commission.round_turn} round turn), applied to evaluation and funded trades. Source commission replaced once; source slippage retained. Risk uses conservative commission-adjusted bounds.`:commission.explanation,'prop-assumption-note'));
    if(f&&e.pass_rate===0)root.append(el('p','No holdout evaluation passed. Funded outcomes are conditional on starting with a funded account; training-selected size and replay economics remain frozen.','prop-assumption-note'));
    const nav=el('div',undefined,'prop-report-tabs');nav.setAttribute('role','tablist');nav.setAttribute('aria-label','Simulation report views');
    root.append(nav);
    const views={},buttons={},definitions=[['overview','Overview'],['evaluation','Evaluation'],...(f||c.joint_sizing?[['sizing','Sizing']]:[]),...(f?[['history','Historical replay']]:[]),['model','Source & model']];
    function selectView(key,moveFocus=false){
      for(const [name] of definitions){const active=name===key;views[name].hidden=!active;buttons[name].setAttribute('aria-selected',String(active));buttons[name].tabIndex=active?0:-1;}
      if(moveFocus){buttons[key].focus({preventScroll:true});root.scrollIntoView({block:'start'});buttons[key].scrollIntoView({block:'nearest',inline:'nearest'});}
    }
    for(const [key,label] of definitions){
      const button=el('button',label);button.type='button';button.id=`prop-tab-${key}`;button.setAttribute('role','tab');button.setAttribute('aria-controls',`prop-view-${key}`);
      const panel=el('div',undefined,'prop-report-view');panel.id=`prop-view-${key}`;panel.setAttribute('role','tabpanel');panel.setAttribute('aria-labelledby',button.id);panel.tabIndex=0;
      buttons[key]=button;views[key]=panel;nav.append(button);root.append(panel);
      button.addEventListener('click',()=>selectView(key,true));
      button.addEventListener('keydown',event=>{
        const keys=definitions.map(d=>d[0]),index=keys.indexOf(key);let next;
        if(event.key==='ArrowRight')next=(index+1)%keys.length;if(event.key==='ArrowLeft')next=(index+keys.length-1)%keys.length;
        if(event.key==='Home')next=0;if(event.key==='End')next=keys.length-1;
        if(next!==undefined){event.preventDefault();selectView(keys[next],true);}
      });
    }
    function viewButton(parent,label,key){const b=el('button',label,'button secondary');b.type='button';b.addEventListener('click',()=>selectView(key,true));parent.append(b);}
    const fileBase=`/api/prop-analyses/${r.id}/files/`;
    function fileLink(parent,path,label){if(!r.files[path])return;const a=el('a',label,'prop-file-link');a.href=fileBase+path.split('/').map(encodeURIComponent).join('/');a.title=path;parent.append(a);}

    // The overview deliberately keeps one funded account separate from slot history.
    if(f){
      let p=reportBlock(views.overview,'What happens to one funded account?',`${s.micros} MNQ · ${number(s.sims)} simulated accounts on holdout days. Payouts are before evaluation and activation costs.`);
      const kpis=el('div',undefined,'prop-metric-grid');p.append(kpis);
      metricCard(kpis,'Average lifetime payout',money(s['E[payout]']),'Average across every funded account, including those paid $0.',s['E[payout]']);
      metricCard(kpis,'Median lifetime payout',money(s['median life']),'The middle account in the simulated outcomes.',s['median life']);
      metricCard(kpis,'Receives a payout',percent(s['P(>=1 payout)']),'At least one payout over the account’s lifetime.',s['P(>=1 payout)']);
      metricCard(kpis,'Fails the drawdown limit',percent(s.blown),'May have received payouts before the account failed.',s.blown,'prop-risk-metric');
      const takeaway=el('div',undefined,'prop-takeaway');
      if(f.outcomes.never_paid>=.5){takeaway.append(el('strong','Most accounts receive no payout.'),el('p',`${percent(f.outcomes.never_paid)} finish without a payout. Read the ${money(s['E[payout]'])} average alongside the ${money(s['median life'])} median.`));}
      else{takeaway.append(el('strong','The average and the typical account can differ.'),el('p',`${percent(f.outcomes.never_paid)} receive no payout. The lifetime average is ${money(s['E[payout]'])}; the median is ${money(s['median life'])}.`));}
      p.insertBefore(takeaway,kpis);
      const split=el('div',undefined,'prop-two-column');views.overview.append(split);
      p=reportBlock(split,'How far do accounts get?','These three payout outcomes are mutually exclusive.');
      probabilityRows(p,[['No payouts',f.outcomes.never_paid,'prop-neutral'],[`1–${payoutLimit-1} payouts`,f.outcomes.paid_partial,''],[`All ${payoutLimit} payouts`,f.outcomes.paid_all,'prop-complete']]);
      p.append(el('p','Drawdown failure is a separate measure: an account can be paid and later fail. Do not add the failure rate to these payout outcomes.','prop-explainer'));
      p=reportBlock(split,'When is the first payout?','Among accounts that receive at least one payout.');
      facts(p,[['Median',days(s['T1 median'])],['75th percentile',days(s['T1 p75'])],['90th percentile',days(s['T1 p90'])]]);
      p.append(el('p','Trading days include zero-trade weekdays; they are not calendar days.','prop-explainer'));
      p=reportBlock(views.overview,'First year and account lifetime',lucid?'Trader receipts after the 90/10 split; before acquisition fees. Sim-funded stage only.':'Gross payouts per funded account, not the net profit of a slot portfolio.');
      readableTable(p,[{horizon:'First year · 261 trading days',average:s['E[P] 12m'],median:s['median 12m'],chance:s['P(>=1) 12m']},{horizon:`Lifetime · up to ${number(s.horizon_weekdays||2000)} trading days`,average:s['E[payout]'],median:s['median life'],chance:s['P(>=1 payout)']}],[{key:'horizon',label:'Horizon'},{key:'average',label:'Average payout',format:money,numeric:true},{key:'median',label:'Median payout',format:money,numeric:true},{key:'chance',label:'Receives a payout',format:percent,numeric:true}],{caption:'First-year and lifetime payout comparison'});
      if(s.censored_paths)p.append(el('p',`${number(s.censored_paths)} holdout accounts remain open at the computational limit. Receipts and lifetime days are observed through that limit; a complete holdout annualized rate is unavailable.`, 'prop-assumption-note'));
      explanation(p,'Why can the payout chances differ slightly?','First-year and lifetime outcomes come from independent simulation runs. Each is an estimate from its own random draws; the first-year chance can be slightly higher or lower.');
      p=reportBlock(views.overview,'Getting to this funded account','Evaluation costs and timing are shown separately from funded payouts.');
      facts(p,[['Evaluation size',`${e.selected_micros} MNQ`],['Funded size',`${s.micros} MNQ`],['Average acquisition cost',money(e.cost_per_funded),'Repeated evaluation fees plus one activation fee.']],'prop-facts-inline');
      const actions=el('div',undefined,'prop-inline-actions');p.append(actions);viewButton(actions,'Inspect evaluation & costs','evaluation');viewButton(actions,`Why ${s.micros} MNQ? Compare sizes`,'sizing');
    }else{
      const p=reportBlock(views.overview,'Funded outcomes are unavailable',c.unavailable||'The saved analysis does not contain funded-account results.');
      p.classList.add('prop-unavailable');
      const censored=c.unavailable?.includes('funding chain is censored');
      const earlierLimit=censored&&(e.horizon_weekdays||2000)<20000;
      p.append(el('p',c.joint_sizing?.reason|| (censored?'An evaluation path remained open at this report’s computational limit. Funding time was not estimated from only the completed paths.'+(earlierLimit?' Configure a new analysis to use the current model; the source backtest does not need to run again.':' The extended computational limit was reached; acquisition timing and funded sizing remain unavailable.'):'Training acquisition economics could not be calibrated. No acquisition time or funded payout is substituted.')));
      if(earlierLimit){const retry=el('a','Configure new analysis','button primary');retry.href=rerun.href;p.append(retry);}
      facts(p,[['Evaluation pass rate',percent(e.pass_rate)],['Evaluation size',`${e.selected_micros} MNQ`],['Source net P&L',money(source.reconciliation.source_totals.net_pnl)]]);
      viewButton(p,'Inspect evaluation outcomes','evaluation');
    }

    let p=reportBlock(views.evaluation,'Can the strategy reach funded status?',`${e.selected_micros} MNQ${c.joint_sizing?.status==='unavailable'?' · diagnostic size; joint selection unavailable':''} · ${number(e.simulations)} evaluation paths · holdout ${dateRange(c.samples.validation)}.`);
    const evalCards=el('div',undefined,'prop-metric-grid prop-three-metrics');p.append(evalCards);
    metricCard(evalCards,'Passes evaluation',percent(e.pass_rate),`${number(e.passed)} of ${number(e.simulations)} paths.`,e.pass_rate);
    metricCard(evalCards,'Average cost to get funded',money(e.cost_per_funded),'Across repeated evaluations, including activation.',e.cost_per_funded);
    metricCard(evalCards,'Average time to get funded',days(e.days_to_funded),lucid?'All evaluation attempts; no extra activation weekday.':'All evaluation attempts plus one activation weekday.',e.days_to_funded);
    probabilityRows(p,[['Pass',e.pass_rate,''],['Fails drawdown',e.fail_drawdown,'prop-risk'],[lucid?`Still open at ${number(e.horizon_weekdays||2000)} sessions`: 'Deadline reached',e.timeout,'prop-neutral'],...(lucid?[['Inactive',e.inactivity,'prop-neutral']]:[])]);
    if(lucid&&e.continued_paths!==undefined)facts(p,[['Paths continued beyond '+number(e.initial_horizon_weekdays)+' sessions',number(e.continued_paths)],['Longest evaluation attempt',days(e.longest_attempt_weekdays)],['Computational limit per attempt',days(e.horizon_weekdays)]]);
    p.append(el('p',`95% simulation interval for the pass rate: ${e.pass_rate_ci.map(percent).join(' – ')}. This describes sampling uncertainty within the model.`, 'prop-explainer'));
    p=reportBlock(views.evaluation,'Acquisition cost and timing','The pass-rate estimate determines the expected number of paid evaluations.');
    facts(p,[['One evaluation',money(r.settings.EVAL_PRICE)],['Activation fee',money(r.settings.ACTIVATION_FEE)],['Evaluations per funded account',number(e.evaluations_per_funded,2)],['Median time to funded',days(e.days_to_funded_median)],['Median time to pass',days(e.median_days_to_pass),'Among successful evaluation attempts.']]);
    explanation(p,'How is acquisition cost calculated?',available(e.cost_per_funded)?`${money(r.settings.EVAL_PRICE)} evaluation fee ÷ ${percent(e.pass_rate)} pass rate + ${money(r.settings.ACTIVATION_FEE)} activation fee = approximately ${money(e.cost_per_funded)}. Calculations use the unrounded saved pass rate.`:'No evaluation passed, so a finite acquisition cost and replacement time are unavailable.');
    const evalDetails=el('details',undefined,'prop-help');evalDetails.append(el('summary','Evaluation sizes tried on training days'));p.append(evalDetails);
    readableTable(evalDetails,c.evaluation_sweep,[{key:'micros',label:'Size',format:v=>`${v} MNQ`},{key:'passed',label:'Passed paths',format:number,numeric:true},{key:'simulations',label:'Paths simulated',format:number,numeric:true}],{caption:'Training evaluation size sweep',selected:row=>row.micros===e.selected_micros});
    details(p,'Full-precision evaluation metrics',e);
    if(c.training_economics){
      const t=c.training_economics;p=reportBlock(views.evaluation,'Training calibration used for selection','Estimated before holdout testing; the holdout figures above do not choose or rescore the funded size.');
      facts(p,[['Training evaluation size',`${t.evaluation_micros} MNQ`],['Training pass rate',percent(t.pass_rate)],['Training acquisition cost',money(t.cost_per_funded)],['Training replacement time',days(t.replacement_days)]]);
      if(t.funding_chain_diagnostics)facts(p,[['Funding chains continued beyond '+number(t.funding_chain_diagnostics.initial_horizon_weekdays)+' sessions',number(t.funding_chain_diagnostics.continued_paths)],['Longest funding-chain attempt',days(t.funding_chain_diagnostics.longest_attempt_weekdays)]]);
      if(t.reason)p.append(el('p',t.reason,'prop-assumption-note'));
      details(p,'Training calibration and sample identity',t);fileLink(p,'training_economics.json','Download training calibration (JSON)');
    }
    if(c.joint_sizing){
      const j=c.joint_sizing,chosen=j.selected;
      p=reportBlock(views.sizing,'Evaluation and funded sizes chosen together','Maximizes long-run annualized net per slot on training days. This is not cash during the first 261 days starting unfunded.');
      p.id='prop-joint-sizing';
      if(chosen){
        facts(p,[['Evaluation size',`${chosen.evaluation_micros} MNQ`],['Funded size',`${chosen.funded_micros} MNQ`],['Training annualized net / slot',money(chosen.slot_year)],['Monte Carlo standard error',money(chosen.slot_year_se)],['Pairs compared',number(j.pairs.length)],['Statistically close pairs',number(j.overlapping_pairs)]]);
        if(j.nonpositive)p.append(el('p','The best qualified estimate is nonpositive. No positive annualized net is estimated for these candidates.','prop-assumption-note'));
        if(j.validation)facts(p,[['Holdout annualized net / slot',money(j.validation.slot_year),'Validation of the frozen pair; never used to choose sizes.']]);
      }else p.append(el('p',j.reason,'prop-assumption-note'));
      p.append(el('p','261 × (expected funded trader receipts − expected acquisition cost) ÷ (expected funded lifetime + expected acquisition weekdays). Evaluation fees and failed-attempt time enter every pair. All candidates use the same saved account rules, costs and source sample.'));
      p.append(el('p',j.uncertainty,'prop-explainer'));
      if(j.excluded_acquisition_candidates?.length){
        const block=reportBlock(p,'Uncompetitive evaluation sizes excluded','Unknown acquisition times remain unknown. These candidates cannot beat the complete pair even under their optimistic acquisition bounds.');block.id='prop-acquisition-exclusions';
        readableTable(block,j.excluded_acquisition_candidates,[{key:'evaluation_micros',label:'Eval MNQ'},{key:'passed',label:'Refined passes',format:number,numeric:true},{key:'simulations',label:'Paths',format:number,numeric:true},{key:'pass_probability_upper',label:'Optimistic pass probability',format:percent,numeric:true},{key:'acquisition_cost_lower_bound',label:'Minimum acquisition cost',format:money,numeric:true},{key:'payout_cap',label:'Maximum funded receipts',format:money,numeric:true},{key:'upper_bound',label:'Annualized upper bound / slot',format:money,numeric:true}],{caption:'Acquisition candidates excluded by optimistic bounds'});
        block.append(el('p','Probability bounds use exact one-sided binomial limits with 95% family coverage across evaluation sizes, conditional on the sampled model. All censored evaluation paths count as possible passes. These bounds do not certify future performance.','prop-explainer'));
      }
      if(j.blocking_acquisition_candidates?.length)details(p,'Acquisition candidates that still prevent selection',j.blocking_acquisition_candidates);
      p.append(el('p','A size that cannot produce a qualifying payout day is bounded analytically at zero possible receipts. Its lifetime is unknown and no Monte Carlo paths are claimed; the provenance download records the bound and actual simulation counts.','prop-explainer'));
      const control=el('label','Evaluation size to inspect'),filter=el('select');filter.id='prop-joint-eval-filter';
      for(const size of j.evaluation_range){const option=el('option',`${size} MNQ`);option.value=String(size);filter.append(option);}
      filter.value=String(chosen?.evaluation_micros||e.selected_micros);control.append(filter);p.append(control);
      const target=el('div');target.id='prop-joint-pairs';p.append(target);
      function drawPairs(){
        target.replaceChildren();
        const rows=j.pairs.filter(row=>row.evaluation_micros===Number(filter.value)).sort((a,b)=>(b.slot_year??-Infinity)-(a.slot_year??-Infinity));
        readableTable(target,rows,[{key:'evaluation_micros',label:'Eval MNQ'},{key:'funded_micros',label:'Funded MNQ'},{key:'pass_rate',label:'Eval pass',format:percent,numeric:true},{key:'acquisition_cost',label:'Acquisition cost',format:money,numeric:true},{key:'acquisition_days',label:'Acquisition days',format:v=>number(v,2),numeric:true},{key:'expected_receipts',label:'Funded receipts',format:money,numeric:true},{key:'funded_days',label:'Funded days',format:v=>number(v,2),numeric:true},{key:'slot_year',label:'Annualized net / slot',format:money,numeric:true},{key:'slot_year_se',label:'MC standard error',format:money,numeric:true},{key:'upper_bound',label:'Optimistic upper / slot',format:money,numeric:true},{key:'status',label:'Estimate'}],{caption:'Training evaluation/funded pair comparison',selected:row=>chosen&&row.evaluation_micros===chosen.evaluation_micros&&row.funded_micros===chosen.funded_micros});
      }
      filter.addEventListener('change',drawPairs);drawPairs();
      fileLink(p,'joint_sizing.csv','Download all evaluation/funded pairs (CSV)');fileLink(p,'joint_sizing.json','Download joint sizing and provenance (JSON)');
      details(p,'Selection stages, censoring bounds, seeds and tie-break',j);
    }

    if(f){
      p=reportBlock(views.sizing,`Why was ${s.micros} MNQ selected?`,'The highest estimated annual net per slot on training days selects the funded size. It is then tested on separate holdout days.');
      facts(p,[['Chosen funded size',`${s.micros} MNQ`],['Training window',dateRange(c.samples.train)],['Screening paths per size',number(c.joint_sizing?.screen_simulations||f.sweep[0]?.sims)],...(c.joint_sizing?[['Refined training paths',number(c.joint_sizing.refinement_simulations)]]:[])],'prop-facts-inline');
      if(f.search_range){const g=f.search_range;p.append(el('p',`Tried every size from ${g.min_micros} to ${g.max_micros} MNQ in increments of ${g.step}. Funded scaling limits actual orders to 20, 30 or 40 MNQ from the prior closing balance. ${g.selected_at_limit ? 'The selected size is at the search limit; no size above the permitted or user cap was tested.' : ''}`,'prop-assumption-note'));}
      const assumptions=f.selection_economics;
      if(assumptions?.method==='training_simulation'){
        facts(p,[['Training evaluation pass rate',percent(assumptions.pass_rate)],['Training acquisition cost',money(assumptions.cost_per_funded)],['Training replacement time',days(assumptions.replacement_days)]],'prop-facts-inline');
        p.append(el('p',`Funded sizing uses training-derived acquisition economics at ${assumptions.evaluation_micros} MNQ: ${percent(assumptions.pass_rate)} evaluation pass rate, ${number(assumptions.replacement_days,2)} replacement trading days including activation, and ${money(assumptions.cost_per_funded)} per funded account. Frozen before holdout testing; Evaluation shows separate holdout estimates.`, 'prop-assumption-note'));
        details(p,'Inspect training calibration, samples and seeds',assumptions);
      }else if(assumptions)p.append(el('p',`Training selection assumes a ${percent(assumptions.pass_rate)} evaluation pass rate and ${number(assumptions.replacement_days)} replacement trading days. Acquisition figures in Evaluation use the holdout evaluation simulation.`, 'prop-assumption-note'));
      const control=el('div',undefined,'prop-table-control'),label=el('label','Sort sizes by'),sort=el('select');sort.id='prop-sweep-sort';label.htmlFor=sort.id;
      for(const [value,text] of [['slot_year','Annual net per slot · highest first'],['micros','Size · smallest first'],['E[payout]','Average lifetime payout · highest first'],['blown','Drawdown failure · lowest first']]){const option=el('option',text);option.value=value;sort.append(option);}
      control.append(label,sort);p.append(control);const target=el('div');p.append(target);
      function drawSweep(){
        const rows=[...f.sweep].sort((a,b)=>['micros','blown'].includes(sort.value)?a[sort.value]-b[sort.value]:b[sort.value]-a[sort.value]);target.replaceChildren();
        readableTable(target,rows,[{key:'micros',label:'Size',render:(v)=>{const cell=el('span',`${v} MNQ`);if(v===s.micros)cell.append(el('span','Selected','prop-selected-badge'));return cell;}},{key:'slot_year',label:'Annual net / slot',format:money,numeric:true,tone:true},{key:'E[payout]',label:'Avg. lifetime payout',format:money,numeric:true},{key:'P(>=1 payout)',label:'Any payout',format:percent,numeric:true},{key:'blown',label:'Drawdown failure',format:percent,numeric:true},{key:'days alive',label:'Avg. lifetime · days',format:v=>number(v,1),numeric:true}],{caption:'Training funded size comparison',selected:row=>row.micros===s.micros});
      }
      sort.addEventListener('change',drawSweep);drawSweep();
      p.append(el('p',assumptions?.method==='training_simulation'?'All rows use training-derived acquisition cost and replacement time. Annual net / slot is an annualized renewal estimate, not the lifetime payout of one account.':'All rows are training estimates. “Annual net / slot” includes the fixed acquisition assumptions and replacement delay; it is not the lifetime payout of one account.','prop-explainer'));
      fileLink(p,'funded_sizing.csv','Download all sizing metrics (CSV)');
      details(p,'All training metrics at full precision',f.sweep);
      details(p,`Full-precision holdout metrics at ${s.micros} MNQ`,s);

      p=reportBlock(views.history,'What did the slots earn in the observed history?',`${r.settings.SLOTS} slots taking the same trades · full history ${dateRange(c.samples.data)} · not an annual forecast.`);
      if(c.history.acquisition_economics?.source==='training')p.append(el('p','Historical acquisition costs and replacement delays use the frozen training calibration. Evaluation holdout estimates are reserved for validation.','prop-assumption-note'));
      const totals=c.history.totals,historyCards=el('div',undefined,'prop-metric-grid prop-three-metrics');p.append(historyCards);
      metricCard(historyCards,'Historical net',money(totals.net,0),'Total payouts minus acquisition costs, over the full history.',totals.net);
      metricCard(historyCards,'Total payouts',money(totals.payouts,0),'Across all historical slots.',totals.payouts);
      metricCard(historyCards,'Acquisition costs',money(totals.costs,0),`${number(totals.new_funded_accounts)} funded account starts across all slots.`,totals.costs);
      p.append(el('p','All slots share one strategy’s trade path; multiplying the slot count does not diversify it. Training years also supplied the sizing choice.','prop-assumption-note'));
      readableTable(p,c.history.years,[{key:'year',label:'Year'},{key:'out_of_sample_share',label:'Holdout share',format:percent,numeric:true},{key:'payouts',label:'Payouts',format:v=>money(v,0),numeric:true},{key:'costs',label:'Acquisition costs',format:v=>money(v,0),numeric:true},{key:'net',label:'Net',format:v=>money(v,0),numeric:true,tone:true},{key:'new_funded_accounts',label:'Funded starts',format:number,numeric:true}],{caption:'Historical cash by year for all slots'});
      p.append(el('p','A 0% holdout share means the year is entirely in the training sample. Partial first/last years are shown in the data window above. Quarterly rounding is applied before annual cash totals are added.','prop-explainer'));
      fileLink(p,'slots_year_by_year.csv','Download yearly cash (CSV)');fileLink(p,'slots_by_quarter.csv','Inspect quarter-by-quarter cash (CSV)');
      p=reportBlock(views.history,'Follow each historical account','A single slot’s chronological account trace. The cash totals above scale that shared trace to all slots.');
      const trace=el('details',undefined,'prop-help');trace.append(el('summary',`Inspect ${number(c.history.accounts.length)} ${c.history.accounts.length===1?'account lifecycle':'account lifecycles'} and payout dates`));p.append(trace);
      const outcome={blown:'Drawdown failure',inactive:'Closed for inactivity',paid_all:'All 6 payouts paid',open:'Open at end of data'};
      readableTable(trace,c.history.accounts,[{key:'account',label:'Account'},{key:'start',label:'Funded on'},{key:'end',label:'Ended on'},{key:'outcome',label:'Outcome',format:v=>outcome[v]||v},{key:'payouts',label:'Payouts',format:number,numeric:true},{key:'payout_days',label:'Payout dates',format:v=>v.length?v.join(', '):'No payouts'}],{caption:'Historical account lifecycles'});
      fileLink(p,'slot_accounts.csv','Download the account trace (CSV)');
    }

    p=reportBlock(views.model,'Source and sample checks','The backtest supplies trade identity, quantities, UTC fills and net costs.');
    const riskFacts=external?[['Observed ordered marks',`${number(source.excursion_input.ordered_mark_count)} events`],['Trades with ordered risk',`${number(source.excursion_input.matched_trades)} trades`]]:[['Measured MAE',`${number(source.excursion_input.measured_mae_count)} trades`],['Held OHLC risk',`${number(source.excursion_input.native_ohlc_count||0)} trades`]];
    facts(p,[['Source trades',number(source.reconciliation.source_count)],['Source net P&L',money(source.reconciliation.source_totals.net_pnl)],...riskFacts,['Training',`${dateRange(c.samples.train)} · ${number(c.samples.weekdays[0])} weekdays`],['Holdout',`${dateRange(c.samples.validation)} · ${number(c.samples.weekdays[1])} weekdays`]]);
    p.append(el('p',source.excursion_provenance,'prop-assumption-note'));
    explanation(p,'How are training, holdout and session days used?','Sizes are selected on the training sample; reported account simulations use the holdout sample. Entries are grouped by Chicago session date, with zero-trade weekdays retained. The historical replay includes both samples and is labelled separately.');
    details(p,'Source identity and exact cost reconciliation',source);
    p=reportBlock(views.model,'Read the model correctly','Saved statistics describe this versioned analytical model.');
    explanation(p,'Average payout, median payout and acquisition cost','The average includes all simulated funded accounts. The median describes the middle account; a $0 median means at least half receive $0. Payouts do not subtract evaluation and activation fees. Acquisition cost is shown separately, while historical net subtracts it.');
    explanation(p,'Drawdown failures can also receive payouts','Payout outcomes partition accounts by how many payouts they received. Drawdown failure describes how an account closed. An account can belong to a paid group and later fail its drawdown limit.');
    explanation(p,'Simulation and historical replay answer different questions','Simulation resamples historical days to estimate account outcomes. Historical replay follows the one observed sequence of trades. Slots share that sequence, and training years influenced the size choice.');
    explanation(p,'Model limits and missing excursions',external?'The model replays supplied ordered marks and treats every adverse observation as a jump. Observation completeness, calendar coverage and size invariance remain exporter declarations; missing ticks and executable fills are not verified. Unsupported risk and cross-session trades reject. Payouts, costs and delays are model estimates.':'Measured adverse excursions do not reveal the exact intratrade price path. New native reports use conservative held-OHLC bounds and observed opening/cost jumps; target-exit ordering can be ambiguous. Cross-session native inputs reject. Legacy sources without capture use a disclosed close-only fallback that may understate risk. The model supports one strategy with nonoverlapping positions; payouts, costs and delays are model estimates.');
    if(lucid&&c.provider_contract){
      p.append(el('h3','LucidFlex rules checked '+c.provider_contract.checked_on));
      p.append(el('p',c.provider_contract.documentation_conflict),el('p',c.provider_contract.daily_loss_assumption),el('p',c.provider_contract.source_hours),el('p',c.provider_contract.timing),el('p',c.provider_contract.horizon),el('p',c.provider_contract.renewal));
      for(const [name,url] of Object.entries(c.provider_contract.sources)){const a=el('a',name.replaceAll('_',' ')+' · official rules');a.href=url;a.target='_blank';a.rel='noopener';p.append(a,el('br'));}
      details(p,'Dated provider contract and model limits',c.provider_contract);fileLink(p,'provider_rules.json','Download LucidFlex rule snapshot (JSON)');
    }
    if(commission){
      p.append(el('h3','Trading commission reconciliation'));
      if(commission.applied)facts(p,[['Broker',commission.broker],['Source instrument',commission.source_instrument],['Simulated instrument',commission.simulated_instrument],['Commission per side',money(commission.per_side)],['Commission round turn',money(commission.round_turn)]]);
      p.append(el('p',commission.applied?commission.formula:commission.explanation));
      if(commission.applied)p.append(el('p',commission.risk_policy));
      details(p,'Commission settings, provenance and normalized totals',commission);
      fileLink(p,'commission_reconciliation.json','Download commission reconciliation (JSON)');
    }
    details(p,'Account rules',c.rules);details(p,'Resolved settings',r.settings);details(p,'Random streams and samples',{samples:c.samples,seeds:c.seeds});
    details(p,'Report identity and reproducibility',{id:r.id,created_at_utc:r.created_at_utc,model:r.model_version,application_commit:r.application_commit,implementation:r.implementation_sha256,runtime:r.runtime});
    p=reportBlock(views.model,'Downloads and full precision','Display values are rounded. The original saved values remain in the report data and exports.');
    const names={'calculations.json':'All calculated metrics (JSON)','joint_sizing.json':'Joint sizing and provenance (JSON)','joint_sizing.csv':'Evaluation/funded pair comparison (CSV)','commission_reconciliation.json':'Trading commission reconciliation (JSON)','training_economics.json':'Training acquisition calibration (JSON)','evaluation_sizing.csv':'Evaluation size sweep (CSV)','funded_sizing.csv':'Funded size sweep (CSV)','slot_accounts.csv':'Historical account trace (CSV)','slots_by_quarter.csv':'Quarterly cash (CSV)','slots_year_by_year.csv':'Yearly cash (CSV)','trades.csv':'Source trade reconciliation (CSV)','charts/data.json':'Saved chart values (JSON)','inputs/settings.json':'Run settings (JSON)','inputs/intratrade_risk.csv':'Captured OHLC risk bounds (CSV)'};
    for(const path of Object.keys(r.files).sort())fileLink(p,path,names[path]||(path.startsWith('charts/')?`Original ${path.split('/').pop().replace('.svg','')} chart (SVG)`:path.endsWith('.xlsx')?'Original measured-excursion export (XLSX)':path));
    selectView('overview');window.scrollTo(0,0);
  }
  async function watch(id,t){
    $('#prop-config').hidden=true;$('#prop-report').hidden=true;$('#prop-report-content').replaceChildren();
    while(t===token){
      const j=await read(`/api/prop-analyses/${id}`);if(t!==token)return;
      $('#prop-status').textContent=`${j.status} · ${j.progress}`;
      if(['error','incompatible'].includes(j.status))throw Error(j.error);
      if(j.status==='cancelled'){
        $('#prop-report').hidden=false;const p=$('#prop-report-content');p.replaceChildren();
        p.append(el('p','The phase analysis stopped at a safe checkpoint. No partial candidate population is published. A new run must evaluate the complete saved declaration.'));
        const back=el('a','Return to source configuration');back.href=`#backtests/prop/new/${j.source_id}`;p.append(back);return;
      }
      if(j.capabilities?.cooperative_cancel){
        $('#prop-report').hidden=false;let stop=$('#prop-analysis-cancel');
        if(!stop){const p=$('#prop-report-content');p.replaceChildren(el('p','A stop request takes effect at the next safe calculation checkpoint. A finishing report may complete before the request arrives.'));
          stop=el('button','Request stop at next checkpoint','button secondary');stop.id='prop-analysis-cancel';stop.type='button';p.append(stop);
          stop.onclick=async()=>{stop.disabled=true;try{const response=await window.portalLoading.fetch(`/api/prop-analyses/${id}/cancel`,{method:'POST'});const result=await response.json();if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:'Could not request a stop.');}catch(e){$('#prop-status').textContent=e.message;stop.disabled=false;}};
        }
        if(j.stop_requested)stop.disabled=true;
      }
      if(j.status==='complete'){
        const r=await read(`/api/prop-analyses/${id}/downloads/report.json`);
        if(t===token){if(r.model_version==='forward-monitor-v1')window.forwardMonitoring.renderAnalysis(r);else if(r.request?.mode==='predefined_lifecycle_comparison')window.pairComparison.renderAnalysis(r);else if(r.request?.mode==='native_phase_replay')window.nativeReplay.renderAnalysis(r);else if(['evaluation','funded'].includes(r.phase))window.phaseCampaigns.renderAnalysis(r);else if(r.phase==='research_integrity')window.robustResearch.renderAnalysis(r);else render(r);}return;
      }
      await new Promise(resolve=>setTimeout(resolve,700));
    }
  }
  async function navigate(){const t=++token;$('#prop-delete').hidden=true;$('#prop-delete-status').hidden=true;const route=location.hash.split('?')[0],params=new URLSearchParams(location.hash.split('?')[1]||''),match=route.match(/^#backtests\/prop\/(new|job)\/([a-f0-9]{32})(?:\/from\/([a-f0-9]{32}))?$/);const active=location.hash.startsWith('#backtests/prop/');$('#prop-screen').hidden=!active;if(!active)return;$('#datasets-screen').hidden=true;$('#backtests-screen').hidden=true;$('#current-screen').textContent='Prop analysis';document.title='Prop analysis · AlphaQuest';try{const monitor=route.match(/^#backtests\/prop\/monitor\/([a-f0-9]{32})$/);if(monitor){await window.forwardMonitoring.renderMonitor(monitor[1],()=>t===token);return;}const campaign=location.hash.match(/^#backtests\/prop\/campaign\/([a-f0-9]{32})$/);if(campaign){await window.phaseCampaigns.watch(campaign[1],()=>t===token);return;}if(!match)throw Error('This legacy prop URL is retired. Open a completed backtest report to configure a local analysis.');if(match[1]==='new')await configure(match[2],t,match[3],{draftId:params.get('draft'),researchId:params.get('research')});else await watch(match[2],t);}catch(e){if(t===token)$('#prop-status').textContent=e.message;}}

  async function deleteProp(id,row){
    if(deletingReports.has(id)||!confirm(`Delete prop report ${id}?\n\nThis permanently removes this analysis and its downloads. Backtest reports, source datasets, saved optimization metrics and OOS execution history are kept. This cannot be undone.`))return;
    deletingReports.add(id);const hash=location.hash,status=$('#prop-delete-status');status.hidden=false;status.textContent='Deleting selected prop report…';$('#prop-delete').disabled=true;if(row)row.querySelector('button').disabled=true;
    try{
      const response=await window.portalLoading.fetch(`/api/prop-analyses/${id}`,{method:'DELETE'});
      if(!response.ok&&response.status!==404){const error=await response.json();throw Error(error.detail||`HTTP ${response.status}`);}
      if(location.hash===hash){
        status.textContent='Prop report deleted. Backtests, datasets and OOS execution history kept.';
        if(row)row.remove();else{const notice=document.querySelector('#strategy-delete-status')||document.querySelector('#backtest-delete-status');if(notice){notice.hidden=false;notice.textContent=status.textContent;}location.hash='#strategies';}
      }
    }catch(error){if(location.hash===hash)status.textContent=`Could not delete prop report: ${error.message}`;}
    finally{deletingReports.delete(id);$('#prop-delete').disabled=false;if(row?.isConnected)row.querySelector('button').disabled=false;}
  }
  window.addEventListener('hashchange',navigate);navigate();
})();
