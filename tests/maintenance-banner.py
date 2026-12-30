"""Maintenance test: notice before 2pm, full closed screen 2pm-4pm UK for visitors, admin link still works, back after 4pm."""
import asyncio,functools,http.server,threading,sys
from playwright.async_api import async_playwright
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..')));h.log_message=lambda *a:None
    s=http.server.ThreadingHTTPServer(('127.0.0.1',8813),h);threading.Thread(target=s.serve_forever,daemon=True).start()
async def main():
    serve();ok=[]
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path='/usr/bin/google-chrome');errs=[]
        for who,url in [('visitor','http://127.0.0.1:8813/index.html#home'),('admin','http://127.0.0.1:8813/index.html?admin=x#home')]:
            pg=await b.new_page(viewport={'width':390,'height':844});pg.on('pageerror',lambda e:errs.append(str(e)))
            await pg.route('https://motyclrfubkxfhetvvdk.supabase.co/**',lambda r:r.fulfill(status=200,body='true' if 'rpc/br_is_admin' in r.request.url else '[]',content_type='application/json',headers={'access-control-allow-origin':'*'}))
            await pg.goto(url);await pg.wait_for_timeout(800)
            for label,t,want_banner,want_screen in [('13:40 before','2026-12-15T13:40:00Z','starts in 20 min',False),('08:00 morning','2026-12-15T08:00:00Z','starts in 6h 00m',False),('14:05','2026-12-15T14:05:00Z',None,True),('15:59','2026-12-15T15:59:00Z',None,True),('16:00','2026-12-15T16:00:00Z','starts in 22h 00m',False),('next day 15:00','2026-12-16T15:00:00Z',None,True),('summer 14:30 BST','2027-07-01T13:30:00Z',None,True),('summer 16:30 BST','2027-07-01T15:30:00Z','starts in 21h 30m',False),('00:30 night (open now)','2026-12-16T00:30:00Z','starts in 13h 30m',False)]:
                await pg.evaluate(f"window.DEMO_T=Date.parse('{t}');BRMAINT.render(window.DEMO_T)")
                scr=await pg.is_visible('#maintScreen');ban=await pg.is_visible('#maint');tx=(await pg.text_content('#maint')) if ban else ''
                if who=='admin' and want_screen: good=(not scr) and 'Maintenance mode is ON' in tx
                elif want_screen: good=scr and 'Back at 4pm local time' in (await pg.text_content('#maintScreen'))
                elif want_banner: good=(not scr) and ban and want_banner in tx
                else: good=(not scr) and (not ban)
                ok.append(good);print('PASS' if good else 'FAIL',who,label,'| screen',scr,'| banner:',tx[:70])
                if who=='visitor' and label=='14:05':
                    await pg.wait_for_timeout(1300)
                    cd=[await pg.text_content(x) for x in ('#mtH','#mtM','#mtS')]; bar=await pg.evaluate("parseFloat(document.querySelector('#mtBar').style.width)")
                    g=cd[0]=='1' and cd[1]=='54' and 0<bar<5; ok.append(g); print('PASS' if g else 'FAIL','countdown 14:05 -> 1:54:xx, bar just started',cd,bar)
                    await pg.locator('[data-mtp=kick]').dispatch_event('pointerdown'); await pg.wait_for_timeout(100)
                    n=await pg.locator('#mtSeq .st').count(); on=await pg.locator('#mtSeq .st.on').count()
                    g=n==64 and on>5; ok.append(g); print('PASS' if g else 'FAIL','beat maker: 4 rows x 16 steps, drill pattern loaded',n,on)
                    await pg.click('#mtPlay'); await pg.wait_for_timeout(300); a=await pg.evaluate("[...document.querySelectorAll('#mtSeq .st.now')].map(x=>+x.dataset.si)[0]")
                    await pg.wait_for_timeout(450); b2=await pg.evaluate("[...document.querySelectorAll('#mtSeq .st.now')].map(x=>+x.dataset.si)[0]")
                    g=a is not None and b2 is not None and a!=b2 and (await pg.text_content('#mtPlay'))=='■ Stop'; ok.append(g); print('PASS' if g else 'FAIL','beat maker: Play loops through the steps',a,b2)
                    cell=pg.locator('#mtSeq .st[data-sr=snare][data-si="3"]'); before=await cell.get_attribute('class'); await cell.click(); after=await cell.get_attribute('class')
                    g=('on' in after.split())!=('on' in before.split()); ok.append(g); print('PASS' if g else 'FAIL','beat maker: tapping a square turns it on/off')
                    await pg.click('[data-mtpre=afro]'); await pg.wait_for_timeout(100); g=(await pg.text_content('#mtBpm'))=='108 BPM'; ok.append(g); print('PASS' if g else 'FAIL','beat maker: Afro preset switches to 108 BPM')
                    await pg.click('#mtClear'); g=await pg.locator('#mtSeq .st.on').count()==0; ok.append(g); print('PASS' if g else 'FAIL','beat maker: Clear empties the grid')
                    t1=await pg.text_content('#mtNew'); await pg.wait_for_timeout(4500); t2=await pg.text_content('#mtNew'); g=t1!=t2; ok.append(g); print('PASS' if g else 'FAIL','"New on BeatRoom" rotates',t1,'->',t2)
                    await pg.click('[data-mtpre=drill]'); await pg.wait_for_timeout(300)
                    g=await pg.locator('#mtDisco .mt-beams i').count()==7 and await pg.locator('.mt-ball').count()==0 and await pg.locator('#mtFlash').count()==1; ok.append(g); print('PASS' if g else 'FAIL','disco: light beams + screen flash, no mirror ball')
                    # measure the flashes: sample the flash layer for 3 seconds while the beat maker plays
                    if (await pg.text_content('#mtPlay'))!='■ Stop': await pg.click('#mtPlay')
                    samp=await pg.evaluate("new Promise(r=>{const f=document.querySelector('#mtFlash'),o=[];const t0=performance.now();(function s(){o.push(+getComputedStyle(f).opacity);if(performance.now()-t0<3000)requestAnimationFrame(s);else r(o)})()})")
                    rises=sum(1 for a,b in zip(samp,samp[1:]) if a<0.1<=b)
                    g=2<=rises<=7; ok.append(g); print('PASS' if g else 'FAIL',f'flash: screen flashes on the beat, {rises} flashes in 3s (safe limit is 9)')
                    g=max(samp)<=0.3; ok.append(g); print('PASS' if g else 'FAIL','flash: soft (max strength',round(max(samp),2),')')
                    await pg.click('#mtPlay')
                    await pg.click('#mtLights'); g=not await pg.is_visible('#mtFlash') and (await pg.text_content('#mtLights'))=='💡 Lights on'; ok.append(g); print('PASS' if g else 'FAIL','disco: Lights off also stops the flashing')
                    await pg.click('#mtLights'); g=await pg.locator('#mtFlash.off').count()==0; ok.append(g); print('PASS' if g else 'FAIL','disco: Lights back on')
                    await pg.screenshot(path='/tmp/maint_screen.png')
                if who=='visitor' and label=='15:59':
                    await pg.wait_for_timeout(1300); cd=[await pg.text_content(x) for x in ('#mtH','#mtM')]; bar=await pg.evaluate("parseFloat(document.querySelector('#mtBar').style.width)")
                    g=cd==['0','00'] and bar>99; ok.append(g); print('PASS' if g else 'FAIL','countdown 15:59 -> 0:00:xx, bar nearly full',cd,bar)
                if who=='visitor' and label.startswith('13:40'): await pg.screenshot(path='/tmp/maint.png',clip={'x':0,'y':0,'width':390,'height':300})
            await pg.close()
        print('errs',errs);r=all(ok) and not errs;print('OVERALL','PASS' if r else 'FAIL');await b.close();sys.exit(0 if r else 1)
asyncio.run(main())
