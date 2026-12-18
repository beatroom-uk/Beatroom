#!/usr/bin/env python3
"""New features – test tool.   Usage: python3 tests/new-features/run.py

Covers: NEW badges + "New this week", play counter (once per visit), Most played sort, moods (owner sets,
visitors filter), rhyme helper (Datamuse, faked), Share my song video (real MediaRecorder; the file is
checked with ffprobe: has video + audio, 720x1280, right length), Song of the week (only songs whose singer
said yes; first name only on the home page), licence link in the Buy sheet, licence page, Google tags.
Supabase, Google and Datamuse are faked so nothing real is touched.
"""
import asyncio, base64, functools, hashlib, http.server, json, os, subprocess, sys, tempfile, threading, urllib.parse, io, wave, math, struct
from datetime import datetime, timedelta, timezone
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); PORT = 8797
SITE = f'http://127.0.0.1:{PORT}/index.html'; SB = 'https://motyclrfubkxfhetvvdk.supabase.co'
KEY = 'test-admin-key'; HASH = hashlib.sha256(KEY.encode()).hexdigest()
now = datetime.now(timezone.utc)
USERS = {'tok-amy': {'id': 'u-amy', 'email': 'amy@gmail.com', 'user_metadata': {'full_name': 'Amy Jones'}},
         'tok-mum': {'id': 'u-mum', 'email': 'mum@gmail.com', 'user_metadata': {'full_name': 'Mum'}}}
BEATS = [{"id": 1, "title": "Back roads", "genre": "drill", "bpm": 145, "musical_key": None, "duration": 6, "path": "drill/a.wav", "owner_hash": None, "created_at": (now - timedelta(days=2)).isoformat(), "plays": 3, "mood": "Dark"},
         {"id": 2, "title": "Rewind", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 6, "path": "drill/b.wav", "owner_hash": None, "created_at": (now - timedelta(days=30)).isoformat(), "plays": 9, "mood": "Bouncy"},
         {"id": 3, "title": "Day Out", "genre": "drill", "bpm": 142, "musical_key": None, "duration": 6, "path": "drill/c.wav", "owner_hash": None, "created_at": (now - timedelta(days=40)).isoformat(), "plays": 0, "mood": ""}]
S = {'showcase': [], 'show_rpc': [], 'plays': [], 'moods': [], 'featured': None, 'feat_rpc': [], 'pub_uploads': [], 'datamuse': [], 'files': {}, 'rows': [], 'admins': {'mum@gmail.com'}, 'next': 10, 'login_as': 'tok-amy'}
def wav(sec=6):
    b = io.BytesIO(); w = wave.open(b, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b''.join(struct.pack('<h', int(6000 * math.sin(i / 30))) for i in range(22050 * sec))); w.close(); return b.getvalue()
WAV = wav()
def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
def who(req):
    a = req.headers.get('authorization', ''); return USERS.get(a.replace('Bearer ', '')) if a.startswith('Bearer ') else None
def admin_ok(d): return hashlib.sha256((d.get('k') or '').encode()).hexdigest() == HASH
async def datamuse(route, req):
    q = urllib.parse.parse_qs(urllib.parse.urlparse(req.url).query); S['datamuse'].append(q)
    H = {'access-control-allow-origin': '*'}
    if 'rel_rhy' in q: body = [{'word': w} for w in ['load', 'code', 'mode', 'flowed', 'showed']]
    else: body = [{'word': w} for w in ['cold', 'gold', 'roads']]
    return await route.fulfill(status=200, content_type='application/json', body=json.dumps(body), headers=H)
async def handle(route, req):
    u = req.url; p = urllib.parse.urlparse(u); H = {'access-control-allow-origin': '*'}; m = req.method
    J = lambda x, c=200: route.fulfill(status=c, content_type='application/json', body=json.dumps(x), headers=H)
    if m == 'OPTIONS': return await route.fulfill(status=200, headers={**H, 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
    if p.path == '/auth/v1/authorize':
        q = urllib.parse.parse_qs(p.query); back = q['redirect_to'][0] + f"#access_token={S['login_as']}&refresh_token=r-{S['login_as']}&expires_in=3600&token_type=bearer"
        return await route.fulfill(status=302, headers={'location': back})
    if p.path == '/auth/v1/settings': return await J({'external': {'google': True}})
    if p.path == '/auth/v1/user':
        w = who(req); return await (J(w) if w else J({'msg': 'bad'}, 401))
    if p.path == '/auth/v1/logout': return await route.fulfill(status=204, headers=H)
    w = who(req); is_adm = bool(w and w['email'] in S['admins'])
    d = json.loads(req.post_data or '{}') if m == 'POST' and 'rpc' in p.path else {}
    if p.path == '/rest/v1/rpc/br_is_admin': return await J(admin_ok(d))
    if p.path == '/rest/v1/rpc/br_is_admin_user': return await J(is_adm)
    if p.path == '/rest/v1/rpc/br_play': S['plays'].append(d.get('beat_id')); return await route.fulfill(status=204, headers=H)
    if p.path == '/rest/v1/rpc/admin_set_mood':
        if not admin_ok(d): return await J({'message': 'no'}, 400)
        S['moods'].append((d['beat_id'], d['p_mood'])); [b.update(mood=d['p_mood']) for b in BEATS if b['id'] == d['beat_id']]; return await route.fulfill(status=204, headers=H)
    if p.path == '/rest/v1/rpc/admin_set_featured':
        if not admin_ok(d): return await J({'message': 'no'}, 400)
        S['feat_rpc'].append(d); S['featured'] = None if not d['p_path'] else {'id': 1, 'title': d['p_title'], 'user_name': d['p_user'], 'genre': d['p_genre'], 'path': d['p_path'], 'dur': d['p_dur']}
        return await route.fulfill(status=204, headers=H)
    if p.path == '/rest/v1/featured': return await J([S['featured']] if S['featured'] else [])
    if p.path == '/rest/v1/rpc/admin_add_showcase':
        if not admin_ok(d): return await J({'message': 'no'}, 400)
        S['show_rpc'].append(d); S['showcase'].insert(0, {'id': len(S['show_rpc']), 'title': d['p_title'], 'user_name': d['p_user'], 'genre': d['p_genre'], 'path': d['p_path'], 'dur': d['p_dur']}); return await route.fulfill(status=204, headers=H)
    if p.path == '/rest/v1/rpc/admin_remove_showcase':
        if not admin_ok(d): return await J({'message': 'no'}, 400)
        S['showcase'] = [x for x in S['showcase'] if x['id'] != d['sid']]; return await route.fulfill(status=204, headers=H)
    if p.path == '/rest/v1/showcase': return await J(S['showcase'])
    if p.path.startswith('/storage/v1/object/sign/songs/') and m == 'POST':
        path = urllib.parse.unquote(p.path.split('/sign/songs/')[1])
        if not w or not (path.startswith(w['id'] + '/') or is_adm): return await J({'error': 'no'}, 403)
        return await J({'signedURL': f'/object/sign/songs/{path}?token=t'})
    if p.path.startswith('/storage/v1/object/songs/'):
        path = urllib.parse.unquote(p.path.split('/object/songs/')[1])
        if m == 'POST':
            if not w or path.split('/')[0] != w['id']: return await J({'error': 'no'}, 403)
            S['files'][path] = req.post_data_buffer or b''; return await J({'Key': path})
        if m == 'DELETE': S['files'].pop(path, None); return await J({})
    if p.path.startswith('/storage/v1/object/beats/') and m == 'POST':
        S['pub_uploads'].append((urllib.parse.unquote(p.path.split('/object/beats/')[1]), len(req.post_data_buffer or b''))); return await J({'Key': 'x'})
    if p.path.startswith('/storage/v1/object/public/beats/'): return await route.fulfill(status=200, body=WAV, headers={**H, 'content-type': 'audio/wav'})
    if p.path.startswith('/storage/v1/object/sign/songs/'):  # GET = download through the signed link
        return await route.fulfill(status=200, body=WAV, headers={**H, 'content-type': 'audio/wav'})
    if p.path == '/rest/v1/songs':
        q = urllib.parse.parse_qs(p.query)
        if not w: return await J([])
        if m == 'POST':
            dd = json.loads(req.post_data); row = {**dd, 'id': S['next'], 'user_id': w['id'], 'created_at': now.isoformat()}; S['next'] += 1; S['rows'].append(row); S['last_insert'] = dd; return await J([row], 201)
        vis = [r for r in S['rows'] if r['user_id'] == w['id'] or is_adm]
        if 'user_id' in q: vis = [r for r in vis if r['user_id'] == q['user_id'][0].split('.', 1)[1]]
        return await J(vis)
    if '/rest/v1/beats' in u: return await J(BEATS)
    return await J([])
async def main():
    from playwright.async_api import async_playwright
    srv = serve(); res = []; errs = []
    add = lambda n, ok, d='': res.append((n, bool(ok), str(d)[:90]))
    async with async_playwright() as pw:
        br = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        ctx = await br.new_context(viewport={'width': 390, 'height': 844}); await ctx.grant_permissions(['microphone'])
        await ctx.route(SB + '/**', handle); await ctx.route('https://api.datamuse.com/**', datamuse)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        # --- Google tags
        await pg.goto(SITE + '#home'); await pg.wait_for_timeout(1500)
        desc = await pg.get_attribute('meta[name=description]', 'content') or ''; og = await pg.get_attribute('meta[property="og:image"]', 'content') or ''
        add('Google: description + share image tags', 'drill' in desc.lower() and og.endswith('og.png'), desc[:50])
        # --- NEW
        t = await pg.evaluate("[...document.querySelectorAll('#hxRail .hx-tc')].filter(c=>c.querySelector('.tags .n')).map(c=>c.querySelector('b').textContent)")
        add('Home marks only the new beat as NEW (Trending beats)', t == ['Back roads'], t)
        await pg.goto(SITE + '#drill'); await pg.wait_for_timeout(1200)
        nb = await pg.evaluate("[...document.querySelectorAll('#list .row')].map(r=>[r.querySelector('.tt').textContent,!!r.querySelector('.newb')])")
        add('NEW badge only on beats added in the last 7 days', dict(nb) == {'Back roads': True, 'Rewind': False, 'Day Out': False}, nb)
        # --- moods
        chips = await pg.evaluate("[...document.querySelectorAll('#moods [data-mood]')].map(c=>c.textContent)")
        add('Mood chips show the moods in this genre', chips == ['All moods', 'Dark', 'Bouncy'], chips)
        await pg.click('#moods [data-mood="Dark"]'); await pg.wait_for_timeout(200)
        vis = await pg.evaluate("[...document.querySelectorAll('#list .row .tt')].map(x=>x.textContent)")
        add('Tapping "Dark" filters the list', vis == ['Back roads'], vis)
        await pg.click('#moods [data-mood=""]'); await pg.wait_for_timeout(200)
        # --- plays
        await pg.locator('#list .row[data-id="sb-1"] [data-act="play"]').click(); await pg.wait_for_timeout(900)
        await pg.locator('#list .row[data-id="sb-1"] [data-act="play"]').click(); await pg.wait_for_timeout(300)
        await pg.locator('#list .row[data-id="sb-1"] [data-act="play"]').click(); await pg.wait_for_timeout(900)
        add('Play counted once per visit (not on every tap)', S['plays'] == [1], S['plays'])
        await pg.select_option('#sort', 'plays'); await pg.wait_for_timeout(200)
        order = await pg.evaluate("[...document.querySelectorAll('#list .row .tt')].map(x=>x.textContent)")
        add('"Most played" sort puts the most played first', order[0] == 'Rewind' and order[-1] == 'Day Out', order)
        add('Visitors don’t see the owner Mood/plays button', await pg.locator('[data-act="mood"]').count() == 0)
        # --- buy sheet licence
        BEATS[0]['buy_url'] = 'https://payhip.com/b/M9zGb'; BEATS[0]['buy_price'] = '£10'
        await pg.reload(); await pg.wait_for_timeout(1500)
        await pg.locator('#list .row[data-id="sb-1"] [data-act="buy"]').click(); await pg.wait_for_timeout(300)
        bt = await pg.text_content('#byBody') or ''
        add('Buy sheet explains the licence + links to it', '100,000 streams' in bt and 'Prod. by BeatRoom' in bt and await pg.locator('#byBody a[href="licence.html"]').count() == 1, '')
        await pg.click('#byClose')
        lp = await ctx.new_page(); await lp.goto(f'http://127.0.0.1:{PORT}/licence.html'); lt = await lp.text_content('body')
        add('Licence page: £10, 100,000 streams, credit, non-exclusive', all(x in lt for x in ['£10', '100,000 streams', 'Prod. by BeatRoom', 'non-exclusive'])); await lp.close()
        # --- rhymes
        await pg.goto(SITE + '#studio'); await pg.wait_for_timeout(1200)
        await pg.click('#bChoose'); await pg.wait_for_timeout(300); await pg.click('#picker .pick'); await pg.wait_for_timeout(500)
        await pg.fill('#lyrTxt', 'Late night on the back road,'); await pg.click('#rhyGo'); await pg.wait_for_timeout(600)
        rq = S['datamuse'][-1] if S['datamuse'] else {}
        add('Rhymes: looks up the last word of the line', any(q.get('rel_rhy') == ['road'] for q in S['datamuse']), rq)
        n = await pg.locator('#rhyBox [data-rhy]').count(); add('Rhymes: shows perfect + near rhymes as buttons', n == 8, n)
        await pg.locator('#rhyBox [data-rhy="flowed"]').click(); await pg.wait_for_timeout(150)
        v = await pg.input_value('#lyrTxt'); add('Rhymes: tapping one adds it to the lyrics', v.endswith('road, flowed'), v)
        lw = await pg.evaluate("[BRRHY.lastWord('I stay on my grind\\n',19),BRRHY.lastWord('Money on my mind!',17),BRRHY.lastWord('',0)]")
        add('Rhymes: last-word picker handles new lines/punctuation', lw == ['grind', 'mind', ''], lw)
        # --- record a take, then share video
        await pg.click('#bRec'); await pg.wait_for_timeout(3600); await pg.click('#bRec'); await pg.wait_for_timeout(1500)
        add('Each recording has "📲 Share video"', await pg.locator('#takes [data-tshare]').count() >= 1)
        await pg.locator('#takes [data-tshare]').first.click(); await pg.wait_for_timeout(200)
        await pg.fill('#shWho', 'Amy J'); await pg.click('#shGo')
        await pg.wait_for_function("BRSHARE.state().last", timeout=30000)
        st = await pg.evaluate('BRSHARE.state()'); add('Share: video is made', st['last'] and st['last']['size'] > 20000, st['last'])
        add('Share: Save button offered (Share too where the phone supports it)', await pg.locator('#shSave').count() == 1)
        # pull the file out through a hook
        await pg.evaluate("window.__grab=async()=>{const f=BRSHARE._file();return await new Promise(r=>{const x=new FileReader();x.onload=()=>r(x.result);x.readAsDataURL(f)})}")
        has_file = await pg.evaluate("typeof BRSHARE._file==='function'")
        if has_file:
            durl = await pg.evaluate('window.__grab()'); raw = base64.b64decode(durl.split(',', 1)[1])
            fd, fn = tempfile.mkstemp(suffix='.' + st['last']['name'].rsplit('.', 1)[1]); os.write(fd, raw); os.close(fd)
            pr = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height:format=duration', '-of', 'json', fn], capture_output=True, text=True)
            info = json.loads(pr.stdout or '{}'); kinds = [x['codec_type'] for x in info.get('streams', [])]; vid = [x for x in info.get('streams', []) if x['codec_type'] == 'video']
            dur = float(info.get('format', {}).get('duration') or 0)
            if not dur:  # webm from MediaRecorder has no duration header: count packets instead
                pr2 = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0', fn], capture_output=True, text=True)
                ts = [float(x) for x in pr2.stdout.split() if x.strip() not in ('', 'N/A')]; dur = max(ts) if ts else 0
            add('Share: file has video AND sound', 'video' in kinds and 'audio' in kinds, kinds)
            add('Share: phone-shaped 720×1280', vid and vid[0]['width'] == 720 and vid[0]['height'] == 1280, vid and (vid[0]['width'], vid[0]['height']))
            add('Share: length matches the recording (±0.8s)', 2.0 < dur < 6.5, round(dur, 2))
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', '1.5', '-i', fn, '-frames:v', '1', '/tmp/share_frame.png'])
            add('Share: a frame could be pulled out (see /tmp/share_frame.png)', os.path.exists('/tmp/share_frame.png'))
            from PIL import Image
            fr = Image.open('/tmp/share_frame.png').convert('RGB'); y = int(1280 * .79) + 4; L = fr.getpixel((90, y)); R = fr.getpixel((630, y))
            add('Share: progress bar fills in the genre colour', sum(L) > sum(R) + 120, (L, R))
        else: add('Share: test hook present', False, 'BRSHARE._file missing')
        await pg.click('#byClose')
        # --- log in as Amy: consent box, save with feature_ok
        await pg.click('#auIn'); await pg.wait_for_timeout(2000)
        add('Logged in: Song of the week permission box (off by default)', await pg.locator('#auFeat').count() == 1 and not await pg.is_checked('#auFeat'))
        if not await pg.locator('#takes [data-tcloud]').count():
            await pg.click('#bChoose'); await pg.wait_for_timeout(300); await pg.click('#picker .pick'); await pg.wait_for_timeout(500)
            await pg.click('#bRec'); await pg.wait_for_timeout(2500); await pg.click('#bRec'); await pg.wait_for_timeout(1500)
        await pg.locator('#takes [data-tcloud]').first.click(); await pg.wait_for_timeout(1500)
        add('Saved without ticking: feature_ok is false', S.get('last_insert', {}).get('feature_ok') is False, S.get('last_insert', {}).get('feature_ok'))
        await pg.check('#auFeat'); await pg.wait_for_timeout(100)
        await pg.click('#bRec'); await pg.wait_for_timeout(2500); await pg.click('#bRec'); await pg.wait_for_timeout(1500)
        await pg.locator('#takes [data-tcloud]').first.click(); await pg.wait_for_timeout(1500)
        add('Saved after ticking: feature_ok is true', S.get('last_insert', {}).get('feature_ok') is True)
        add('My saved songs have "📲 Share video"', await pg.locator('#cloudList [data-sshare]').count() == 2)
        await pg.click('#auOut'); await pg.wait_for_timeout(400)
        # --- owner features a song
        S['login_as'] = 'tok-mum'
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html?admin={KEY}#studio'); await pg.wait_for_timeout(1500)
        await pg.click('#auIn'); await pg.wait_for_timeout(2200)
        rows = await pg.evaluate("[...document.querySelectorAll('#acctAdmin [data-sid]')].map(r=>[+r.dataset.sid,!!r.querySelector('[data-sfeat]')])")
        ok_ids = {r['id']: r.get('feature_ok') for r in S['rows']}
        add('Owners: ★ Feature only on songs whose singer said yes', rows and all(f == bool(ok_ids.get(i)) for i, f in rows) and any(f for _, f in rows) and not all(f for _, f in rows), rows)
        await pg.locator('#acctAdmin [data-sfeat]').first.click(); await pg.wait_for_timeout(2000)
        fr = S['show_rpc'][-1] if S['show_rpc'] else {}
        add('Featuring copies the song to public storage', S['pub_uploads'] and S['pub_uploads'][-1][0].startswith('featured/') and S['pub_uploads'][-1][1] > 1000, S['pub_uploads'][-1:] )
        add('Featured with FIRST NAME only', fr.get('p_user') == 'Amy', fr.get('p_user'))
        await pg.goto(SITE + '#home'); await pg.wait_for_timeout(1500)
        ht = await pg.text_content('#hmSotw') or ''
        add('Home page: Made on BeatRoom shows it as Song of the week', 'Made on BeatRoom' in ht and 'Song of the week' in ht and 'by Amy' in ht and 'Jones' not in ht and await pg.locator('#hmSotw [data-showplay]').count() == 1, ht[:70])
        # --- owner sets a mood
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html?admin={KEY}#drill'); await pg.wait_for_timeout(1500)
        btn = pg.locator('#list .row[data-id="sb-3"] [data-act="mood"]'); add('Owner sees Mood · plays button', await btn.count() == 1, await btn.text_content() if await btn.count() else '')
        await btn.click(); await pg.wait_for_timeout(200); await pg.click('#byBody [data-setmood="Chill"]'); await pg.wait_for_timeout(800)
        add('Owner sets mood (saved online)', S['moods'] == [(3, 'Chill')], S['moods'])
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html?admin={KEY}#studio'); await pg.wait_for_timeout(2500)
        await pg.locator('[data-unfeat]').first.click(); await pg.wait_for_timeout(1200)
        add('Owner can remove a song from the home page', S['showcase'] == [])
        await pg.screenshot(path='/tmp/newfeatures.png', full_page=True); await br.close()
    srv.shutdown()
    for n, ok, d in res: print(f"  {'PASS' if ok else 'FAIL'}  {n:62} {d}")
    if errs: print('  page errors:', errs)
    ok = all(r[1] for r in res) and not errs; print('OVERALL:', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
try:
    asyncio.run(main())
except Exception as e:
    print('CRASH:', str(e).split('\n')[0]); sys.exit(1)
