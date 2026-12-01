// The Sample Rally as the app loads it: sample/ packed by tools/pack_sample.js (the app's own zip writer) and read back
// through RallyFile.decode (the app's own decoder). The unit tests use this and never parse sample/rally.json themselves.
// Returns what the app's Load gives: {kind, rally, rows, ta, images, problems}, plus `zip`, the packed bytes.
const RF = require('../src/rallyfile.js'), Core = require('../src/core.js'), { pack } = require('../tools/pack_sample.js');

async function loadSample() {
  const zip = pack(), d = await RF.decode(zip);
  return { ...d, zip };
}

// A rally object as the app builds it from a decoded file (finishLoad), for Core.compute and Core.toCSV. Sign paths stay paths.
const rallyOf = d => ({ speedo: 35, closeMi: 0.5, ...d.rally, crew: { driver: '', navigator: '', passengers: [], ...(d.rally.crew || {}) }, rows: d.rows, taEvents: d.ta });

module.exports = { loadSample, rallyOf, Core };
