// the Tools tab: the page's Tools dropdown as a list, one chip a tool in a Makefile target chip's manner
(function () {
  // the tool's own button as the chip's play button, its own icon moved beside it as the chip's kind
  function row(a, btn) {
    var ui = window.tktUi, item = document.createElement('div'), chip = document.createElement('span'), lhs = document.createElement('span');
    var kind = document.createElement('span'), label = document.createElement('code'), tag = [].concat(a.tags || [])[0], label_text = a.label || a.name;
    item.className = 'tkt-mk-target tkt-newspaper-item';
    chip.className = 'tkt-wgt tkt-action-chip tkt-mk-chip tkt-tool-chip tkt-no-ref';
    lhs.className = 'tkt-wgt-lhs';
    kind.className = 'tkt-mk-kind';
    kind.title = 'tool';
    kind.append.apply(kind, [].slice.call(btn.childNodes));
    btn.append(ui.icon('player-play', 'services'));
    btn.classList.add('tkt-action-run', 'tkt-mk-play');
    btn.title = 'Run: ' + label_text;
    btn.setAttribute('aria-label', btn.title);
    label.className = 'tkt-wgt-label';
    label.textContent = label_text;
    label.title = 'Tool ' + a.name;
    lhs.append(btn, kind, label);
    if (tag && tag !== 'tools') lhs.append(Object.assign(document.createElement('span'), { className: 'tkt-action-scope', textContent: tag, title: 'Group: ' + tag }));
    chip.append(lhs);
    item.append(chip);
    if (a.hint) {
      var docs = document.createElement('button'), doc = document.createElement('p');
      docs.type = 'button';
      docs.className = 'tkt-mk-docs';
      docs.title = 'Show Docs';
      docs.setAttribute('aria-expanded', 'false');
      docs.append(ui.icon('info-circle'));
      doc.className = 'tkt-mk-doc';
      doc.hidden = true;
      doc.textContent = a.hint;
      lhs.append(docs);
      item.append(doc);
    }
    return item;
  }
  window.tkt = window.tkt || {};
  window.tkt.project = Object.assign(window.tkt.project || {}, { toolRow: row });
  function fill() {
    var list = document.querySelector('.tkt-tools-list'), ui = window.tktUi;
    if (!list || !ui || !ui.toolActions) return;
    ui.toolActions(list.dataset.urn).then(function (drawn) {
      list.replaceChildren.apply(list, drawn.map(function (d) { return row(d[0], d[1]); }));
      list.closest('.tkt-tab-panel').querySelector('.tkt-tools-none').hidden = drawn.length > 0;
      list.dispatchEvent(new CustomEvent('tkt-mk-drawn', { bubbles: true }));
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fill); else fill();
})();
