// on a wiki page, its wiki actions (and template ones on templates/*) on the left of the submenu; the forms stay hidden so script.js handles each submit
(function () {
  var me = document.currentScript && document.currentScript.src;
  var mark = document.querySelector('meta[name="tkt-urn"]'), marked = mark && /^urn:tkt:wiki:(.+)$/.exec(mark.content);
  var name = marked ? decodeURIComponent(marked[1]) : new URLSearchParams(location.search).get('name');
  var bar = document.querySelector('.submenu');
  if (!me || !name || !bar) return;
  var drawn = [];

  // forms kept from another wiki page run on this one
  function fill(held) {
    Array.prototype.forEach.call(held.querySelectorAll('input[name=wiki_page], input[name=ctx_wiki_page]'), function (i) { i.value = name; });
  }

  function draw(all, held) {
    drawn.forEach(function (n) { n.remove(); });
    drawn = [held];
    // a template is not synced with itself, so its own page leaves the template sync out
    var forms = /^templates\//.test(name) ? Array.prototype.filter.call(all, function (f) { return !/\/run\/wiki-template-sync$/.test(f.getAttribute('action') || ''); }) : all;
    if (window.tktActionsSubmenu && window.tktActionsSubmenu(forms, name, null, ['Template'])) {
      bar.after(held);
      return;
    }
    // without the ui plugin they are a dropdown in the submenu
    if (!forms.length || !window.tktActionsMenu) return;
    var menu = window.tktActionsMenu(forms, { title: 'Actions for ' + name });
    bar.append(menu, held);
    drawn.push(menu);
  }

  // a template's page has the template actions too, so it keeps its own; script.js, which loads after this, holds what this calls
  function start() {
    var kind = /^templates\//.test(name) ? 'wiki-template' : 'wiki';
    if (window.tktActionsLoad) window.tktActionsLoad(kind, me.replace(/[^/]*$/, '') + 'buttons?wiki_page=' + encodeURIComponent(name), fill, draw);
  }
  if (window.tktActionsLoad) start(); else document.addEventListener('DOMContentLoaded', start);
})();
