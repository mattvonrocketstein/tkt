// tkt.mcp.browser, a notebook whose #mcp channel takes each line as a command against the gateway, and tkt.mcp.selector, its tree alone
(function () {
  'use strict';

  var HELP = [
    'Commands:',
    '  help [tool|template]     these commands, or a tool\'s or template\'s listing and schema',
    '  info                     the gateway and its protocol',
    '  ls [prompts|resources|templates|tools]',
    '  get <prompt> [json]      a prompt, with its arguments as a json object',
    '  read <uri>               a resource',
    '  call <tool> [json]       a tool, with its arguments as a json object',
  ].join('\n');

  // replies are markdown, so json and aligned text go in fences
  function fence(s, lang) { return '```' + (lang || '') + '\n' + s + '\n```'; }
  function shown(result, limit) {
    var json = typeof result !== 'string', lines = (json ? JSON.stringify(result, null, 2) : result).split('\n');
    var s = (lines.length > limit ? lines.slice(0, limit).concat(['… ' + (lines.length - limit) + ' more lines']) : lines).join('\n');
    return json ? fence(s, 'json') : s;
  }

  // a prompt's or tool's text parts as plain lines, anything else as json
  function text(result) {
    var parts = (result.messages || []).map(function (m) { return m.content; }).concat(result.content || [], result.contents || []);
    if (parts.length && parts.every(function (p) { return p && typeof p.text === 'string'; })) {
      return parts.map(function (p) { return p.text; }).join('\n');
    }
    return result;
  }

  function args(rest) {
    if (!rest) return {};
    try { return JSON.parse(rest); } catch (e) { throw new Error('the arguments are not a json object'); }
  }

  var LISTS = {
    prompts: function (c) { return c.listPrompts(); },
    resources: function (c) { return c.listResources(); },
    templates: function (c) { return c.listResourceTemplates(); },
    tools: function (c) { return c.listTools(); },
  };

  function ls(c, what) {
    var kinds = what ? [what] : Object.keys(LISTS);
    if (what && !LISTS[what]) throw new Error('ls takes one of ' + Object.keys(LISTS).join(', '));
    return Promise.all(kinds.map(function (k) { return LISTS[k](c); })).then(function (all) {
      return kinds.map(function (k, i) {
        var items = all[i];
        return k + ' (' + items.length + ')' + items.map(function (it) {
          return '\n  ' + (it.name || it.uri || it.uriTemplate) + (it.description ? '  ' + it.description : '');
        }).join('');
      }).join('\n');
    });
  }

  function handle(line) {
    // an item's listing and its content, as one reply
    function both(listed, key, content) {
      return Promise.all([listed, content]).then(function (r) {
        var meta = r[0].filter(function (it) { return it[key] === name; })[0];
        return (meta ? shown(meta, 40) + '\n\n' : '') + shown(text(r[1]), 80);
      });
    }
    var m =/^\s*(\S*)\s*(\S*)\s*(.*)$/.exec(line), cmd = m[1], name = m[2], rest = m[3].trim();
    if (!cmd || (cmd === 'help' && !name)) return fence(HELP);
    return globalThis.tktMcp().then(function (c) {
      if (cmd === 'help') return Promise.all([c.listTools(), c.listResourceTemplates()]).then(function (r) {
        var meta = r[0].filter(function (it) { return it.name === name; })[0]
          || r[1].filter(function (it) { return it.uriTemplate === name; })[0];
        if (!meta) throw new Error('no tool or template ' + name);
        return shown(meta, 80);
      });
      if (cmd === 'info') return shown(c.info, 40);
      if (cmd === 'ls') return ls(c, name).then(fence);
      if (!name) throw new Error(cmd + ' needs a name; help lists the commands');
      if (cmd === 'get') return both(c.listPrompts(), 'name', c.getPrompt(name, args(rest)));
      if (cmd === 'read') return both(c.listResources(), 'uri', c.readResource(name));
      if (cmd === 'call') return c.callTool(name, args(rest)).then(function (r) { return shown(text(r), 80); });
      throw new Error('no command ' + cmd + '; help lists them');
    });
  }

  var opts = {
    channel: '#mcp', title: 'MCP console', handle: handle,
    topic: 'tkt mcp: the gateway\'s prompts, resources and tools; help lists the commands',
    complete: function () { return ['help', 'info', 'ls', 'get', 'read', 'call']; },
  };

  var ROLE = /^roles\//;

  // a prompt's chat button opens its irc channel, when the session plugin is here
  function chat(kind, name) {
    var session = window.tkt && window.tkt.session;
    return kind === 'prompt' && session && session.chat
      ? [{ icon: 'message-circle', title: 'Chat about ' + name,
           click: function () { session.chat({ kind: 'mcp', primitive: 'prompts', name: name }); } }] : [];
  }

  // the notebook's branches: Right on a leaf gets, reads, or shows help for it, but never calls a tool
  function branch(label, list, run, kind, className) {
    return {
      label: label,
      load: function () {
        return globalThis.tktMcp().then(list).then(function (items) {
          return items.map(function (it) {
            var name = it.name || it.uri || it.uriTemplate;
            // a picked leaf's ref: a resource by its own uri, a prompt or tool by its urn
            var ref = kind === 'resource' || kind === 'template' ? (it.uri || it.uriTemplate) : 'urn:tkt:mcp:' + kind + 's:' + name;
            return { label: name, title: it.description || name, value: it, run: run && run(it), className: className, actions: chat(kind, name),
              pick: { kind: kind, ref: ref, item: it } };
          });
        });
      },
    };
  }
  opts.branches = [
    branch('Prompts', function (c) { return LISTS.prompts(c).then(function (all) { return all.filter(function (it) { return !ROLE.test(it.name); }); }); },
      function (it) { return 'get ' + it.name; }, 'prompt', 'tkt-harness-prompt'),
    branch('Roles', function (c) { return LISTS.prompts(c).then(function (all) { return all.filter(function (it) { return ROLE.test(it.name); }); }); },
      function (it) { return 'get ' + it.name; }, 'prompt', 'tkt-harness-prompt'),
    branch('Tools', LISTS.tools, function (it) { return 'help ' + it.name; }, 'tool', 'tkt-harness-tool'),
    branch('Resources', LISTS.resources, function (it) { return 'read ' + it.uri; }, 'resource'),
    branch('Resource templates', LISTS.templates, function (it) { return 'help ' + it.uriTemplate; }, 'template'),
  ];

  // each looks up tkt.ui when called, since the skin's ui.js loads after the page body
  var mcp = (window.tkt = window.tkt || {}).mcp = window.tkt.mcp || {};
  mcp.branches = opts.branches;
  mcp.browser = function (more) { return window.tkt.ui.notebook(Object.assign({}, opts, more)); };
  mcp.selector = function (more) { return window.tkt.ui.selector(Object.assign({ title: 'MCP', branches: opts.branches }, more)); };
  // a selector modal as a promise of the picked item's kind, ref and listing, or null
  mcp.pick = function (more) {
    return window.tkt.ui.selector.pick(Object.assign({ key: 'tkt-mcp-pick', title: 'Pick from MCP', branches: opts.branches }, more));
  };

  // the page's slot, else nothing until something asks
  function start() {
    var slot = document.querySelector('.tkt-mcp-browser'), state = document.querySelector('.tkt-mcp-state');
    if (slot) { window.tkt.ui.spa(slot); mcp.browser({ into: slot }); }
    var sel = document.querySelector('.tkt-mcp-selector'), out = sel && sel.querySelector('.tkt-mcp-picked');
    if (sel) mcp.selector({ into: sel, pick: function (v) { out.textContent = JSON.stringify({ kind: v.kind, ref: v.ref }); } });
    if (state) globalThis.tktMcp().catch(function (e) {
      state.textContent = 'no gateway: ' + (e.message || e);
      state.hidden = false;
      window.tkt.ui.toast(state.textContent, 'danger', 0);
    });
  }
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
