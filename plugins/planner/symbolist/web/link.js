// the way into symbolist from any page: tkt.symbolist's href, open and post, and the planner.symbolist action-manager that opens a file's view
(function () {
  var PAGE = 'urn:tkt:plugin:planner/symbolist';

  // a src urn's symbolist view, for a symbol of it when one is given, else at its lines
  function href(at, symbol) {
    var u = window.tkt.urn.load(String(at)), params = Object.assign({}, u.params);
    if (symbol) params.symbol = symbol;
    return window.tkt.ref.href(String(new window.tkt.urn.Urn(u.kind, u.id, 'symbolist', params)));
  }

  function open(at, symbol) { location.href = href(at, symbol); }

  // a src id's page by its provider's short route when it has one, else by id; a file at a ref always goes by id
  function srcHref(id, line) {
    var routes = window.TKT_ROUTES || {}, m = /^([a-z]+):([^:]*):(.*)$/.exec(String(id)), site = window.tkt.urn && window.tkt.urn.site || '';
    var short = m && !m[2] && routes['src/' + m[1]];
    var page = short ? short + '/' + m[3].split('/').map(encodeURIComponent).join('/') : (routes.src || '/ext/tkt/plugin/src') + '/?id=' + encodeURIComponent(id);
    return site + page + (line ? '#L' + line : '');
  }

  // a src urn's file as a path in the repo: a plugin's under plugins, fs and git by their own path; empty for any other
  function repoPath(at) {
    var m = /^urn:tkt:src:([a-z]+):([^:]*):(.*?)(#.*)?$/.exec(String(at || ''));
    if (!m) return '';
    if (m[1] === 'plugin') return 'plugins/' + m[2] + '/' + m[3];
    return m[1] === 'fs' || m[1] === 'git' ? m[3] : '';
  }

  // a microscope point's call graph, centered on its site in its file; empty when its file has no path in the repo
  function graph(point) {
    var path = repoPath(point.at), site = window.tkt.urn && window.tkt.urn.site || '';
    if (!path) return '';
    var q = new URLSearchParams({ path: path }), stem = path.replace(/^.*\//, '').replace(/\.[^.]*$/, '') + '.';
    var symbol = String(point.site || '');
    if (symbol.indexOf(stem) === 0) symbol = symbol.slice(stem.length);
    if (symbol) q.set('symbol', symbol);
    return site + '/graph/symbolist/callgraph.json?' + q;
  }

  // a microscope point, posted whole to the symbolist page, since its kind, note and confidence have no address
  function post(point) {
    var form = document.createElement('form'), field = document.createElement('input');
    form.method = 'post';
    form.action = window.tkt.ref.href(PAGE);
    form.hidden = true;
    field.type = 'hidden';
    field.name = 'point';
    field.value = JSON.stringify(point);
    form.append(field);
    document.body.append(form);
    form.submit();
  }

  window.tkt = window.tkt || {};
  window.tkt.symbolist = { href: href, open: open, post: post, graph: graph, page: PAGE, srcHref: srcHref };

  function init() {
    var ui = window.tktUi;
    if (!ui || !ui.actionman) return;
    ui.actionman('planner.symbolist', {
      // the file's view, at the page's own lines from its line query when the urn has none
      callback: function (urn) {
        var line = new URLSearchParams(location.search).get('line'), u = String(urn).replace(/;.*$/, '');
        open(line && u.indexOf('#') < 0 ? u + '#L' + line.replace('-', '-L') : u);
      },
    });
  }
  if (document.readyState === 'complete') init(); else window.addEventListener('load', init);
})();
