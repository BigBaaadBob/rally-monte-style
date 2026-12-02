"""Rally files (issue #62): the Rallies-tab and Data-tab controls, Save (share sheet, download, cancelling), Load (storage refused,
over 50 MB, kinds, a file built by hand from docs/RALLY-FILE.md), and Delete on the Rallies list. The Save-then-Load round trip with
sign images, Replace, Keep both, and the pending-image cases are in images.py; Replace during a read is in pwa.py.
Run from the repo root after a build:
  Windows:    .venv/Scripts/python build.py && .venv/Scripts/python test/e2e/rallyfile.py
  Linux/WSL:  .venv/bin/python build.py && .venv/bin/python test/e2e/rallyfile.py
Exits 1 if any check fails or an unexpected page error is captured."""
from _common import APP_URL, OUT_DIR, ROOT, LAYOUTS, SAMPLE_ID, SAMPLE_DETAILS, SAMPLE_DECODED, launch_browser, check, capture_errors, run, new_sample
import datetime, io, json, zipfile
from playwright.async_api import async_playwright

FIXTURE = ROOT / 'test' / 'fixtures' / 'hand-built.rally'
# What the sample rally holds, for comparing before and after: its rows, and a hash of each sign image's bytes in row order.
SNAP = """async () => { const fnv = u => { let h = 2166136261; for (const v of u) h = Math.imul(h ^ v, 16777619) >>> 0; return h; }; const r = R(), imgs = [];
  for (const x of r.rows) for (const id of x.signs) { const b = await pageGet(id); imgs.push([b.type, fnv(new Uint8Array(await b.arrayBuffer()))]); }
  return { rows: r.rows.map(x => [x.ri, x.om, x.restart, x.czt, x.cp, x.instr, x.info, x.signs.length, x.done]), imgs, name: r.name, id: r.id }; }"""


async def main():
    async with async_playwright() as p:
        b = await launch_browser(p)
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg = await ctx.new_page(); capture_errors(pg, label='rallyfile')
        downloads = []
        pg.on('download', lambda d: downloads.append(d))
        await pg.goto(APP_URL); await pg.evaluate("localStorage.clear(); indexedDB.deleteDatabase('rallyMonteStyle.pages')"); await pg.reload()
        await new_sample(pg)
        sample = await pg.evaluate("({ id: R().id, name: R().name, rows: R().rows.length, base: fileBase(R()) })")
        await pg.click('#tabs button[data-v=rallies]')

        # ---- Rallies tab (DESIGN § Rallies and navigation) ----
        top = await pg.evaluate("[...document.querySelectorAll('#v-rallies > .narrow > .row > *')].map(e => e.textContent.trim())")
        check(top == ['New rally', 'New from sample', 'Load'], f'the Rallies tab starts with New rally, New from sample, and Load ({top})')
        check(not await pg.evaluate("document.getElementById('fLoad').hasAttribute('accept')"), 'Load has no accept filter')
        per = await pg.evaluate("[...document.querySelectorAll('#rallyList .rally-item')].map(i => [...i.querySelectorAll('button')].map(x => x.textContent.trim()))")
        check(per == [['Open', 'Save', 'Delete']], f'each rally has Open, Save, and Delete ({per})')
        for w, h, label in LAYOUTS:
            await pg.set_viewport_size({'width': w, 'height': h})
            fit = await pg.evaluate("[...document.querySelectorAll('#rallyList .rally-btns button')].every(x => x.getBoundingClientRect().right <= innerWidth) && document.documentElement.scrollWidth <= innerWidth")
            check(fit, f'the rally controls fit the width at {label}')
        await pg.set_viewport_size({'width': 390, 'height': 844})

        # ---- Data tab (DESIGN § Data) ----
        await pg.click(f'[data-open="{sample["id"]}"]'); await pg.click('#tabs button[data-v=data]')
        gone = await pg.evaluate("['fImport', 'cJSON', 'bDup', 'bDel'].filter(id => document.getElementById(id))")
        check(gone == [], f'Import JSON, Copy JSON, Duplicate rally, and Delete rally are off the Data tab ({gone})')
        kept = await pg.evaluate("['xCSV', 'xSupport', 'cCSV', 'bResetRun'].filter(id => !document.getElementById(id))")
        check(kept == [], 'Download CSV, Save support file, Copy CSV, and Clear run data stay')
        text = await pg.inner_text('#dataBody')
        check('Duplicate' not in text and 'Import' not in text and 'Copy JSON' not in text, 'the Data tab no longer mentions the removed controls')

        # ---- Save: download, share sheet, cancelling the share sheet, a failed share ----
        await pg.click('#tabs button[data-v=rallies]')
        n = len(downloads)
        await pg.click(f'[data-save="{sample["id"]}"]'); await pg.wait_for_timeout(600)
        check(len(downloads) == n + 1 and downloads[-1].suggested_filename == sample['base'] + '.rally', f'Save downloads <date>_<name>.rally ({downloads[-1].suggested_filename if downloads else None})')
        f = OUT_DIR / 'sample.rally'; await downloads[-1].save_as(f)
        z = zipfile.ZipFile(f); doc = json.loads(z.read('rally.json'))
        check(doc['format'] == 'rally-monte-style' and doc['version'] == 1 and doc['kind'] == 'saved' and doc['rally']['name'] == sample['name'] and len(doc['ris']) == sample['rows'], 'the file is a rally-monte-style version 1 file of the rally, kind saved')
        await pg.evaluate("() => { window.__shared = null; navigator.canShare = () => true; navigator.share = async d => { window.__shared = d.files.map(f => [f.name, f.type]); }; }")
        n = len(downloads)
        await pg.click(f'[data-save="{sample["id"]}"]'); await pg.wait_for_timeout(600)
        shared = await pg.evaluate("window.__shared")
        check(shared == [[sample['base'] + '.rally', 'application/octet-stream']] and len(downloads) == n, f'where the device can share the file, Save opens the share sheet and does not download ({shared})')
        await pg.wait_for_function("!document.getElementById('toast').classList.contains('on')")      # the earlier download's toast
        await pg.evaluate("() => { window.__shared = null; navigator.share = async () => { throw new DOMException('cancelled', 'AbortError'); }; }")
        await pg.click(f'[data-save="{sample["id"]}"]'); await pg.wait_for_timeout(600)
        check(len(downloads) == n and not await pg.evaluate("document.getElementById('toast').classList.contains('on')") and not await pg.evaluate("document.getElementById('modal').classList.contains('on')"), 'cancelling the share sheet saves nothing and shows no message')
        await pg.evaluate("() => { navigator.share = async () => { throw new DOMException('no', 'NotAllowedError'); }; }")
        await pg.click(f'[data-save="{sample["id"]}"]'); await pg.wait_for_timeout(600)
        check(len(downloads) == n + 1, 'any other share failure falls back to the download')
        await pg.evaluate("() => { navigator.canShare = undefined; navigator.share = undefined; }")

        # ---- Load: storage that cannot save, and a file over 50 MB ----
        async def load(data, name='x.rally'):
            await pg.click('#tabs button[data-v=rallies]')
            if isinstance(data, bytes): data = {'name': name, 'mimeType': 'application/octet-stream', 'buffer': data}
            await pg.set_input_files('#fLoad', files=[data])
        async def dlg():
            await pg.wait_for_selector('#modal.on', timeout=10000)
            return await pg.inner_text('#mTitle'), await pg.inner_text('#mBody')
        n_r = await pg.evaluate("Object.keys(store.rallies).length")
        await pg.evaluate("lsOK = false")
        await load(f.read_bytes()); title, body = await dlg()
        check(title == 'Rally file not loaded' and body.startswith('This browser is not letting the page save on the device.'), f'Load is refused when the device cannot save ({body[:60]!r})')
        await pg.click('#mOk'); await pg.evaluate("lsOK = true")
        big = OUT_DIR / 'big.rally'
        with open(big, 'wb') as fh: fh.truncate(50 * 1024 * 1024 + 1)
        await load(str(big)); title, body = await dlg()
        big.unlink()
        check(title == 'Rally file not loaded' and 'over 50 MB' in body, 'a file over 50 MB is refused with a message')
        await pg.click('#mOk')
        check(await pg.evaluate("Object.keys(store.rallies).length") == n_r, 'neither changed the rallies')

        # ---- a file built by hand from docs/RALLY-FILE.md, deflated by a zip tool ----
        await load(str(FIXTURE))
        await pg.wait_for_function("(n) => Object.keys(store.rallies).length > n", arg=n_r)
        check(await pg.evaluate("document.getElementById('v-setup').classList.contains('on')") and not await pg.evaluate("document.getElementById('modal').classList.contains('on')"), 'a distributed file opens on Setup, with no notice when nothing is wrong')
        got = await pg.evaluate("({ name: R().name, date: R().date, cn: R().cn, cls: R().cls, ocf: R().ocf, crew: R().crew, n: R().rows.length, ta: R().taEvents.length })")
        check(got == {'name': 'Example Rally', 'date': '2026-05-02', 'cn': 7, 'cls': 'C', 'ocf': 1.01, 'crew': {'driver': 'Jane Driver', 'navigator': 'John Navigator', 'passengers': []}, 'n': 3, 'ta': 1}, f'the Setup fields and rows are as the spec says ({got})')
        done_at = datetime.datetime(2026, 5, 2, 16, 0, 5, tzinfo=datetime.timezone.utc).timestamp() * 1000
        rows = await pg.evaluate("R().rows.map(x => [x.done, x.doneAt, x.ttDone, x.signs.length, x.restart])")
        check(rows == [[True, done_at, 9 * 3600 + 7 * 60, 0, True], [False, None, None, 0, False], [False, None, None, 1, False]], f'run state and sign images are as the spec says ({rows})')
        tt = await pg.evaluate("Core.compute(R())[2].tt")
        check(tt == 9 * 3600 + 4 * 60 + 30 + 7 * 60 + 65, 'TT = CZT + car number minutes + the Time Allowance that applies from RI 2')
        await pg.click('#tabs button[data-v=route]')
        await pg.wait_for_function("document.querySelector('#rtEdit img.sgimg') && document.querySelector('#rtEdit img.sgimg').naturalWidth === 2")
        check(True, 'the sign image of RI 3 shows on Route, replacing its tag')
        check('sign image' not in await pg.inner_text('#routeBody') and 'page image' not in await pg.inner_text('#routeBody'), 'no flags: one tag, one image')
        await pg.click('#tabs button[data-v=run]')
        check(await pg.evaluate("document.querySelector('.active-card .ac-ri').textContent.trim()") == 'RI 2', 'Run is at the first RI not complete')
        await pg.click('#tabs button[data-v=data]')
        check((await pg.inner_text('#dataBody')).count('Page images: none; sign images 0.0 MB') == 1, 'the Data line for a rally with sign images only')

        # ---- kind decides where a loaded rally opens ----
        src = zipfile.ZipFile(FIXTURE)
        def with_doc(edit):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as zo:
                d = json.loads(src.read('rally.json')); edit(d); zo.writestr('rally.json', json.dumps(d))
                for nme in src.namelist():
                    if nme != 'rally.json': zo.writestr(nme, src.read(nme))
            return buf.getvalue()
        def set_kind(k):
            def edit(d):
                if k is None: d.pop('kind', None)
                else: d['kind'] = k
            return edit
        for k, view, notice in [('saved', 'run', False), ('distributed', 'setup', False), (None, 'setup', False), ('pocket', 'setup', True)]:
            await load(with_doc(set_kind(k)))
            if notice:
                title, body = await dlg()
                check(title == 'Rally file loaded' and 'kind “pocket” is not known' in body and 'opens on Setup' in body, f'an unknown kind opens Setup with a notice ({body!r})')
                await pg.click('#mOk')
            else:
                await pg.wait_for_timeout(300)
                check(not await pg.evaluate("document.getElementById('modal').classList.contains('on')"), f'kind {k}: no notice')
            check(await pg.evaluate(f"document.getElementById('v-{view}').classList.contains('on')"), f'kind {k!r} opens on {view}')

        # ---- Delete on the Rallies list ----
        await pg.click('#tabs button[data-v=rallies]')
        ids = await pg.evaluate("Object.keys(store.rallies)")
        cur = await pg.evaluate("store.cur"); other = next(i for i in ids if i != cur)
        name = await pg.evaluate("(i) => store.rallies[i].name || 'Untitled rally'", other)
        await pg.click(f'[data-rdel="{other}"]')
        check(await pg.inner_text('#mTitle') == 'Delete rally' and (await pg.inner_text('#mOk')).strip() == 'Delete' and
              await pg.inner_text('#mBody') == f'Delete “{name}” and all its data from this device? This cannot be undone. Save it to a file first if you want to keep it.', 'the Delete text names saving to a file')
        await pg.click('#mCancel')
        check(await pg.evaluate("Object.keys(store.rallies).length") == len(ids), 'Cancel keeps the rally')
        await pg.click(f'[data-rdel="{other}"]'); await pg.click('#mOk')
        check(await pg.evaluate("[Object.keys(store.rallies).length, store.cur]") == [len(ids) - 1, cur], 'deleting another rally leaves the open one open')
        await pg.click(f'[data-rdel="{cur}"]'); await pg.click('#mOk')
        check(await pg.evaluate("store.cur") is None and await pg.evaluate("document.getElementById('v-rallies').classList.contains('on')"), 'deleting the open rally closes it and stays on the list')

        # ---- New from sample (#64): the bundled rally file, loaded exactly as Load loads it (DESIGN § Scope, § Storage → Rally files) ----
        await pg.evaluate("localStorage.clear(); indexedDB.deleteDatabase('rallyMonteStyle.pages')"); await pg.reload()
        S = await pg.evaluate(SAMPLE_DECODED)
        check(S['problems'] == 0 and S['kind'] == 'distributed' and S['id'] == SAMPLE_ID and S['n'] == SAMPLE_DETAILS['rows'], f'the shipped sample decodes cleanly: distributed, id {SAMPLE_ID}, {SAMPLE_DETAILS["rows"]} RIs')
        await new_sample(pg)
        check(await pg.evaluate("document.getElementById('v-setup').classList.contains('on')"), 'New from sample opens on Setup (kind distributed)')
        toast = (await pg.inner_text('#toast')).strip()
        check(toast == 'Loaded “Sample Rally”', f'the Loaded toast shows ({toast!r})')
        check(not await pg.evaluate("document.getElementById('modal').classList.contains('on')"), 'no notice: the sample has no content problems')
        snap0 = await pg.evaluate(SNAP)
        check(snap0['id'] == SAMPLE_ID and len(snap0['rows']) == SAMPLE_DETAILS['rows'] and [r[7] for r in snap0['rows']] == S['signs'], 'the rally has the sample id, its RIs, and as many sign images per RI as the file says')
        check(len(snap0['imgs']) == sum(S['signs']) > 0 and all(t == 'image/png' for t, _ in snap0['imgs']), f'its {len(snap0["imgs"])} sign images are in the image store, as PNG, as they were shipped')
        run_state = await pg.evaluate("R().rows.some(x => x.done || x.doneAt || x.ttDone || x.estLock) || R().taEvents.length > 0")
        check(not run_state, 'a clean run state: nothing complete, no estimate lock, no Time Allowance')
        info = await pg.evaluate("(() => { const C = Core.compute(R()); return [C.length, new Set(C.map(c => c.leg)).size, R().rows.filter(x => x.cp != null && x.cp !== '').length]; })()")
        check(info == [43, 5, 15], f'43 RIs, 5 legs, 15 CPs ({info})')
        await pg.click('#tabs button[data-v=route]')
        await pg.wait_for_function("document.querySelectorAll('#rtEdit img.sgimg[src]').length > 0")
        rt = await pg.inner_text('#routeBody')
        flags = await pg.evaluate("[...document.querySelectorAll('.flags')].flatMap(f => f.innerText.split('\\n').map(x => x.trim()).filter(Boolean))")
        no_om = await pg.evaluate("R().rows.filter(x => x.om == null).map(x => x.ri)")
        check(len(no_om) == 1 and flags == [f'RI {no_om[0]}: no OM'], f"the sample's only Route flag is the no-OM flag of its one row with no OM ({flags}, row with no OM: {no_om})")
        check(await pg.evaluate("document.querySelectorAll('#rtEdit .sgph').length") == 0 and await pg.evaluate("document.querySelectorAll('#rtEdit img.sgimg').length") == sum(S['signs']), 'every tag on Route shows its image inline, and no placeholder')
        # Save the clean sample now; Load it again at the end
        await pg.click('#tabs button[data-v=rallies]')
        n = len(downloads); await pg.click(f'[data-save="{SAMPLE_ID}"]'); await pg.wait_for_timeout(600)
        saved = OUT_DIR / 'sample-saved.rally'; await downloads[-1].save_as(saved)
        check(len(downloads) == n + 1 and sum(1 for nm in zipfile.ZipFile(saved).namelist() if nm.startswith('signs/')) == len(snap0['imgs']), 'Save writes the sample with its sign images')
        # second tap: the same-rally dialog; Replace puts the sample back as shipped
        await pg.evaluate("() => { const r = R(); r.rows[0].instr = 'edited'; r.rows[1].done = true; r.taEvents = Core.setTA(r, r.rows[2].ri, 60, 1); save(r); }")
        await pg.click('#btnNewSample'); await pg.wait_for_selector('#modal.on')
        check(await pg.inner_text('#mTitle') == 'Rally already loaded' and 'Replace' in await pg.inner_text('#mOk') and 'Keep both' in await pg.inner_text('#mAlt'), 'a second tap asks: Rally already loaded, with Replace, Keep both, and Cancel')
        await pg.click('#mCancel'); await pg.wait_for_timeout(300)
        check(await pg.evaluate("[Object.keys(store.rallies).length, R().rows[0].instr, R().rows[1].done]") == [1, 'edited', True], 'Cancel changes nothing')
        await new_sample(pg, 'replace')
        snap1 = await pg.evaluate(SNAP)
        check(snap1['rows'] == snap0['rows'] and snap1['imgs'] == snap0['imgs'] and await pg.evaluate("[Object.keys(store.rallies).length, R().id, R().taEvents.length]") == [1, SAMPLE_ID, 0], 'Replace resets the sample to its shipped state (edits, completion, and Time Allowance gone, one rally)')
        await new_sample(pg, 'both')
        check(await pg.evaluate("[R().name, Object.keys(store.rallies).length, R().id !== 'sample-rally']") == ['Sample Rally (2)', 2, True], 'Keep both adds "Sample Rally (2)"')
        snap2 = await pg.evaluate(SNAP)
        check(snap2['rows'] == snap0['rows'] and snap2['imgs'] == snap0['imgs'], 'the copy has the same rows and sign images')
        await pg.evaluate("() => { R().rows[0].instr = 'copy edited'; save(R()); }")
        await new_sample(pg, 'cancel')
        check(await pg.evaluate("[Object.keys(store.rallies).length, R().name, R().rows[0].instr]") == [2, 'Sample Rally (2)', 'copy edited'], 'Cancel after Keep both changes nothing')
        # the storage banner: refused with its text, nothing changes
        await pg.click('#tabs button[data-v=rallies]')
        await pg.evaluate("lsOK = false")
        await pg.click('#btnNewSample'); title, body = await dlg()
        check(title == 'Rally file not loaded' and body.startswith('This browser is not letting the page save on the device.'), f'with storage unavailable, New from sample is refused with the banner text ({body[:60]!r})')
        await pg.click('#mOk'); await pg.evaluate("lsOK = true")
        check(await pg.evaluate("Object.keys(store.rallies).length") == 2, 'the refusal changed nothing')
        # Save, then Load: the saved sample comes back with the same rows and images
        await load(saved.read_bytes(), 'sample.rally'); title, _ = await dlg()
        check(title == 'Rally already loaded', 'Loading the saved sample finds it already on the device')
        await pg.click('#mOk'); await pg.wait_for_function("document.getElementById('v-run').classList.contains('on')")
        snap3 = await pg.evaluate(SNAP)
        check(snap3['rows'] == snap0['rows'] and snap3['imgs'] == snap0['imgs'] and snap3['id'] == SAMPLE_ID, 'Save then Load gives the same rows and sign images')
        await b.close()

run(main)
