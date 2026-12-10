"use strict";
(() => {
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  };
  const number = new Intl.NumberFormat('en-US', {maximumFractionDigits:0});
  const money = v => v == null ? '—' : (v < 0 ? '−' : v > 0 ? '+' : '') + number.format(Math.abs(v));
  const percent = v => v == null ? '—' : Number(v.toFixed(1)) + '%';
  const date = v => v?.slice(0,10) || '—';
  const badge = state => {
    const n = el('span',state,'monitor-badge');
    n.dataset.state = state;
    return n;
  };
  const colors = {earlier:'#929497', oos:'#ffad12', median:'#2383db', inner:'#123d68',
    outer:'#10263f', Good:'#38cc67', Warning:'#ffa914', Critical:'#f04438'};
  function legend(entries) {
    const list = el('div',null,'monitor-legend');
    for (const [label,color,block] of entries) {
      const key=el('span',label);
      const swatch=el('i'); swatch.style.background=color;
      if (block) swatch.className='area-key';
      key.prepend(swatch); list.append(key);
    }
    return list;
  }
  function tabs(names, active, change) {
    const group=el('div',null,'monitor-tabs');
    for (const [i,name] of names.entries()) {
      const button=el('button',name); button.type='button';
      button.setAttribute('aria-pressed',String(i===active));
      button.onclick=()=>{
        const panel=group.closest('.monitor-card').parentElement;
        change(i);
        panel.querySelector('[aria-pressed="true"]')?.focus({preventScroll:true});
      };
      group.append(button);
    }
    return group;
  }
  function card(title) {
    const box=el('section',null,'monitor-card');
    const header=el('div',null,'monitor-card-head');
    header.append(el('h3',title)); box.append(header);
    return {box,header};
  }
  function facts(rows, headings) {
    const table=el('table',null,'monitor-facts');
    if(headings) {
      const head=table.createTHead().insertRow();
      for(const h of headings)head.append(el('th',h));
    }
    const body=table.createTBody();
    for(const [label,...values] of rows) {
      const row=body.insertRow(); const key=el('th',label); key.scope='row'; row.append(key);
      for(const value of values) {
        const cell=row.insertCell(); cell.append(value instanceof Node ? value : String(value));
      }
    }
    return table;
  }
  const svgPart=(tag,attributes)=>{
    const n=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [k,v] of Object.entries(attributes))n.setAttribute(k,String(v));
    return n;
  };
  function plot({x0,x1,y0,y1,title}) {
    const width=1000,height=174;
    const x=n=>4+(width-8)*(n-x0)/Math.max(1,x1-x0);
    const y=n=>height-8-(height-16)*(n-y0)/(y1-y0 || 1);
    const svg=svgPart('svg',{viewBox:`0 0 ${width} ${height}`,preserveAspectRatio:'none',role:'img','aria-label':title});
    function line(points,color,stroke=1.6,dash) {
      if(!points.length)return;
      const path=points.map(([i,v],idx)=>(idx?'L':'M')+x(i).toFixed(2)+' '+y(v).toFixed(2)).join(' ');
      const n=svgPart('path',{d:path,fill:'none',stroke:color,'stroke-width':stroke,'vector-effect':'non-scaling-stroke','stroke-linejoin':'round'});
      if(dash)n.setAttribute('stroke-dasharray',dash);
      svg.append(n);
    }
    function band(rows,lo,hi) {
      const points=[...rows.map(r=>[r[0],r[1][hi]]),...rows.slice().reverse().map(r=>[r[0],r[1][lo]])];
      svg.append(svgPart('polygon',{points:points.map(([i,v])=>x(i).toFixed(2)+','+y(v).toFixed(2)).join(' '),fill:lo===0?colors.outer:colors.inner}));
    }
    function dot(i,v,color) {
      const n=svgPart('circle',{cx:x(i),cy:y(v),r:2.1,fill:color,stroke:color,'stroke-width':3,'vector-effect':'non-scaling-stroke'});
      svg.append(n);
    }
    return {svg,line,band,dot};
  }
  function chartBody(svg,readings,dates) {
    const grid=el('div',null,'monitor-chart-grid'), values=el('div',null,'monitor-values');
    for(const [label,value,color] of readings) {
      const row=el('div');row.style.color=color;row.append(el('span',label),el('strong',money(value)));values.append(row);
    }
    grid.append(svg,values);
    const axis=el('div',null,'monitor-axis');axis.append(...dates.map(d=>el('span',d)));
    const block=el('div');block.append(grid,axis);return block;
  }
  function performance(data,recentOnly,change) {
    const {box,header}=card('OOS against the Monte Carlo');
    const n=data.cone.horizon_trades,last=data.curve.at(-1)[0],start=last-n;
    const anchor=data.curve.find(r=>r[0]===start)[2], offset=recentOnly?anchor:0;
    const rows=data.curve.filter(r=>!recentOnly||r[0]>=start);
    const bands=data.cone.points.map(p=>[start+p.trade,p.bands.map(v=>v+anchor-offset)]);
    const values=rows.map(r=>r[2]-offset).concat(bands.flatMap(r=>[r[1][0],r[1][4]]));
    const y0=Math.min(0,...values), y1=Math.max(0,...values);
    const chart=plot({x0:rows[0][0],x1:last,y0,y1,title:'Observed trade-close equity and IS-sampled percentile bands'});
    chart.line([[rows[0][0],0],[last,0]],'#26292e',1);
    chart.band(bands,0,4);chart.band(bands,1,3);
    chart.line(bands.map(([i,v])=>[i,v[2]]),colors.median,1.6);
    if (!recentOnly) {
      chart.line(rows.filter(r=>r[0]<=start).map(r=>[r[0],r[2]]),colors.earlier);
      chart.line([[start,y0],[start,y1]],'#66696e',1,'3 4');
    }
    chart.line(rows.filter(r=>r[0]>=start).map(r=>[r[0],r[2]-offset]),colors.oos,2.2);
    chart.dot(last,rows.at(-1)[2]-offset,colors.oos);
    const end=data.cone.points.at(-1).bands;
    header.append(tabs(['Whole history','Last '+n+' trades'],Number(recentOnly),change),
      legend([['Earlier trades',colors.earlier],['OOS',colors.oos],['Median path',colors.median],['Middle 50%',colors.inner,true],['Middle 90%',colors.outer,true]]));
    box.append(chartBody(chart.svg,[['Upper 5%',end[4],colors.median],['OOS',data.recent_net,colors.oos],['Median',end[2],'#b5b8c1'],['Lower 5%',end[0],colors.median]],
      [date(rows[0][1]),'Last '+n+' trades · '+date(data.recent_start)+' – '+date(data.curve.at(-1)[1])]));
    box.append(el('p',`The last ${n} OOS trades earned ${money(data.recent_net)} CU, above ${percent(data.cone.observed_endpoint_percentile)} of 2,000 equal-length paths sampled from IS.`,'monitor-caption'));
    return box;
  }
  function drawdowns(data,state,recentOnly) {
    const {box,header}=card('Drawdown since the last high');
    const last=data.curve.at(-1)[0], n=data.cone.horizon_trades, start=last-n;
    const rows=data.curve.filter(r=>!recentOnly||r[0]>=start), isEnd=data.is_summary.trades;
    const warning=-Number(state.warning_depth),critical=-Number(state.critical_depth);
    const low=Math.min(-1,critical,...rows.map(r=>r[3]));
    const chart=plot({x0:rows[0][0],x1:last,y0:low,y1:0,title:'Trade-close drawdown, frozen warning and critical depths'});
    chart.line([[rows[0][0],0],[last,0]],'#383a40',1);
    if(!recentOnly)chart.line(rows.filter(r=>r[0]<=isEnd).map(r=>[r[0],r[3]]),colors.earlier);
    const oos=[[isEnd,0],...rows.filter(r=>r[0]>isEnd).map(r=>[r[0],r[3]])];
    if(!recentOnly)chart.line(oos.filter(r=>r[0]<=start),colors.earlier);
    chart.line([[start,warning],[last,warning]],colors.Warning,1,'3 3');
    chart.line([[start,critical],[last,critical]],colors.Critical,1,'3 3');
    chart.line(oos.filter(r=>r[0]>=start),colors.Critical,1.6);
    header.append(el('small','Lines from 10,000 IS-sampled paths'));
    box.append(chartBody(chart.svg,[['Now',-Number(state.current_depth),'#e3e4e7'],['Warning',warning,colors.Warning],['Critical',critical,colors.Critical]],[]));
    const strip=el('div',null,'monitor-strip'), counts={Good:0,Warning:0,Critical:0};
    let active='Good', changeIndex=0;
    for(let i=1;i<=data.oos_summary.trades;i++){
      if(state.changes[changeIndex]?.trade===i)active=state.changes[changeIndex++].status;
      if(i<=data.oos_summary.trades-n)continue;
      counts[active]++;const cell=el('i');cell.style.background=colors[active];cell.title='OOS trade '+i+' · '+active;strip.append(cell);
    }
    const foot=el('div',null,'monitor-dd-foot');
    foot.append(legend(Object.entries(counts).map(([key,value])=>[key+' '+percent(100*value/n),colors[key],true])));
    const status=el('div',null,'monitor-strip-group');status.append(strip,el('small','Status after each of the last '+n+' OOS trades'));foot.append(status);
    box.append(foot);return box;
  }
  function matrixCard(data,state,sums,change) {
    const {box,header}=card('Drawdown matrix');
    header.append(tabs(['Drawdown','Sum'],Number(sums),change));
    box.append(el('p',sums?'Net P&L over the latest N OOS trades against 10,000 IS-sampled sums.':'Current OOS depth against the deepest drawdown in 10,000 IS-sampled sequences of N trades.','monitor-note'));
    const scroll=el('div',null,'monitor-matrix-scroll'),table=el('table',null,'monitor-matrix');
    const head=table.createTHead().insertRow();
    for (const h of ['Trade horizon','OOS now','5th','Median','95th','Percentile',sums?'Lower to higher P&L':'Shallower to deeper'])head.append(el('th',h));
    const ranges=sums
      ? [[5,colors.Critical],[25,colors.Warning],[40,'#e8ce64'],[95,'#a5a7af'],[100,colors.Good]]
      : [[5,colors.Good],[60,'#a5a7af'],[75,'#e8ce64'],[95,colors.Warning],[100,colors.Critical]];
    const body=table.createTBody();
    for (const r of data.matrix) {
      const row=body.insertRow(),rank=sums?r.sum_rank:r.drawdown_rank;
      const title=el('th','Within '+r.trades+' trades');title.scope='row';row.append(title);
      for(const value of [sums?r.observed_sum:-Number(state.current_depth),...(sums?r.sums:r.drawdown)])row.insertCell().textContent=money(value);
      if(rank!=null){
        const band=rank<5?ranges[0]:ranges.slice(1).find(([end])=>rank<=end);
        row.style.setProperty('--rank-color',band[1]);
      }
      row.insertCell().append(el('span',percent(rank),'monitor-rank'));
      const track=el('div',null,'monitor-rank-track');if(sums)track.classList.add('sum-track');
      if(rank!=null){const pin=el('i');pin.style.left=rank+'%';track.append(pin);}
      row.insertCell().append(track);
    }
    scroll.append(table);
    const labels=['Below 5th',...ranges.slice(1,-1).map(([end],i)=>ranges[i][0]+'th to '+end+'th'),'Above 95th'];
    const key=legend(labels.map((name,i)=>[name,ranges[i][1],true]));
    key.classList.add('monitor-matrix-key');
    box.append(scroll,key);return box;
  }
  function summaries(data,state,item) {
    const grid=el('div',null,'monitor-summary-grid'), now=card('Status now'), comparison=card('OOS against the backtest'), moves=card('Status changes');
    const high=state.last_high_trade?'Trade '+state.last_high_trade+' · '+date(data.last_high_date):'Start of OOS';
    now.box.append(facts([['Drawdown status',badge(state.status)],['OOS eligibility',item.status.replaceAll('_',' ')],
      ['Drawdown now',Number(state.current_depth)?money(-state.current_depth):'On a high'],['Deepest since the high',money(-state.deepest_since_high)],
      ['Last high',high],['Warning line',money(-state.warning_depth)],['Critical line',money(-state.critical_depth)]]));
    const recovery={Good:'Warning starts past the 10-trade line. Crossing the 100-trade line triggers Critical.',
      Warning:'Warning clears at the high or below half the warning depth. Crossing the critical line triggers Critical.',
      Critical:'Recovering half the deepest drawdown since the high moves Critical to Warning. Reaching the high clears it.'};
    now.box.append(el('p',recovery[state.status],'monitor-note monitor-policy-note'));
    const periods=[data.is_summary,data.oos_summary];
    comparison.box.append(facts([
      ['Trades',...periods.map(p=>number.format(p.trades))],['Won',...periods.map(p=>percent(p.win_rate))],
      ['Average trade',...periods.map(p=>money(p.average))],['Profit factor',...periods.map(p=>p.profit_factor?.toFixed(2) || (p.wins?'No losses':'—'))],
      ['Deepest drawdown',...periods.map(p=>money(p.max_drawdown))],
      ['Per year',money(item.is_reference.metrics.is_annual_net_profit),money(item.metrics.oos_annual_net_profit)],
      ['Net',...periods.map(p=>money(p.net))]],['','IS','OOS']));
    const changes=state.changes;
    moves.header.append(el('small',changes.filter(c=>c.status==='Warning').length+' to Warning · '+changes.filter(c=>c.status==='Critical').length+' to Critical'));
    if(!changes.length)moves.box.append(el('p','No status changes during OOS.','monitor-note'));
    else {
      const list=el('ol',null,'monitor-changes');list.setAttribute('aria-label','OOS status changes, most recent first');
      for(const c of changes.slice().reverse()){
        const li=el('li');li.title=c.reason;li.append(el('time',date(c.date)),badge(c.status),el('span','Trade '+c.trade+' · '+money(c.drawdown)));list.append(li);
      }
      moves.box.append(list);
    }
    grid.append(now.box,comparison.box,moves.box);return grid;
  }
  function mount(host,{items,base,job,workflow,request,alive,overview}) {
    const measured=items.filter(i=>i.measurements?.degradation?.status);
    if (!measured.length) return;
    const cache=new Map();
    let version=0,recent=false,sums=false,selected=measured[0];
    const header=el('header',null,'monitor-heading'), left=el('div'), title=el('div',null,'monitor-title');
    const name=document.querySelector('#mechanic-title').textContent;
    const back=el('button','All configurations ↓','monitor-jump');back.type='button';back.onclick=overview;
    const select=el('select');select.setAttribute('aria-label','Configuration to inspect');
    for(const i of measured)select.add(new Option('Configuration '+i.trial+' · '+i.measurements.degradation.status,String(i.trial)));
    const meta=el('p',null,'monitor-note');left.append(title,meta);const actions=el('div',null,'monitor-selection');actions.append(select,back);
    header.append(left,actions);const content=el('div',null,'monitor-body');host.replaceChildren(header,content);host.hidden=false;
    async function show(trial){
      selected=measured.find(i=>i.trial===trial);
      if(!selected)return;
      const ticket=++version, item=selected,state=item.measurements.degradation;
      select.value=String(trial);
      title.replaceChildren(el('h2',name),badge(state.status));
      meta.textContent=`${workflow.declaration.dataset.symbol || workflow.declaration.dataset.name} · Broad ${item.broad_trial} / Narrow ${item.narrow_trial} · ${number.format(item.is_reference.closed_trades)} IS trades · ${number.format(item.measurements.closed_trades)} OOS trades · Net of costs, CU`;
      host.setAttribute('aria-busy','true');
      back.disabled=true;
      const loading=window.portalLoading.message('Loading performance charts…');
      content.replaceChildren(loading);
      try {
        if(!cache.has(trial))cache.set(trial,request(base+'/configurations/'+trial+'/monitor?job='+job.id));
        const data=await cache.get(trial);
        if(!alive() || !host.isConnected || ticket!==version)return;
        const perf=el('div'),dd=el('div'),matrix=el('div');
        function paintTime(mode){
          recent=Boolean(mode);
          perf.replaceChildren(performance(data,recent,paintTime));dd.replaceChildren(drawdowns(data,state,recent));
        }
        function paintMatrix(mode){
          sums=Boolean(mode);matrix.replaceChildren(matrixCard(data,state,sums,paintMatrix));
        }
        paintTime(recent);paintMatrix(sums);
        content.replaceChildren(perf,dd,matrix,summaries(data,state,item));
      } catch(error) {
        cache.delete(trial);
        if(!alive() || ticket!==version)return;
        const retry=el('button','Retry','monitor-jump');retry.type='button';retry.onclick=()=>show(trial);
        content.replaceChildren(el('p',error.message,'monitor-note'),retry);
      } finally {
        window.portalLoading.clear(loading);
        if(alive() && ticket===version){
          host.removeAttribute('aria-busy');
          back.disabled=false;
        }
      }
    }
    select.onchange=()=>show(Number(select.value));show(selected.trial);
    return show;
  }
  window.oosMonitor={mount};
})();
