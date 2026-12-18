// tkt.ui.BaseAction and tkt.ui.actionman over a stand-in ui, under node: node tests/actionman_check.js <urn.js> <ui-actionman.js> <case>
const fs = require('fs'), vm = require('vm');
const ran = [], made = [];
function button(icon, label) {
  const el = { icon, label, title: '', dataset: {}, on: {}, attrs: {} };
  el.addEventListener = (type, fn) => { (el.on[type] = el.on[type] || []).push(fn); };
  el.setAttribute = (k, v) => { el.attrs[k] = v; };
  el.click = () => (el.on.click || []).forEach((fn) => fn({ preventDefault() {}, stopPropagation() {} }));
  made.push(el);
  return el;
}
const ui = { _: {}, iconButton: button, runUrn: (urn, opts) => { ran.push({ urn, opts }); return Promise.resolve(); }, ask: () => Promise.resolve({}) };
const page = { tktUi: ui, tkt: { ui }, document: { readyState: 'complete' }, Promise, setTimeout };
page.window = page;
vm.createContext(page);
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), page);
vm.runInContext(fs.readFileSync(process.argv[3], 'utf8'), page);
const Base = ui.BaseAction, man = ui.actionman;
const URN = 'urn:tkt:ticket:abc', ACTION = { name: 'go', label: 'Go', icon: 'bolt', urn: ['urn:tkt:ticket:*'] };
const fails = (fn) => { try { fn(); return ''; } catch (e) { return String(e && e.message || e); } };
const tick = () => new Promise((ok) => setTimeout(ok, 0));

const CASES = {
  base_is_exported: async () => (Base && ['when', 'render', 'callback'].every((k) => typeof Base[k] === 'function') ? '' : 'tkt.ui.BaseAction lacks when, render and callback'),
  every_manager_extends_base: async () => {
    const a = man('test.a', {}), b = man('test.b', { extends: 'test.a' }), c = man({ extends: 'test.b' }), d = man({});
    return [a, b, c, d].every((m) => Base.isPrototypeOf(m)) ? '' : 'a manager does not extend BaseAction';
  },
  no_ui_is_base: async () => (man(undefined) === Base ? '' : 'an action with no ui is not BaseAction itself'),
  a_name_resolves_to_its_manager: async () => {
    const m = man('test.named', {});
    return man('test.named') === m ? '' : 'a registered name does not resolve to its manager';
  },
  an_unknown_name_fails_naming_it: async () => (/test\.nowhere/.test(fails(() => man('test.nowhere'))) ? '' : 'an unknown name did not fail naming it'),
  an_unqualified_name_is_refused: async () => (fails(() => man('bare', {})) ? '' : 'an unqualified name was registered'),
  an_unknown_base_fails: async () => (/test\.missing/.test(fails(() => man({ extends: 'test.missing' }))) ? '' : 'extending an unknown name did not fail naming it'),
  the_base_guard_is_the_urn_patterns: async () => {
    const m = man({});
    const on = await m.draw(URN, ACTION), off = await m.draw('urn:tkt:wiki:Home', ACTION);
    return on && off === null ? '' : 'drawn ' + !!on + ' on a fitting urn and ' + !!off + ' on another';
  },
  an_override_guard_runs_only_after_the_base_one: async () => {
    let asked = 0;
    const m = man({ when: () => { asked++; return true; } });
    const off = await m.draw('urn:tkt:wiki:Home', ACTION);
    return off === null && asked === 0 ? '' : 'an override guard ran, or drew, where the urn patterns do not fit';
  },
  an_override_guard_may_leave_it_out_async: async () => {
    const m = man({ when: () => Promise.resolve(null) });
    return (await m.draw(URN, ACTION)) === null ? '' : 'a guard answering null did not leave the action out';
  },
  a_guard_hands_its_answer_down_and_to_render: async () => {
    const seen = {};
    man('test.sinks', { when: () => ['note', 'draft'] });
    const m = man({ extends: 'test.sinks', when: (urn, a, got) => { seen.when = got; return got.slice(0, 1); }, render: (urn, a, got) => { seen.render = got; return button('x', 'y'); } });
    await m.draw(URN, ACTION);
    return JSON.stringify(seen) === JSON.stringify({ when: ['note', 'draft'], render: ['note'] }) ? '' : 'guard answers went ' + JSON.stringify(seen);
  },
  a_failed_guard_stops_the_ones_below_it: async () => {
    let asked = 0;
    man('test.closed', { when: () => false });
    const m = man({ extends: 'test.closed', when: () => { asked++; return true; } });
    return (await m.draw(URN, ACTION)) === null && asked === 0 ? '' : 'a guard below a failed one ran';
  },
  the_base_render_is_an_icon_button: async () => {
    const el = await man({}).draw(URN, ACTION);
    return el && el.icon === 'bolt' && el.label === 'Go' ? '' : 'the base render is not ui.iconButton of its icon and label';
  },
  a_click_runs_the_callback_with_its_element: async () => {
    const got = [];
    const el = await man({ callback: (urn, a, at) => got.push([urn, a.name, at]) }).draw(URN, ACTION);
    el.click();
    await tick();
    return got.length === 1 && got[0][0] === URN && got[0][1] === 'go' && got[0][2] === el ? '' : 'a click ran ' + got.length + ' callbacks, not one with its urn, action and element';
  },
  the_base_callback_runs_the_action_on_the_server: async () => {
    const el = await man({}).draw(URN, ACTION);
    el.click();
    await tick();
    return ran.length === 1 && ran[0].urn === URN && ran[0].opts.action === 'go' ? '' : 'the base callback did not ui.runUrn the urn with its action';
  },
  an_object_gives_its_manager_parameters: async () => {
    const seen = [];
    const own = man('test.bot', { sinks: ['draft'], when() { seen.push(this.sinks); return true; } });
    await man({ extends: 'test.bot', sinks: ['note'] }).draw(URN, ACTION);
    await own.draw(URN, ACTION);
    return JSON.stringify(seen) === JSON.stringify([['note'], ['draft']]) ? '' : 'parameters seen were ' + JSON.stringify(seen);
  },
};

const name = process.argv[4], run = CASES[name];
(run ? run() : Promise.resolve('no case ' + name)).then(
  (bad) => { if (bad) { process.stderr.write(name + ': ' + bad + '\n'); process.exit(1); } },
  (e) => { process.stderr.write(name + ': ' + (e && e.stack || e) + '\n'); process.exit(1); },
);
