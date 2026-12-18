// static's service worker: a request under site/name/ is answered by the hub's static socket for that site, not by fossil
importScripts('../hub/mux.js');

const BASE = self.location.pathname.replace(/\/sw\.js$/, '');
const SITES = BASE + '/site/';
const socks = {}, waiting = {}, injects = {};
let mux = null, next = 1;

function hub() {
  if (mux) return mux;
  mux = fetch(BASE.replace(/\/static$/, '/hub') + '/?format=json').then((r) => r.json()).then((o) => {
    if (!o.websocketd.up) throw new Error('the hub is down; tkt services start hub');
    return tktMux('ws://' + self.location.hostname + ':' + o.websocketd.port + '/_/mux');
  });
  mux.catch(() => { mux = null; });
  return mux;
}

// the site's socket, once its server says it is ready; one per site, shared by every page the worker serves
function site(name) {
  if (socks[name]) return socks[name];
  socks[name] = hub().then((m) => new Promise((ok, fail) => {
    const s = m.open('static', name);
    s.onmessage = (e) => {
      let r;
      try { r = JSON.parse(e.data); } catch (err) { return; }
      if (r.ready) { injects[name] = r.inject || []; return ok(s); }
      if (r.error) return fail(new Error(r.error));
      const w = waiting[r.id];
      if (w) { delete waiting[r.id]; w(r); }
    };
    s.onclose = (e) => { if (!e.reconnecting) delete socks[name]; };
  }));
  socks[name].catch(() => { delete socks[name]; });
  return socks[name];
}

// a site's configured files from the plugin's own folder, added to an html page before its head closes
function inject(bytes, files) {
  const tags = files.map((f) => {
    const src = BASE + '/' + f.replace(/^\/+/, '');
    return /\.css$/.test(f) ? '<link rel="stylesheet" href="' + src + '">' : '<script src="' + src + '" data-static-base="' + BASE + '" defer></script>';
  }).join('');
  const html = new TextDecoder().decode(bytes), at = html.search(/<\/head>/i);
  return at < 0 ? tags + html : html.slice(0, at) + tags + html.slice(at);
}

async function serve(name, path) {
  try {
    const s = await site(name);
    const id = String(next++);
    const r = await new Promise((ok, fail) => {
      waiting[id] = ok;
      s.send(JSON.stringify({ id, path }));
      setTimeout(() => { if (waiting[id]) { delete waiting[id]; fail(new Error('no answer for ' + path)); } }, 15000);
    });
    const bin = atob(r.body), bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const body = /^text\/html/.test(r.type) && (injects[name] || []).length ? inject(bytes, injects[name]) : bytes;
    return new Response(body, { status: r.status, headers: { 'Content-Type': r.type } });
  } catch (err) {
    return new Response('static: ' + err.message + '\n', { status: 502, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  }
}

self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (u.origin !== self.location.origin || !u.pathname.startsWith(SITES)) return;
  const rest = u.pathname.slice(SITES.length), i = rest.indexOf('/');
  if (i < 0) return e.respondWith(Response.redirect(u.pathname + '/' + u.search, 301));
  e.respondWith(serve(rest.slice(0, i), rest.slice(i + 1)));
});
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
