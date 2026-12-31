"use strict";

window.auditPerformance = function (el, eastern, api, report, strategies, retry, check) {
  const result = report.performance;
  const box = el('section');
  box.id = 'audit-performance';
  const format = value => value == null ? '—' : typeof value === 'number'
    ? String(Number(value.toFixed(4))) : String(value);
  const time = value => value ? eastern(value) : '—';
  const chart = r => result.coverage[r.book].chart;
  const account = c => c.profile + ' / ' + c.account;
  function table(headers, rows) {
    const wrap = el('div'), grid = el('table');
    wrap.className = 'table-scroll';
    grid.className = 'data-table';
    const header = grid.createTHead().insertRow();
    for (const name of headers) header.append(el('th', name));
    const body = grid.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      tr.dataset.finding = row.status || '';
      for (const [index, value] of row.cells.entries()) {
        const cell = tr.insertCell();
        cell.dataset.label = headers[index];
        cell.append(value instanceof Node ? value : format(value));
      }
    }
    wrap.append(grid);
    return wrap;
  }
  function pair(first, second) {
    const p = el('div');
    p.append(el('strong', first), el('div', second));
    return p;
  }
  const top = el('div');
  top.className = 'report-downloads';
  const retryButton = el('button', 'Recalculate this window');
  retryButton.className = 'button secondary';
  retryButton.onclick = retry;
  top.append(el('h2', 'Expected vs actual executions'), retryButton);
  const summary = el('div');
  summary.className = 'audit-metrics';
  const overlaps = c => {
    if (!c.sha256) return false;
    const start = c.chart.provisional_before_effective ? Date.parse(report.start) :
      Math.max(Date.parse(report.start), Date.parse(c.chart.effective || report.start));
    const end = Math.min(Date.parse(report.end), Date.parse(c.chart.until || report.end));
    return start < end && Date.parse(c.start) < end && Date.parse(c.end) >= start;
  };
  const available = result.coverage.filter(overlaps).length;
  const independent = result.coverage.filter(s => s.replay);
  const shortened = independent.filter(s => s.freshness?.state === 'partial');
  const partial = independent.some(s => ['partial', 'gaps'].includes(s.freshness?.state)) ||
    available < result.coverage.length || strategies?.some(s => s.partial);
  const expected = available ? result.expected : 'Unknown';
  // Count agreement separately from the saved review of replay coverage.
  const provisionalMatch = r => r.status === 'Needs review' && r.provisional === 'Matched' &&
    (r.finding === 'Replay unqualified' || r.finding === 'Coverage unknown');
  const comparisonStatus = r => provisionalMatch(r) ? 'Matched' : r.status;
  const totals = new Map();
  let provisional = 0;
  for (const row of result.rows) {
    const key = comparisonStatus(row);
    totals.set(key, (totals.get(key) || 0) + 1);
    if (provisionalMatch(row)) provisional++;
  }
  for (const name of ['Expected', 'Matched', 'Discrepancy', 'Needs review', 'Pending']) {
    let label = name;
    if (name === 'Expected' && partial && available) label = 'Expected (partial)';
    if (name === 'Matched' && provisional) label = provisional === totals.get(name)
      ? 'Matched (provisional)' : 'Matched · ' + provisional + ' provisional';
    const item = pair(name === 'Expected' ? expected : totals.get(name) || 0, label);
    item.dataset.finding = name;
    summary.append(item);
  }
  const status = el('strong', result.complete ? 'Chart coverage available' : 'Incomplete audit');
  status.className = result.complete ? 'coverage-ok' : 'coverage-gap';
  box.append(top, el('p', 'From ' + time(report.start) + ' up to but excluding ' + time(report.end)), status,
    el('span', ' · ' + result.origin + ' · ' + available + ' of ' + result.coverage.length +
      ' chart histories overlap this range.'));
  if (result.workspace_status) box.append(el('p', result.workspace_status));
  if (shortened.length) {
    box.append(el('p', 'Partial replay · Expected executions cover completed chart bars only. ' +
      'Later orders and exits remain unverified. Recalculate this window when the missing data is available.'));
    const gaps = new Set();
    for (const info of shortened) {
      const tail = info.replay.market.missing_tail;
      for (const [symbol, source] of Object.entries(tail.sources)) {
        if (!source.missing_minutes) continue;
        gaps.add(symbol + ' · ' + source.missing_minutes + ' missing ' +
          (source.missing_minutes === 1 ? 'minute' : 'minutes') + ' · last available ' +
          time(source.last) + ' · required through ' + time(tail.last_required));
      }
    }
    for (const gap of gaps) box.append(el('p', gap));
  }
  if (report.comparison) {
    const {previous, before, after} = report.comparison;
    const link = el('a', 'Download previous report ' + previous.slice(0, 12));
    link.href = api + '/' + previous + '?download=true';
    const diff = el('details');
    diff.append(el('summary', 'Recalculation · ' + (JSON.stringify(before) === JSON.stringify(after) ?
      'same evidence summary' : 'evidence changed')), link,
      el('pre', JSON.stringify({before, after}, null, 2)));
    box.append(diff);
  }
  if (independent.length) {
    const qm = independent.map(s => s.replay).filter(r => r.quotemanager);
    if (qm.length) {
      const receipt = qm.find(r => r.quotemanager.status === 'exported')?.quotemanager;
      box.append(el('p', receipt ? 'QuoteManager · exported ' + time(receipt.started) + ' · ' +
        Object.keys(receipt.files).join(', ') : 'QuoteManager · ' + qm[0].quotemanager.status + ' · ' +
        (qm[0].issues[0] || 'Check the export task.')));
      const omitted = new Map();
      for (const replay of qm) {
        for (const [at, symbols] of Object.entries(replay.market.omitted_closes || {})) {
          for (const symbol of symbols) {
            if (!omitted.has(symbol)) omitted.set(symbol, new Set());
            omitted.get(symbol).add(at.slice(0, 10));
          }
        }
      }
      if (omitted.size) {
        box.append(el('p', 'Provisional replay skips missing 4:00 PM Central closes and any affected 15-minute candles. ' +
          'No prices were substituted. Later signals can change.'));
        for (const [symbol, days] of omitted) {
          box.append(el('p', symbol + ' · ' + [...days].sort().join(', ')));
        }
      }
      if (qm.some(r => r.market.observed_warmup)) box.append(el('p',
        'Historical warmup contains gaps. Expected executions are provisional. Review the missing minutes and Data2 timing in source evidence.'));
    }
    const qualified = independent.filter(s => s.replay.state === 'qualified').length;
    const covered = independent.filter(s => s.replay.market.minutes).length;
    box.append(el('p', 'Independent replay · ' + covered + ' of ' + independent.length +
      ' configurations with minute coverage · ' + qualified + ' qualified · ' + report.filled_orders +
      ' retained filled orders across accounts'));
    if (qualified < independent.length) {
      const replayed = independent.every(s => s.freshness?.state === 'covered' && overlaps(s));
      if (replayed && independent.some(s => s.replay.state === 'unqualified strategy')) {
        box.append(el('p', 'Minute data covers each replay interval. Unqualified strategies still need an independently reviewed historical comparison. Recalculating the same data cannot supply that evidence.'));
      }
      box.append(el('p', 'Review gaps below. Provisional comparisons cannot verify an execution or prove a missing order.'));
    }
  }
  if (result.changes?.length) {
    box.append(el('h3', 'Saved configuration changes'),
      table(['Strategy / instance', 'Previous', 'Current', 'Change'], result.changes.map(c => ({
        cells:[pair(c.strategy.replace(/^OFB_|_Signal$/g,''), c.instance), c.previous || '—', c.current || '—', c.field]
      }))));
  } else if (result.changes && result.workspace_sha256 && !result.issues.length) {
    box.append(el('p', 'No saved configuration changes detected.'));
  }
  const unlinked = result.coverage.filter(c =>
    c.issues?.includes('No chart-linked automation session in retained traces'));
  if (unlinked.length) {
    const names = [...new Set(unlinked.map(c => c.chart.strategy.replace(/^OFB_|_Signal$/g, '')))];
    box.append(el('p', 'AlphaQuest could not verify Auto Trading for ' + names.join(', ') +
      '. The retained logs lack a unique order link to each chart. Refreshing simulated history cannot restore that link.'));
  }
  const coverage = el('details');
  const sources = [];
  if (strategies?.length) {
    const overview = table(['Strategy / contract', 'Expected entries', 'Filled entries', 'Missing', 'Unexpected', 'Executions and coverage', 'Details'],
      strategies.map(s => {
        const c = chart(s);
        const review = el('button', 'Inspect');
        review.type = 'button';
        review.className = 'button secondary';
        review.setAttribute('aria-label', 'Inspect ' + c.strategy + ' on ' + c.account);
        review.onclick = () => inspect(s.book);
        const title = pair(c.strategy.replace(/^OFB_|_Signal$/g,''), c.contract + ' · ' + c.minutes + ' min');
        title.append(el('div', account(c)));
        title.append(el('div', c.instance));
        if (c.effective) title.append(el('div', (c.confirmed === false ? 'Observed ' : 'From ') + time(c.effective)));
        if (c.until) title.append(el('div', 'Until ' + time(c.until)));
        const extra = [s.discrepancies && s.discrepancies + (s.discrepancies === 1 ? ' discrepancy' : ' discrepancies'),
          s.reviews && s.reviews + ' for review', s.provisional && s.provisional + ' provisional',
          s.earlier_submissions && s.earlier_submissions + ' submitted before the window and filled within it',
          s.other_contract_entries && s.other_contract_entries + ' on other contracts'].filter(Boolean);
        const label = s.status === 'Discrepancy' ? s.reason :
          s.status === 'Needs review' ? 'Review · ' + s.reason : s.reason;
        const verdict = pair(['Matched','No trades expected'].includes(s.reason) ? s.reason : label, extra.join(' · '));
        verdict.append(el('div', s.history), el('div', s.account_coverage), el('div', s.automation));
        const replay = result.coverage[s.book].replay;
        if (replay) {
          verdict.append(el('div', 'Replay · ' + replay.state));
          if (replay.market.minutes) verdict.append(el('div', replay.market.minutes.toLocaleString() +
            ' minutes through ' + time(replay.market.last)));
          else if (result.coverage[s.book].sha256) verdict.append(el('div',
            s.expected_entries === 0 && result.coverage[s.book].events === 0 && !s.partial ?
              'Legacy simulation only · No trades expected' : 'Legacy evidence only'));
          const info = result.coverage[s.book];
          if (info.freshness?.state === 'partial') {
            verdict.append(el('div', 'Replayed through ' + time(info.end)));
            if (info.open_trades?.length) verdict.append(el('div', 'Simulated position open at cutoff · exit unknown'));
            if (info.pending) verdict.append(el('div', 'Simulated order pending at cutoff'));
          } else if (replay.issues.length) verdict.append(el('div', replay.issues[0]));
        }
        // Partial implies overlapping history. A null total here means zero entries in the covered period.
        const entries = s.partial ? (s.expected_entries ?? 0) + ' (partial)' : s.expected_entries ?? 'Unknown';
        return {status:s.status, cells:[title, entries,
          s.actual_entries, s.missing, s.unexpected, verdict, review]};
      }));
    overview.id = 'audit-overview';
    box.append(overview, el('p', 'Filled entries count distinct entry orders on this contract by fill completion time, including orders submitted earlier. Missing and unexpected counts include exits. A dash means the count is uncertain.'));
  }
  box.append(el('h3', 'Execution findings'), summary);
  for (const msg of result.issues) box.append(el('p', msg));
  if (provisional) box.append(el('p', 'Provisional matches agree with the simulation. ' +
    'Review the gaps in Report coverage and source evidence before relying on the replay.'));
  box.append(pnlSummary());

  function pnlSummary() {
    // Use the audit's existing trade links and quantity-weighted fill prices.
    // Never pair orders by time or combine trade numbers across chart versions.
    const groups = new Map();
    for (const r of result.rows) {
      if (r.trade == null) continue;
      const key = r.book + '/' + r.trade;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(r);
    }
    const trades = [];
    let included = 0;
    for (const legs of groups.values()) {
      const [entry, ...exits] = legs;
      const multiplier = chart(entry).point_value;
      if (!(multiplier > 0) || entry.role !== 'Entry' || !['Buy', 'Sell'].includes(entry.side) ||
          exits.some(r => r.role !== 'Exit' || r.side !== (entry.side === 'Buy' ? 'Sell' : 'Buy')) ||
          legs.some(r => comparisonStatus(r) !== 'Matched' || !Number.isFinite(r.price) ||
            !Number.isFinite(r.actual_price) || !(r.expected > 0) || r.filled !== r.expected) ||
          exits.reduce((sum, r) => sum + r.filled, 0) !== entry.filled) continue;
      // Signed cash flows in cents. Positive impact always increases gross P&L.
      const cash = (r, price) => (r.side === 'Buy' ? -1 : 1) * Math.round(price * r.filled * multiplier * 100);
      const total = field => legs.reduce((sum, r) => sum + cash(r, r[field]), 0);
      const expected = total('price'), actual = total('actual_price');
      const open = cash(entry, entry.actual_price) - cash(entry, entry.price);
      trades.push({book:entry.book, entry, exits, provisional:legs.some(provisionalMatch),
        expected, actual, impact:actual - expected, open, close:actual - expected - open});
      included += legs.length;
    }
    const section = el('section');
    section.id = 'audit-pnl';
    section.append(el('h3', 'Closed-trade P&L'));
    if (!trades.length) {
      section.append(el('p', 'No complete matched trades with both prices and a contract point value in this window.'));
      return section;
    }
    const usd = new Intl.NumberFormat('en-US', {style:'currency', currency:'USD'});
    const fields = ['expected', 'actual', 'impact', 'open', 'close'];
    const labels = ['Expected gross P&L', 'Actual gross P&L', 'Slippage impact', 'Entry impact', 'Exit impact'];
    const amounts = items => fields.map((field, i) => {
      const cents = items.reduce((sum, t) => sum + t[field], 0);
      return (i >= 2 && cents > 0 ? '+' : '') + usd.format(cents / 100);
    });
    const metrics = el('div');
    metrics.className = 'audit-metrics';
    amounts(trades).forEach((value, i) => {
      const item = pair(value, labels[i]);
      if (i >= 2 && value !== '$0.00') item.className = value.startsWith('+') ? 'positive' : 'negative';
      metrics.append(item);
    });
    const unverified = trades.filter(t => t.provisional).length;
    const excluded = result.rows.length - included;
    section.append(metrics, el('p', 'All charts · ' + trades.length + (trades.length === 1 ? ' matched trade' : ' matched trades') +
      (unverified ? ' · ' + unverified + ' provisional' : '') +
      (excluded ? ' · ' + excluded + (excluded === 1 ? ' execution row' : ' execution rows') + ' excluded from both totals' : '') +
      '. Gross USD before fees and commissions. Impact is actual minus expected. Positive values improve P&L. ' +
      'Price differences can also reflect timing or simulation assumptions.'));
    const details = el('details');
    details.append(el('summary', 'P&L by strategy and trade'));
    const byChart = new Map();
    for (const trade of trades) {
      if (!byChart.has(trade.book)) byChart.set(trade.book, []);
      byChart.get(trade.book).push(trade);
    }
    const strategy = t => chart(t).strategy.replace(/^OFB_|_Signal$/g, '');
    details.append(table(['Strategy / account', 'Trades', ...labels], [...byChart.values()].map(items => {
      const first = items[0], c = chart(first);
      return {cells:[pair(strategy(first) + ' · ' + c.contract, account(c) + ' · ' + c.instance),
        items.length, ...amounts(items)]};
    })));
    details.append(el('h4', 'Matched trades'), table(['Strategy / trade', 'Entry → exit', ...labels],
      trades.map(t => ({cells:[pair(strategy(t) + ' #' + t.entry.trade + (t.provisional ? ' (provisional)' : ''),
        account(chart(t)) + ' · ' + chart(t).contract),
        pair(t.entry.signal + ' → ' + t.exits.map(r => r.signal).join(', '),
          (t.entry.side === 'Buy' ? 'Long' : 'Short') + ' × ' + t.entry.filled + ' · ' + time(t.entry.due_at || t.entry.at)),
        ...amounts([t])]}))));
    section.append(details);
    return section;
  }

  const desktop = result.desktop;
  if (desktop) {
    const timeline = el('details');
    const sessions = desktop.sessions || [];
    const linked = sessions.filter(s => s.book != null).length;
    timeline.append(el('summary', 'Desktop history · ' + desktop.changes.length + ' contract changes · ' +
      linked + ' of ' + sessions.length + ' automation sessions linked'));
    for (const warning of desktop.warnings) timeline.append(el('p', warning));
    timeline.append(el('p', 'Retained account changes can explain a different contract. They do not establish the settings of an individual chart.'));
    if (desktop.changes.length) timeline.append(table(['Time (Eastern)', 'Account', 'From', 'To', 'Profile object', 'Source'],
      desktop.changes.map(e => ({cells:[time(e.at), account(e), e.previous, e.contract, e.object_id, e.file + ' line ' + e.line]}))));
    if (sessions.length) timeline.append(el('p', 'A controller start and its last observation bound the evidence. A missing stop leaves the end unknown. Unlinked sessions cannot identify a chart.'),
      table(['Account / strategy', 'Contract', 'Started (Eastern)', 'Last seen (Eastern)', 'Stopped (Eastern)', 'Link', 'Controller / source'],
        sessions.map(s => {
          const c = result.coverage[s.book]?.chart;
          return {cells:[c ? pair(account(c), c.strategy) : 'Unlinked', s.contract + ' · ' + s.minutes + 'm',
            time(s.start.at), time(s.last.at), time(s.stop?.at), s.order_id ? '#' + s.order_id : '—',
            pair(s.controller, s.start.file + ' line ' + s.start.line)]};
        })));
    box.append(timeline);
  }
  coverage.open = !strategies?.length && !result.complete;
  coverage.append(el('summary', 'Report coverage and source evidence'));
  for (const [i, info] of result.coverage.entries()) {
    const c = info.chart;
    const row = el('div');
    sources.push(row);
    row.className = 'audit-source';
    row.append(pair(c.strategy + ' · ' + c.contract, account(c) + ' · ' + c.instance),
      el('p', info.sha256 ? (info.source || 'Excel workbook') + ' · ' + time(info.start) + ' – ' + time(info.end) +
        ' · ' + (overlaps(info) ? info.events + ' in-window executions' : 'Outside selected range') : 'Expected history unavailable'));
    if (info.archived_from) {
      const original = el('a', 'Download source audit ' + info.archived_from.slice(0, 12));
      original.href = api + '/' + info.archived_from + '?download=true';
      row.append(el('p', 'History from a saved audit. No new calculation.'), original);
    }
    for (const issue of info.issues) row.append(el('p', issue));
    if (info.differences) row.append(table(['Setting', 'Expected on audit copy', 'Observed in snapshot'],
      info.differences.map(d => ({cells:[d.field, d.expected || '(blank)', d.observed || '(blank)']}))));
    if (info.session_close) row.append(el('p', 'History reaches the regular CME close at ' +
      time(info.session_close) + '. The selected window ends during a scheduled break.'));
    if (info.sha256 && !info.source) {
      const link = el('a', 'Download Excel workbook');
      link.href = api + '/' + report.id + '/workbooks/' + i;
      row.append(link);
    }
    if (info.replay) {
      const r = info.replay;
      const trace = el('details');
      trace.append(el('summary', 'Replay inputs, market data and qualification · ' + r.state));
      if (r.mapping) trace.append(table(['MultiCharts input','Original','Purpose','AlphaQuest field','Value'],
        r.mapping.rows.map(v => ({cells:[v.input,v.original,v.kind,v.parameter,v.value]}))));
      trace.append(el('pre', JSON.stringify(r, null, 2)));
      row.append(trace);
    }
    if (info.source === 'MultiCharts SDK positions' && info.sha256) {
      const label = el('label', 'Check saved SDK history against Excel (.xlsx)');
      const file = el('input'), output = el('div');
      file.type = 'file';
      file.accept = '.xlsx';
      output.setAttribute('aria-live', 'polite');
      label.append(file);
      row.append(label, output);
      file.onchange = async () => {
        if (!file.files.length) return;
        file.disabled = true;
        output.textContent = 'Checking the common history…';
        try {
          const x = await check(i, file.files[0]);
          const different = x.sdk_only + x.excel_only;
          const verdict = el('strong', different ? 'Executions differ' :
            x.matched ? 'Executions agree' : 'No executions to verify');
          verdict.className = !different && x.matched ? 'coverage-ok' : 'coverage-gap';
          output.replaceChildren(verdict, el('p', time(x.start) + ' – ' + time(x.end) + ' · ' +
            x.matched + ' identical · ' + x.sdk_only + ' SDK only · ' + x.excel_only + ' Excel only'));
          if (different) output.append(el('pre', JSON.stringify({
            first_10_sdk_only:x.sdk_examples, first_10_excel_only:x.excel_examples
          }, null, 2)));
        } catch (error) {
          output.textContent = error.message;
        } finally {
          file.value = '';
          file.disabled = false;
        }
      };
    }
    const detail = el('details');
    detail.append(el('summary', 'Configuration and source hashes'), el('pre', JSON.stringify({
      chart:c, settings:info.settings, source_sha256:info.sha256, workspace_sha256:result.workspace_sha256
    }, null, 2)));
    row.append(detail);
    coverage.append(row);
  }
  box.append(coverage);
  const filters = el('div'), body = el('div');
  filters.className = 'audit-filters';
  const choices = [];
  function select(label, read, values) {
    const field = el('label', label), input = el('select');
    input.add(new Option('All', ''));
    for (const v of new Set(values || result.rows.map(read))) input.add(new Option(v, v));
    field.append(input);
    filters.append(field);
    choices.push([input, read]);
  }
  select('Comparison status', comparisonStatus, ['Matched','Discrepancy','Needs review','Pending']);
  select('Comparison account', r => account(chart(r)));
  select('Comparison strategy', r => chart(r).strategy);
  select('Finding', r => r.finding);
  const priority = r => r.status === 'Discrepancy' ? 0 : provisionalMatch(r) ? 3 :
    r.status === 'Needs review' ? 1 : r.status === 'Pending' ? 2 : 4;
  const ranked = [...result.rows].sort((a,b) => priority(a) - priority(b));
  const focus = el('div'), toggle = el('button');
  focus.className = 'report-downloads';
  toggle.type = 'button';
  toggle.className = 'button secondary';
  let selected = null;
  let exceptions = ranked.some(r => priority(r) < 3) && ranked.some(r => priority(r) >= 3);
  toggle.onclick = () => {
    exceptions = !exceptions && !choices.some(([input]) => input.value);
    for (const [input] of choices) input.value = '';
    draw();
  };
  for (const [field] of choices) field.onchange = () => { exceptions = false; draw(); };
  function inspect(book) {
    selected = book;
    exceptions = false;
    for (const [input] of choices) input.value = '';
    draw();
    if (book != null && !ranked.some(r => r.book === book)) {
      coverage.open = true;
      sources[book].scrollIntoView({block:'center'});
    } else {
      focus.scrollIntoView({block:'center'});
    }
  }
  const quality = el('details');
  function evidence(r) {
    const detail = el('details');
    detail.append(el('summary', provisionalMatch(r) ? 'Matched (provisional) · ' + r.finding : r.finding));
    if (r.submission) detail.append(el('p', r.submission + ' · ' + r.kind +
      (r.level ? ' at ' + r.level : '') + ' · ' + r.qualification));
    if (r.other_accounts) detail.append(el('pre', JSON.stringify(r.other_accounts, null, 2)));
    const state = r.automation;
    if (state) {
      const session = desktop.sessions[state.session];
      const resumed = desktop.sessions[state.resumed];
      detail.append(el('p', 'Automation · ' + state.state +
        (session ? ' · controller ' + session.controller + ' linked by #' + session.order_id : '') +
        (resumed ? ' · stopped ' + time(session.stop.at) + ' · resumed ' + time(resumed.start.at) : '') +
        (state.contract ? ' · live ' + state.contract + ' · simulated ' + chart(r).contract : '')));
    }
    const change = desktop?.changes[r.contract_change];
    if (change) detail.append(el('p', 'Account contract changed from ' + change.previous + ' to ' +
      change.contract + ' at ' + time(change.at) + '. Verify the earlier chart settings.'));
    if (r.due_at) detail.append(el('p', 'Next-bar open ' + time(r.due_at) +
      ' · simulated bar close ' + time(r.at) + (r.opening_match ? ' · order generated near the open' : '')));
    if (r.number) detail.append(el('p', 'Simulated trade #' + r.trade + ' · execution #' + r.number +
      ' · ' + r.signal + ' · ' + r.side + ' ' + r.quantity + ' at ' + r.price));
    if (r.provisional) detail.append(el('p', 'Provisional result if this configuration applied at execution time — ' + r.provisional));
    for (const o of r.orders) detail.append(el('p', '#' + o.id + ' · ' + o.signal + ' · ' +
      o.side + ' ' + o.submitted + ' ' + o.symbol + ' · ' + o.kind + ' · ' + o.state +
      ' · submitted ' + time(o.generated) + ' · completed ' + time(o.final) + (o.reason ? ' · ' + o.reason : '')));
    if (!r.orders.length) detail.append(el('p', 'No uniquely linked execution. Check account history, chart settings and timing.'));
    if (r.finding === 'Execution model difference') detail.append(el('p', 'A simulated stop or limit fill does not establish an actual trigger. Check intrabar prices and order history.'));
    if (r.finding === 'Missing execution') detail.append(el('p', 'The backtest expected a fill. Check automation, the connection and optional decision evidence for the cause.'));
    return detail;
  }
  function draw() {
    const rows = ranked.filter(r => (selected == null || r.book === selected) && (!exceptions || priority(r) < 3)
      && choices.every(([input, read]) => !input.value || input.value === read(r)));
    toggle.textContent = exceptions || choices.some(([input]) => input.value) ? 'Show all executions' : 'Exceptions only';
    const c = result.coverage[selected]?.chart;
    const title = c ? c.strategy + ' · ' + account(c) : 'All charts';
    focus.replaceChildren(el('strong', title + ' · ' + rows.length + ' shown'), toggle);
    if (selected != null) {
      const reset = el('button', 'All charts');
      reset.type = 'button';
      reset.className = 'button secondary';
      reset.onclick = () => inspect(null);
      focus.append(reset);
      const issues = result.coverage[selected].issues;
      if (issues.length) focus.append(el('p', issues.join(' · ')));
    }
    body.replaceChildren(rows.length ? table(['Expected time (Eastern)', 'Account / strategy', 'Signal', 'Expected',
      'Submitted', 'Filled', 'Finding and evidence'], rows.map(r => ({status:comparisonStatus(r), cells:[
      time(r.due_at || r.at), pair(chart(r).account, chart(r).profile + ' · ' + chart(r).strategy),
      pair(r.signal || 'Unknown', [r.role, r.side, chart(r).contract].join(' · ')),
      r.expected, r.submitted, r.filled, evidence(r)]}))) : el('p', 'No comparisons in this view.'));
    quality.replaceChildren(el('summary', 'Execution quality for filtered comparisons'),
      el('p', 'Positive costs mean worse prices and reduce P&L. Dollars use filled contracts. Seconds measure completion relative to the displayed expected time.'),
      table(['Account', 'Signal', 'Expected price', 'Actual price', 'Points', 'Ticks', 'Cost (USD)', 'Seconds'],
        rows.filter(r => r.actual_price != null).map(r => ({cells:[chart(r).account, r.signal, r.price, r.actual_price,
          r.difference, r.ticks, r.dollars, r.seconds_from_due ?? r.seconds]}))));
  }
  draw();
  body.id = 'audit-executions';
  box.append(focus, filters, body, quality);
  const routes = el('details');
  routes.open = result.followers.some(r => r.status === 'Discrepancy');
  routes.append(el('summary', 'Mirroring · ' + result.followers.length + ' historical tickets'));
  if (result.followers.length) routes.append(table(['Follower','Signal','Allocated','Submitted','Filled','Finding','Journal evidence'],
    result.followers.map(r => ({status:r.status, cells:[account(r),r.signal,r.expected_fill,r.submitted,r.filled,r.finding,r.evidence]}))));
  else routes.append(el('p', 'No linked follower tickets in the retained history.'));
  box.append(routes);
  return box;
};
