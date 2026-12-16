const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1200, height: 900 } }); const pg = await ctx.newPage();
  const errs = []; pg.on('pageerror', e => errs.push('pageerror ' + e.message)); pg.on('console', m => { if (m.type() === 'error') errs.push('console ' + m.text()); });
  const rows = [
    { id: 'c1', author_id: 'u1', title: 'Cool Mod', slug: 'cool', category: 'mods', pricing_model: 'free', price_cents: 0, package_url: 'https://x.supabase.co/storage/v1/object/public/packages/u1/cool.bsmod', sha256_hash: 'ab'.repeat(32), downloads: 4, description: 'Does cool things', pkg_license: 'MIT', pkg_version: '1.2', profiles: { username: 'Gerold' } },
    { id: 'c2', author_id: 'u1', title: 'Old Row', slug: 'old', category: 'textures', pricing_model: 'fixed', price_cents: 300, package_url: 'u1/old.zip', sha256_hash: 'cd'.repeat(32), downloads: 0, profiles: { username: 'Gerold' } } ];
  const calls = [];
  await pg.route('**/*', route => {
    const u = route.request().url();
    if (u.startsWith('file:') || u.startsWith('data:') || u.startsWith('http://localhost')) return route.continue();
    if (u.includes('tailwindcss')) return route.fulfill({ contentType: 'text/javascript', body: 'window.tailwind={};' });
    if (u.includes('supabase-js')) return route.fulfill({ contentType: 'text/javascript', body: `
      window.__calls = [];
      const q = (rows) => { const o = { select: () => o, order: () => o, eq: () => o, in: () => o, upsert: () => o, insert: () => o, update: (v) => { (window.__calls = window.__calls || []).push(['update', v]); return o; }, delete: () => o, maybeSingle: async () => ({ data: null }), single: async () => ({ data: null }), then: (f) => f({ data: rows, error: null }) }; return o; };
      window.supabase = { createClient: () => ({
        auth: { getSession: async () => ({ data: { session: { access_token: 'TOK', user: { id: 'u1', email: 'a@b.c', created_at: '2026-01-01' } } } }), onAuthStateChange: () => {}, signOut: async () => {} },
        from: (t) => t === 'creations' ? q(${JSON.stringify(rows)}) : q([]),
        rpc: async (n, a) => { window.__calls.push(['rpc', n, a]); return { error: null }; },
        storage: { from: (bk) => ({ upload: async (p) => { (window.__calls = window.__calls || []).push(['upload', bk, p]); return { error: null }; }, getPublicUrl: (p) => ({ data: { publicUrl: 'https://x.supabase.co/storage/v1/object/public/packages/' + p } }) }) },
        functions: { invoke: async () => ({}) } }) };` });
    if (u.includes('three.js')) return route.fulfill({ contentType: 'text/javascript', body: '' });
    if (u.includes('jszip')) return route.fulfill({ contentType: 'text/javascript', body: fs.readFileSync('/tmp/gl/njs/node_modules/jszip/dist/jszip.min.js', 'utf8') });
    return route.fulfill({ status: 204, body: '' });
  });
  await pg.goto('file:///tmp/claude-0/s/site/free.html?engine_callback=http://127.0.0.1:49152/auth&state=abcdefghijklmnop1234');
  await pg.waitForTimeout(800);
  await pg.evaluate(() => switchMainTab('hub')).catch(() => {});
  await pg.waitForTimeout(300);
  console.log('errs so far', errs, await pg.evaluate(() => [typeof appState !== 'undefined' && appState.hub.items.length, document.getElementById('hub-items-grid').innerHTML.length])); console.log('cards', await pg.locator('#hub-items-grid article').count());
  console.log('download links', await pg.locator('#hub-items-grid a[download]').evaluateAll(els => els.map(e => e.getAttribute('href'))));
  console.log('card text', (await pg.locator('#hub-items-grid article').first().innerText()).replace(/\n+/g, ' | '));
  await pg.locator('#hub-items-grid a[download]').first().evaluate(a => { a.addEventListener('click', e => e.preventDefault()); a.click(); });
  console.log('rpc calls', JSON.stringify(await pg.evaluate(() => window.__calls)));
  const html = await pg.content();
  console.log('mentions of paying:', /stripe|pay-what|fixed price|\$\d/i.test(await pg.locator('body').innerText()));
  console.log('engine banner:', (await pg.locator('#engine-signin-banner').innerText()).replace(/\n/g, ' | '));
  // publish modal package check
  await pg.evaluate(() => openPublishModal());
  const zip = await pg.evaluate(async () => { const z = new JSZip(); z.file('cool_mod/mod.conf', 'title = Cool\nauthor = G\nlicense = MIT\nversion = 1.0\ndescription = hi\n'); z.file('cool_mod/init.lua', 'x'); const b = await z.generateAsync({ type: 'uint8array' }); const f = new File([b], 'cool_mod.bsmod'); const dt = new DataTransfer(); dt.items.add(f); const i = document.getElementById('pub-package-file'); i.files = dt.files; await onPackageChosen(i); return document.getElementById('pub-check').textContent + ' || title=' + document.getElementById('pub-title').value; });
  console.log('publish check:', zip);
  await pg.screenshot({ path: '/tmp/gl/free_pub.png' });
  await pg.evaluate(() => { closePublishModal(); switchMainTab('hub'); }); await pg.waitForTimeout(200);
  await pg.screenshot({ path: '/tmp/gl/free_hub.png' });
  // edit flow
  await pg.evaluate(() => { openEditCreation('c1'); });
  await pg.setInputFiles('#edit-add-images', [{ name: 'a.png', mimeType: 'image/png', buffer: Buffer.from('x') }, { name: 'b.gif', mimeType: 'image/gif', buffer: Buffer.from('x') }]);
  console.log('edit images listed', await pg.locator('#edit-images img').count(), '(expect 1: gif refused)');
  await pg.fill('#edit-title', 'Cool Mod 2');
  await pg.fill('#edit-desc', 'Longer text');
  await pg.evaluate(() => document.querySelector('#edit-modal form').requestSubmit());
  await pg.waitForTimeout(400);
  console.log('edit calls', JSON.stringify((await pg.evaluate(() => window.__calls)).filter(c => c[0] !== 'rpc')).slice(0, 500));
  console.log('card title now', await pg.evaluate(() => appState.hub.items[0].title), 'modal hidden', await pg.locator('#edit-modal').evaluate(e => e.classList.contains('hidden')));
  console.log('errors', errs);
  await b.close();
})();
