// Unit tests for src/supportfile.js (docs/SUPPORT-FILE.md): the support file's container, the read log's cap, size omission, and what never
// reaches the file. Expected values come from the brief's rules (#88), never from current output. The app parts (IndexedDB, pinning, Delete
// rally, the v1 to v2 upgrade) are in test/e2e/supportfile.py.
'use strict';
const assert = require('assert');
const RF = require('../src/rallyfile.js'), SF = require('../src/supportfile.js'), { loadSample } = require('./sample_load.js');

const dec = b => JSON.parse(new TextDecoder().decode(b));
const JPG = n => { const b = new Uint8Array(n); b.set([0xFF, 0xD8, 0xFF, 0xE0]); return b; };
const same = (a, b) => a.length === b.length && a.every((x, i) => x === b[i]);

(async () => {
  const D = await loadSample();
  // a rally as the app stores it: the decoded sample, sign paths turned into ids, plus bands and an imgCheck row
  const images = new Map(); let n = 0;
  const rows = D.rows.map((x, i) => ({ ...x, signs: x.signs.map(p => { const id = 'sg' + (++n); images.set(id, D.images.get(p)); return id; }) }));
  rows[0].band = { page: 'pgA', top: 0.1, bottom: 0.2, left: 0.4, right: 0.9, src: 'rules', check: true, pageCheck: true };
  rows[1].band = { page: 'pgB', top: 0.2, bottom: 0.3, left: 0.4, right: 0.9, src: 'fallback' };
  rows[2].imgCheck = 'pgB';
  const rally = { ...D.rally, crew: { driver: '', navigator: '', passengers: [], ...(D.rally.crew || {}) }, rows, taEvents: D.ta };
  const saved = '2026-12-01T10:00:00.000Z';
  const entry = (at, ids, extra = {}) => SF.makeEntry({ at, build: 'b1', model: 'claude-sonnet-5-5', screen: { w: 390, h: 844, orientation: 'portrait-primary' }, viewport: { w: 384, h: 700 }, dpr: 2.625,
    pages: ids.map((id, i) => ({ page: i + 1, sent: { w: 1500, h: 2000, bytes: 123456 }, rotation: 0, reply: [{ row: 1, y: 0.2, note: 'n', instr: 'text', ri: 1 }], copy: { id, w: 1500, h: 2000 }, ...extra })) });
  const have = new Map([['pgA', JPG(300)], ['pgB', JPG(400)], ['pgC', JPG(500)], ['pgD', JPG(600)]]);
  const o = log => ({ rally, images, savedAt: saved, build: 'v-test', userAgent: 'UA', screen: { w: 390, h: 844, orientation: 'portrait-primary' }, viewport: { w: 384, h: 700 }, dpr: 2.625, settings: { model: 'm', fmt: 'hms', theme: 'day' }, log, pageBytes: have });

  // ---- container: the same rally.json and signs/ as Save, and Load reads it as Save's file ----
  const plain = RF.encode(rally, images, saved), sup = SF.build(o([entry('t1', ['pgA'])]));
  const zp = RF.zipOpen(plain), zs = RF.zipOpen(sup.bytes);
  for (const name of [...zp.keys()]) {
    assert.ok(zs.has(name), `the support file has ${name}`);
    assert.ok(same(await RF.zipRead(plain, zp.get(name)), await RF.zipRead(sup.bytes, zs.get(name))), `${name} is the same bytes as in Save's file`);
  }
  assert.deepStrictEqual([...zs.keys()].filter(k => !zp.has(k)).sort(), ['pages/pgA.jpg', 'pages/pgB.jpg', 'support.json'], 'the extra entries are support.json and the page copies the bands and the log refer to');
  assert.strictEqual(dec(await RF.zipRead(sup.bytes, zs.get('rally.json'))).kind, 'saved', 'rally.json has kind "saved"');
  { const a = await RF.decode(plain), b = await RF.decode(sup.bytes);
    assert.deepStrictEqual(b.rally, a.rally); assert.deepStrictEqual(b.rows.map(r => ({ ...r })), a.rows.map(r => ({ ...r }))); assert.deepStrictEqual(b.ta, a.ta);
    assert.deepStrictEqual([...b.images.keys()], [...a.images.keys()], 'the same sign images');
    assert.deepStrictEqual(b.problems, a.problems, 'no extra notice'); assert.strictEqual(b.kind, a.kind); }

  // ---- support.json: the header, the band state at save, and the byte-identical page copies ----
  const sj = dec(await RF.zipRead(sup.bytes, zs.get('support.json')));
  assert.strictEqual(sj.format, 'rally-monte-style-support'); assert.strictEqual(sj.version, 1);
  assert.strictEqual(sj.savedAt, saved); assert.strictEqual(sj.build, 'v-test'); assert.strictEqual(sj.userAgent, 'UA');
  assert.deepStrictEqual(sj.screen, { w: 390, h: 844, orientation: 'portrait-primary' }); assert.deepStrictEqual(sj.viewport, { w: 384, h: 700 }); assert.strictEqual(sj.dpr, 2.625);
  assert.deepStrictEqual([sj.log[0].screen, sj.log[0].viewport, sj.log[0].dpr], [{ w: 390, h: 844, orientation: 'portrait-primary' }, { w: 384, h: 700 }, 2.625], 'the log entry holds the screen, viewport, and pixel ratio'); assert.deepStrictEqual(sj.settings, { model: 'm', fmt: 'hms', theme: 'day' });
  assert.strictEqual(sj.bands.length, rows.length, 'one band record for each row, in rally order');
  assert.deepStrictEqual(sj.bands[0].band, { page: 'pgA', top: 0.1, bottom: 0.2, left: 0.4, right: 0.9, src: 'rules', check: true, pageCheck: true });
  assert.strictEqual(sj.bands[1].band.check, false); assert.strictEqual(sj.bands[1].band.pageCheck, false);
  assert.strictEqual(sj.bands[2].imgCheck, 'pgB'); assert.ok(!('band' in sj.bands[2]), 'a row with imgCheck has no band');
  assert.ok(sj.bands.slice(3).every(b => !('band' in b) && !('imgCheck' in b)), 'a row with neither has neither');
  sj.bands.forEach((b, i) => assert.strictEqual(b.ri, rows[i].ri, 'RI in rally order'));
  assert.ok(same(await RF.zipRead(sup.bytes, zs.get('pages/pgA.jpg')), have.get('pgA')) && same(await RF.zipRead(sup.bytes, zs.get('pages/pgB.jpg')), have.get('pgB')), 'page copies are the stored bytes');
  assert.strictEqual(sj.log[0].pages[0].copyStatus, 'included');

  // ---- a support file is not read for its diagnostics: extra entries and a damaged support.json do not matter to Load ----
  { const z = RF.zipWrite([...RF.encodeEntries(rally, images, saved), { name: 'support.json', data: new TextEncoder().encode('{not json') }, { name: 'pages/x.jpg', data: JPG(50) }]);
    const a = await RF.decode(plain), b = await RF.decode(z); assert.deepStrictEqual(b.rally, a.rally); assert.deepStrictEqual(b.problems, a.problems); }

  // ---- the read log: one entry per action, the last 20 kept, the oldest dropped ----
  { let list = [], dropped = [];
    for (let i = 1; i <= 21; i++) { const r = SF.appendLog(list, entry('t' + i, ['pgA'])); list = r.list; dropped = dropped.concat(r.dropped); }
    assert.strictEqual(list.length, 20); assert.strictEqual(list[0].at, 't2', 'the oldest entry was dropped'); assert.strictEqual(list[19].at, 't21');
    assert.deepStrictEqual(dropped.map(e => e.at), ['t1']); }
  assert.strictEqual(SF.MAX_LOG, 20);
  { const e = entry('t', ['pgA', 'pgB']); assert.strictEqual(e.pages.length, 2, 'an entry holds every page of the action'); }
  { // a failed read is an entry with its error, the cause, the HTTP status, and the message
    const e = SF.makeEntry({ at: 't', build: 'b', model: 'm', screen: {}, pages: [{ page: 2, sent: { w: 1, h: 2, bytes: 3 }, error: { cause: 'key-rejected', status: 401, message: 'The API key was rejected (401).', extra: 'x' } }] });
    assert.deepStrictEqual(e.pages[0].error, { cause: 'key-rejected', status: 401, message: 'The API key was rejected (401).' }); assert.strictEqual(e.pages[0].page, 2); assert.strictEqual(e.pages[0].copy, null); }
  assert.deepStrictEqual(SF.logPages([entry('a', ['pgA', 'pgB']), entry('b', ['pgB', 'pgC'])]).sort(), ['pgA', 'pgB', 'pgC'], 'the copies a log refers to (what pins them)');
  { const e = SF.makeEntry({ at: 't', pages: [{ page: 1, error: { cause: 'network', message: 'm' } }] }); assert.deepStrictEqual(SF.logPages([e]), [], 'a page with no copy pins nothing'); }

  // ---- size: log-only copies are left out oldest entry first, marked, with their diagnostics kept ----
  { const log = [entry('t1', ['pgC']), entry('t2', ['pgD'])];       // pgA and pgB are the rally's own; pgC (older) and pgD are log-only
    const big = SF.build({ ...o(log), limit: 1e9 });
    assert.deepStrictEqual(big.omitted, [], 'under the limit nothing is left out');
    const mk = lim => SF.build({ ...o(log), limit: lim });
    const lim1 = big.bytes.length - 1;                              // one byte short: the oldest log-only copy goes
    const r1 = mk(lim1); assert.deepStrictEqual(r1.omitted, ['pgC'], 'the oldest entry\'s copy is left out first');
    assert.ok(r1.bytes.length <= lim1, 'the file fits');
    const z1 = RF.zipOpen(r1.bytes); assert.ok(!z1.has('pages/pgC.jpg') && z1.has('pages/pgD.jpg') && z1.has('pages/pgA.jpg') && z1.has('pages/pgB.jpg'));
    const s1 = dec(await RF.zipRead(r1.bytes, z1.get('support.json')));
    assert.strictEqual(s1.pages.pgC.status, 'omitted: size'); assert.strictEqual(s1.pages.pgC.file, null); assert.strictEqual(s1.log[0].pages[0].copyStatus, 'omitted: size');
    assert.deepStrictEqual(s1.log[0].pages[0].reply, log[0].pages[0].reply, 'the diagnostics of an omitted copy are kept'); assert.strictEqual(s1.log[1].pages[0].copyStatus, 'included');
    const r2 = mk(r1.bytes.length - 1); assert.deepStrictEqual(r2.omitted, ['pgC', 'pgD'], 'then the next'); assert.ok(r2.bytes.length <= r1.bytes.length - 1);
    const r3 = mk(10); assert.deepStrictEqual(r3.omitted, ['pgC', 'pgD']); assert.strictEqual(r3.over, true, 'the rally\'s own copies are never left out: the file is over the limit and is reported as such');
    assert.ok(RF.zipOpen(r3.bytes).has('pages/pgA.jpg'), 'the copies the rally itself uses stay');
    assert.strictEqual(RF.zipOpen(big.bytes).has('pages/pgC.jpg'), true); }
  // a copy that is no longer on the device is marked
  { const gone = new Map(have); gone.delete('pgC');
    const r = SF.build({ ...o([entry('t1', ['pgC'])]), pageBytes: gone }), z = RF.zipOpen(r.bytes), s = dec(await RF.zipRead(r.bytes, z.get('support.json')));
    assert.strictEqual(s.log[0].pages[0].copyStatus, 'not on device'); assert.strictEqual(s.pages.pgC.status, 'not on device'); assert.ok(!z.has('pages/pgC.jpg')); assert.deepStrictEqual(r.omitted, []); }

  // ---- nothing but the whitelisted fields reaches the file: an API key, a header, anything else on an entry or a row ----
  { const KEY = 'sk-ant-TEST-KEY-0123456789abcdef';
    const hostile = SF.makeEntry({ at: 't', build: 'b', model: 'm', screen: { w: 1, h: 2, orientation: 'o', key: KEY }, apiKey: KEY, headers: { 'x-api-key': KEY },
      pages: [{ page: 1, headers: { 'x-api-key': KEY }, apiKey: KEY, request: { headers: { 'x-api-key': KEY } }, copy: { id: 'pgA', w: 1, h: 1, key: KEY }, reply: [{ row: 1, y: 0.1, instr: 'ok', nested: { 'x-api-key': KEY } }], rows: [{ row: 1, src: 'rules', reason: 'row-agrees', band: true, token: KEY }] }] });
    const r = SF.build({ ...o([hostile]), settings: { model: 'm', fmt: 'hms', theme: 'day', key: KEY }, screen: { w: 1, h: 2, orientation: 'o', key: KEY } });
    const hay = Buffer.from(r.bytes).toString('latin1'); assert.ok(!hay.includes(KEY) && !hay.includes('x-api-key'), 'the key and headers are not in the file'); }

  console.log('supportfile tests: all passed');
})().catch(e => { console.error(e); process.exit(1); });
