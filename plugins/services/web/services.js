// the services page, kept current in place: polls the state route, touches only the cells that changed, and rests while the tab is hidden
(function () {
  var table = document.getElementById('tkt-services');
  var ui = window.tktUi;
  if (!table || !ui || !ui.poll) return;
  if (ui.spa) ui.spa(table);
  var base = table.getAttribute('data-base');
  var poller = null;

  var ACTS = { start: ['Start the service', 'player-play'], stop: ['Stop the service', 'player-stop'], restart: ['Restart the service', 'refresh'] };
  function actButton(name, act) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'tkt-ui-iconbtn';
    var label = ACTS[act][0];
    var icon = document.createElement('span');
    icon.className = 'tkt-svc-icon';
    icon.setAttribute('aria-hidden', 'true');
    icon.style.setProperty('--tkt-icon', 'url("' + base.replace('/ext/tkt/plugin/', '/uv/plugin/') + '/icons/' + ACTS[act][1] + '.svg")');
    b.title = label;
    b.setAttribute('aria-label', label);
    b.append(icon);
    b.addEventListener('click', function () { run(name, act, b); });
    return b;
  }

  // the enabled switch: a checkbox that writes the project's config, then lets the next poll redraw the row
  function switchBox(name, on) {
    var label = document.createElement('label');
    label.className = 'tkt-wgt-toggle';
    label.title = on ? 'Enabled in the config, click to disable' : 'Disabled in the config, click to enable';
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.setAttribute('role', 'switch');
    box.setAttribute('aria-label', (on ? 'Disable ' : 'Enable ') + name);
    box.checked = on;
    box.addEventListener('change', function () { run(name, box.checked ? 'enable' : 'disable', box); });
    label.append(box);
    return label;
  }

  // a cell is rewritten only when its value changed, so nothing flickers between polls
  function set(cell, key, build) {
    if (!cell || cell.getAttribute('data-v') === key) return;
    cell.setAttribute('data-v', key);
    cell.replaceChildren.apply(cell, build());
  }

  // an empty slot is a muted dash, as the server draws it
  function dash() {
    var d = document.createElement('span');
    d.className = 'tkt-card-meta';
    d.textContent = '—';
    return d;
  }

  function text(v) { return v ? document.createTextNode(v) : dash(); }

  // a log is two icons: copy its full path, which the tooltip shows, and tail it
  function logTools(path) {
    var tail = ui.iconButton('search', 'Tail the log: ' + path);
    tail.addEventListener('click', function () { ui.log_tail(path); });
    return [ui.copyButton(path, 'Copy the log path: ' + path), tail];
  }

  function show(data) {
    (data.services || []).forEach(function (s) {
      var row = table.querySelector('tr[data-name="' + CSS.escape(s.name) + '"]');
      if (!row) return;
      set(row.querySelector('.tkt-service-state'), s.state, function () { return [ui.serviceDot(s.state)]; });
      set(row.querySelector('.tkt-svc-pid'), s.pid || '', function () { return [text(s.pid)]; });
      set(row.querySelector('.tkt-svc-port'), s.port || '', function () { return [text(s.port)]; });
      var on = s.enabled !== false;
      if (s.name !== 'tkt' && s.type === 'managed') set(row.querySelector('.tkt-service-enabled'), on ? 'on' : 'off', function () { return [switchBox(s.name, on)]; });
      set(row.querySelector('.tkt-svc-log'), s.log || '-', function () { return s.log ? logTools(s.log) : []; });
      var act = s.act || '';
      set(row.querySelector('.tkt-svc-act'), act, function () {
        if (!act) return [];
        return act === 'stop' ? [actButton(s.name, 'stop'), actButton(s.name, 'restart')] : [actButton(s.name, act)];
      });
    });
  }

  function poll() {
    if (poller) poller.stop();
    poller = ui.poll(base + '/state', show, { interval: 2000, until: function () { return false; } });
    poller.done.catch(function () { ui.toast('Lost touch with the server; the states shown may be stale', 'warning'); });
  }

  function run(name, act, button) {
    button.disabled = true;
    fetch(base + '/' + act, {
      method: 'POST', credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
      body: 'json=1&name=' + encodeURIComponent(name)
    }).then(function (r) {
      return r.json().then(function (j) { if (!r.ok) throw new Error(j && j.error || 'http ' + r.status); return j; });
    }).then(function () {
      var done = { start: 'Started ', stop: 'Stopped ', restart: 'Restarted ', enable: 'Enabled ', disable: 'Disabled ' };
      ui.toast(done[act] + name, 'success');
    }, function (e) {
      button.disabled = false;
      if (button.type === 'checkbox') button.checked = !button.checked;
      ui.toast('Could not ' + act + ' ' + name + ': ' + e.message, 'danger', 10000);
    }).then(poll);
  }

  // the forms the page was drawn with become script buttons, which report through toasts instead of leaving the page
  [].forEach.call(table.querySelectorAll('.tkt-svc-act form'), function (f) {
    var name = f.querySelector('input[name="name"]').value;
    f.replaceWith(actButton(name, f.getAttribute('action').split('/').pop()));
  });
  // the service chips are ui's, built now so the first poll finds their slots and draws the switches
  if (ui.services) ui.services();

  // the card's tabs filter the rows: all of them, or the services of one type
  function filter(tab) {
    var want = /^type=/.test(tab || '') ? tab.slice(5) : '';
    [].forEach.call(table.querySelectorAll('tbody tr[data-type]'), function (tr) { tr.hidden = !!want && tr.dataset.type !== want; });
  }
  table.closest('.tkt-card').addEventListener('tkt-tab', function (e) { filter(e.detail.tab); });
  filter(decodeURIComponent(location.hash.slice(1)));

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { if (poller) poller.stop(); poller = null; } else poll();
  });
  if (!document.hidden) poll();
})();
