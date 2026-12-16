// BlockSmith store additions for index.html: package checking in the browser, and "sign the game in" (engine_callback).
// SPDX-License-Identifier: LGPL-2.1-or-later
// The browser check is for the developer's convenience only: the rules that count are enforced again by the database policies
// (supabase_store.sql) and by tools/build_hub_index.py, and the game checks every package when it installs it.
(function () {
  'use strict';
  const ALLOWED = ['lua', 'json', 'txt', 'md', 'conf', 'png', 'jpg', 'jpeg', 'ogg', 'wav', 'bbmodel', 'obj', 'b3d'];
  const RESERVED = ['default', 'base', 'clientmods', 'cache', 'saves', 'mods', 'games', 'lualib', 'api', 'server', 'servers'];
  const CONF = { mod: 'mod.conf', texturepack: 'pack.conf', game: 'game.conf' };
  const MAX_PACKAGE = 16 * 1024 * 1024, MAX_FILES = 4000;
  const KIND_FOR_CATEGORY = { mods: 'mod', textures: 'texturepack' };

  function parseConf(text) {
    const kv = {};
    String(text).split(/\r?\n/).forEach(function (line) {
      line = line.trim();
      if (!line || line[0] === '#' || line.indexOf('=') < 0) return;
      const i = line.indexOf('=');
      kv[line.slice(0, i).trim().toLowerCase()] = line.slice(i + 1).trim();
    });
    return kv;
  }

  // -> { ok, errors[], kind, id, title, author, version, license, description, files }
  async function inspectPackage(file) {
    const r = { ok: false, errors: [] };
    if (file.size > MAX_PACKAGE) { r.errors.push('Bigger than 16 MB (' + (file.size / 1048576).toFixed(1) + ' MB).'); return r; }
    if (!window.JSZip) { r.errors.push('The package checker did not load. Reload the page.'); return r; }
    let zip;
    try { zip = await JSZip.loadAsync(await file.arrayBuffer()); }
    catch (e) { r.errors.push('This is not a zip file.'); return r; }
    const names = Object.keys(zip.files).filter(function (n) { return !zip.files[n].dir; });
    if (!names.length) { r.errors.push('The package is empty.'); return r; }
    if (names.length > MAX_FILES) { r.errors.push('More than ' + MAX_FILES + ' files.'); return r; }
    const tops = {};
    names.forEach(function (n) { tops[n.split('/')[0]] = 1; });
    const topList = Object.keys(tops);
    if (topList.length !== 1) { r.errors.push('A package holds exactly one folder; this one holds ' + topList.length + '. Use the converter tool (zip2bsmod).'); return r; }
    const id = topList[0];
    if (!/^[a-z][a-z0-9_]{1,39}$/.test(id) || RESERVED.indexOf(id) >= 0) r.errors.push("The folder name '" + id + "' is not a valid id (lower case letters, digits, _; starts with a letter; not a reserved name).");
    const lower = {};
    names.forEach(function (n) {
      const parts = n.split('/');
      if (n.indexOf('\\') >= 0 || n[0] === '/' || parts.indexOf('..') >= 0 || parts.some(function (p) { return p[0] === '.'; })) { r.errors.push('A file name is not allowed: ' + n); return; }
      const last = parts[parts.length - 1];
      const ext = last.indexOf('.') >= 0 ? last.split('.').pop().toLowerCase() : '';
      if (ALLOWED.indexOf(ext) < 0) r.errors.push('A file type is not allowed: ' + n);
      if (lower[n.toLowerCase()]) r.errors.push('Two files differ only by capital letters: ' + n);
      lower[n.toLowerCase()] = 1;
    });
    const confs = Object.keys(CONF).filter(function (k) { return zip.files[id + '/' + CONF[k]]; });
    if (confs.length !== 1) { r.errors.push('The folder needs exactly one of mod.conf, pack.conf, game.conf.'); return r; }
    const kind = confs[0];
    const kv = parseConf(await zip.files[id + '/' + CONF[kind]].async('string'));
    ['title', 'author', 'license', 'version'].forEach(function (k) { if (!kv[k]) r.errors.push(CONF[kind] + ' needs a ' + k + ' line.'); });
    if (kv.version && !/^\d+(\.\d+){0,3}$/.test(kv.version)) r.errors.push("The version must be numbers and dots (1.2.0), not '" + kv.version + "'.");
    if (kind === 'texturepack' && names.some(function (n) { return n.toLowerCase().endsWith('.lua'); })) r.errors.push('A texture pack holds no Lua files.');
    Object.assign(r, { kind: kind, id: id, title: kv.title || '', author: kv.author || '', version: kv.version || '', license: kv.license || '',
                       description: kv.description || '', files: names.length });
    r.ok = r.errors.length === 0;
    return r;
  }

  // The publish form: what the selected category needs. Throws a readable Error when the file can't be published.
  async function requirePackageOk(file, category) {
    const ext = (file.name.split('.').pop() || '').toLowerCase();
    const want = KIND_FOR_CATEGORY[category];
    if (!want) return null;                                   // worlds, skins, blueprints: not game packages (yet)
    if (ext !== 'bsmod') throw new Error('Mods and texture packs are published as .bsmod files. Turn your zip into one with the converter tool (tools/zip2bsmod_gui.py), then upload that.');
    const r = await inspectPackage(file);
    if (!r.ok) throw new Error('This package would not install: ' + r.errors[0] + (r.errors.length > 1 ? ' (+' + (r.errors.length - 1) + ' more)' : ''));
    if (r.kind !== want) throw new Error('This is a ' + r.kind + ' but the category says ' + category + '. Change the category or the file.');
    return r;
  }

  // shows the result under the file picker
  async function onPackageChosen(input) {
    const box = document.getElementById('pub-check');
    if (!box) return;
    const file = input.files && input.files[0];
    if (!file) { box.textContent = ''; return; }
    const ext = (file.name.split('.').pop() || '').toLowerCase();
    if (ext !== 'bsmod' && ext !== 'zip') { box.textContent = ''; return; }
    box.className = 'text-xs text-slate-400'; box.textContent = 'Checking...';
    const r = await inspectPackage(file);
    if (ext === 'zip' && !r.ok) { box.className = 'text-xs text-amber-400'; box.textContent = 'A plain zip is not a BlockSmith package yet: ' + r.errors[0] + ' Use the converter tool to make a .bsmod.'; return; }
    if (r.ok) {
      box.className = 'text-xs text-emerald-400';
      box.textContent = 'OK: ' + r.kind + " '" + r.id + "' v" + r.version + ' by ' + r.author + ' (' + r.license + '), ' + r.files + ' files. The game can install this.';
      const t = document.getElementById('pub-title'); if (t && !t.value) t.value = r.title;
      const d = document.getElementById('pub-desc'); if (d && !d.value && r.description) d.value = r.description.slice(0, 220);
      const c = document.getElementById('pub-category'); if (c) c.value = r.kind === 'texturepack' ? 'textures' : (r.kind === 'mod' ? 'mods' : c.value);
    } else {
      box.className = 'text-xs text-red-400';
      box.textContent = r.errors.slice(0, 4).join(' ');
    }
  }

  // -------------------------------------------------------------------------
  // The game signs in through the browser:  <site>/?engine_callback=http://127.0.0.1:<port>/auth&state=<random>
  // After the player is signed in here and presses "Allow", the browser goes to
  //   http://127.0.0.1:<port>/auth?state=<same state>&token=<access token>&user=<username>
  // Only a loopback address (the player's own computer) is accepted, and the player must press the button: a link on another
  // site can't sign anybody's game in by itself.
  // -------------------------------------------------------------------------
  function engineRequest() {
    const q = new URLSearchParams(window.location.search);
    const cb = q.get('engine_callback') || '', state = q.get('state') || '';
    const m = /^http:\/\/(127\.0\.0\.1|localhost):(\d{4,5})\/auth$/.exec(cb);
    if (!m || !/^[A-Za-z0-9_-]{16,128}$/.test(state)) return null;
    const port = Number(m[2]);
    if (port < 1024 || port > 65535) return null;
    return { url: cb, state: state };
  }

  async function showEngineBanner() {
    const req = engineRequest();
    if (!req) return;
    let host = document.getElementById('engine-signin-banner');
    if (!host) {
      host = document.createElement('div'); host.id = 'engine-signin-banner';
      host.style.cssText = 'position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:9999;max-width:92vw;background:#0f172a;border:1px solid #38bdf8;border-radius:12px;padding:14px 18px;color:#fff;font:14px system-ui,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.5)';
      document.body.appendChild(host);
    }
    const { data } = await supabaseClient.auth.getSession();
    const session = data && data.session;
    host.textContent = '';
    const msg = document.createElement('div'); msg.style.marginBottom = '8px';
    const row = document.createElement('div'); row.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap';
    function btn(text, bg, fn) { const b = document.createElement('button'); b.textContent = text; b.style.cssText = 'padding:6px 14px;border-radius:8px;border:0;font-weight:700;cursor:pointer;background:' + bg + ';color:#020617'; b.onclick = fn; row.appendChild(b); }
    if (!session) {
      msg.textContent = 'The BlockSmith game wants to sign in. Sign in here first, then come back to this page.';
      btn('Sign in', '#38bdf8', function () { if (window.switchMainTab) window.switchMainTab('account'); host.style.display = 'none'; });
    } else {
      const name = (typeof appState !== 'undefined' && appState.profile && appState.profile.username) || session.user.email;
      msg.textContent = 'Let the BlockSmith game on this computer sign in as ' + name + '?';
      btn('Allow', '#34d399', function () {
        const u = new URL(req.url);
        u.searchParams.set('state', req.state);
        u.searchParams.set('token', session.access_token);
        u.searchParams.set('user', name);
        window.location.href = u.toString();
      });
      btn('Cancel', '#94a3b8', function () { host.remove(); });
    }
    host.appendChild(msg); host.appendChild(row);
  }

  window.inspectPackage = inspectPackage;
  window.requirePackageOk = requirePackageOk;
  window.onPackageChosen = onPackageChosen;
  window.showEngineBanner = showEngineBanner;
  window.__bsmodWeb = { parseConf: parseConf, engineRequest: engineRequest };
  if (typeof module !== 'undefined') module.exports = window.__bsmodWeb;
})();
