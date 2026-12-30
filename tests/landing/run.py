#!/usr/bin/env python3
"""Landing page test. Run: python3 tests/daytime.py tests/landing/run.py
Checks the featured-beat player (new beat first, never a demo), Play/Pause + spinning record, Sing on it -> Studio with that beat,
Buy opens the shop sheet, empty genres hidden and listed as Coming soon, no 'upload' wording, no page errors, phone + laptop."""
import asyncio, functools, http.server, json, threading, sys, io, wave, math, struct, os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'));PORT=8799;SB='https://motyclrfubkxfhetvvdk.supabase.co'
def wav():
    b=io.BytesIO();w=wave.open(b,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes(b''.join(struct.pack('<h',int(5000*math.sin(i/30))) for i in range(22050*6)));w.close();return b.getvalue()
WAV=wav()
from datetime import datetime,timedelta,timezone
now=datetime.now(timezone.utc)
BEATS=[{"id":2,"title":"Rewind","genre":"drill","bpm":140,"duration":6,"path":"d/b.wav","created_at":(now-timedelta(days=30)).isoformat(),"plays":40,"buy_url":"https://payhip.com/b/iba0D","buy_price":"£10"},
       {"id":1,"title":"Back roads","genre":"drill","bpm":145,"duration":6,"path":"d/a.wav","created_at":(now-timedelta(days=2)).isoformat(),"plays":3,"mood":"Dark","buy_url":"https://payhip.com/b/M9zGb","buy_price":"£10"},
       {"id":3,"title":"Day Out","genre":"drill","bpm":142,"duration":6,"path":"d/c.wav","created_at":(now-timedelta(days=1)).isoformat(),"plays":99}]
SHOWCASE={'rows':[],'status':200}
FEATURED=[]
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT);h.log_message=lambda *a:None
    s=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),h);threading.Thread(target=s.serve_forever,daemon=True).start()
async def handle(route,req):
    u=req.url;H={'access-control-allow-origin':'*'}
    if '/storage/v1/object/public/beats/' in u:return await route.fulfill(status=200,body=WAV,headers={**H,'content-type':'audio/wav'})
    if '/rest/v1/showcase' in u:return await route.fulfill(status=SHOWCASE['status'],content_type='application/json',body=json.dumps(SHOWCASE['rows'] if SHOWCASE['status']==200 else {'message':'not found'}),headers=H)
    if '/rest/v1/featured' in u:return await route.fulfill(status=200,content_type='application/json',body=json.dumps(FEATURED),headers=H)
    if '/rest/v1/beats' in u:return await route.fulfill(status=200,content_type='application/json',body=json.dumps(BEATS),headers=H)
    return await route.fulfill(status=200,content_type='application/json',body='[]',headers=H)
async def main():
    from playwright.async_api import async_playwright
    serve();res=[];errs=[];add=lambda n,ok,d='':res.append((n,bool(ok),str(d)[:70]))
    async with async_playwright() as pw:
        br=await pw.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--autoplay-policy=no-user-gesture-required'])
        for name,vw in [('phone',{'width':390,'height':844}),('laptop',{'width':1280,'height':800})]:
            c=await br.new_context(viewport=vw);await c.route(SB+'/**',handle);pg=await c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.goto(f'http://127.0.0.1:{PORT}/index.html#home');await pg.wait_for_timeout(1500)
            t=await pg.text_content('#hxTitle')
            add(f'{name}: featured beat is the NEW one (not the demo, not just most played)',t=='Back roads',t)
            add(f'{name}: label says New beat + BPM + mood',(await pg.text_content('#hxLbl'))=='New beat' and (await pg.text_content('#hxBpm'))=='145 BPM' and 'Dark' in (await pg.text_content('#hxSub')))
            add(f'{name}: big headline + Start singing button visible',await pg.is_visible('.hx-h1') and await pg.is_visible('.hx-btn.pri'))
            await pg.click('#hxPlay');await pg.wait_for_timeout(700)
            add(f'{name}: Play starts the beat, record spins',await pg.evaluate("document.querySelector('#hxCard').classList.contains('playing')") and (await pg.text_content('#hxPlay'))=='❚❚')
            await pg.click('#hxPlay');await pg.wait_for_timeout(500)
            add(f'{name}: Pause stops it',not await pg.evaluate("document.querySelector('#hxCard').classList.contains('playing')"))
            await pg.click('#hxBuy');await pg.wait_for_timeout(300)
            add(f'{name}: Free clean beat opens the download panel for that beat','Back roads' in (await pg.text_content('#byBody') or '') and await pg.locator('#dlGo').count()==1)
            await pg.click('#byClose');await pg.wait_for_timeout(200)
            hidden=await pg.evaluate("[...document.querySelectorAll('#hmGenres .hm-g')].filter(a=>a.offsetParent).map(a=>a.getAttribute('href'))")
            soon=await pg.evaluate("[...document.querySelectorAll('#hxSoon a')].map(a=>a.textContent)")
            add(f'{name}: only genres with beats get big cards',hidden==['#drill'],hidden)
            add(f'{name}: empty genres listed as Coming soon',len(soon)==4 and 'Jazz' in soon,soon)
            body=(await pg.text_content('#v-home')).lower()
            add(f'{name}: no out-of-date "upload" wording on the landing page','upload' not in body)
            st=await pg.evaluate("[...document.querySelectorAll('#hxStats b')].map(b=>b.textContent)")
            add(f'{name}: live stats show real numbers (3 beats, 142 plays)',st[:2]==['3','142'],st)
            w1=await pg.text_content('#hxWord');await pg.wait_for_timeout(2900);w2=await pg.text_content('#hxWord')
            add(f'{name}: headline word changes (Your voice -> Your bars...)',w1!=w2 and w2.startswith('Your'),f'{w1} -> {w2}')
            order=await pg.evaluate("[...document.querySelectorAll('#hxRail .hx-tc b')].map(b=>b.textContent)")
            add(f'{name}: Trending beats ordered by plays',order==['Day Out','Rewind','Back roads'],order)
            demo=pg.locator('#hxRail .hx-tc').first
            add(f'{name}: demo beat in Trending is listen-only',await demo.locator('[data-tsing]').count()==0 and 'Listen only' in (await demo.text_content()))
            await pg.locator('#hxRail .hx-tc').nth(1).locator('[data-tplay]').click();await pg.wait_for_timeout(600)
            add(f'{name}: Trending play button plays that beat',await pg.evaluate("document.querySelectorAll('#hxRail .hx-tc')[1].classList.contains('playing')"))
            await pg.locator('#hxRail .hx-tc').nth(1).locator('[data-tplay]').click();await pg.wait_for_timeout(300)
            add(f'{name}: "New this week" not repeated when Trending shows',not await pg.is_visible('#hmNew'))
            await pg.evaluate('window.scrollTo(0,document.body.scrollHeight)');await pg.wait_for_timeout(1200)
            n_in=await pg.evaluate("document.querySelectorAll('.rv.in').length");n_all=await pg.evaluate("document.querySelectorAll('.rv').length")
            add(f'{name}: sections animate in when scrolled to',n_all>=6 and n_in>=n_all-1,f'{n_in}/{n_all}')
            await pg.evaluate('window.scrollTo(0,0)');await pg.wait_for_timeout(300)
            if name=='phone':
                t=await pg.text_content('#hmSotw') or ''
                add('Made on BeatRoom: no songs yet -> "Your song could be here" + Record button (visible)','Your song could be here' in t and await pg.is_visible('#hmSotw .mob-empty') and await pg.locator('#hmSotw a[href="#studio"]').count()==1,t[:50])
                add('Hype: light beams + reactive canvas in the hero',await pg.locator('.hx-beams i').count()==4 and await pg.locator('#hxFx').count()==1)
                await pg.click('#hxPlay');await pg.wait_for_timeout(1500)
                add('Hype: hero reacts while a beat plays (canvas drawing)',await pg.evaluate("(()=>{const c=document.querySelector('#hxFx');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=3;i<d.length;i+=4)if(d[i])n++;return n>200})()"))
                await pg.click('#hxPlay');await pg.wait_for_timeout(300)
                SHOWCASE['rows']=[{'id':3,'title':'Late Night','user_name':'Amy','genre':'drill','path':'featured/3.wav','dur':6},{'id':2,'title':'Sunday','user_name':'Jo','genre':'afro','path':'featured/2.wav','dur':6},{'id':1,'title':'Rain','user_name':'Kai','genre':'rnb','path':'featured/1.wav','dur':6}]
                await pg.evaluate('BRSHOW.reload()');await pg.wait_for_timeout(600)
                t=await pg.text_content('#hmSotw') or ''
                add('Made on BeatRoom: newest song is Song of the week, others in a grid','Song of the week' in t and await pg.text_content('#hmSotw .mob-t')=='Late Night' and await pg.locator('#hmSotw .mob-c').count()==2)
                await pg.click('#hxPlay');await pg.wait_for_timeout(500)
                await pg.locator('#hmSotw .mob-top [data-showplay]').click();await pg.wait_for_timeout(900)
                add('Playing a fan song works and pauses the beat',await pg.evaluate("document.querySelector('#hmSotw .mob-top').classList.contains('playing')") and not await pg.evaluate("document.querySelector('#hxCard').classList.contains('playing')"))
                await pg.locator('#hmSotw .mob-top [data-showplay]').click();await pg.wait_for_timeout(300)
                add('Pausing the fan song works',not await pg.evaluate("document.querySelector('#hmSotw .mob-top').classList.contains('playing')"))
                SHOWCASE['status']=404;FEATURED.append({'id':1,'title':'Old Song','user_name':'Sam','genre':'drill','path':'featured/9.wav','dur':4})
                await pg.reload();await pg.wait_for_timeout(1500)
                add('Before the new SQL is run, the old Song of the week still shows',await pg.text_content('#hmSotw .mob-t')=='Old Song')
                SHOWCASE['status']=200;SHOWCASE['rows']=[];FEATURED.clear()
            await pg.click('#hxSing');await pg.wait_for_timeout(800)
            add(f'{name}: Sing on it opens the Studio with that beat',(await pg.evaluate('location.hash'))=='#studio' and 'Back roads' in (await pg.text_content('#v-studio') or ''))
            await c.close()
        await br.close()
    for n,ok,d in res:print(f"  {'PASS' if ok else 'FAIL'}  {n:70} {d}")
    if errs:print('  page errors:',errs)
    ok=all(r[1] for r in res) and not errs;print('OVERALL:','PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
