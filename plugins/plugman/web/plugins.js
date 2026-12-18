// the plugins list's enabled switches: each form becomes a checkbox that writes the project's config and reports through a toast
(function () {
  var table = document.getElementById('tkt-plugins');
  if (!table) return;
  var base = table.getAttribute('data-base');
  var ui = window.tktUi;

  function toast(msg, kind, ms) {
    if (ui && ui.toast) ui.toast(msg, kind, ms); else if (kind === 'danger') alert(msg);
  }

  function setBox(label, box, name, on) {
    box.checked = on;
    label.title = on ? 'Disable' : 'Enable';
    box.setAttribute('aria-label', (on ? 'Disable ' : 'Enable ') + name);
  }

  function switchBox(name, on) {
    var label = document.createElement('label');
    label.className = 'tkt-wgt-toggle';
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.setAttribute('role', 'switch');
    setBox(label, box, name, on);
    box.addEventListener('change', function () {
      var act = box.checked ? 'enable' : 'disable';
      box.disabled = true;
      fetch(base + '/' + act, {
        method: 'POST', credentials: 'same-origin',
        headers: { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'json=1&name=' + encodeURIComponent(name)
      }).then(function (r) {
        return r.json().then(function (j) { if (!r.ok) throw new Error(j && j.error || 'http ' + r.status); return j; });
      }).then(function () {
        setBox(label, box, name, box.checked);
        toast((box.checked ? 'Enabled ' : 'Disabled ') + name + '; a restart picks up its menu and skin', 'success');
      }, function (e) {
        setBox(label, box, name, !box.checked);
        toast('Could not ' + act + ' ' + name + ': ' + e.message, 'danger', 10000);
      }).then(function () { box.disabled = false; });
    });
    label.append(box);
    return label;
  }

  // the card's tabs filter the chips: all of them, or the plugins of one origin; globals always shows
  function filter(tab) {
    var want = tab === 'project-config' ? 'project config' : /^origin=/.test(tab || '') ? tab.slice(7).replace(/-/g, ' ') : '';
    [].forEach.call(table.querySelectorAll('span.tkt-plugin[data-origin]'), function (chip) {
      chip.hidden = !!want && chip.dataset.name !== 'globals' && chip.dataset.origin !== want;
    });
    // a group heading hides when every chip under it is hidden
    [].forEach.call(table.querySelectorAll('.tkt-plugin-group'), function (head) {
      var shown = false;
      for (var n = head.nextElementSibling; n && !n.classList.contains('tkt-plugin-group'); n = n.nextElementSibling) shown = shown || !n.hidden;
      head.hidden = !shown;
    });
  }
  table.closest('.tkt-card').addEventListener('tkt-tab', function (e) { filter(e.detail.tab); });
  var active = table.closest('.tkt-card').querySelector('.tkt-tab-active');
  if (active) filter(active.dataset.tab);

  if (ui && ui.plugins) ui.plugins();
  [].forEach.call(table.querySelectorAll('span.tkt-plugin[data-switch]'), function (chip) {
    var slot = chip.querySelector('.tkt-plugin-enabled');
    if (slot) slot.replaceChildren(switchBox(chip.getAttribute('data-name'), chip.getAttribute('data-enabled') === 'on'));
  });
})();
