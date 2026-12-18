// tkt.git.paths: source paths resolved against the tree's listing, with no page needed, so a server-side scan reads them as the page does
(function (root) {
  var EXT = /\.[A-Za-z][A-Za-z0-9]{0,7}$/;

  // a resolver over ix, the listing paths.json serves: a token's path and line in the tree, or null
  function paths(ix) {
    var files = {}, dirs = {}, byName = {};
    (ix.files || []).forEach(function (f) {
      files[f] = true;
      var name = f.slice(f.lastIndexOf('/') + 1);
      (byName[name] = byName[name] || []).push(f);
    });
    (ix.dirs || []).forEach(function (d) { dirs[d] = true; });

    // a project-relative path from an absolute one: under the root or an alias, else after the project folder's name
    function relative(p) {
      var roots = [ix.root].concat(ix.aliases || []), i, at;
      for (i = 0; i < roots.length; i++) if (p.indexOf(roots[i] + '/') === 0) return p.slice(roots[i].length + 1);
      at = p.lastIndexOf('/' + ix.name + '/');
      return at >= 0 ? p.slice(at + ix.name.length + 2) : p.replace(/^~?\/+/, '');
    }

    // the one indexed path a suffix names, a file before a folder; null when none or several
    function bySuffix(rel) {
      var name = rel.slice(rel.lastIndexOf('/') + 1), hits = (byName[name] || []).filter(function (f) {
        return f === rel || f.slice(-rel.length - 1) === '/' + rel;
      });
      if (hits.length === 1) return { path: hits[0], kind: 'file' };
      if (hits.length || rel.indexOf('/') < 0) return null;
      var ds = Object.keys(dirs).filter(function (d) { return d.slice(-rel.length - 1) === '/' + rel; });
      return ds.length === 1 ? { path: ds[0], kind: 'dir' } : null;
    }

    function resolve(token) {
      var m = /^(.*?)(?::(\d+)(?::\d+)?|#L(\d+)(?:-L?(\d+))?)?$/.exec(String(token).replace(/^(?:file|repo):\/\//i, '').replace(/[.,;:!?'"]+$/, ''));
      var p = m[1], line = (m[2] || m[3] || '') + (m[4] ? '-' + m[4] : ''), hit = null, rel;
      if (p.length < 3 || /^\/\//.test(p) || !(p.indexOf('/') >= 0 || (ix.bare && EXT.test(p)))) return null;
      rel = /^~?\//.test(p) ? relative(p) : p.replace(/^\.\//, '');
      rel = rel.replace(/\/+$/, '');
      if (/^[ab]\//.test(rel) && !dirs[rel.slice(0, 1)]) rel = rel.slice(2);
      if (!rel) return null;
      if (files[rel]) hit = { path: rel, kind: 'file' };
      else if (dirs[rel] && rel.indexOf('/') >= 0) hit = { path: rel, kind: 'dir' };
      else if (ix.partial && dirs[rel.split('/')[0]] && EXT.test(rel)) hit = { path: rel, kind: 'file' };
      else hit = bySuffix(rel);
      // a copy of the tree, as a worktree under scratch: its leading folders dropped while two or more segments remain
      for (var parts = rel.split('/'); !hit && parts.length > 2;) {
        parts.shift();
        if (files[parts.join('/')]) hit = { path: parts.join('/'), kind: 'file' };
      }
      if (hit) hit.line = hit.kind === 'file' ? line : '';
      return hit;
    }
    return { resolve: resolve, urn: function (hit) { return 'urn:tkt:src:git::' + hit.path; } };
  }

  root.tkt = root.tkt || {};
  root.tkt.git = root.tkt.git || {};
  root.tkt.git.paths = paths;
})(typeof window !== 'undefined' ? window : globalThis);
