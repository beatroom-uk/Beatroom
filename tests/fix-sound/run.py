#!/usr/bin/env python3
"""Fix my sound – test tool.

Usage:  python3 tests/fix-sound/run.py [--mp3 OUTDIR]

1. Signal test: runs the app's real clean-up code on a badly recorded test singer at
   Light / Normal / Strong and checks the numbers against pass marks.
2. App test: records a take in the Studio, taps "Fix my sound on my last take",
   switches Before/After, nudges a slider and saves a mix — fails on any page error.
Needs: playwright + Chrome at /usr/bin/google-chrome. Starts its own local web server.
"""
import asyncio, base64, json, os, subprocess, sys, time, http.server, threading, functools
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HARNESS = open(os.path.join(os.path.dirname(__file__), 'harness.js')).read()
PORT = 8799
# pass marks (dB = change vs the bad recording, positive = better)
MARKS = {
 'light':  {'noise': 5, 'echo': 4},
 'normal': {'noise': 7, 'echo': 7},
 'strong': {'noise': 8, 'echo': 9},
}
def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s

async def signal_test(pw, mp3dir):
    from playwright.async_api import async_playwright
    b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg = await b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(f'http://127.0.0.1:{PORT}/index.html'); await pg.wait_for_timeout(500)
    ok = True
    print('\nSIGNAL TEST   (average of 3 fixed test recordings; dB relative to the sung notes; noise/echo lower = better)')
    print(f"{'level':7} {'noise':>14} {'echo tail':>14} {'quiet part':>14} {'voice match':>13} {'distort':>7}  result")
    for lv in ['light', 'normal', 'strong']:
        runs = [await pg.evaluate(HARNESS, [lv, seed]) for seed in (11, 222, 3333)]
        avg = lambda side, k: sum(float(x[side][k]) for x in runs) / len(runs)
        r = runs[0]; r['peak'] = max(x['peak'] for x in runs); r['squashed'] = max(x['squashed'] for x in runs)
        bf = {k: f"{avg('before', k):.1f}" for k in ['noise', 'echoTail', 'quietPhrase']}; af = {k: f"{avg('after', k):.1f}" for k in ['noise', 'echoTail', 'quietPhrase']}
        dn = float(bf['noise']) - float(af['noise']); de = float(bf['echoTail']) - float(af['echoTail'])
        q = float(af['quietPhrase']); ec_b, ec_a = avg('before', 'envCorr'), avg('after', 'envCorr')
        checks = [dn >= MARKS[lv]['noise'], de >= MARKS[lv]['echo'], abs(q) <= 4, ec_a >= ec_b, r['peak'] <= 1.0 and r['squashed'] < 0.05]
        res = 'PASS' if all(checks) else 'FAIL ' + ','.join(n for n, c in zip(['noise', 'echo', 'quiet', 'match', 'distortion'], checks) if not c)
        ok &= all(checks)
        print(f"{lv:7} {bf['noise']:>6}→{af['noise']:>6} {bf['echoTail']:>6}→{af['echoTail']:>6} {bf['quietPhrase']:>6}→{af['quietPhrase']:>6} {ec_b:.2f}→{ec_a:.2f} {r['squashed']:5.2f}%  {res}")
        if mp3dir:
            os.makedirs(mp3dir, exist_ok=True)
            for k in ['Before', 'After']:
                w = os.path.join(mp3dir, f'{lv}-{k}.wav'); open(w, 'wb').write(base64.b64decode(r['wav' + k]))
                subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', w, '-b:a', '192k', w[:-4] + '.mp3']); os.remove(w)
    if errs: print('page errors:', errs); ok = False
    await b.close(); return ok

async def app_test(pw):
    b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
    c = await b.new_context(viewport={'width': 390, 'height': 844}); await c.grant_permissions(['microphone'])
    rows = [{"id": 1, "title": "Test Beat", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 8, "path": "drill/t.wav", "owner_hash": None}]
    import io, wave, math, struct
    buf = io.BytesIO(); w = wave.open(buf, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b''.join(struct.pack('<h', int(6000 * math.sin(2 * math.pi * 55 * i / 22050) * (1 - (i % 11025) / 11025))) for i in range(22050 * 8))); w.close(); beat = buf.getvalue()
    async def handle(route, req):
        u = req.url; H = {'access-control-allow-origin': '*'}
        if '/storage/v1/object/public/beats/' in u and beat: return await route.fulfill(status=200, body=beat, headers=H)
        if '/rest/v1/beats' in u: return await route.fulfill(status=200, content_type='application/json', body=json.dumps(rows), headers=H)
        return await route.fulfill(status=200, content_type='application/json', body='[]', headers=H)
    await c.route('https://motyclrfubkxfhetvvdk.supabase.co/**', handle)
    pg = await c.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    async def wait_stat(txts, n=60):
        for _ in range(n):
            await pg.wait_for_timeout(500); s = await pg.text_content('#mxStat')
            if any(t in s for t in txts): return s
        return s
    print('\nAPP TEST')
    await pg.goto(f'http://127.0.0.1:{PORT}/index.html#studio'); await pg.wait_for_timeout(900)
    await pg.click('#bChoose'); await pg.wait_for_timeout(300); await pg.click('#picker .pick'); await pg.wait_for_timeout(500)
    await pg.click('#bRec'); await pg.wait_for_timeout(4500); await pg.click('#bRec'); await pg.wait_for_timeout(1500)
    steps = []
    steps.append(('Studio shortcut shown', await pg.is_visible('#stFix')))
    await pg.click('#stFix'); s = await wait_stat(['Playing your fixed', 'Done', 'Couldn']); print('   status:', s, '| play button:', await pg.text_content('#mxPlay'), '| time:', await pg.text_content('#mxT'))
    found = await pg.text_content('#fxFound')
    steps.append(('Fix my sound ran', 'Removed' in found or 'Balanced' in found or 'tone' in found.lower()))
    steps.append(('Plays after fixing', 'Stop' in await pg.text_content('#mxPlay')))
    await pg.click('#fxAbB'); await pg.wait_for_timeout(1200); steps.append(('Before selected', 'on' in (await pg.get_attribute('#fxAbB', 'class') or '')))
    await pg.click('#fxAbA'); await wait_stat(['Done', ''], 6); await pg.wait_for_timeout(1500); steps.append(('After selected', 'on' in (await pg.get_attribute('#fxAbA', 'class') or '')))
    await pg.click('#fxFine summary'); await pg.fill('#fx_noise', '95'); await pg.dispatch_event('#fx_noise', 'input'); await pg.wait_for_timeout(3000)
    steps.append(('Slider updates value', '95' in await pg.text_content('#fxv_noise')))
    await pg.click('[data-mat="natural"]'); await pg.wait_for_timeout(4000)
    if 'Stop' in await pg.text_content('#mxPlay'): await pg.click('#mxPlay')
    await pg.click('#mxSave'); s = await wait_stat(['Saved', 'Couldn'], 80); steps.append(('Mix saves with fix + autotune', 'Saved' in s))
    await pg.reload(); await pg.wait_for_timeout(1200); await pg.goto(f'http://127.0.0.1:{PORT}/index.html#mix'); await pg.wait_for_timeout(800)
    await pg.click('#mxList [data-vxo]'); await pg.wait_for_timeout(2500)
    steps.append(('Fix remembered after reload', 'on' in (await pg.get_attribute('#fxAbA', 'class') or '')))
    await pg.screenshot(path='/tmp/fix-sound-app.png', full_page=True)
    for n, v in steps: print(f"  {'PASS' if v else 'FAIL'}  {n}")
    if errs: print('  page errors:', errs)
    await b.close(); return all(v for _, v in steps) and not errs

async def main():
    from playwright.async_api import async_playwright
    mp3 = sys.argv[sys.argv.index('--mp3') + 1] if '--mp3' in sys.argv else None
    srv = serve()
    async with async_playwright() as pw:
        a = await signal_test(pw, mp3); b = await app_test(pw)
    srv.shutdown(); print('\nOVERALL:', 'PASS' if a and b else 'FAIL'); sys.exit(0 if a and b else 1)
asyncio.run(main())
