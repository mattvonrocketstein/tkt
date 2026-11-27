// static's socket on the hub: a file server for one site, its name the arg; each line in asks for a path, each line out answers it
import * as std from 'std';

const { say, stdin, readBytes, base64 } = await import(std.getenv('HUB_LIB'));
const name = std.getenv('TKT_SOCKET_ARG') || '';
const sites = (JSON.parse(std.getenv('TKT_SOCKET_CONFIG') || '{}').sites) || {};
const project = std.getenv('TKT_PROJECT') || '/opt/project';
const TYPES = {
  html: 'text/html; charset=utf-8', htm: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8',
  js: 'text/javascript; charset=utf-8', mjs: 'text/javascript; charset=utf-8', json: 'application/json',
  map: 'application/json', txt: 'text/plain; charset=utf-8', md: 'text/plain; charset=utf-8', xml: 'application/xml',
  svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', gif: 'image/gif', webp: 'image/webp',
  ico: 'image/x-icon', woff: 'font/woff', woff2: 'font/woff2', ttf: 'font/ttf', pdf: 'application/pdf',
  webmanifest: 'application/manifest+json', wasm: 'application/wasm',
};

// a site's folder: the plugin's own for the plugin placeholder, an absolute path as given (one under zip is the binary's), else the project's
function root(path) {
  if (path.startsWith('{plugin}')) return (std.getenv('TKT_SOCKET_DIR') || '') + path.slice('{plugin}'.length);
  return path.startsWith('/') ? path : project + '/' + path.replace(/^\.\//, '');
}

const site = sites[name];
if (!site || !site.path) {
  say(JSON.stringify({ error: 'no site ' + JSON.stringify(name) + '; the sites are ' + Object.keys(sites).join(', ') }));
  std.exit(1);
}
const base = root(site.path).replace(/\/+$/, '');

function answer(id, rel) {
  let path = rel.split('?')[0].split('#')[0];
  try { path = decodeURIComponent(path); } catch (e) { }
  if (path.split('/').includes('..')) return { id, status: 400, type: TYPES.txt, body: '' };
  if (path === '' || path.endsWith('/')) path += 'index.html';
  let bytes = readBytes(base + '/' + path.replace(/^\/+/, ''));
  if (!bytes && !/\.[A-Za-z0-9]+$/.test(path)) { path += '/index.html'; bytes = readBytes(base + '/' + path.replace(/^\/+/, '')); }
  let status = 200;
  if (!bytes) { status = 404; path = '404.html'; bytes = readBytes(base + '/404.html') || new Uint8Array(0); }
  const ext = (/\.([A-Za-z0-9]+)$/.exec(path) || [])[1] || '';
  return { id, status, type: TYPES[ext.toLowerCase()] || 'application/octet-stream', body: base64(bytes) };
}

say(JSON.stringify({ ready: name, root: base, inject: site.inject || [] }));
stdin((line) => {
  let req;
  try { req = JSON.parse(line); } catch (e) { return; }
  say(JSON.stringify(answer(req.id, String(req.path || ''))));
});
