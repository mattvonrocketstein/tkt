// injected into a served site: each data-plugin hook adds a reference to that plugin's live page on this tracker
(function () {
  var base = (document.currentScript && document.currentScript.getAttribute('data-static-base')) || '';
  if (!base) return;
  var root = base.replace(/\/ext\/tkt\/plugin\/static$/, '');

  // the page's footnote list, made at the end of the hook's content when the page has none
  function references(hook) {
    var list = document.querySelector('div.footnote ol');
    if (list) return list;
    var div = document.createElement('div');
    div.className = 'footnote';
    div.appendChild(document.createElement('hr'));
    list = div.appendChild(document.createElement('ol'));
    hook.parentElement.appendChild(div);
    return list;
  }

  fetch(base + '/plugins.json').then(function (r) { return r.ok ? r.json() : {}; }).then(function (pages) {
    document.querySelectorAll('.plugin-intro[data-plugin]').forEach(function (intro) {
      var url = pages[intro.getAttribute('data-plugin')];
      if (!url) return;
      var p = intro.appendChild(document.createElement('p')), a = p.appendChild(document.createElement('a'));
      a.href = root + url;
      a.target = '_blank';
      a.textContent = 'Open on this tracker ↗';
    });
    document.querySelectorAll('.plugin-live[data-plugin]').forEach(function (hook) {
      var name = hook.getAttribute('data-plugin'), url = pages[name];
      if (!url) return;
      var li = document.createElement('li'), p = li.appendChild(document.createElement('p')), a = document.createElement('a');
      li.id = 'fn:live-' + name;
      a.href = root + url;
      a.target = '_blank';
      a.textContent = name + ' on this tracker';
      p.appendChild(a);
      references(hook).appendChild(li);
      document.querySelectorAll('h2.references[hidden]').forEach(function (h) { h.hidden = false; });
    });
  }, function () { });
})();
