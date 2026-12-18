// on the omnibus, the new ticket form's triage row is a ticket chip whose dropdowns and tags set the form's own fields, kept hidden
(function () {
  var FILES = document.currentScript ? document.currentScript.src.replace(/\/tktnew\.js(\?.*)?$/, '') : '';
  function rich() {
    var ui = window.tkt && window.tkt.ui;
    return ui && ui.rich ? ui.rich() : fetch(FILES + '/rich').then(function (r) { return r.ok ? r.json() : {}; }).then(function (j) { return !!j.rich; });
  }
  function chip() {
    var ui = window.tkt && window.tkt.ui;
    var row = [].filter.call(document.querySelectorAll('.tkt-form .tkt-field'), function (r) {
      var s = r.querySelector(':scope > span'); return s && s.textContent.trim() === 'Triage';
    })[0];
    var box = row && row.querySelector('.tkt-fields');
    if (!ui || !ui.ticket || !box || box.classList.contains('tkt-chipped')) return;
    var o = { mark: false, edit: {} }, labels = [];
    [].forEach.call(box.querySelectorAll(':scope > label'), function (l) {
      var pick = l.querySelector('select'); if (!pick || !pick.name) return;
      var f = pick.name;
      o[f] = pick.value;
      o.edit[f] = {
        choices: [].map.call(pick.options, function (p) { return p.value; }).filter(Boolean),
        save: function (want) { pick.value = want; pick.dispatchEvent(new Event('change', { bubbles: true })); }
      };
      labels.push(l);
    });
    if (!labels.length) return;
    var tags = document.querySelector('.tkt-form input[name="tags"]'), tagRow = tags && tags.closest('.tkt-field');
    if (tagRow) {
      o.tags = tags.value;
      o.edit.tags = { save: function (want) { tags.value = want.join(' '); return want; } };
      tagRow.hidden = true;
    }
    box.classList.add('tkt-chipped');
    labels.forEach(function (l) { l.hidden = true; });
    box.append(ui.ticket(o));
  }
  rich().then(function (on) {
    if (!on) return;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', chip); else chip();
  }).catch(function () {});
  // the title takes the focus, so typing starts the ticket, unless something else already has it
  function focusTitle() {
    var t = document.querySelector('.tkt-form input[name="title"]');
    if (t && (!document.activeElement || document.activeElement === document.body)) t.focus({ preventScroll: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', focusTitle); else focusTitle();
})();
