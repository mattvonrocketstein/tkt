// the project dboard's container types: each a tab's content from its data api, as a treegrid group of that tab's chips
(function () {
  var tkt = window.tkt = window.tkt || {}, types = tkt.dboardTypes = tkt.dboardTypes || {};
  function site(path) { return path.charAt(0) === '/' ? ((tkt.urn && tkt.urn.site) || '') + path : path; }
  function json(src) {
    return fetch(site(src), { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); });
  }
  // a container's chips as its group, headed by its label, which links to its tab; null for none, so the pane is left out
  function group(c, leads) {
    if (!leads.length) return null;
    return [{ name: c.label || c.type, path: c.type, href: c.href ? site(c.href) : undefined, kids: leads.map(function (el, i) { return { name: '', path: c.type + '/' + i, lead: el }; }) }];
  }
  // what a pane of favorites says when there are none, its link the full list
  function noFavorites(href) {
    var p = document.createElement('span');
    p.className = 'tkt-mk-none';
    p.append('No targets are favorite -- ', Object.assign(document.createElement('a'), { href: href, textContent: 'make some' }));
    return p;
  }
  // the Makefile's targets its src gives, each chip knowing the api its favorite button posts to and the full list's address
  types.targets = function (c) {
    var all = c.href ? site(c.href) : '';
    return json(c.src).then(function (d) {
      var chips = (d.targets || []).map(function (t) {
        var el = mkTarget(t);
        el.dataset.mkApi = site(c.src.replace(/\?.*$/, ''));
        el.dataset.mkAll = all;
        return el;
      });
      return group(c, chips.length || !all ? chips : [noFavorites(all)]);
    });
  };
  // the last favorite gone from a pane leaves the same line in its place
  document.addEventListener('tkt-mk-gone', function (e) {
    var body = e.target;
    if (!e.detail.all || body.querySelector('[data-mk-fav]')) return;
    body.insertRow().insertCell().append(noFavorites(e.detail.all));
  });
  // the actions its src lists, those of one origin when the container names it
  types.actions = function (c) {
    return json(c.src).then(function (d) {
      return group(c, (d.items || []).filter(function (a) { return !c.origin || a.origin === c.origin; }).map(function (a) { return window.tktUi.action(a); }));
    });
  };
  // the tools that fit its urn
  types.tools = function (c) {
    return window.tktUi.toolActions(c.urn).then(function (drawn) {
      return group(c, drawn.map(function (d) { return tkt.project.toolRow(d[0], d[1]); }));
    });
  };
})();
