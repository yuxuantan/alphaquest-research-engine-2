"use strict";

window.auditEvidence = function (el, eastern, view) {
  const value = x => x == null || x === '' ? 'Unknown' : String(x);
  function table(headings, rows) {
    const wrap = el('div');
    wrap.className = 'table-scroll';
    const grid = el('table');
    grid.className = 'data-table';
    const header = grid.createTHead().insertRow();
    for (const h of headings) header.append(el('th', h));
    const body = grid.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const item of row) tr.insertCell().textContent = value(item);
    }
    wrap.append(grid);
    return wrap;
  }
  function disclosure(title, build) {
    const details = el('details');
    details.append(el('summary', title));
    details.addEventListener('toggle', () => {
      if (details.open && details.children.length === 1) details.append(build());
    });
    return details;
  }
  function coverage() {
    return disclosure('Account coverage by signal (' + view.coverage.length + ' account checks)', () => {
      const box = el('div');
      box.append(el('p', view.unknown_coverage + ' reviewed orders have no linked decision, route or unique plan row. ' +
        'Follower quantities are journal totals for the logical order at capture. Prices use captured physical fills.'));
      if (view.coverage.length) box.append(table(
        ['Signal / strategy', 'Ticket or plan interval', 'Role', 'Profile / account', 'Expected', 'Filled', 'Average price', 'Finding / source'],
        view.coverage.map(c => [[c.signal, c.strategy].join(' / '), c.role === 'Plan' ?
          eastern(c.logical) + ' – ' + eastern(c.episode) : c.logical + ' / ' + c.episode,
          c.role, c.profile + ' / ' + c.account, c.expected, c.actual, c.price, c.finding + ' · ' + c.source])));
      return box;
    });
  }
  function comparisons(order, protection) {
    const sources = [];
    if (protection) sources.push([protection.source + ' · entry #' + protection.entry_id, protection]);
    if (order.decision) {
      const d = order.decision;
      sources.push(['Live decision · ' + d.signal + ' · ' + eastern(d.decision),
        {...d, quantity:d.expected, filled:d.expected_fill}]);
    }
    if (order.declaration) sources.push(['Named signal declaration ' + order.declaration.source_sha256.slice(0, 12), order.declaration]);
    for (const b of order.bindings) sources.push(['Router ' + b.role + ' · ' + b.destination, {...b, role: b.order_role}]);
    if (order.plan) sources.push(['Expected execution CSV', {...order.plan, filled: Number(order.plan.quantity), quantity: null}]);
    const rows = [];
    for (const [field, title] of Object.entries({side:'Side', role:'Order role', symbol:'Contract', kind:'Order type',
      quantity:'Submitted quantity', filled:'Filled quantity', limit:'Limit price', stop:'Stop price', price:'Average fill price'})) {
      const applicable = sources.filter(([, terms]) => terms[field] != null);
      if (!applicable.length) rows.push([title, null, order[field], 'No independent expectation']);
      for (const [source, terms] of applicable) {
        const label = field === 'role' && source.startsWith('Router follower') ? title + ' (SDK classification)' : title;
        rows.push([label, terms[field], order[field], source]);
      }
    }
    return table(['Field', 'Expected', 'Recorded', 'Expected value source'], rows);
  }
  function episode(o) {
    const ids = new Set(o.bindings.map(b => JSON.stringify([b.instance, b.episode])));
    return ids.size === 1 ? [...ids][0] : null;
  }
  function timeline(o) {
    const box = el('div');
    const scope = view.orders.filter(p => o.account?.trim() && o.symbol && p.account === o.account && p.profile === o.profile && p.symbol === o.symbol);
    const id = episode(o);
    let related = id ? scope.filter(p => episode(p) === id) : [];
    let title = 'Router trade episode';
    if (!related.length && o.oco && scope.length) {
      related = scope.filter(p => p.oco === o.oco);
      title = 'Native OCO group ' + o.oco;
    }
    if (!related.length) {
      related = scope.length ? scope : [o];
      title = scope.length ? 'Account and contract activity · trade linkage unknown' : 'Selected order only';
    }
    box.append(el('p', title));
    const events = [];
    for (const p of related) {
      const leg = [p.name || p.bindings[0]?.signal || 'Unattributed', p.bindings[0]?.order_role || p.role, p.side, p.kind].join(' · ');
      const event = (time, state, detail) => events.push([time, '#' + p.id, leg, state, detail]);
      event(p.generated, 'Submitted', p.quantity + ' contracts');
      if (p.broker_event) event(p.broker_event.time, p.broker_event.event, p.broker_event.detail);
      event(p.final || view.captured, p.final ? p.state : p.state + ' at capture',
        p.filled + ' filled' + (p.filled && p.price != null ? ' @ ' + p.price : ''));
    }
    events.sort((a,b) => Date.parse(a[0]) - Date.parse(b[0]));
    box.append(table(['Eastern time', 'Order', 'Signal / leg', 'Event', 'Detail'], events.map(e => [eastern(e[0]), ...e.slice(1)])));
    return box;
  }
  function detail(o, protection) {
    return disclosure('Order evidence', () => {
      const box = el('div');
      box.append(el('p', 'MultiCharts #' + o.id + ' · Broker ID ' + value(o.broker_id) + ' · OCO ' + value(o.oco)));
      if (!o.bindings.length && !o.plan && !o.decision) box.append(el('p', 'Intended account coverage unknown for this order.'));
      if (o.bindings.some(b => b.role === 'follower' && b.order_role && b.order_role !== o.role))
        box.append(el('p', 'The audit uses the router ticket role for this follower. MultiCharts can classify unmanaged exits as entries.'));
      if (o.broker_event) {
        const e = o.broker_event;
        box.append(el('p', [e.detail, eastern(e.time), 'Broker order ' + e.order_number, e.file + ' line ' + e.line].join(' · ')));
      }
      if (protection) {
        box.append(el('p', 'Native protection · entry #' + protection.entry_id + ' filled at ' +
          protection.entry_price + ' · distance ' + protection.distance + ' points · tick ' + protection.tick));
        if (protection.rounded_entry) box.append(el('p', 'Cancelled sibling #' + protection.cancelled_sibling_id +
          ' confirms the half-tick entry rounded to ' + protection.rounded_entry + '.'));
      }
      box.append(comparisons(o, protection), disclosure('Trade timeline', () => timeline(o)));
      return box;
    });
  }
  function automatic(audit) {
    const box = el('section');
    box.id = 'audit-automatic';
    box.append(el('h3', 'Expected vs actual'));
    for (const issue of audit.issues) box.append(el('p', issue));
    const intervals = audit.coverage;
    const gaps = intervals.filter(c => c.reason).length;
    box.append(disclosure('Chart coverage · ' + (intervals.length ? gaps + ' gaps' : 'unknown'), () =>
      table(['Account', 'Strategy / chart', 'Contract', 'From (Eastern)', 'Until (Eastern)', 'Evidence'],
        intervals.map(c => [[c.profile, c.account].join(' / '), [c.strategy, c.instance].join(' / '), c.symbol,
          eastern(c.start), eastern(c.end), c.reason || 'Live calculations and retained history']))));
    if (!audit.rows.length) {
      box.append(el('p', 'No recorded expectations in this window. Coverage outside observed intervals is unknown.'));
      return box;
    }
    const totals = new Map();
    for (const row of audit.rows) totals.set(row.finding, (totals.get(row.finding) || 0) + 1);
    box.append(el('p', [...totals].map(([finding, n]) => n + ' ' + finding).join(' · ')));
    const filter = el('select');
    filter.setAttribute('aria-label', 'Signal finding');
    filter.add(new Option('All signal findings', ''));
    for (const name of totals.keys()) filter.add(new Option(name, name));
    const accounts = el('select');
    accounts.setAttribute('aria-label', 'Signal account');
    accounts.add(new Option('All signal accounts', ''));
    const account = r => [r.profile, r.account || 'Account unknown'].join(' / ');
    for (const name of [...new Set(audit.rows.map(account))].sort()) accounts.add(new Option(name, name));
    const results = el('div');
    function draw() {
      const rows = audit.rows.filter(r => (!filter.value || filter.value === r.finding) &&
        (!accounts.value || accounts.value === account(r)));
      if (!rows.length) {
        results.replaceChildren(el('p', 'No decisions match these filters.'));
        return;
      }
      results.replaceChildren(table(['Profile / account', 'Signal / strategy', 'Decision / due (Eastern)',
        'Instruction', 'Expected order', 'Expected fill', 'Submitted', 'Filled', 'Finding', 'Evidence'],
        rows.map(r => [account(r), [r.signal, r.strategy, r.instance].filter(Boolean).join(' · '),
          [r.decision && eastern(r.decision), r.timing === 'next' ? 'Next bar' : r.timing, r.due_by && eastern(r.due_by)].filter(Boolean).join(' · '),
          [r.role, r.side, r.symbol, r.kind, r.stop != null && 'stop ' + r.stop, r.limit != null && 'limit ' + r.limit].filter(Boolean).join(' · '),
          r.expected, r.expected_fill ?? (r.role !== 'Follower' && r.kind && r.kind !== 'Market' ? 'Conditional' : null), r.submitted, r.filled,
          r.finding, [r.evidence, ...r.order_ids.map(id => '#' + id)].join(' · ')])));
    }
    filter.onchange = accounts.onchange = draw;
    draw();
    box.append(filter, accounts, results);
    return box;
  }
  return {coverage, detail, automatic};
};
