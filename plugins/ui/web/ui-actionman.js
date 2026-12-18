// urn action-managers: tkt.ui.BaseAction's guard, render and callback, extended by name through tkt.ui.actionman; loaded after ui.js
(function (root) {
  'use strict';
  var ui = root.tktUi = root.tktUi || {};
  var QUALIFIED = /^[a-z][a-z0-9-]*\.[a-z][a-z0-9_-]*$/, OWN = ['when', 'extends'];
  var managers = {};

  // a param of the manager, else of the action, as an action's menu fields stay beside its ui
  function param(m, a, k) { return m[k] !== undefined ? m[k] : a[k]; }

  // the urn a run goes with, once its dialog is answered: its ask's params filled in, or confirm said yes; null when cancelled
  function asked(m, urn, a) {
    var ask = param(m, a, 'ask') || {}, confirm = param(m, a, 'confirm');
    if (!Object.keys(ask).length && !confirm) return Promise.resolve(urn);
    return ui.ask({ label: a.label || urn, text: typeof confirm === 'string' ? confirm : a.hint, fields: ask, go: a.go }).then(function (said) {
      if (!said) return null;
      var u = root.tkt.urn.load(urn);
      return String(new root.tkt.urn.Urn(u.kind, u.id, u.view || null, Object.assign({}, u.params, said)));
    });
  }

  // a run's feedback, from its click till its callback's promise ends: its element held off, and what its urn names on the page pulsing
  function feedback(urn, el, on) {
    if (ui.busy) ui.busy(el, on);
    if (ui.aimAt) ui[on ? 'aimAt' : 'unaim']('click ' + urn, urn);
  }

  var BaseAction = {
    // whether the action is offered for the urn: its urn patterns fit; an answer other than true goes to render
    when: function (urn, a) { return root.tkt.urn.fits(a.urn, urn); },
    // its element: a button of its icon and label, a string answer from the guard its tip
    render: function (urn, a, got) {
      var b = ui.iconButton(a.icon || 'wand', a.label || a.name);
      b.setAttribute('data-urn-action', urn);
      if (typeof got === 'string') { b.dataset.tip = got; b.title = got; b.setAttribute('aria-label', got); }
      return b;
    },
    // a click: the action run on the server on the urn; the promise it returns is how long its feedback lasts
    callback: function (urn, a) {
      var self = this;
      return asked(self, urn, a).then(function (run) {
        if (run == null) return;
        var opts = { icon: a.icon, label: a.label, action: a.name, plugin: a.plugin, agent: a.agent, model: a.model, ask: param(self, a, 'ask'), hint: a.hint, go: a.go, confirm: param(self, a, 'confirm') };
        return ui.runUrn(run, opts);
      });
    },
    // the guards from BaseAction's down to this manager's, each given the answer above it, stopping at the first falsy one
    guard: function (urn, a) { return BaseAction.when.call(this, urn, a); },
    // the action drawn for the urn: a promise of its element with its callback on a click, or null when a guard leaves it out; at says where it is drawn, as at.page for the whole page
    draw: function (urn, a, at) {
      var self = this;
      return Promise.resolve(self.guard(urn, a, at)).then(function (got) {
        if (!got) return null;
        var el = self.render(urn, a, got, at);
        if (el && typeof self.callback === 'function') el.addEventListener('click', function (e) {
          if (e && e.preventDefault) e.preventDefault();
          if (el.disabled) return;
          feedback(urn, el, true);
          Promise.resolve(self.callback(urn, a, el, e)).catch(function () {}).then(function () { feedback(urn, el, false); });
        });
        return el || null;
      });
    },
  };

  function named(name) {
    if (!managers[name]) throw new Error('no action-manager ' + name);
    return managers[name];
  }

  // a manager extending the one its overrides name, else BaseAction; its own guard after the inherited ones
  function extend(over) {
    var parent = over.extends ? named(over.extends) : BaseAction, m = Object.create(parent), own = over.when;
    Object.keys(over).forEach(function (k) { if (OWN.indexOf(k) < 0) m[k] = over[k]; });
    if (typeof own === 'function') m.guard = function (urn, a, at) {
      var self = this;
      return Promise.resolve(parent.guard.call(self, urn, a, at)).then(function (got) { return got ? own.call(self, urn, a, got, at) : got; });
    };
    return m;
  }

  // a manager by an action's ui: nothing, BaseAction; a qualified name, the one registered; an object, an extension of what it names; with overrides, one registered under the name
  function actionman(x, over) {
    if (x === undefined || x === null) return BaseAction;
    if (typeof x !== 'string') return extend(x);
    if (over === undefined) return named(x);
    if (!QUALIFIED.test(x)) throw new Error('not a qualified action-manager name: ' + x + '; one is <plugin>.<name>');
    return (managers[x] = extend(over));
  }

  // a manager by an action's ui, once the page's scripts have all had their turn to register theirs; it fails as actionman does after that
  actionman.ready = function (x) {
    try { return Promise.resolve(actionman(x)); } catch (e) {
      if (root.document && root.document.readyState === 'complete') return Promise.reject(e);
      return new Promise(function (ok) { root.addEventListener('load', ok); }).then(function () { return actionman(x); });
    }
  };

  ui.BaseAction = BaseAction;
  ui.actionman = actionman;
})(typeof window !== 'undefined' ? window : globalThis);
