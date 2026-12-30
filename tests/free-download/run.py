#!/usr/bin/env python3
"""Free clean download test. Run: python3 tests/daytime.py tests/free-download/run.py
Checks: every beat has '⬇ Free' (not the demo), no Buy/£ anywhere for visitors, the panel shows the free-for-profit terms,
the downloaded file is byte-for-byte the clean beat (no tag) with a 'Prod. by BeatRoom' file name, the landing button works,
licence + privacy pages say free, no page errors."""
import asyncio, functools, hashlib, http.server, json, threading, sys, io, wave, math, struct, os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'));PORT=8801;SB='https://motyclrfubkxfhetvvdk.supabase.co'
def wav(f):
    b=io.BytesIO();w=wave.open(b,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(b''.join(struct.pack('<h',int(5000*math.sin(i*f))) for i in range(22050*3)));w.close();return b.getvalue()
FILES={'d/a.wav':wav(.03),'d/b.wav':wav(.05),'d/c.wav':wav(.07)}
from datetime import datetime,timedelta,timezone
now=datetime.now(timezone.utc)
BEATS=[{"id":1,"title":"Back roads","genre":"drill","bpm":145,"duration":3,"path":"d/a.wav","created_at":(now-timedelta(days=2)).isoformat(),"plays":3,"buy_url":"https://payhip.com/b/M9zGb","buy_price":"£10"},
       {"id":2,"title":"Rewind","genre":"drill","bpm":140,"duration":3,"path":"d/b.wav","created_at":(now-timedelta(days=30)).isoformat(),"plays":9,"buy_url":"https://payhip.com/b/iba0D","buy_price":"£10"},
       {"id":3,"title":"Day Out","genre":"drill","bpm":142,"duration":3,"path":"d/c.wav","created_at":(now-timedelta(days=40)).isoformat(),"plays":1}]
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT);h.log_message=lambda *a:None
    s=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),h);threading.Thread(target=s.serve_forever,daemon=True).start()
async def handle(route,req):
    u=req.url;H={'access-control-allow-origin':'*'}
    if '/storage/v1/object/public/beats/' in u:
        k=u.split('/public/beats/')[1].split('?')[0];return await route.fulfill(status=200,body=FILES.get(k,b''),headers={**H,'content-type':'audio/wav'})
    if '/rest/v1/beats' in u:return await route.fulfill(status=200,content_type='application/json',body=json.dumps(BEATS),headers=H)
    return await route.fulfill(status=200,content_type='application/json',body='[]',headers=H)
async def main():
    from playwright.async_api import async_playwright
    serve();res=[];errs=[];add=lambda n,ok,d='':res.append((n,bool(ok),str(d)[:70]))
    async with async_playwright() as pw:
        br=await pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--autoplay-policy=no-user-gesture-required'])
        c=await br.new_context(viewport={'width':390,'height':844},accept_downloads=True);await c.route(SB+'/**',handle);pg=await c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html#drill');await pg.wait_for_timeout(1500)
        rows=await pg.evaluate("[...document.querySelectorAll('#list .row')].map(r=>[r.querySelector('.tt').textContent,!!r.querySelector('[data-act=dl]')])")
        add('Every beat has ⬇ Free, except the demo (Day Out)',dict(rows)=={'Back roads':True,'Rewind':True,'Day Out':False},rows)
        txt=await pg.text_content('#list')
        add('No Buy buttons or £ prices on the beat list','Buy' not in txt and '£' not in txt)
        await pg.locator('#list .row[data-id="sb-1"] [data-act="dl"]').click();await pg.wait_for_timeout(300)
        t=await pg.text_content('#byBody')
        add('Panel shows free-for-profit terms + credit rule','Free' in t and 'unlimited streams' in t and 'Prod. by BeatRoom' in t and '£' not in t,t[:60])
        async with pg.expect_download() as dl:
            await pg.click('#dlGo')
        d=await dl.value;path=await d.path();data=open(path,'rb').read()
        add('Download file name: "Back roads (Prod. by BeatRoom).wav"',d.suggested_filename=='Back roads (Prod. by BeatRoom).wav',d.suggested_filename)
        add('Downloaded file is exactly the clean beat (no tag added)',hashlib.sha256(data).hexdigest()==hashlib.sha256(FILES['d/a.wav']).hexdigest(),len(data))
        await pg.wait_for_timeout(300);add('Says saved + reminds to credit','Prod. by BeatRoom' in (await pg.text_content('#dlStat')))
        await pg.click('#byClose')
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html#home');await pg.wait_for_timeout(1500)
        add('Landing page: "⬇ Free clean beat" button (no £10)',await pg.is_visible('#hxBuy') and 'Free' in (await pg.text_content('#hxBuy')) and '£10' not in (await pg.text_content('#v-home')))
        await pg.click('#hxBuy');await pg.wait_for_timeout(300)
        add('Landing button opens the free download panel','Back roads' in (await pg.text_content('#byBody')) and await pg.locator('#dlGo').count()==1)
        lp=await c.new_page();await lp.goto(f'http://127.0.0.1:{PORT}/licence.html');lt=await lp.text_content('body')
        add('Licence page: free for profit, no stream limit, credit, no £',all(x in lt for x in ['free for profit','no stream limit','Prod. by BeatRoom','non-exclusive']) and '£' not in lt)
        await lp.goto(f'http://127.0.0.1:{PORT}/privacy.html');pt=await lp.text_content('body')
        add('Privacy page: no Payhip, says downloads need no details','Payhip' not in pt and 'free to download' in pt)
        await br.close()
    for n,ok,d in res:print(f"  {'PASS' if ok else 'FAIL'}  {n:62} {d}")
    if errs:print('  page errors:',errs)
    ok=all(r[1] for r in res) and not errs;print('OVERALL:','PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
