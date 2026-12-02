// Support file: a rally file plus diagnostics (docs/SUPPORT-FILE.md). Pure: values in, bytes out; no DOM, no clock (the caller passes the
// times). The app never loads the diagnostics back; the extra entries are ignored by Load (docs/RALLY-FILE.md).
(function (root) {
  'use strict';
  const RallyFile = (typeof module !== 'undefined' && module.exports) ? require('./rallyfile.js') : root.RallyFile;

  const FORMAT = 'rally-monte-style-support', VERSION = 1;
  const MAX_LOG = 20;                          // read log: actions kept per rally

  // A reader's row as returned: every field with a string, number, or boolean value (long strings cut), nothing else.
  const rawRow = r => {
    const o = {};
    if (r && typeof r === 'object') for (const [k, v] of Object.entries(r)) {
      if (typeof v === 'string') o[k] = v.slice(0, 4000); else if (typeof v === 'number' || typeof v === 'boolean') o[k] = v; else if (v === null) o[k] = null;
    }
    return o;
  };
  const num = v => typeof v === 'number' && isFinite(v) ? v : null;
  const str = (v, n) => typeof v === 'string' ? v.slice(0, n || 400) : null;
  const jsonOf = v => v === undefined ? null : JSON.parse(JSON.stringify(v, (k, x) => typeof x === 'number' && !isFinite(x) ? null : x));

  // The log keeps only these fields, so nothing else (a header, a key) can reach a file by way of an entry.
  function cleanPage(p) {
    p = p || {};
    const o = { page: Number.isInteger(p.page) ? p.page : null,
      sent: p.sent ? { w: num(p.sent.w), h: num(p.sent.h), bytes: num(p.sent.bytes) } : null,
      decode: p.decode ? { path: str(p.decode.path), scale: num(p.decode.scale), turns: num(p.decode.turns), w: num(p.decode.w), h: num(p.decode.h) } : null,
      rotation: num(p.rotation),
      reply: Array.isArray(p.reply) ? p.reply.map(rawRow) : null,
      error: p.error ? { cause: str(p.error.cause, 40), status: num(p.error.status), message: str(p.error.message, 600) } : null,
      copy: p.copy ? { id: str(p.copy.id, 80), w: num(p.copy.w), h: num(p.copy.h) } : null,
      analysis: p.analysis ? jsonOf(p.analysis) : null,
      rows: Array.isArray(p.rows) ? p.rows.map(r => ({ row: r.row === undefined ? null : r.row, ri: r.ri === undefined ? null : r.ri, src: str(r.src, 20), reason: str(r.reason, 40), band: !!r.band, boxes: jsonOf(r.boxes || []) })) : null };
    return o;
  }
  const screenOf = s => ({ w: num((s || {}).w), h: num((s || {}).h), orientation: str((s || {}).orientation, 40) });
  const viewportOf = v => ({ w: num((v || {}).w), h: num((v || {}).h) });
  // One entry per Read or Re-read action: {at, build, model, screen: {w, h, orientation}, viewport: {w, h}, dpr, pages: [...]}.
  function makeEntry(e) {
    return { at: str(e.at, 40), build: str(e.build, 80), model: str(e.model, 80), screen: screenOf(e.screen), viewport: viewportOf(e.viewport), dpr: num(e.dpr), pages: (e.pages || []).map(cleanPage) };
  }
  // list: a rally's entries, oldest first. Returns {list, dropped}: the new list (at most MAX_LOG, the oldest dropped) and the entries dropped.
  function appendLog(list, entry, max) {
    const all = (list || []).concat([entry]), n = Math.max(0, all.length - (max || MAX_LOG));
    return { list: all.slice(n), dropped: all.slice(0, n) };
  }
  const copyIds = entry => (entry.pages || []).map(p => p.copy && p.copy.id).filter(Boolean);
  const logPages = list => [...new Set((list || []).flatMap(copyIds))];       // page copy ids a log refers to

  const enc = new TextEncoder();
  const pagePath = id => `pages/${id}.jpg`;
  const entrySize = e => e.data.length + 76 + 2 * enc.encode(e.name).length;  // stored zip entry: local header 30 + directory 46 + the name twice

  // opts: {rally, images (sign images, as Save gets), savedAt, build, userAgent, screen, viewport, dpr, settings: {model, fmt, theme}, log (entries, oldest first),
  //   pageBytes: Map(id -> Uint8Array) of the stored page copies, limit (default RallyFile.MAX_BYTES)}
  // Returns {bytes, omitted: [ids left out for size], missing: [ids not on the device], over: true when the file is still over limit with every log-only copy left out}.
  function build(opts) {
    const rally = opts.rally, rows = rally.rows || [], limit = opts.limit || RallyFile.MAX_BYTES, have = opts.pageBytes || new Map();
    const base = RallyFile.encodeEntries(rally, opts.images || new Map(), opts.savedAt);
    const log = (opts.log || []).map(e => ({ ...e, pages: (e.pages || []).map(cleanPage) }));
    const own = [...new Set(rows.flatMap(x => [x.band && x.band.page, x.imgCheck]).filter(Boolean))];       // copies the rally's own bands and imgCheck refer to
    const logOnly = [];                                                                               // log-only copies, oldest entry first
    for (const e of log) for (const id of copyIds(e)) if (!own.includes(id) && !logOnly.includes(id) && have.has(id)) logOnly.push(id);
    const missing = [...new Set([...own, ...logPages(log)].filter(id => !have.has(id)))];
    const omitted = [];
    const doc = () => {
      const status = id => omitted.includes(id) ? 'omitted: size' : have.has(id) ? 'included' : 'not on device';
      const d = { format: FORMAT, version: VERSION, savedAt: opts.savedAt, build: opts.build, userAgent: opts.userAgent,
        screen: screenOf(opts.screen), viewport: viewportOf(opts.viewport), dpr: num(opts.dpr),
        settings: { model: str((opts.settings || {}).model, 80), fmt: str((opts.settings || {}).fmt, 20), theme: str((opts.settings || {}).theme, 20) },
        bands: rows.map(x => { const o = { ri: x.ri === undefined ? null : x.ri };
          if (x.band) o.band = { page: x.band.page, top: x.band.top, bottom: x.band.bottom, left: x.band.left, right: x.band.right, src: x.band.src, check: !!x.band.check, pageCheck: !!x.band.pageCheck };
          else if (x.imgCheck) o.imgCheck = x.imgCheck;
          return o; }),
        pages: Object.fromEntries([...own, ...logOnly.filter(id => !own.includes(id)), ...missing.filter(id => !own.includes(id) && !logOnly.includes(id))]
          .map(id => [id, { file: have.has(id) && !omitted.includes(id) ? pagePath(id) : null, status: status(id), bytes: have.has(id) ? have.get(id).length : null }])),
        log: log.map(e => ({ ...e, pages: e.pages.map(p => ({ ...p, copyStatus: p.copy && p.copy.id ? status(p.copy.id) : null })) })) };
      return { name: 'support.json', data: enc.encode(JSON.stringify(d, null, 1) + '\n') };
    };
    const pageEntries = () => [...own, ...logOnly].filter(id => have.has(id) && !omitted.includes(id)).map(id => ({ name: pagePath(id), data: have.get(id) }));
    const total = () => [...base, doc(), ...pageEntries()].reduce((n, e) => n + entrySize(e), 22);
    for (const id of logOnly) { if (total() <= limit) break; omitted.push(id); }          // oldest entry first
    const over = total() > limit;
    return { bytes: RallyFile.zipWrite([...base, doc(), ...pageEntries()]), omitted, missing, over };
  }

  const SupportFile = { FORMAT, VERSION, MAX_LOG, makeEntry, cleanPage, appendLog, logPages, pagePath, build };
  if (typeof module !== 'undefined' && module.exports) module.exports = SupportFile; else root.SupportFile = SupportFile;
})(typeof window !== 'undefined' ? window : globalThis);
