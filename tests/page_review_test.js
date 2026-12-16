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
      const q = (rows) => { const o = { select: () => o, order: () => o, eq: () => o, in: () => o, upsert: () => o, insert: (v) => { (window.__calls = window.__calls || []).push(['insert', v]); return o; }, update: (v) => { (window.__calls = window.__calls || []).push(['update', v]); return o; }, delete: () => o, maybeSingle: async () => ({ data: null }), single: async () => ({ data: null }), then: (f) => f({ data: rows, error: null }) }; return o; };
      window.supabase = { createClient: () => ({
        auth: { getSession: async () => ({ data: { session: { access_token: 'TOK', user: { id: 'u1', email: 'a@b.c', created_at: '2026-01-01' } } } }), onAuthStateChange: () => {}, signOut: async () => {} },
        from: (t) => t === 'creations' ? q(${JSON.stringify(rows)}) : t === 'creation_ratings' ? q([{ creation_id: 'c1', avg_rating: 4.5, reviews: 2 }]) : t === 'reviews' ? q([{ id: 'r1', user_id: 'u9', rating: 5, body: 'Great <b>mod</b>', created_at: '2026-02-01T00:00:00Z', profiles: { username: 'Sam' } }]) : q([]),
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
  // details + reviews: a creation that is not mine
  const other = await pg.evaluate(() => { const it = appState.hub.items.find(i => i.author_id !== appState.user.id) || appState.hub.items[1]; it.author_id = 'u2'; return it.id; });
  console.log('stars on card', await pg.locator('#hub-items-grid article').first().innerText().then(t => /4\.5/.test(t)));
  await pg.locator('#hub-items-grid article').nth(0).click();
  await pg.waitForTimeout(300);
  console.log('detail open', !(await pg.locator('#detail-modal').evaluate(e => e.classList.contains('hidden'))), '| title', await pg.locator('#detail-title').innerText());
  console.log('review text safe', await pg.locator('#detail-reviews').innerHTML().then(h => h.includes('&lt;b&gt;mod') && !h.includes('<b>mod')), '| reviewer', await pg.locator('#detail-reviews').innerText().then(t => /Sam/.test(t)));
  console.log('own creation cannot be reviewed:', await pg.locator('#detail-review-form').innerText());
  await pg.evaluate(() => closeCreationDetail());
  await pg.evaluate((id) => openCreationDetail(id), other); await pg.waitForTimeout(300);
  console.log('form shown', await pg.locator('#review-stars button').count(), 'stars');
  await pg.locator('#review-stars button').nth(3).click();
  await pg.fill('#review-body', 'Works well');
  await pg.evaluate(() => document.querySelector('#detail-review-form form').requestSubmit()); await pg.waitForTimeout(400);
  console.log('insert', JSON.stringify((await pg.evaluate(() => window.__calls)).filter(c => c[0] === 'insert')));
  await pg.keyboard.press('Escape');
  console.log('esc closes', await pg.locator('#detail-modal').evaluate(e => e.classList.contains('hidden')));
  console.log('errors', errs);
  await b.close();
})();
