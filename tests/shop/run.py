#!/usr/bin/env python3
"""Shop ("Buy" button) – test tool.   Usage: python3 tests/shop/run.py

Pattern from beat-store research: a price/Buy button on each beat opens the licence options,
checkout + file delivery happen on the store (Payhip etc.).
Checks:
 1. Visitors see "Buy £15" only on beats that have a shop link; none on beats without one.
 2. Unsafe links (javascript:, http:) never show a Buy button.
 3. The Buy sheet points at the exact link, opens in a new tab with rel=noopener, and names the checkout site.
 4. Family (admin link): no Buy buttons, a Shop button on each shared beat; saving sends the right data and the card updates;
    a non-https link is refused before anything is sent; removing the link works; missing SQL gives a clear message.
 5. Family still hear beats clean (no producer tag).  6. No page errors.
"""
import asyncio, functools, hashlib, http.server, io, json, math, os, struct, sys, threading, wave
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); PORT = 8797
KEY = 'test-admin-key'; HASH = hashlib.sha256(KEY.encode()).hexdigest()
def wav(sec=20, sr=22050):
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(b''.join(struct.pack('<h', int(6000 * math.sin(2 * math.pi * 55 * i / sr))) for i in range(sec * sr))); w.close(); return b.getvalue()
BEAT = wav()
def rows():
    return [
     {"id": 1, "title": "For Sale", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 20, "path": "drill/1.wav", "owner_hash": None, "buy_url": "https://payhip.com/b/AbC12", "buy_price": "£15"},
     {"id": 2, "title": "Not For Sale", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 20, "path": "drill/2.wav", "owner_hash": None, "buy_url": None, "buy_price": None},
     {"id": 3, "title": "Evil Link", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 20, "path": "drill/3.wav", "owner_hash": None, "buy_url": "javascript:alert(1)", "buy_price": "£1"},
     {"id": 4, "title": "Plain Http", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 20, "path": "drill/4.wav", "owner_hash": None, "buy_url": "http://example.com/x", "buy_price": ""}]
STATE = {'calls': [], 'sql': True, 'store': False}
def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
async def handle(route, req):
    u = req.url; H = {'access-control-allow-origin': '*'}; J = lambda x, c=200: route.fulfill(status=c, content_type='application/json', body=json.dumps(x), headers=H)
    if '/rpc/' in u:
        d = json.loads(req.post_data or '{}'); ok = hashlib.sha256((d.get('k') or '').encode()).hexdigest() == HASH
        if '/rpc/br_is_admin' in u: return await J(ok)
        if '/rpc/admin_set_buy' in u:
            STATE['calls'].append(d)
            if not STATE['sql']: return await J({'message': 'not found'}, 404)
            return await (J(None, 204) if ok else J({'message': 'not admin'}, 400))
        return await J([])
    if '/storage/v1/object/public/beats/' in u: return await route.fulfill(status=200, body=BEAT, headers=H)
    if '/rest/v1/beats' in u:
        rs = rows()
        if STATE['store']:
            for x in rs[1:]: x['buy_url'] = 'https://payhip.com/Beatroom'; x['buy_price'] = '£10'
        return await J(rs)
    return await J([])
async def page(pw, admin=False):
    b = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required'])
    c = await b.new_context(viewport={'width': 390, 'height': 844}); await c.route('https://motyclrfubkxfhetvvdk.supabase.co/**', handle)
    pg = await c.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(f'http://127.0.0.1:{PORT}/index.html' + (f'?admin={KEY}' if admin else '') + '#drill'); await pg.wait_for_timeout(1500)
    return b, pg, errs
import re
def card(pg, title): return pg.locator('#list .row').filter(has=pg.locator('.tt', has_text=re.compile('^' + re.escape(title) + '$')))
async def main():
    from playwright.async_api import async_playwright
    srv = serve(); res = []; allerr = []
    async with async_playwright() as pw:
        b, pg, errs = await page(pw)
        res.append(('Visitor: "Buy £15" on the beat for sale', (await card(pg, 'For Sale').locator('[data-act="buy"]').text_content() or '') == 'Buy £15', ''))
        res.append(('Visitor: no Buy on beat without a link', await card(pg, 'Not For Sale').locator('[data-act="buy"]').count() == 0, ''))
        res.append(('Unsafe javascript: link hidden', await card(pg, 'Evil Link').locator('[data-act="buy"]').count() == 0, ''))
        res.append(('Plain http:// link hidden', await card(pg, 'Plain Http').locator('[data-act="buy"]').count() == 0, ''))
        res.append(('Visitor: no Shop editor', await pg.locator('[data-act="buyset"]').count() == 0, ''))
        await card(pg, 'For Sale').locator('[data-act="buy"]').click(); await pg.wait_for_timeout(300)
        a = pg.locator('#byGo'); href, tgt, rel = await a.get_attribute('href'), await a.get_attribute('target'), await a.get_attribute('rel')
        body = await pg.text_content('#byBody')
        res.append(('Buy sheet links to the exact product', href == 'https://payhip.com/b/AbC12', href))
        res.append(('Opens in new tab, rel=noopener', tgt == '_blank' and 'noopener' in (rel or ''), f'{tgt} {rel}'))
        res.append(('Sheet names checkout site + price', 'payhip.com' in body and '£15' in body, ''))
        await pg.click('#byClose'); res.append(('Sheet closes', await pg.is_hidden('#buysheet'), ''))
        await b.close(); allerr += errs
        b, pg, errs = await page(pw, admin=True)
        res.append(('Family: no Buy buttons at all', await pg.locator('[data-act="buy"]').count() == 0, ''))
        res.append(('Family: Shop button on each beat', await pg.locator('[data-act="buyset"]').count() == 4, str(await pg.locator('[data-act="buyset"]').count())))
        await card(pg, 'For Sale').locator('[data-act="play"]').click(); await pg.wait_for_timeout(1200)
        res.append(('Family: beats play clean (no tag)', await pg.evaluate('BRTAG.times()') == [], ''))
        await card(pg, 'For Sale').locator('[data-act="play"]').click()
        await card(pg, 'Not For Sale').locator('[data-act="buyset"]').click(); await pg.wait_for_timeout(300)
        await pg.fill('#byUrl', 'http://bad.example'); n0 = len(STATE['calls']); await pg.click('#bySave'); await pg.wait_for_timeout(300)
        res.append(('Non-https link refused, nothing sent', len(STATE['calls']) == n0 and 'https' in await pg.text_content('#byStat'), ''))
        await pg.fill('#byUrl', 'https://payhip.com/b/NEW1.'); await pg.fill('#byPrice', '20'); await pg.click('#bySave'); await pg.wait_for_timeout(800)
        c = STATE['calls'][-1] if STATE['calls'] else {}
        res.append(('Save trims stray dot + adds £ to bare price', c.get('k') == KEY and c.get('beat_id') == 2 and c.get('p_url') == 'https://payhip.com/b/NEW1' and c.get('p_price') == '£20', json.dumps({k: c.get(k) for k in ('beat_id', 'p_url', 'p_price')})))
        res.append(('Card shows Shop ✓ after saving', 'Shop ✓' in (await card(pg, 'Not For Sale').locator('[data-act="buyset"]').text_content() or ''), ''))
        await card(pg, 'Not For Sale').locator('[data-act="buyset"]').click(); await pg.wait_for_timeout(300); await pg.click('#byDel'); await pg.wait_for_timeout(800)
        c = STATE['calls'][-1]; res.append(('Remove link sends empty link', c.get('p_url') == '' and c.get('beat_id') == 2, ''))
        # "Use for all beats": store link on one beat fills every beat without its own link
        n0 = len(STATE['calls'])
        await card(pg, 'Not For Sale').locator('[data-act="buyset"]').click(); await pg.wait_for_timeout(300)
        await pg.fill('#byUrl', 'https://payhip.com/Beatroom'); await pg.fill('#byPrice', '£10'); await pg.check('#byAll'); await pg.click('#bySave'); await pg.wait_for_timeout(1500)
        ids = sorted(c.get('beat_id') for c in STATE['calls'][n0:]); urls = {c.get('p_url') for c in STATE['calls'][n0:]}
        res.append(('All beats: fills only beats without own link', ids == [2, 3, 4] and urls == {'https://payhip.com/Beatroom'}, str(ids)))
        res.append(('All beats: product-link beat kept', 'Shop ✓' in (await card(pg, 'For Sale').locator('[data-act="buyset"]').text_content() or '') and all(c.get('beat_id') != 1 for c in STATE['calls'][n0:]), ''))
        n1 = len(STATE['calls']); await pg.evaluate("BRSHOP.applyAllLink({rid:99,shared:true,buyUrl:''})"); await pg.wait_for_timeout(300)
        c = STATE['calls'][-1] if len(STATE['calls']) > n1 else {}
        res.append(('New upload inherits the all-beats link', c.get('beat_id') == 99 and c.get('p_url') == 'https://payhip.com/Beatroom' and c.get('p_price') == '£10', json.dumps({k: c.get(k) for k in ('beat_id', 'p_url')})))
        STATE['sql'] = False
        await card(pg, 'For Sale').locator('[data-act="buyset"]').click(); await pg.wait_for_timeout(300); await pg.click('#bySave'); await pg.wait_for_timeout(800)
        res.append(('Missing SQL → clear message', 'SQL' in await pg.text_content('#byStat'), await pg.text_content('#byStat')))
        await pg.screenshot(path='/tmp/shop-admin.png'); await b.close(); allerr += errs
        STATE['store'] = True; STATE['sql'] = True
        b, pg, errs = await page(pw)
        res.append(('Visitor: store-link beats show Buy £10', (await card(pg, 'Not For Sale').locator('[data-act="buy"]').text_content() or '') == 'Buy £10', ''))
        await card(pg, 'Not For Sale').locator('[data-act="buy"]').click(); await pg.wait_for_timeout(300)
        body = await pg.text_content('#byBody'); go = await pg.text_content('#byGo')
        res.append(('Store-link sheet tells buyer which beat to pick', 'Not For Sale' in body and 'Buy Now' in body and 'store' in go.lower(), go.strip()))
        await b.close(); allerr += errs
    srv.shutdown()
    for n, ok, d in res: print(f"  {'PASS' if ok else 'FAIL'}  {n:42} {d}")
    if allerr: print('  page errors:', allerr)
    ok = all(r[1] for r in res) and not allerr; print('OVERALL:', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
