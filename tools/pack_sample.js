// Packs sample/ (rally.json and signs/*.png) into the Sample Rally's rally file with src/rallyfile.js's own zip writer.
// `node tools/pack_sample.js` prints the bytes as base64 (build.py inlines them into dist/index.html).
// test/sample_load.js requires this file and decodes the result through RallyFile.decode.
const fs = require('fs'), path = require('path');
const RF = require('../src/rallyfile.js');

const dir = path.join(__dirname, '..', 'sample');

// Returns the rally file as a Uint8Array. Entries are in a fixed order so the output is the same on every machine.
function pack(sampleDir = dir) {
  const entries = [{ name: 'rally.json', data: new Uint8Array(fs.readFileSync(path.join(sampleDir, 'rally.json'))) }];
  const signs = path.join(sampleDir, 'signs');
  if (fs.existsSync(signs)) for (const f of fs.readdirSync(signs).filter(n => n.endsWith('.png')).sort()) entries.push({ name: 'signs/' + f, data: new Uint8Array(fs.readFileSync(path.join(signs, f))) });
  return RF.zipWrite(entries);
}

if (require.main === module) process.stdout.write(Buffer.from(pack()).toString('base64'));
module.exports = { pack };
