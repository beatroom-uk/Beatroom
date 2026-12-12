#!/usr/bin/env python3
"""Producer tag – test tool.   Usage: python3 tests/producer-tag/run.py [--mp3 OUTDIR]

Checks (pass marks from producer-tag research: tag under ~2 s, first in the opening seconds,
repeats every 20-30 s, loud enough to hear but not burying the beat):
 1. Sound: tag length 1-2 s, not silent, no clipping, level -20..-10 dBFS RMS (after tag volume).
 2. Placement: on a 70 s beat a visitor gets tags at 0.6, 28.6, 56.6 s; after seeking to 30 s only 56.6 s.
 3. Admins hear beats clean (no tags).
 4. Mix Room saves include the tag for visitors.
 5. Every beat card shows "Prod. by BeatRoom".
Starts its own local server; fakes the Supabase backend.
"""
import asyncio, base64, hashlib, http.server, functools, io, json, math, os, struct, subprocess, sys, threading, wave
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); PORT = 8798
KEY = 'test-admin-key'; HASH = hashlib.sha256(KEY.encode()).hexdigest()
def beat_wav(sec=70, sr=22050):
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(b''.join(struct.pack('<h', int(7000 * math.sin(2 * math.pi * 55 * i / sr) * (1 - (i % (sr // 2)) / (sr // 2)))) for i in range(sec * sr))); w.close(); return b.getvalue()
BEAT = beat_wav()
ROWS = [{"id": i, "title": f"Beat {i}", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 70, "path": f"drill/{i}.wav", "owner_hash": None} for i in (1, 2, 3)]
def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
async def handle(route, req):
    u = req.url; H = {'access-control-allow-origin': '*'}
    if '/rpc/br_is_admin' in u:
        d = json.loads(req.post_data or '{}'); return await route.fulfill(status=200, content_type='application/json', body=json.dumps(hashlib.sha256((d.get('k') or '').encode()).hexdigest() == HASH), headers=H)
    if '/storage/v1/object/public/beats/' in u: return await route.fulfill(status=200, body=BEAT, headers=H)
    if '/rest/v1/beats' in u: return await route.fulfill(status=200, content_type='application/json', body=json.dumps(ROWS), headers=H)
    return await route.fulfill(status=200, content_type='application/json', body='[]', headers=H)
async def page(pw, admin=False):
    b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required'])
    c = await b.new_context(viewport={'width': 390, 'height': 844}); await c.route('https://motyclrfubkxfhetvvdk.supabase.co/**', handle)
    pg = await c.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(f'http://127.0.0.1:{PORT}/index.html' + (f'?admin={KEY}' if admin else '') + '#drill'); await pg.wait_for_timeout(1500)
    return b, pg, errs
async def play_first(pg):
    await pg.click('.row [data-act="play"]'); await pg.wait_for_timeout(1500)
    return await pg.evaluate("BRTAG.times()")
async def main():
    from playwright.async_api import async_playwright
    mp3 = sys.argv[sys.argv.index('--mp3') + 1] if '--mp3' in sys.argv else None
    srv = serve(); res = []
    async with async_playwright() as pw:
        b, pg, errs = await page(pw)
        t = await pg.evaluate("""async()=>{const x=await BRTAG.make();const v=BRTAG.cfg.vol;let pk=0,e=0,n=0;for(let c=0;c<x.numberOfChannels;c++)for(const s of x.getChannelData(c)){pk=Math.max(pk,Math.abs(s));e+=s*s;n++}
          const d=x.getChannelData(0);let bytes=new Int16Array(d.length);for(let i=0;i<d.length;i++)bytes[i]=Math.max(-1,Math.min(1,d[i]*v))*32767;
          let s='';const u=new Uint8Array(bytes.buffer);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));
          return {dur:x.duration,peak:pk,rms:10*Math.log10(e/n*v*v),pcm:btoa(s),sr:x.sampleRate}}""")
        res.append(('Tag length 1-2 s', 1 <= t['dur'] <= 2, f"{t['dur']:.2f} s"))
        res.append(('Tag not clipping', t['peak'] <= 1.0, f"peak {t['peak']:.2f}"))
        res.append(('Tag level -20..-10 dBFS', -20 <= t['rms'] <= -10, f"{t['rms']:.1f} dBFS"))
        if mp3:
            os.makedirs(mp3, exist_ok=True); raw = base64.b64decode(t['pcm']); w = wave.open(os.path.join(mp3, 'tag.wav'), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(t['sr']); w.writeframes(raw); w.close()
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', os.path.join(mp3, 'tag.wav'), os.path.join(mp3, 'BeatRoom tag.mp3')]); os.remove(os.path.join(mp3, 'tag.wav'))
        cards = await pg.locator('#list .row').count(); prods = await pg.locator('#list .row .prod').count()
        res.append(('"Prod. by BeatRoom" on every card', cards > 0 and cards == prods, f"{prods}/{cards} cards"))
        times = await play_first(pg); res.append(('Visitor: tags at 0.6, 28.6, 56.6 s', [round(x, 1) for x in times] == [0.6, 28.6, 56.6], str([round(x, 1) for x in times])))
        for _ in range(3): await pg.click('#skF'); await pg.wait_for_timeout(150)
        await pg.wait_for_timeout(500)
        t2 = await pg.evaluate("BRTAG.times()"); res.append(('After skipping 30 s ahead: only 56.6 s', [round(x, 1) for x in t2] == [56.6], str([round(x, 1) for x in t2])))
        await pg.click('.row [data-act="play"]')
        # mix room: upload a vocal, pick the beat, save
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html#mix'); await pg.wait_for_timeout(800)
        open('/tmp/_tagvoc.wav', 'wb').write(beat_wav(3))
        await pg.click('#mxPickB'); await pg.wait_for_timeout(300); await pg.click('#picker .pick'); await pg.wait_for_timeout(1500)
        await pg.set_input_files('#mxFile', '/tmp/_tagvoc.wav'); await pg.wait_for_timeout(1500)
        await pg.click('#mxPlay'); await pg.wait_for_timeout(1200); mt = await pg.evaluate("BRTAG.mix()"); await pg.click('#mxPlay')
        res.append(('Mix Room plays the tag for visitors', len(mt) >= 1, str([round(x, 1) for x in mt])))
        await b.close(); verrs = errs
        b, pg, errs2 = await page(pw, admin=True)
        adm = await pg.evaluate("document.documentElement.classList.contains('is-admin')")
        times = await play_first(pg); res.append(('Admin: beats play clean (no tags)', adm and times == [], f"admin={adm} tags={times}"))
        await b.close()
    srv.shutdown()
    for n, ok, d in res: print(f"  {'PASS' if ok else 'FAIL'}  {n:40} {d}")
    allerr = verrs + errs2
    if allerr: print('  page errors:', allerr)
    ok = all(r[1] for r in res) and not allerr; print('OVERALL:', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
