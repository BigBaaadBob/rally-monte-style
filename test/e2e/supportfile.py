"""Support file (issue #88; docs/SUPPORT-FILE.md, DESIGN § Storage and Rally files): the Data tab's Save support file, the read log (one entry
per Read or Re-read action, failures included), pinning of page copies, Delete rally, Clear Route Instructions, Load → Replace and Keep both,
a read running while its rally is deleted, and the IndexedDB v1 to v2 upgrade. The Anthropic API is mocked. Logic is checked at 390x844 only.
Run from the repo root after a build."""
from _common import ROOT, APP_URL, launch_browser, check, capture_errors, run, new_sample
import base64, io, json, re, zipfile
from playwright.async_api import async_playwright

PAGE = ROOT / 'test/e2e/page.png'
KEY = 'sk-ant-test-e2e-KEY-7c1d9e0f4a'
IMG = {'name': 'p1.png', 'mimeType': 'image/png', 'buffer': PAGE.read_bytes()}
# The reader's reply for a page (invented). The rows' row and y are what the log must hold back as the raw reply.
REPLY = [{'ri': 401, 'om': '1.10', 'czt': None, 'cp': None, 'instr': 'L at T', 'info': '', 'row': 1, 'y': 0.3},
         {'ri': 402, 'om': '2.00', 'czt': None, 'cp': None, 'instr': 'R at stop', 'info': '', 'row': 2, 'y': 0.5}]
RULE5_PAGE = ['page', 'sent', 'decode', 'rotation', 'reply', 'error', 'copy', 'analysis', 'rows']
RULE5_ANALYSIS = ['pass1', 'pass2', 'corrected', 'useRules', 'head', 'headFound', 'pageCheck', 'sound', 'instruction', 'disagree', 'reasons']
RULE5_PASS = ['raw', 'rejEdge', 'rejStreak', 'grid', 'ok', 'diag', 'hout']


async def main():
    async with async_playwright() as p:
        b = await launch_browser(p)
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, accept_downloads=True)
        mock = {'mode': 'ok', 'delay': 0, 'calls': 0}

        async def api(route):
            import asyncio
            mock['calls'] += 1
            if mock['delay']: await asyncio.sleep(mock['delay'])
            if mock['mode'] == '401':
                await route.fulfill(status=401, content_type='application/json', body='{"error":"bad key"}', headers={'access-control-allow-origin': '*'}); return
            await route.fulfill(status=200, content_type='application/json', headers={'access-control-allow-origin': '*'},
                                body=json.dumps({'content': [{'type': 'text', 'text': '```json\n' + json.dumps(REPLY) + '\n```'}], 'stop_reason': 'end_turn'}))
        await ctx.route('https://api.anthropic.com/**', api)
        pg = await ctx.new_page(); capture_errors(pg, label='support', allow=[('console', r'status of 401', 'the mocked API refuses the key, for the failed-read check')])
        downloads = []
        pg.on('download', lambda d: downloads.append(d))
        await pg.goto(APP_URL); await pg.evaluate("localStorage.clear(); indexedDB.deleteDatabase('rallyMonteStyle.pages')"); await pg.reload()
        await pg.evaluate("navigator.canShare = undefined; navigator.share = undefined")
        await pg.click('#btnNew'); await pg.fill('#fName', 'Support Test'); await pg.click('#tabs button[data-v=route]')
        await pg.fill('#fKey', KEY); await pg.click('#bKey')

        async def ok(): await pg.wait_for_selector('#modal.on'); await pg.click('#mOk')
        async def idle(): await pg.wait_for_function("!readingBy.size", timeout=30000); await pg.wait_for_timeout(300)
        async def log_len(rid=None): return await pg.evaluate("(rid) => (readLogs.get(rid || R().id) || []).length", rid)
        async def in_idb(ids): return await pg.evaluate("async (ids) => { const out = []; for (const i of ids) out.push(!!(await pageGet(i))); return out; }", ids)
        async def log_in_idb(rid): return await pg.evaluate("async (rid) => (await idbReq('readonly', s => s.get(rid), LOG_STORE)) !== undefined", rid)
        async def read_pages(photo=True):
            await pg.click('#tabs button[data-v=route]')
            if photo: await pg.set_input_files('#fPages', IMG)
            await pg.click('#btnRead'); await ok(); await idle()
        async def reread(i=0):
            await pg.click('#tabs button[data-v=route]')
            await pg.click(f'[data-reread="{i}"]'); await ok(); await idle()
        async def download(selector):
            n = len(downloads)
            await pg.click(selector)
            await pg.wait_for_function('1', timeout=100); await pg.wait_for_timeout(600)
            check(len(downloads) == n + 1, f'{selector} downloads one file')
            d = downloads[-1]; path = await d.path()
            return d.suggested_filename, open(path, 'rb').read()

        # ---- Data tab: Save support file replaces Download JSON ----
        await read_pages()
        rid = await pg.evaluate('R().id')
        await pg.click('#tabs button[data-v=data]')
        check(await pg.query_selector('#xSupport') is not None and (await pg.inner_text('#xSupport')).strip() == 'Save support file', 'the Data tab has Save support file')
        check(await pg.query_selector('#xJSON') is None, 'Download JSON is gone from the Data tab')
        txt = await pg.inner_text('#v-data')
        check('Download JSON' not in txt and 'Save support file' in txt, 'the Data tab no longer mentions Download JSON')

        # ---- the read log: one entry for the action, with every field of rule 5 for the page ----
        check(await log_len() == 1, 'a Read action adds one log entry')
        e = await pg.evaluate("readLogs.get(R().id)[0]")
        check(all(k in e for k in ('at', 'build', 'model', 'screen', 'pages')) and e['model'] == 'claude-sonnet-5-5' and e['build'] == await pg.evaluate('APP_VERSION'), 'the entry holds the time, build, and model')
        check(set(e['screen']) == {'w', 'h', 'orientation'} and e['screen']['w'] > 0 and e['screen']['orientation'], f"the entry holds the screen size and orientation ({e['screen']})")
        vp = await pg.evaluate("({ w: innerWidth, h: innerHeight, dpr: devicePixelRatio })")
        check(e['viewport'] == {'w': vp['w'], 'h': vp['h']} and e['dpr'] == vp['dpr'], f"the entry holds the viewport and the pixel ratio ({e['viewport']}, {e['dpr']})")
        pgl = e['pages'][0]
        check(all(k in pgl for k in RULE5_PAGE), f'the page record has every rule 5 field ({sorted(pgl)})')
        check(pgl['sent']['w'] > 0 and pgl['sent']['h'] > 0 and pgl['sent']['bytes'] > 0, 'the size of the image sent (pixels and bytes)')
        check(pgl['rotation'] == 0, 'the rotation returned')
        check([(r['row'], r['y']) for r in pgl['reply']] == [(r['row'], r['y']) for r in REPLY] and pgl['reply'][0]['instr'] == 'L at T', "the reader's raw reply for each row (row, y, text fields)")
        a = pgl['analysis']
        check(all(k in a for k in RULE5_ANALYSIS), 'the analysis has the page-level fields')
        check(all(k in a['pass1'] for k in RULE5_PASS), 'pass 1 has the raw and kept counts, rejected rules, and gridOf results')
        check(a['pass2'] == 'not run' or all(k in a['pass2'] for k in RULE5_PASS), 'pass 2 is "not run" or has the same fields (never 0)')
        check(len(pgl['rows']) == len(REPLY) and all(r['src'] in ('rules', 'row', 'fallback', 'y', None) for r in pgl['rows']), 'each row has its band source and reason')
        check(pgl['copy'] and pgl['copy']['w'] > 0 and pgl['copy']['id'] in await pg.evaluate("R().rows.map(x => x.band ? x.band.page : x.imgCheck)"), 'the page-copy id and size are those the rows use')
        c1 = pgl['copy']['id']

        # ---- a failed read is logged, with its cause and HTTP status ----
        mock['mode'] = '401'
        await reread(); n = await log_len()
        check(n == 2, 'a Re-read that fails adds an entry')
        err = (await pg.evaluate("readLogs.get(R().id)[1]"))['pages'][0]
        check(err['error'] and err['error']['status'] == 401 and err['error']['cause'] == 'key-rejected' and '401' in err['error']['message'], f"the entry holds the cause, the status, and the message ({err['error']})")
        check(err['sent']['bytes'] > 0 and err['copy'] is None and err['reply'] is None, 'the failed page holds the image sent, and no reply or copy')
        mock['mode'] = 'ok'

        # ---- pinning: a copy a log entry refers to survives Re-read and the startup sweep ----
        await reread()
        used = await pg.evaluate("R().rows.map(x => x.band ? x.band.page : x.imgCheck)")
        check(await log_len() == 3 and c1 not in used, 'after a Re-read the rows use a new page copy')
        check(await in_idb([c1]) == [True], 'the earlier copy, no longer used by any row, is kept because a log entry refers to it')
        await pg.reload(); await pg.wait_for_function('pagesReady'); await pg.wait_for_timeout(500)
        check(await in_idb([c1]) == [True] and await log_len(rid) == 3, 'the startup sweep keeps it, and the log survives the reload')
        await pg.evaluate("navigator.canShare = undefined; navigator.share = undefined")

        # ---- Save support file: name, container, header, log, no key, page copies byte for byte ----
        await pg.click('#tabs button[data-v=data]')
        rally = await pg.evaluate("({ date: R().date, name: R().name })")
        name, sup = await download('#xSupport')
        want = re.sub(r'[^\w.-]+', '_', f"{rally['date']} {rally['name'] or 'rally'} support".strip(), flags=re.ASCII) + '.rally'
        check(name == want and name.endswith('support.rally'), f'the file is named like Save with support before .rally ({name!r})')
        z = zipfile.ZipFile(io.BytesIO(sup)); names = z.namelist()
        check('rally.json' in names and 'support.json' in names and any(n.startswith('pages/') for n in names), f'the container: rally.json, support.json, pages/ ({names})')
        check(all(i.compress_type == 0 for i in z.infolist()), 'entries are stored')
        check(KEY.encode() not in sup and b'x-api-key' not in sup, 'the API key and the request headers are not in the file')
        sj = json.loads(z.read('support.json'))
        check(sj['format'] == 'rally-monte-style-support' and sj['version'] == 1, 'support.json names its format and version')
        check(all(k in sj for k in ('savedAt', 'build', 'userAgent', 'screen', 'viewport', 'dpr', 'settings', 'bands', 'log', 'pages')), 'support.json has the header (with the viewport and pixel ratio), bands, log, and pages')
        check(sj['viewport'] == {'w': vp['w'], 'h': vp['h']} and sj['dpr'] == vp['dpr'], "the header's viewport and pixel ratio are the device's at save")
        check(set(sj['settings']) == {'model', 'fmt', 'theme'} and sj['userAgent'].startswith('Mozilla'), 'the settings are model, time format, and theme; the user agent is recorded')
        check(len(sj['log']) == 3 and [len(x['pages']) for x in sj['log']] == [1, 1, 1], 'the log: one entry for each action, oldest first')
        stored = await pg.evaluate("R().rows.map(x => ({ ri: x.ri, band: x.band || null, imgCheck: x.imgCheck || null }))")
        check(len(sj['bands']) == len(stored) and all((s['band'] is None) == ('band' not in o) for s, o in zip(stored, sj['bands'])), 'band state for each row in rally order (a row with no band has imgCheck, never both)')
        for pid, info in sj['pages'].items():
            if info['status'] == 'included':
                got = base64.b64encode(z.read(f'pages/{pid}.jpg')).decode()
                have = await pg.evaluate("async (id) => { const b = await pageGet(id); const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (const v of u) s += String.fromCharCode(v); return btoa(s); }", pid)
                check(got == have, f'pages/{pid}.jpg is byte-identical to the stored copy')
        check(c1 in sj['pages'] and sj['pages'][c1]['status'] == 'included', 'the copy only the log refers to is in the file')
        # Save for the same rally: the same rally.json (but the save time) and the same sign images
        await pg.click('#tabs button[data-v=rallies]')
        sname, plain = await download(f'[data-save="{rid}"]')
        zp = zipfile.ZipFile(io.BytesIO(plain))
        strip = lambda raw: {k: v for k, v in json.loads(raw).items() if k != 'savedAt'}
        check(strip(zp.read('rally.json')) == strip(z.read('rally.json')), "rally.json is Save's, apart from the save time")
        check(all(zp.read(n) == z.read(n) for n in zp.namelist() if n.startswith('signs/')) and sorted(n for n in zp.namelist() if n.startswith('signs/')) == sorted(n for n in names if n.startswith('signs/')), "signs/ is Save's")
        check(sname != name and sname.endswith('.rally') and 'support' not in sname, f'Save keeps its own name ({sname!r})')

        # ---- Load: a support file loads as its rally; Replace keeps the log and its copies, Keep both starts empty ----
        async def load(data, again):
            await pg.set_input_files('#fLoad', files=[{'name': 'x.rally', 'mimeType': 'application/octet-stream', 'buffer': data}])
            await pg.wait_for_selector('#modal.on')
            await pg.click({'both': '#mAlt', 'replace': '#mOk'}[again]); await pg.wait_for_timeout(800)
        before_ids = await pg.evaluate("Object.keys(store.rallies)")
        await load(sup, 'both')
        new = await pg.evaluate("R().id")
        check(new != rid and new not in before_ids and await log_len(new) == 0, 'Keep both: the new rally has an empty read log')
        check(await pg.evaluate("R().rows.length") == len(stored) and await pg.evaluate("(R().rows.every(x => !x.band && !x.imgCheck))"), 'only the embedded rally loads: no bands or page copies come back')
        check(await log_len(rid) == 3, 'Keep both leaves the original rally\'s log')
        await load(sup, 'replace')
        # Replace of the original id: choose the original by loading while it is the same id
        check(await log_len(rid) == 3 and await in_idb([c1]) == [True] and await pg.evaluate("R().id") == rid, 'Replace keeps the read log and the copies it pins')
        await pg.evaluate("navigator.canShare = undefined; navigator.share = undefined")

        # ---- Delete row and Clear Route Instructions leave the log ----
        await pg.click('#tabs button[data-v=route]')
        await pg.click('#routeBody [data-del="0"]'); await ok(); await pg.wait_for_timeout(300)
        check(await log_len() == 3, 'Delete row leaves the log')
        await pg.click('#btnClearRI'); await ok(); await pg.wait_for_timeout(500)
        check(await pg.evaluate('R().rows.length') == 0 and await log_len() == 3 and await in_idb([c1]) == [True], 'Clear Route Instructions leaves the log and the copies it pins')

        # ---- Delete rally while a read is running: the read is discarded, no entry is written, the log goes ----
        mock['delay'] = 1.5; mock['mode'] = 'ok'
        await pg.set_input_files('#fPages', IMG); await pg.click('#btnRead')
        await pg.wait_for_function("readingBy.has(R().id)", timeout=5000)
        await pg.click('#tabs button[data-v=rallies]'); await pg.click(f'[data-rdel="{rid}"]'); await ok()
        await pg.wait_for_function("!readingBy.size", timeout=30000); await pg.wait_for_timeout(800)
        mock['delay'] = 0
        check(rid not in await pg.evaluate("Object.keys(store.rallies)"), 'the rally is deleted')
        check(not await pg.evaluate("(rid) => readLogs.has(rid)", rid) and not await log_in_idb(rid), 'Delete rally removes the log, and the discarded read wrote no entry')
        check(await in_idb([c1]) == [False], 'the copies the log pinned are freed with it')

        # ---- IndexedDB v1 to v2: a v1 database with page copies and sign images opens as v2 with every record, and the sweep frees nothing a row uses ----
        await new_sample(pg)
        await pg.click('#tabs button[data-v=route]')
        await read_pages()                                        # a page copy used by rows, in the Sample's rally
        used = await pg.evaluate("Core.pagesUsed(R().rows)")
        pgs = [i for i in used if i.startswith('pg')]; sgs = [i for i in used if i.startswith('sg')]
        check(pgs and sgs, f'the rally uses page copies and sign images ({len(pgs)}, {len(sgs)})')
        dump = await pg.evaluate("""async () => { const out = []; for (const id of [...pageIndex.keys()]) { const b = await pageGet(id); const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (const v of u) s += String.fromCharCode(v); out.push([id, b.type, btoa(s)]); } return out; }""")
        await pg.goto(PAGE.as_uri())                              # another page of the same origin: build a v1 database holding those records
        await pg.evaluate("""async (dump) => {
          await new Promise((res, rej) => { const q = indexedDB.deleteDatabase('rallyMonteStyle.pages'); q.onsuccess = res; q.onerror = () => rej(q.error); q.onblocked = res; });
          const db = await new Promise((res, rej) => { const q = indexedDB.open('rallyMonteStyle.pages', 1); q.onupgradeneeded = () => q.result.createObjectStore('pages'); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
          await new Promise((res, rej) => { const tx = db.transaction('pages', 'readwrite'), s = tx.objectStore('pages');
            for (const [id, type, b64] of dump) s.put(new Blob([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], { type }), id); tx.oncomplete = res; tx.onerror = () => rej(tx.error); });
          const ver = db.version, stores = [...db.objectStoreNames]; db.close(); return { ver, stores }; }""", dump)
        v1 = await pg.evaluate("indexedDB.databases().then(l => l.filter(d => d.name === 'rallyMonteStyle.pages').map(d => d.version))")
        check(v1 == [1], f'the test database is version 1 ({v1})')
        await pg.goto(APP_URL); await pg.wait_for_function('pagesReady'); await pg.wait_for_timeout(800)
        info = await pg.evaluate("idb().then(db => ({ ver: db.version, stores: [...db.objectStoreNames] }))")
        check(info['ver'] == 2 and set(info['stores']) == {'pages', 'readlog'}, f'it opens as version 2 with the log store ({info})')
        back = await pg.evaluate("""async (ids) => { const out = []; for (const id of ids) { const b = await pageGet(id); if (!b) { out.push([id, null]); continue; } const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (const v of u) s += String.fromCharCode(v); out.push([id, b.type, btoa(s)]); } return out; }""", [d[0] for d in dump])
        mine = {d[0] for d in dump}
        check(all(r[1] is not None for r in back if r[0] in used), 'every record a row uses is still there after the upgrade and the startup sweep')
        check(all(tuple(r) == tuple(d) for r, d in zip(back, dump) if r[0] in used), 'the records are byte-identical (type and bytes)')
        check(await pg.evaluate("(ids) => ids.every(id => pageIndex.has(id))", used), 'the page index holds every id the rows use')
        check(await pg.evaluate("readLogs.size") == 0, 'a v1 database has no read log')
        await b.close()


run(main)
