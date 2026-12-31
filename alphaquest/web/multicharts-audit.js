"use strict";

(() => {
  const get = id => document.getElementById('audit-' + id);
  const api = '/api/multicharts-audits';
  const el = (tag, text) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const easternClock = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23', timeZoneName: 'short'
  });
  const eastern = value => value ? easternClock.format(new Date(value)) : 'Open';
  const easternDate = new Intl.DateTimeFormat('en-US', {
    timeZone:'America/New_York', month:'2-digit', day:'2-digit', year:'numeric'
  });
  function savedRange({start, end}) {
    if (!start) return eastern(end);
    const midnight = value => easternDate.format(Date.parse(value)) !== easternDate.format(Date.parse(value) - 1);
    if (midnight(start) && midnight(end)) {
      const first = easternDate.format(new Date(start));
      const last = easternDate.format(new Date(Date.parse(end) - 1));
      return (first === last ? first : first + ' – ' + last) + ' ET';
    }
    return eastern(start) + ' – ' + eastern(end);
  }
  const customDates = () => get('period').value === 'custom';
  function updateRange() {
    const custom = customDates();
    const parts = Object.fromEntries(easternClock.formatToParts(new Date()).map(p => [p.type, p.value]));
    for (const input of [get('from'), get('through')]) {
      input.parentElement.hidden = !custom;
      input.max = [parts.year, parts.month, parts.day].join('-');
      input.disabled = busy || !custom;
    }
    get('through').min = get('from').value || '2000-01-01';
    get('date-hint').hidden = !custom;
    get('capture').textContent = custom ? 'Import date range' :
      'Import ' + get('period').selectedOptions[0].text.replace(' (Eastern)', '').toLowerCase();
  }
  let busy = false;
  let mapping;
  function controls() {
    for (const id of ['period', 'capture', 'history', 'file', 'plan', 'workbook', 'chart', 'refresh']) get(id).disabled = busy;
    updateRange();
    get('effective').disabled = busy || !mapping?.hash;
    get('import').disabled = busy || !get('file').files.length;
  }
  async function request(path, body) {
    const response = await fetch(api + path, body === undefined ? {} : {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
    });
    const active = response.headers.get('X-Audit-Token');
    if (response.status === 409 && active) return followCapture(active);
    const data = await response.json();
    if (!response.ok) throw Error(Array.isArray(data.detail)
      ? data.detail.slice(0, 3).map(x => x.loc.join('.') + ' ' + x.msg).join('. ') : data.detail);
    return data;
  }
  async function history(selected) {
    const list = await request('');
    get('history').replaceChildren(new Option('Choose an audit', ''));
    for (const r of list) get('history').add(new Option(savedRange(r) + ' · ' + r.id.slice(0, 8), r.id));
    get('history').value = selected || '';
  }
  async function render(report) {
    const view = await request('/' + report.id + '/investigation');
    const filledOrders = view.filled_orders ?? report.filled_orders;
    const evidence = window.auditEvidence(el, eastern, view);
    const sources = new Map(view.orders.filter(o => o.row != null).map(o => [report.rows[o.row], o]));
    const panel = get('report');
    panel.hidden = false;
    panel.replaceChildren(el('h2', 'Execution review'), el('p', savedRange(report)),
      el('p', filledOrders + ' filled orders within the window · ' + (view.filled.Matched || 0) + ' matched · ' +
        (view.filled['Discrepancy'] || 0) + ' with discrepancies · ' + (view.filled['Needs review'] || 0) + ' need review'));
    if (report.performance) {
      panel.prepend(window.auditPerformance(el, eastern, api, {...report, filled_orders: filledOrders},
        view.strategies, () => importAudit(true, report.id),
        async (index, file) => request('/' + report.id + '/positions/' + index + '/check', {xlsx:await readWorkbook(file)})));
    } else {
      const recalc = el('button', 'Recalculate this window');
      recalc.className = 'button secondary';
      recalc.onclick = () => importAudit(true, report.id);
      panel.append(recalc);
    }
    if (view.revised_fill_counts) panel.append(el('p',
      'Counts use fill completion times. This saved audit used submission times as well. ' +
      'Its original findings and download are unchanged. Recalculate this window to update the comparison.'));
    const native = report.rows.filter(r => r.native_protection);
    if (native.length) panel.append(el('p',
      'Native protection checks · ' + native.filter(r => r.status === 'Matched').length + ' of ' +
      native.length + ' matched. Order evidence shows the actual entry fill and expected stop or target. ' +
      'Replay qualification is assessed separately.'));
    const failed = view.failures.reduce((count, group) => count + group.count, 0);
    const manual = report.rows.filter(r => r.basis === 'Manual position close');
    if (manual.length) {
      panel.append(el('h3', 'Manual position closes'),
        el('p', 'Possible entries balance the observed close on the same account and contract. Opening inventory and individual lot allocations remain unverified.'));
      for (const r of manual) {
        const detail = el('details');
        detail.append(el('summary', r.profile + ' / ' + r.account + ' · #' + r.order_id + ' · ' +
          r.side + ' ' + r.filled + ' ' + r.symbol + ' · ' + eastern(r.final) + ' · ' +
          (r.possible_entries?.length === 1 ? '1 possible entry' :
            r.possible_entries ? r.possible_entries.length + ' possible entries' : 'Attribution unknown')));
        for (const entry of r.possible_entries || []) detail.append(el('p', '#' + entry.order_id + ' · ' +
          entry.strategy + ' · ' + entry.signal + ' × ' + entry.filled + ' · ' + eastern(entry.final)));
        detail.append(el('p', 'This manual order does not satisfy an expected strategy exit.'));
        panel.append(detail);
      }
    }
    const expectedSummary = report.has_plan
      ? view.missing + ' missing expected orders · ' + view.ambiguous + ' ambiguous expectations'
      : report.automatic || report.performance ? '' : 'Missing expected orders unknown (no execution plan)';
    const routeSummary = view.orders.some(o => o.bindings.length)
      ? view.routes + ' follower route findings' : 'Follower coverage unknown (no linked route)';
    panel.append(el('p', [failed + ' failed submissions with zero fills', expectedSummary, routeSummary].filter(Boolean).join(' · ')));
    panel.append(el('p', view.boundary + ' filled orders outside the window or with uncertain timing · ' + view.conflicts +
      ' conflicting orders excluded · ' + view.evidence_only + ' additional orders retained as evidence'));
    if (report.automatic && (!report.performance || report.automatic.rows.length || report.automatic.coverage.length))
      panel.append(evidence.automatic(report.automatic));
    for (const group of view.failures) {
      const details = el('details');
      details.append(el('summary', group.profile + ' / ' + (group.account || 'Account unknown') +
        ' · ' + group.count + ' failed submissions'));
      const periods = el('ul');
      for (const p of group.periods) periods.append(el('li', eastern(p.first) + ' – ' + eastern(p.last) +
        ' · ' + p.count + ' ' + p.state + ' · ' + p.reason));
      details.append(periods, el('p', group.signals.map(s => [s.strategy, s.signal].filter(Boolean).join(' / ') +
        ' (' + s.count + ')').join(' · ')));
      panel.append(details);
    }
    panel.append(el('p', 'Matched orders agree with the recorded signal evidence. Quantities and prices are cumulative per order. ' +
      (report.performance ? 'Historical comparisons are shown separately above.' : report.has_plan ? 'Expected executions were also checked.' : report.automatic ? 'Live signal findings are shown separately.' :
        'Missing executions require a supplied expectation or recorded route imbalance.')));
    for (const msg of report.warnings) panel.append(el('p', msg));
    if (report.conflicts?.length) {
      panel.append(el('h3', 'Conflicting source records'));
      const list = el('ul');
      for (const r of report.conflicts) list.append(el('li', r.profile + ' / ' + (r.account?.trim() || 'Account unknown') + ' · #' + r.order_id +
        ' · ' + eastern(r.generated) + '. Excluded from totals. Both records are in the evidence download.'));
      panel.append(list);
    }
    if (report.route_findings.length) {
      panel.append(el('h3', 'Follower routes needing attention'));
      const list = el('ul');
      for (const r of report.route_findings) list.append(el('li',
        r.destination + ' · ' + r.status + '. Episode ' + r.episode + ' expected ' + r.expected_buys +
        ' buys / ' + r.expected_sells + ' sells. The journal recorded ' + r.actual_buys + ' / ' + r.actual_sells + '.'));
      panel.append(list);
    }
    if (report.expected_findings.length) {
      panel.append(el('h3', 'Expected executions needing attention'));
      const list = el('ul');
      for (const r of report.expected_findings) list.append(el('li',
        [r.profile, r.account, r.strategy, r.signal, r.side, r.quantity, r.symbol, r.finding].join(' · ')));
      panel.append(list);
    }
    const accounts = el('details');
    accounts.append(el('summary', 'Accounts in capture (' + report.accounts.length + ')'));
    const list = el('ul');
    const profiles = report.profiles || [];
    for (const p of profiles) {
      const known = report.accounts.filter(a => a.profile === p.name);
      const names = known.map(a => a.account + (p.accounts.includes(a.account) ? '' : ' (history only)'));
      list.append(el('li', p.name + ' · ' + p.connection.replace('eTM_CC_', '') + ' · ' +
        (names.join(', ') || 'No accounts listed')));
    }
    for (const a of report.accounts.filter(a => !profiles.some(p => p.name === a.profile))) {
      list.append(el('li', a.profile + ' / ' + a.account + ' (history only)'));
    }
    accounts.append(list);
    panel.append(accounts, evidence.coverage());
    const notesFor = i => view.notes.filter(n => n.order_index === i);
    const reviewState = r => notesFor(sources.get(r).row).at(-1)?.state || 'Open';
    const filters = el('div');
    filters.className = 'audit-filters';
    const criteria = [];
    function addFilter(title, read, choices) {
      const label = el('label', title);
      const select = el('select');
      select.setAttribute('aria-label', title);
      select.add(new Option('All', ''));
      for (const name of choices || [...new Set(report.rows.map(read))].sort()) select.add(new Option(name, name));
      label.append(select);
      filters.append(label);
      criteria.push([select, read]);
      select.onchange = draw;
    }
    addFilter('Show orders', r => r.status, ['Discrepancy', 'Needs review', 'Matched']);
    addFilter('Order population', r => !r.filled ? 'Failed submission' :
      (sources.get(r).in_window ?? r.in_window) ? 'In-window fill' : 'Open or boundary fill');
    addFilter('Profile / account', r => r.profile + ' / ' + (r.account?.trim() || 'Account unknown'));
    addFilter('Strategy', r => r.strategy || 'Unattributed');
    addFilter('Signal', r => r.signal || 'Unattributed');
    addFilter('Order source', r => r.basis);
    addFilter('Execution state', r => r.state);
    addFilter('Broker reason', r => sources.get(r).broker_event?.detail || (r.filled ? 'No broker event' : 'Reason unavailable'));
    addFilter('Investigation', reviewState, ['Open', 'Investigated']);
    const clear = el('button', 'Clear filters');
    clear.type = 'button';
    clear.onclick = () => { for (const [select] of criteria) select.value = ''; draw(); };
    filters.append(clear);
    const count = el('p');
    count.setAttribute('aria-live', 'polite');
    const table = el('table');
    table.className = 'data-table';
    const header = table.createTHead().insertRow();
    for (const name of ['Account / order', 'Signal', 'Submitted / completed (Eastern)', 'Execution', 'Finding']) header.append(el('th', name));
    const body = table.createTBody();
    function annotation(r, o) {
      const details = el('details');
      details.append(el('summary', 'Investigation · ' + reviewState(r)));
      details.addEventListener('toggle', () => {
        if (!details.open || details.children.length > 1) return;
        const form = el('form');
        const state = el('select'), note = el('textarea'), reference = el('input');
        for (const name of ['Open', 'Investigated']) state.add(new Option(name, name));
        state.value = reviewState(r);
        note.required = true;
        note.maxLength = 4000;
        reference.maxLength = 2048;
        for (const [title, field] of [['Review state', state], ['Investigation note', note], ['Evidence reference (optional)', reference]]) {
          const label = el('label', title);
          label.append(field);
          form.append(label);
        }
        const button = el('button', 'Save investigation');
        button.type = 'submit';
        const feedback = el('p');
        feedback.setAttribute('role', 'status');
        let pending;
        form.onsubmit = async event => {
          event.preventDefault();
          const values = {order_index:o.row, state:state.value, note:note.value, reference:reference.value};
          if (!pending || JSON.stringify(values) !== pending.values) {
            // Generate a UUID on HTTP LAN portals as well as on localhost.
            const bytes = crypto.getRandomValues(new Uint8Array(16));
            bytes[6] = (bytes[6] & 15) | 64;
            bytes[8] = (bytes[8] & 63) | 128;
            pending = {id:Array.from(bytes, b => b.toString(16).padStart(2, '0')).join(''), values:JSON.stringify(values)};
          }
          button.disabled = true;
          try {
            view.notes = await request('/' + report.id + '/notes', {...values, request_id:pending.id});
            draw();
          } catch (error) {
            feedback.textContent = error.message;
            button.disabled = false;
          }
        };
        for (const n of notesFor(o.row)) details.append(el('p', [eastern(n.created), n.state, n.note, n.reference].filter(Boolean).join(' · ')));
        form.append(button, feedback);
        details.append(form);
      });
      return details;
    }
    function draw() {
      body.replaceChildren();
      const rows = report.rows.filter(r => criteria.every(([select, read]) => !select.value || select.value === read(r)));
      count.textContent = rows.length + ' of ' + report.rows.length + ' reviewed orders';
      for (const r of rows) {
        const tr = body.insertRow();
        tr.dataset.finding = r.status;
        const cell = (title, detail) => {
          const td = tr.insertCell();
          td.append(el('strong', title), el('div', detail));
        };
        cell(r.account?.trim() || 'Account unknown', r.profile + ' · #' + r.order_id);
        cell(r.signal || (r.basis === 'Manual position close' ? 'Close Position' : 'Unattributed'),
          [r.strategy, r.workspace, r.basis].filter(Boolean).join(' · '));
        cell(eastern(r.generated), eastern(r.final));
        cell(r.side + ' ' + r.filled + ' / ' + r.quantity + ' ' + (r.symbol || '—'),
          [r.role, r.state, r.price == null ? null : '@ ' + r.price].filter(Boolean).join(' · '));
        cell(r.status, [...r.discrepancies, ...r.evidence_gaps].join('. '));
        const o = sources.get(r);
        if (o.broker_event) tr.cells[4].append(el('div', o.broker_event.detail));
        tr.cells[4].append(evidence.detail(o, r.native_protection), annotation(r, o));
      }
      if (!rows.length) {
        const td = body.insertRow().insertCell();
        td.colSpan = 5;
        td.textContent = 'No orders in this view.';
      }
    }
    draw();
    const wrapper = el('div');
    wrapper.className = 'table-scroll';
    wrapper.append(table);
    const download = el('a', 'Download report and source evidence');
    download.href = api + '/' + report.id + '?download=true';
    panel.append(filters, count, wrapper, download);
  }
  async function run(label, action) {
    if (busy) return;
    busy = true; controls();
    get('status').textContent = label;
    get('report').hidden = true;
    try {
      await action();
      get('status').textContent = '';
    } catch (error) {
      get('status').textContent = error.message;
    } finally {
      busy = false; controls();
    }
  }
  let checkNumber = 0;
  async function loadMapping(background = false) {
    const id = ++checkNumber;
    const fresh = await request('/configuration');
    if (id !== checkNumber || (background && busy)) return;
    const changed = mapping && (mapping.hash !== fresh.hash ||
      mapping.charts.some((c, i) => c.fingerprint !== fresh.charts[i]?.fingerprint));
    if (changed) {
      get('effective').value = '';
      get('chart').value = '';
    }
    mapping = fresh;
    const preflight = get('preflight');
    const bindings = mapping.readiness || [];
    const exported = bindings.filter(r => r.quotemanager).length;
    const count = bindings.filter(r => r.mapped).length;
    get('readiness').textContent = mapping.charts.length + ' saved strategies · ' +
      (mapping.versions || []).length + ' historical versions · ' + count + ' with minute sources configured';
    preflight.replaceChildren(el('p', 'Import checks coverage and numerical qualification. No audit charts are started.'));
    if (exported) preflight.append(el('p',
      'Import and recalculation request one fresh QuoteManager export for ' + exported + ' configurations.'));
    const groups = new Map();
    bindings.forEach((binding, i) => binding.issues.forEach(issue => {
      if (!groups.has(issue)) groups.set(issue, []);
      groups.get(issue).push(mapping.charts[i].strategy.replace(/^OFB_|_Signal$/g, ''));
    }));
    for (const [issue, signals] of groups) preflight.append(el('p', signals.join(', ') + ' · ' + issue));
    for (const msg of mapping.issues) preflight.append(el('p', msg));
    const sources = mapping.positions || [];
    const ready = sources.filter((s, i) => !bindings[i]?.quotemanager && ['current', 'closed'].includes(s.state)).length;
    get('desktop').textContent = (exported ? 'QuoteManager configured · coverage checked on import.' : mapping.charts.length
      ? ready + ' of ' + mapping.charts.length + ' charts up to date · checked ' + eastern(mapping.checked)
      : 'No saved strategy charts found. Check the workspace mapping or attach an Excel report.') +
      ' Read-only audit. Workspace launch blocked because broker isolation is unverified.';
    get('setup').hidden = !mapping.hash || !mapping.charts.length || !!mapping.issues.length;
    get('bundle').href = api + '/audit-charts.zip?digest=' + encodeURIComponent(mapping.hash);
    const health = get('health');
    const expanded = health.querySelector('.audit-current')?.open;
    const current = el('details');
    current.className = 'audit-current';
    current.open = !!expanded;
    current.append(el('summary', 'Current chart details'));
    health.replaceChildren();
    for (const msg of mapping.issues) health.append(el('p', msg));
    const stale = sources.filter((s, i) => !bindings[i]?.quotemanager && s.state === 'stale').length;
    if (stale) health.append(el('p', 'Stale history on ' + stale + (stale === 1 ? ' chart.' : ' charts.') +
      (mapping.on_demand ? ' Import will request a refresh for the selected range.' :
        ' Check the data feed and refresh the isolated history. Earlier dates may still be covered.')));
    const warnings = el('div');
    warnings.className = 'audit-warnings';
    health.append(warnings);
    for (const [i, source] of sources.entries()) {
      const c = mapping.charts[i];
      const qm = bindings[i]?.quotemanager;
      const ok = qm || ['current','closed'].includes(source.state);
      const row = el('div');
      row.className = ok ? 'audit-source' : 'audit-source audit-warning';
      row.append(el('strong', c.strategy + ' · ' + c.contract + ' · ' + c.minutes + ' min'),
        el('div', c.profile + ' / ' + c.account + ' · ' + c.fingerprint.slice(0, 16)));
      if (!c.installed_source_sha256) row.append(el('div', 'Installed source unavailable'));
      else if (c.installed_source_sha256 !== c.source_sha256)
        row.append(el('div', 'Installed source differs from checkout. Running build unverified.'));
      if (qm) {
        row.append(el('div', 'QuoteManager · Rithmic CME one-minute trades · UTC'));
        current.append(row);
        continue;
      }
      if (source.issue) row.append(el('div', source.issue));
      else row.append(el('div', (source.state === 'stale' ? 'Stale' : source.state === 'closed' ? 'Scheduled break' : 'Current') +
        ' · calculated through ' + eastern(source.end) + ' · ' + source.executions + ' historical executions'));
      if (source.state === 'missing' && !mapping.on_demand) row.append(el('div', 'Supply isolated SDK history or a historical workbook.'));
      if (source.state === 'mismatch') {
        const details = el('details');
        details.open = true;
        details.append(el('summary', source.previous
          ? 'Saved live settings compared with earlier key ' + source.previous.slice(0, 16)
          : 'Expected audit settings compared with the snapshot'));
        for (const d of source.differences) details.append(el('div',
          d.field + ' · expected ' + (d.expected || '(blank)') + ' · observed ' + (d.observed || '(blank)')));
        row.append(details);
      }
      (ok ? current : warnings).append(row);
    }
    if (ready || exported) health.append(current);
    const pending = (mapping.versions || []).filter(v => !v.confirmed && !v.baseline);
    if (pending.length) {
      const review = el('button', 'Review unconfirmed times (' + pending.length + ')');
      review.type = 'button';
      review.className = 'button secondary';
      review.onclick = () => {
        get('configuration').open = true;
        for (const item of get('charts').querySelectorAll('[data-unconfirmed]')) {
          item.parentElement.open = item.open = true;
        }
        get('charts').querySelector('[data-unconfirmed] input')?.focus();
      };
      preflight.append(review);
    }
    if (background && !changed) return;
    const list = get('charts'), select = get('chart');
    list.replaceChildren();
    select.length = 1;
    if (mapping.modified) list.append(el('p', mapping.workspace + ' · last saved ' + eastern(mapping.modified)));
    for (const msg of mapping.issues) list.append(el('p', msg));
    for (const [i, c] of mapping.charts.entries()) {
      const title = [c.strategy, c.profile, c.account, c.contract, c.minutes + ' min', c.instance].join(' · ');
      select.add(new Option(title, String(i)));
      const settings = el('details');
      settings.append(el('summary', title + (c.mirroring ? ' · ' + c.followers : ' · Mirroring off')),
        el('pre', JSON.stringify({inputs:c.inputs, series:c.series, fingerprint:c.fingerprint}, null, 2)));
      list.append(settings);
    }
    if (mapping.versions?.length) {
      const versions = el('details');
      versions.append(el('summary', 'Saved configuration versions (' + mapping.versions.length + ')'));
      for (const v of mapping.versions) {
        const item = el('details');
        if (!v.confirmed && !v.baseline) item.dataset.unconfirmed = 'true';
        item.append(el('summary', [v.chart.strategy, v.instance, v.chart.account,
          v.removed ? 'Removed' : 'Configuration', v.confirmed ? 'Confirmed from ' + eastern(v.effective) :
          'Time unconfirmed', 'Observed ' + eastern(v.observed)].join(' · ')));
        const label = el('label', 'Effective time (Eastern)');
        const input = el('input');
        input.type = 'datetime-local';
        input.step = 1;
        if (v.confirmed || (!v.baseline && v.saved && Date.parse(v.saved) <= Date.parse(v.observed))) {
          input.value = localEastern(v.confirmed ? v.effective : v.saved);
        }
        label.append(input);
        const save = el('button', v.confirmed ? 'Correct time' : 'Confirm time');
        save.type = 'button';
        save.className = 'button secondary';
        const message = el('span');
        save.onclick = async () => {
          if (busy) return;
          if (!input.value) {
            message.textContent = 'Enter a known Eastern time or leave unconfirmed.';
            return;
          }
          save.disabled = true;
          try {
            await request('/confirm', {version:v.id, revision:v.corrections.length, eastern:input.value});
            await loadMapping();
            get('status').textContent = 'Time recorded. Recalculate this window to apply it.';
          } catch (error) {
            message.textContent = error.message;
          } finally { save.disabled = false; }
        };
        item.append(label, save, message);
        if (v.saved) item.append(el('p', 'Saved ' + eastern(v.saved) + ' · activation unverified'));
        for (const edit of v.corrections) item.append(el('p', 'Recorded ' + eastern(edit.recorded) +
          ' · effective ' + eastern(edit.effective)));
        item.append(el('pre', JSON.stringify(v.chart, null, 2)));
        versions.append(item);
      }
      const download = el('a', 'Download configuration history');
      download.download = 'chart-history.json';
      download.href = api + '/configuration';
      list.append(versions, download);
    }
    get('effective').parentElement.hidden = mapping.charts.length !== 1;
    get('effective').disabled = !mapping.hash;
  }
  function localEastern(value) {
    const p = Object.fromEntries(easternClock.formatToParts(new Date(value)).map(x => [x.type, x.value]));
    return p.year + '-' + p.month + '-' + p.day + 'T' + p.hour + ':' + p.minute + ':' + p.second;
  }
  function stamp(id) {
    const value = get(id).value;
    if (!value) return null;
    const matches = ['-04:00', '-05:00'].map(offset => new Date(value + offset))
      .filter(date => localEastern(date) === (value.length === 16 ? value + ':00' : value));
    if (matches.length !== 1) throw Error('Choose an unambiguous Eastern time.');
    return matches[0].toISOString();
  }
  async function readWorkbook(file) {
    if (file.size > 16 * 1024 * 1024) throw Error('Workbook exceeds 16 MiB.');
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.onerror = () => reject(Error('Cannot read the selected workbook.'));
      reader.readAsDataURL(file);
    });
  }
  async function upload(file) {
    let chart = mapping?.charts[get('chart').value];
    if (chart) {
      const latest = mapping.versions?.find(v => v.instance === chart.instance);
      chart = {...chart, effective:stamp('effective') || stamp('valid') ||
        (!latest?.removed && latest?.fingerprint === chart.fingerprint ? latest.effective : null)};
    } else {
      chart = {minutes:Number(get('minutes').value), effective:stamp('valid')};
      for (const key of ['strategy','instance','profile','account','zone','symbol','contract']) {
        chart[key] = get(key).value.trim();
        if (!chart[key]) throw Error('Enter the workbook mapping or choose a saved chart.');
      }
    }
    return {books:[{chart, xlsx:await readWorkbook(file)}]};
  }
  function progressText(state) {
    return 'Audit running · ' + state.elapsed + 's · ' + state.message;
  }
  async function followCapture(token) {
    while (true) {
      const state = await request('/workspace-progress/' + token);
      if (!state.message) {
        if (state.report) return request('/' + state.report);
        throw Error(state.error || 'Capture no longer active. Check saved audits.');
      }
      get('status').textContent = progressText(state);
      await new Promise(resolve => setTimeout(resolve, 700));
    }
  }
  async function captureWithProgress(payload) {
    if (!payload.generate) return request('/capture', payload);
    const token = crypto.randomUUID?.();
    if (!token) return request('/capture', payload);
    let active = true;
    let timer;
    async function poll() {
      try {
        const state = await request('/workspace-progress/' + token);
        if (active && state.message) get('status').textContent = progressText(state);
      } catch {
        // The capture response owns success or failure, independent of progress reads.
      }
      if (active) timer = setTimeout(poll, 1000);
    }
    get('status').textContent = 'Reading retained orders and saved configurations…';
    timer = setTimeout(poll, 350);
    try {
      return await request('/capture', {...payload, workspace_request:token});
    } finally {
      active = false;
      clearTimeout(timer);
    }
  }
  async function importAudit(local, prior) {
    await run(local ? 'Checking order evidence and generating strategy reports. This may take several minutes…' : 'Checking saved capture…', async () => {
      const plan = get('plan').files[0];
      const book = get('workbook').files[0];
      let payload = {expected_csv: plan ? await plan.text() : ''};
      if (book) payload.performance = await upload(book);
      if (local) {
        payload.generate = !book;
        if (prior) payload.recalculate = prior;
        else {
          if (get('period').value !== '24h') payload.period = get('period').value;
          if (customDates()) {
            payload.from_date = get('from').value;
            payload.through_date = get('through').value;
          }
        }
        if (!book && stamp('effective')) {
          payload.confirmed_hash = mapping?.hash;
          payload.effective = stamp('effective');
        }
      }
      if (!local) {
        const file = get('file').files[0];
        if (file.size > 64 * 1024 * 1024) throw Error('Capture exceeds 64 MiB.');
        const data = JSON.parse((await file.text()).replace(/^\uFEFF/, ''));
        payload.capture = data.evidence?.capture || data;
        if (!plan && data.evidence) payload.expected_csv = data.evidence.expected_csv;
        if (!book && data.evidence?.performance && !data.evidence.performance.books.some(b => b.replay))
          payload.performance = data.evidence.performance;
      }
      const report = await (local ? captureWithProgress(payload) : request('/import', payload));
      await history(report.id);
      await render(report);
      get('effective').value = '';
      get('workbook').value = '';
      if (local) await loadMapping();
    });
  }
  get('period').onchange = updateRange;
  get('from').onchange = updateRange;
  get('range').onsubmit = event => {
    event.preventDefault();
    importAudit(true);
  };
  get('import').onclick = () => importAudit(false);
  async function checkCharts() {
    if (busy || document.hidden || location.hash !== '#trade-audit') return;
    try { await loadMapping(true); }
    catch (error) {
      get('readiness').textContent = 'Chart check unavailable. ' + error.message;
      get('health').replaceChildren();
    }
  }
  get('refresh').onclick = checkCharts;
  window.setInterval(checkCharts, 60000);
  document.addEventListener('visibilitychange', checkCharts);
  get('file').onchange = controls;
  get('history').onchange = () => run('Loading audit…', async () => {
    if (get('history').value) await render(await request('/' + get('history').value));
  });
  function navigate() {
    if (location.hash === '#trade-audit') run('Loading saved audits…', async () => {
      const {token} = await request('/workspace-progress');
      if (token) {
        const result = await followCapture(token);
        await Promise.all([history(result.id), loadMapping()]);
        await render(result);
      } else await Promise.all([history(), loadMapping()]);
    });
  }
  window.addEventListener('hashchange', navigate);
  navigate();
})();
