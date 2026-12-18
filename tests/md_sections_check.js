// mdSections.outline in plugins/ui/web/md-sections.js over a stand-in window, under node: node tests/md_sections_check.js <md-sections.js>
const fs = require('fs'), vm = require('vm');
const win = {};
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), { window: win, document: { documentElement: { classList: { add() {}, remove() {} } } } });
const bad = [], md = win.mdSections;
if (!md || typeof md.outline !== 'function' || typeof md.attach !== 'function') bad.push('window.mdSections lacks outline and attach');
else {
  const strip = (n) => ({ id: n.id, level: n.level, children: n.children.map(strip) });
  const root = md.outline([{ id: 'a', level: 2 }, { id: 'a1', level: 3 }, { id: 'a2', level: 3 }, { id: 'b', level: 2 }, { id: 'b1', level: 4 }, { id: 'c', level: 1 }]);
  const want = { id: '', level: undefined, children: [
    { id: 'a', level: 2, children: [{ id: 'a1', level: 3, children: [] }, { id: 'a2', level: 3, children: [] }] },
    { id: 'b', level: 2, children: [{ id: 'b1', level: 4, children: [] }] },
    { id: 'c', level: 1, children: [] },
  ] };
  if (JSON.stringify(strip(root)) !== JSON.stringify(want)) bad.push('outline: ' + JSON.stringify(strip(root)));
  if (JSON.stringify(md.outline([]).children) !== '[]') bad.push('outline of nothing has children');
}
if (bad.length) { process.stderr.write(bad.join('\n') + '\n'); process.exit(1); }
