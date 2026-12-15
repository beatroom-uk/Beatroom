import asyncio,functools,http.server,threading
from playwright.async_api import async_playwright
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory='/home/claude/beatroom');h.log_message=lambda *a:None
    s=http.server.ThreadingHTTPServer(('127.0.0.1',8813),h);threading.Thread(target=s.serve_forever,daemon=True).start()
async def main():
    serve()
    async with async_playwright() as pw:
        b=await pw.chromium.launch(executable_path='/usr/bin/google-chrome');pg=await b.new_page(viewport={'width':390,'height':844});errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.route('https://motyclrfubkxfhetvvdk.supabase.co/**',lambda r:r.fulfill(status=200,body='[]',headers={'access-control-allow-origin':'*'}))
        await pg.goto('http://127.0.0.1:8813/index.html#home');await pg.wait_for_timeout(800)
        ok=[]
        for label,t,want in [('afternoon before','2026-12-15T13:40:00Z','tonight at 00:00'),('just after midnight','2026-12-16T00:05:00Z','in progress')]:
            await pg.evaluate(f"BRMAINT.render(Date.parse('{t}'))");tx=await pg.text_content('#maint');vis=await pg.is_visible('#maint')
            ok.append(vis and want in tx);print('PASS' if ok[-1] else 'FAIL',label,'|',tx)
        await pg.evaluate("BRMAINT.render(Date.parse('2026-12-15T13:40:00Z'))");await pg.screenshot(path='/tmp/maint.png',clip={'x':0,'y':0,'width':390,'height':400})
        print('errs',errs);print('OVERALL','PASS' if all(ok) and not errs else 'FAIL');await b.close()
asyncio.run(main())
