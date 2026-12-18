// on a ticket's page, its ticket actions on the left of the submenu; the forms stay hidden so script.js handles each submit
(function () {
  var me = document.currentScript && document.currentScript.src;
  var title = document.querySelector('#rsrc-title[data-kind=ticket]');
  if (!me || !title) return;
  var mark = document.querySelector('meta[name="tkt-urn"]');
  var m = (mark && /^urn:tkt:ticket:([0-9a-f]+)/i.exec(mark.content)) || location.pathname.match(/\/tktview\/([0-9a-f]+)/) || location.search.match(/[?&]name=([0-9a-f]+)/);
  if (!m) return;
  var id = m[1].slice(0, 10), drawn = [];

  // forms kept from another ticket's page run on this one
  function fill(held) {
    Array.prototype.forEach.call(held.querySelectorAll('input[name=ticket]'), function (i) { i.value = id; });
  }

  function draw(all, held) {
    drawn.forEach(function (n) { n.remove(); });
    drawn = [held];
    var forms = all;
    if (window.tktActionsSubmenu && window.tktActionsSubmenu(forms, 'ticket ' + id)) {
      title.insertAdjacentElement('afterend', held);
      return;
    }
    // without the ui plugin there is no submenu to add to, so they are a dropdown in a row under the title
    if (!forms.length || !window.tktActionsMenu) return;
    var row = document.createElement('div');
    row.id = 'tkt-actions-row';
    row.append(window.tktActionsMenu(forms, { title: 'Actions for ticket ' + id }), held);
    title.insertAdjacentElement('afterend', row);
    drawn.push(row);
  }

  // script.js, which loads after this, holds what this calls
  function start() {
    if (window.tktActionsLoad) window.tktActionsLoad('ticket', me.replace(/[^/]*$/, '') + 'buttons?ticket=' + id, fill, draw);
  }
  if (window.tktActionsLoad) start(); else document.addEventListener('DOMContentLoaded', start);
})();
