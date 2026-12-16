#!/usr/bin/env python3
"""Demo beat test: "Day Out" shows DEMO, can be played, can't be sung on by visitors (no Sing button, not in the Studio list,
blocked in Studio + Mix Room). Owners can still use it. Other beats unaffected.  Run: python3 tests/daytime.py tests/demo-beat/run.py"""
import asyncio, functools, http.server, json, threading, sys, io, wave, math, struct, hashlib, os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'));PORT=8798;SB='https://motyclrfubkxfhetvvdk.supabase.co';KEY='k';HASH=hashlib.sha256(KEY.encode()).hexdigest()
def wav():
    b=io.BytesIO();w=wave.open(b,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(b''.join(struct.pack('<h',int(5000*math.sin(i/30))) for i in range(22050*4)));w.close();return b.getvalue()
WAV=wav()
BEATS=[{"id":1,"title":"Back roads","genre":"drill","bpm":145,"duration":4,"path":"d/a.wav","created_at":"2026-11-01T00:00:00Z"},{"id":3,"title":"Day Out","genre":"drill","bpm":142,"duration":4,"path":"d/c.wav","created_at":"2026-11-01T00:00:00Z"}]
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT);h.log_message=lambda *a:None
    s=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),h);threading.Thread(target=s.serve_forever,daemon=True).start()
async def handle(route,req):
    u=req.url;H={'access-control-allow-origin':'*'}
    if '/storage/v1/object/public/beats/' in u:return await route.fulfill(status=200,body=WAV,headers={**H,'content-type':'audio/wav'})
    if '/rest/v1/beats' in u:return await route.fulfill(status=200,content_type='application/json',body=json.dumps(BEATS),headers=H)
    if 'rpc/br_is_admin' in u:
        d=json.loads(req.post_data or '{}');return await route.fulfill(status=200,content_type='application/json',body=json.dumps(d.get('k')==KEY),headers=H)
    return await route.fulfill(status=200,content_type='application/json',body='[]',headers=H)
async def main():
    from playwright.async_api import async_playwright
    serve();res=[];errs=[];add=lambda n,ok,d='':res.append((n,bool(ok),str(d)[:80]))
    async with async_playwright() as pw:
        br=await pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--autoplay-policy=no-user-gesture-required'])
        for who,url in [('visitor',f'http://127.0.0.1:{PORT}/index.html#drill'),('owner',f'http://127.0.0.1:{PORT}/index.html?admin={KEY}#drill')]:
            c=await br.new_context(viewport={'width':390,'height':844});await c.route(SB+'/**',handle);pg=await c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto(url);await pg.wait_for_timeout(1500)
            day=pg.locator('#list .row[data-id="sb-3"]');back=pg.locator('#list .row[data-id="sb-1"]')
            add(f'{who}: Day Out shows DEMO label',await day.locator('.demob').count()==1)
            add(f'{who}: Back roads has no DEMO label',await back.locator('.demob').count()==0)
            await day.locator('[data-act="play"]').click();await pg.wait_for_timeout(700)
            add(f'{who}: Day Out can still be played',(await pg.evaluate("BRDEMO.playing()"))=='Day Out')
            sing=await day.locator('[data-act="sing"]').count()
            if who=='visitor':
                add('visitor: no Sing button on Day Out (says listen only)',sing==0 and 'listen only' in (await day.text_content()))
                add('visitor: Back roads still has Sing',await back.locator('[data-act="sing"]').count()==1)
                await pg.goto(f'http://127.0.0.1:{PORT}/index.html#studio');await pg.wait_for_timeout(800);await pg.click('#bChoose');await pg.wait_for_timeout(300)
                names=await pg.evaluate("[...document.querySelectorAll('#picker .pick b')].map(x=>x.textContent)")
                add('visitor: Day Out not in the Studio beat list',('Day Out' not in names) and ('Back roads' in names),names)
                blocked=not await pg.evaluate("BRDEMO.tryStudio('Day Out')")
                add('visitor: Studio refuses Day Out even if forced',blocked)
                mx=not await pg.evaluate("BRDEMO.tryMix('Day Out')")
                add('visitor: Mix Room refuses Day Out',mx)
            else:
                add('owner: can still Sing on Day Out (to test it)',sing==1 and await pg.evaluate("BRDEMO.tryStudio('Day Out')"))
            await c.close()
        await br.close()
    for n,ok,d in res:print(f"  {'PASS' if ok else 'FAIL'}  {n:58} {d}")
    if errs:print('  page errors:',errs)
    ok=all(r[1] for r in res) and not errs;print('OVERALL:','PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
