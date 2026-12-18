// the harness dboard's container type: one concern's rows from the harness data api, each a chip that links to its row on that concern's page
(function () {
  var tkt = window.tkt = window.tkt || {}, types = tkt.dboardTypes = tkt.dboardTypes || {};
  function site(path) { return path.charAt(0) === '/' ? ((tkt.urn && tkt.urn.site) || '') + path : path; }
  function at(c, name) { return site(c.href) + '#' + encodeURIComponent(name); }

  // a built chip's label as a link, as a chip given an address draws it
  function linked(chip, href) {
    var label = chip.querySelector('.tkt-wgt-label'), a = document.createElement('a');
    a.className = label.className;
    a.textContent = label.textContent;
    a.title = label.title;
    a.href = href;
    label.replaceWith(a);
    return chip;
  }

  // an engine's row as the engine chip, built from the span the engines page draws
  function engine(c, r) {
    var el = document.createElement('span'), svc = document.createElement('span'), d = svc.dataset;
    el.className = 'tkt-engine-chip';
    el.dataset.api = r.base_url;
    svc.className = 'tkt-service';
    svc.textContent = d.name = r.name;
    d.href = at(c, r.name);
    d.enabled = r.enabled ? 'on' : 'off';
    if (r.state) d.state = r.state;
    el.append(svc);
    return window.tktUi.engine(el);
  }

  // each concern's row as its treegrid node; a model's agents sit under it
  var NODES = {
    agents: function (c, r) { return { lead: window.tktUi.agent(Object.assign({}, r, { href: at(c, r.name) })) }; },
    classifiers: function (c, r) {
      var el = window.tktUi.agent(Object.assign({}, r, { href: at(c, r.name) }));
      el.title = el.title.replace(/^Agent/, 'Classifier');
      return { lead: el };
    },
    models: function (c, r, path) {
      var agents = site(c.href).replace(/\/models$/, '/agents'), chip = linked(window.tktUi.model({ id: r.id, urn: r.urn, mchat: r.urn }), at(c, r.id));
      // its name leads, as an agent's does, so the panes' names line up; its clip button follows
      var name = chip.querySelector('.tkt-wgt-label');
      name.parentNode.prepend(name);
      return {
        lead: chip,
        kids: r.agents.map(function (n) { return { name: n, path: path + '/' + n, href: agents + '#' + encodeURIComponent(n) }; })
      };
    },
    engines: function (c, r) { return { lead: engine(c, r) }; },
    roles: function (c, r) { return { lead: window.tktUi.chip.role(r.urn, { clip: true, description: r.summary, bot: r.bot }) }; }
  };

  types.harness = function (c) {
    return fetch(site(c.src), { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } }).then(function (r) { return r.json(); }).then(function (d) {
      var kids = (d[c.concern] || []).map(function (r, i) {
        var path = c.concern + '/' + i;
        return Object.assign({ name: '', path: path }, NODES[c.concern](c, r, path));
      });
      return kids.length ? [{ name: c.label || c.concern, path: c.concern, href: site(c.href), kids: kids }] : null;
    });
  };
})();
