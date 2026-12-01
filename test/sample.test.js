// Unit tests for the Sample Rally file (sample/, DESIGN § Scope and § Storage → Rally files). Run `python build.py` first.
// The sample is read the way the app reads it: packed by tools/pack_sample.js, decoded by RallyFile.decode.
// Rows are chosen by property (one sign, two signs, a CP row, a restart row), never by RI number.
const assert = require('assert'), fs = require('fs'), path = require('path');
const RF = require('../src/rallyfile.js'), Core = require('../src/core.js');
const { loadSample, rallyOf } = require('./sample_load.js');

const tags = s => (String(s).match(/\[sign:/gi) || []).length;
const png = b => ({ w: new DataView(b.buffer, b.byteOffset).getUint32(16), h: new DataView(b.buffer, b.byteOffset).getUint32(20) });

(async () => {
  const D = await loadSample(), rally = rallyOf(D), rows = D.rows;

  // what the file is
  assert.deepStrictEqual(D.problems, [], 'the sample decodes with no content problems');
  assert.strictEqual(D.kind, 'distributed', 'kind is distributed, so it opens on Setup');
  assert.strictEqual(D.rally.id, 'sample-rally');
  assert.strictEqual(D.rally.name, 'Sample Rally');
  assert.deepStrictEqual([D.rally.cn, D.rally.cls, D.rally.ocf, D.rally.vehicle, D.rally.crew], [7, 'C', 1.01, 'Rally Car', { driver: 'Jane Driver', navigator: 'John Navigator', passengers: [] }], 'the Setup details DESIGN states');
  assert.ok(!('date' in D.rally), 'no date, so a loaded sample takes the day of loading');
  assert.deepStrictEqual(D.ta, [], 'the sample has no Time Allowances');
  assert.ok(rows.every(r => r.done === false && r.doneAt == null && r.ttDone == null && r.estLock == null), 'no run state on any row');
  assert.ok(D.zip.length < RF.MAX_BYTES, 'well under the 50 MB limit');

  // the table, by Core
  const C = Core.compute({ ...rally, cn: 7 });
  assert.strictEqual(C.length, 43, '43 RIs');
  assert.strictEqual(new Set(C.map(c => c.leg)).size, 5, '5 legs');
  assert.strictEqual(rows.filter(r => r.cp != null && r.cp !== '').length, 15, '15 CPs');

  // sign images
  const entries = RF.zipOpen(D.zip), nImages = rows.reduce((n, r) => n + r.signs.length, 0);
  assert.ok(nImages >= 6 && nImages <= 8, `6 to 8 sign images in total (${nImages})`);
  assert.ok(rows.some(r => r.signs.length >= 2), 'a row with two images');
  assert.ok(rows.some(r => r.signs.length === 1), 'a row with one image');
  for (const [i, r] of rows.entries()) {
    assert.strictEqual(tags(r.instr), r.signs.length, `row ${i + 1}: the number of [sign: …] tags equals the number of images`);
    for (const p of r.signs) {
      assert.ok(entries.has(p), `${p} is in the zip`);
      const im = D.images.get(p); assert.ok(im, `${p} was read by the decoder`); assert.strictEqual(im.type, 'image/png', `${p} is a PNG`);
      const { w, h } = png(im.bytes); assert.ok(Math.max(w, h) <= 800, `${p} is at most 800 px on its long side`);
      assert.ok(Math.max(w, h) >= 200 && Math.max(w, h) <= 300, `${p} is about 200-300 px`);
    }
  }
  assert.strictEqual(D.images.size, new Set(rows.flatMap(r => r.signs)).size, 'every image in the file is used');
  assert.ok(!rows.some(r => /\[(?!sign:)/i.test(r.instr)), 'no bracketed sign text other than [sign: …] tags');
  assert.ok(rows.some(r => /["“]/.test(r.instr) && tags(r.instr) === 0), 'some quoted-text instructions stay as text');

  // the mix the brief asks for, found by property
  const legOf = new Map(rows.map((r, i) => [r, C[i].leg]));
  const signRows = rows.filter(r => r.signs.length);
  assert.ok(signRows.some(r => r.cp != null && r.cp !== '' && /^CHECKPOINT at /.test(r.instr)), 'CHECKPOINT at a sign on a CP row');
  assert.ok(signRows.some(r => r.restart && /^RESTART at \[sign:/.test(r.instr)), 'RESTART at a sign on a restart row');
  assert.ok(signRows.some(r => /^\[sign:[^\]]*\]\s+\S/.test(r.instr)), 'a sign before text');
  assert.ok(signRows.some(r => r.signs.some(p => { const { w, h } = png(D.images.get(p).bytes); return w > h * 1.3; })), 'a rectangular (wide) sign');
  assert.ok(new Set(signRows.map(r => legOf.get(r))).size >= 2, 'signs in more than one leg');

  // Core's flags: none, because each tagged row has as many images as tags
  assert.ok(Core.imageFlags(rows, () => true).every(f => f.length === 0), 'Route shows no flags when every stored image is present');
  assert.deepStrictEqual(Core.noSignRows(rows), [], 'no row is flagged for missing sign images');
  for (const r of signRows) assert.ok(Core.signParts(r.instr, r.signs.length).parts.filter(p => p.t === 'tag').every(p => p.img >= 0), 'each tag takes its image inline');

  // the built page carries the same bytes as the packer makes
  const built = path.join(__dirname, '..', 'dist', 'index.html');
  assert.ok(fs.existsSync(built), 'dist/index.html is missing: run build.py before the unit tests');
  const m = fs.readFileSync(built, 'utf8').match(/const SAMPLE_B64 = '([A-Za-z0-9+/=]+)';/);
  assert.ok(m, 'dist/index.html holds the bundled sample');
  assert.deepStrictEqual(new Uint8Array(Buffer.from(m[1], 'base64')), D.zip, 'the bundled sample is the packed sample/');
  assert.ok(!fs.existsSync(path.join(__dirname, '..', 'src', 'sample.js')), 'src/sample.js is retired');

  console.log('sample tests: all passed');
})().catch(e => { console.error(e); process.exit(1); });
