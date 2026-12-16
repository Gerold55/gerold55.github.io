// node test_bsmod_web.js   (needs: npm i jszip)
const JSZip = require('jszip');
global.window = { JSZip }; global.JSZip = JSZip;
global.document = { getElementById: () => null };
require('./bsmod_web.js');
const W = window;
let pass = 0, fail = 0;
const ok = (c, w) => { if (c) pass++; else { fail++; console.log('FAIL ' + w); } };
const fileOf = async (files, name = 'x.bsmod') => { const z = new JSZip(); for (const k in files) z.file(k, files[k]); const buf = await z.generateAsync({ type: 'nodebuffer' });
  return { name, size: buf.length, arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length) }; };
const CONF = (v = '1.0') => `title = T\nauthor = A\nlicense = MIT\nversion = ${v}\ndescription = hi\n`;
(async () => {
  let r = await W.inspectPackage(await fileOf({ 'cool_mod/mod.conf': CONF(), 'cool_mod/init.lua': 'x' }));
  ok(r.ok && r.kind === 'mod' && r.id === 'cool_mod' && r.version === '1.0' && r.files === 2, 'good mod');
  r = await W.inspectPackage(await fileOf({ 'pk/pack.conf': CONF(), 'pk/a.png': 'x' })); ok(r.ok && r.kind === 'texturepack', 'good pack');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': CONF(), 'bb/mod.conf': CONF() })); ok(!r.ok && /one folder/.test(r.errors[0]), 'two folders');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': CONF(), 'aa/run.exe': 'x' })); ok(!r.ok && /not allowed/.test(r.errors.join()), 'exe refused');
  r = await W.inspectPackage(await fileOf({ 'aa/init.lua': 'x' })); ok(!r.ok && /exactly one of/.test(r.errors[0]), 'no conf');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': CONF('1.0-beta') })); ok(!r.ok && /version must/.test(r.errors[0]), 'bad version');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': 'title = T\nversion = 1\n' })); ok(!r.ok && r.errors.length === 2, 'missing author and license');
  r = await W.inspectPackage(await fileOf({ 'Bad/mod.conf': CONF() })); ok(!r.ok && /valid id/.test(r.errors[0]), 'bad id');
  r = await W.inspectPackage(await fileOf({ 'base/mod.conf': CONF() })); ok(!r.ok, 'reserved id');
  r = await W.inspectPackage(await fileOf({ 'aa/pack.conf': CONF(), 'aa/x.lua': 'x' })); ok(!r.ok && /no Lua/.test(r.errors.join()), 'lua in pack');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': CONF(), 'aa/.git/x': 'x' })); ok(!r.ok, 'hidden file');
  r = await W.inspectPackage(await fileOf({ 'aa/mod.conf': CONF(), 'aa/A.png': 'x', 'aa/a.png': 'x' })); ok(!r.ok && /capital/.test(r.errors.join()), 'case duplicates');
  r = await W.inspectPackage({ name: 'x', size: 3, arrayBuffer: async () => new TextEncoder().encode('abc').buffer }); ok(!r.ok && /not a zip/.test(r.errors[0]), 'not a zip');
  r = await W.inspectPackage({ name: 'x', size: 17 * 1048576, arrayBuffer: async () => null }); ok(!r.ok && /16 MB/.test(r.errors[0]), 'too big');
  // the publish rule
  const good = await fileOf({ 'cool_mod/mod.conf': CONF(), 'cool_mod/init.lua': 'x' }, 'cool_mod.bsmod');
  ok((await W.requirePackageOk(good, 'mods')).id === 'cool_mod', 'mods + good bsmod');
  let e = null; try { await W.requirePackageOk(good, 'textures'); } catch (x) { e = x.message; } ok(e && /category/.test(e), 'category mismatch refused');
  e = null; try { await W.requirePackageOk(await fileOf({ 'aa/mod.conf': CONF() }, 'a.zip'), 'mods'); } catch (x) { e = x.message; } ok(e && /\.bsmod/.test(e), 'a plain zip for a mod is refused with directions');
  e = null; try { await W.requirePackageOk(await fileOf({ 'aa/run.exe': 'x', 'aa/mod.conf': CONF() }), 'mods'); } catch (x) { e = x.message; } ok(e && /would not install/.test(e), 'invalid package refused');
  ok((await W.requirePackageOk({ name: 'skin.png', size: 1 }, 'skins')) === null, 'skins are not checked as packages');
  // engine_callback: only the player's own computer, with a state
  const mk = (s) => { global.window.location = { search: s }; return W.__bsmodWeb.engineRequest(); };
  const S = 'abcdefghijklmnop1234';
  ok(mk(`?engine_callback=http://127.0.0.1:49152/auth&state=${S}`), 'loopback accepted');
  ok(mk(`?engine_callback=http://localhost:50000/auth&state=${S}`), 'localhost accepted');
  ok(!mk(`?engine_callback=http://evil.com:49152/auth&state=${S}`), 'other hosts refused');
  ok(!mk(`?engine_callback=http://127.0.0.1.evil.com:49152/auth&state=${S}`), 'lookalike host refused');
  ok(!mk(`?engine_callback=https://127.0.0.1:49152/auth&state=${S}`), 'https loopback not used');
  ok(!mk(`?engine_callback=http://127.0.0.1:80/auth&state=${S}`), 'low ports refused');
  ok(!mk(`?engine_callback=http://127.0.0.1:49152/other&state=${S}`), 'other path refused');
  ok(!mk(`?engine_callback=http://127.0.0.1:49152/auth`), 'no state refused');
  ok(!mk(`?engine_callback=http://127.0.0.1:49152/auth&state=short`), 'short state refused');
  ok(!mk(`?engine_callback=http://user@evil.com:49152/auth&state=${S}`), 'userinfo trick refused');
  console.log(`bsmod_web: ${pass + fail} checks, ${fail} failed`); process.exit(fail ? 1 : 0);
})();
