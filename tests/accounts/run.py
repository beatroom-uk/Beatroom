#!/usr/bin/env python3
"""Accounts ("Continue with Google" + saved songs) – test tool.   Usage: python3 tests/accounts/run.py

Pattern from research (Supabase docs): Google OAuth via Supabase Auth, songs in a PRIVATE bucket in a
folder named after the user's id, a songs table where people see only their own rows, and admins
(family Gmail addresses) who can see everyone's.  This tool fakes Google + Supabase and enforces those
same rules in the fake, so the app is tested against the privacy rules, not just the happy path.
Checks: login button + privacy note; Google redirect goes to Supabase with the right return address;
coming back logs you in and cleans the address bar; saving a take uploads into YOUR folder only and
lists it; play uses a signed link; delete removes file + row; expired sessions refresh; a normal user
never sees other people's songs; family admin sees nothing until their Gmail is allowed, then sees all
songs with names; logout clears everything; no page errors.
"""
import asyncio, functools, hashlib, http.server, json, os, re, sys, threading, time, urllib.parse
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); PORT = 8796
SITE = f'http://127.0.0.1:{PORT}/index.html'; SB = 'https://motyclrfubkxfhetvvdk.supabase.co'
KEY = 'test-admin-key'; HASH = hashlib.sha256(KEY.encode()).hexdigest()
USERS = {'tok-amy': {'id': 'u-amy', 'email': 'amy@gmail.com', 'user_metadata': {'full_name': 'Amy'}},
         'tok-mum': {'id': 'u-mum', 'email': 'mum@gmail.com', 'user_metadata': {'full_name': 'Mum'}}}
S = {'files': {}, 'rows': [{'id': 1, 'user_id': 'u-zed', 'user_name': 'Zed', 'title': 'Zed song', 'genre': 'drill', 'path': 'u-zed/1.webm', 'dur': 5, 'created_at': '2026-12-01T10:00:00Z'}],
     'admins': set(), 'log': [], 'next': 2, 'login_as': 'tok-amy', 'expired_refresh': False}
def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a: None
    s = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), h); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
def who(req):
    a = req.headers.get('authorization', '')
    return USERS.get(a.replace('Bearer ', '')) if a.startswith('Bearer ') else None
async def handle(route, req):
    u = req.url; p = urllib.parse.urlparse(u); H = {'access-control-allow-origin': '*'}; m = req.method
    J = lambda x, c=200: route.fulfill(status=c, content_type='application/json', body=json.dumps(x), headers=H)
    S['log'].append((m, p.path))
    if m == 'OPTIONS': return await route.fulfill(status=200, headers={**H, 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
    if p.path == '/auth/v1/authorize':
        q = urllib.parse.parse_qs(p.query); S['authorize'] = q
        back = q['redirect_to'][0] + f"#access_token={S['login_as']}&refresh_token=r-{S['login_as']}&expires_in=3600&token_type=bearer"
        return await route.fulfill(status=302, headers={'location': back})
    if p.path == '/auth/v1/token':
        rt = json.loads(req.post_data)['refresh_token']; S['refreshed'] = rt
        return await J({'access_token': rt[2:], 'refresh_token': rt, 'expires_in': 3600})
    if p.path == '/auth/v1/settings': return await J({'external': {'google': S.get('google_on', True)}})
    if p.path == '/auth/v1/user':
        w = who(req); return await (J(w) if w else J({'msg': 'bad jwt'}, 401))
    if p.path == '/auth/v1/logout': S['loggedout'] = True; return await route.fulfill(status=204, headers=H)
    w = who(req); is_adm = bool(w and w['email'] in S['admins'])
    if p.path.startswith('/storage/v1/object/sign/songs/'):
        path = urllib.parse.unquote(p.path.split('/sign/songs/')[1])
        if not w or not (path.startswith(w['id'] + '/') or is_adm): return await J({'error': 'not allowed'}, 403)
        return await J({'signedURL': f'/object/sign/songs/{path}?token=t'})
    if p.path.startswith('/storage/v1/object/songs/'):
        path = urllib.parse.unquote(p.path.split('/object/songs/')[1])
        if not w or path.split('/')[0] != w['id'] and not (m == 'DELETE' and is_adm): return await J({'error': 'not allowed'}, 403)
        if m == 'POST': S['files'][path] = len(req.post_data_buffer or b''); return await J({'Key': 'songs/' + path})
        if m == 'DELETE': S['files'].pop(path, None); return await J({})
    if p.path == '/rest/v1/songs':
        q = urllib.parse.parse_qs(p.query)
        if not w: return await J([], 200)
        if m == 'POST':
            d = json.loads(req.post_data)
            if not d['path'].startswith(w['id'] + '/'): return await J({'message': 'rls'}, 403)
            row = {**d, 'id': S['next'], 'user_id': w['id'], 'created_at': '2026-12-12T20:00:00Z'}; S['next'] += 1; S['rows'].append(row); return await J([row], 201)
        if m == 'DELETE':
            i = int(q['id'][0].split('.')[1]); S['rows'] = [r for r in S['rows'] if not (r['id'] == i and (r['user_id'] == w['id'] or is_adm))]; return await route.fulfill(status=204, headers=H)
        vis = [r for r in S['rows'] if r['user_id'] == w['id'] or is_adm]
        if 'user_id' in q: vis = [r for r in vis if r['user_id'] == q['user_id'][0].split('.', 1)[1]]
        return await J(vis)
    if p.path == '/rest/v1/rpc/br_is_admin': d = json.loads(req.post_data or '{}'); return await J(hashlib.sha256((d.get('k') or '').encode()).hexdigest() == HASH)
    if p.path == '/rest/v1/rpc/br_is_admin_user': return await J(is_adm)
    if p.path == '/rest/v1/rpc/admin_add_admin_email':
        d = json.loads(req.post_data or '{}')
        if hashlib.sha256((d.get('k') or '').encode()).hexdigest() != HASH or not w: return await J({'message': 'no'}, 400)
        if len(S['admins']) >= 3 and w['email'] not in S['admins']: return await J({'message': 'owners full'}, 400)
        S['admins'].add(w['email']); return await route.fulfill(status=204, headers=H)
    if '/rest/v1/beats' in u: return await J([{"id": 1, "title": "Test Beat", "genre": "drill", "bpm": 140, "musical_key": None, "duration": 6, "path": "drill/t.wav", "owner_hash": None}])
    if '/storage/v1/object/public/beats/' in u:
        import io, wave, math, struct
        b = io.BytesIO(); wv = wave.open(b, 'wb'); wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(22050); wv.writeframes(b''.join(struct.pack('<h', int(5000 * math.sin(i / 40))) for i in range(22050 * 6))); wv.close()
        return await route.fulfill(status=200, body=b.getvalue(), headers=H)
    return await J([])
async def main():
    from playwright.async_api import async_playwright
    srv = serve(); res = []; errs = []
    async with async_playwright() as pw:
        br = await pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--autoplay-policy=no-user-gesture-required', '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])
        ctx = await br.new_context(viewport={'width': 390, 'height': 844}); await ctx.grant_permissions(['microphone']); await ctx.route(SB + '/**', handle)
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        S['google_on'] = False; await pg.goto(SITE + '#studio'); await pg.wait_for_timeout(1200)
        res.append(('Google not set up: visitors see no login panel', await pg.is_hidden('#acctPanel'), ''))
        S['google_on'] = True; await pg.reload(); await pg.wait_for_timeout(1200)
        res.append(('Logged out: Google button + privacy note', await pg.is_visible('#auIn') and 'owners can see' in (await pg.text_content('#acct')), ''))
        res.append(('Logged out: no "Save to account" buttons', await pg.locator('[data-tcloud]').count() == 0, ''))
        await pg.click('#auIn'); await pg.wait_for_timeout(1800)
        a = S.get('authorize', {})
        res.append(('Login goes to Supabase Google sign-in', a.get('provider') == ['google'] and a.get('redirect_to', [''])[0].endswith('/index.html'), str(a.get('redirect_to'))))
        res.append(('Back on site: logged in as Amy', 'Amy' in (await pg.text_content('#acct') or ''), ''))
        res.append(('Address bar cleaned, back on Studio', 'access_token' not in pg.url and pg.url.endswith('#studio'), pg.url))
        res.append(('Normal user never sees other people’s songs', 'Zed' not in await pg.text_content('#acct') and await pg.evaluate('BRAUTH.state().all') == 0, ''))
        res.append(('Normal user: no admin panel', await pg.is_hidden('#acctAdmin'), ''))
        await pg.click('#bChoose'); await pg.wait_for_timeout(300); await pg.click('#picker .pick'); await pg.wait_for_timeout(500)
        await pg.click('#bRec'); await pg.wait_for_timeout(3500); await pg.click('#bRec'); await pg.wait_for_timeout(1500)
        n = await pg.locator('#takes [data-tcloud]').count(); res.append(('Recording shows "☁ Save to account"', n >= 1, str(n)))
        await pg.locator('#takes [data-tcloud]').first.click(); await pg.wait_for_timeout(1500)
        mine = [k for k in S['files'] if k.startswith('u-amy/')]
        res.append(('Saved into Amy’s own folder only', len(mine) == 1 and all(k.startswith('u-amy/') or k.startswith('u-zed/') for k in S['files']) and S['files'][mine[0]] > 1000, str(list(S['files']))))
        res.append(('Saved song listed under My saved songs', await pg.locator('#cloudList [data-sid]').count() == 1, ''))
        await pg.locator('#cloudList [data-splay]').first.click(); await pg.wait_for_timeout(600)
        src = await pg.locator('#cloudList audio').first.get_attribute('src') or ''
        res.append(('Play uses a private signed link', '/storage/v1/object/sign/songs/u-amy/' in src, src[:70]))
        # expire the session -> must refresh, not log out
        await pg.evaluate("(()=>{const s=JSON.parse(localStorage.getItem('br-auth'));s.exp=1;localStorage.setItem('br-auth',JSON.stringify(s))})()")
        await pg.reload(); await pg.wait_for_timeout(1500)
        res.append(('Expired session refreshes automatically', S.get('refreshed') == 'r-tok-amy' and 'Amy' in (await pg.text_content('#acct') or ''), ''))
        dl = pg.locator('#cloudList [data-sdel]').first; await dl.click(); await dl.click(); await pg.wait_for_timeout(1200)
        res.append(('Delete removes file and row', not [k for k in S['files'] if k.startswith('u-amy/')] and not [r for r in S['rows'] if r['user_id'] == 'u-amy'], ''))
        await pg.click('#auOut'); await pg.wait_for_timeout(500)
        res.append(('Log out clears the session', await pg.evaluate("localStorage.getItem('br-auth')") is None and await pg.is_visible('#auIn') and S.get('loggedout'), ''))
        # family admin
        S['login_as'] = 'tok-mum'; S['rows'].append({'id': 50, 'user_id': 'u-amy', 'user_name': 'Amy', 'title': 'Amy song', 'genre': 'rnb', 'path': 'u-amy/9.webm', 'dur': 7, 'created_at': '2026-12-12T21:00:00Z'})
        await pg.goto(f'http://127.0.0.1:{PORT}/index.html?admin={KEY}#studio'); await pg.wait_for_timeout(1500)
        res.append(('Admin logged out: asked to log in', await pg.is_visible('#acctAdmin') and 'Log in with Google' in await pg.text_content('#acctAdmin'), ''))
        await pg.click('#auIn'); await pg.wait_for_timeout(2000)
        t = await pg.text_content('#acctAdmin')
        res.append(('Not owner yet: sees no songs', 'can’t see saved songs' in t and 'Amy song' not in t, ''))
        await pg.click('#auMakeAdm'); await pg.wait_for_timeout(1500)
        t = await pg.text_content('#acctAdmin')
        res.append(('After allowing Gmail: sees all songs + names', 'Amy song' in t and 'Zed song' in t and 'Amy' in t and 'Zed' in t, ''))
        await pg.locator('#acctAdmin [data-sid="50"] [data-splay]').click(); await pg.wait_for_timeout(600)
        src = await pg.locator('#acctAdmin [data-sid="50"] audio').get_attribute('src') or ''
        res.append(('Admin can play someone else’s song', '/sign/songs/u-amy/9.webm' in src, src[:70]))
        # a second family Gmail can never become owner
        await pg.click('#auOut'); await pg.wait_for_timeout(400); USERS['tok-aunt'] = {'id': 'u-aunt', 'email': 'aunt@gmail.com', 'user_metadata': {'full_name': 'Aunt'}}; S['login_as'] = 'tok-aunt'
        await pg.click('#auIn'); await pg.wait_for_timeout(2000); await pg.click('#auMakeAdm'); await pg.wait_for_timeout(1200)
        t = await pg.text_content('#acctAdmin')
        res.append(('Second owner Gmail allowed (up to 3)', 'Amy song' in t and 'aunt@gmail.com' in S['admins'], ''))
        S['admins'] |= {'x@gmail.com'}; await pg.click('#auOut'); await pg.wait_for_timeout(400); USERS['tok-sis'] = {'id': 'u-sis', 'email': 'sis@gmail.com', 'user_metadata': {'full_name': 'Sis'}}; S['login_as'] = 'tok-sis'
        await pg.click('#auIn'); await pg.wait_for_timeout(2000); await pg.click('#auMakeAdm'); await pg.wait_for_timeout(1200); t = await pg.text_content('#acctAdmin')
        res.append(('4th Gmail refused (3 owners max)', 'already has 3 owners' in t and 'Amy song' not in t and 'sis@gmail.com' not in S['admins'], ''))
        res.append(('Privacy note says BeatRoom owners', 'owners can see' in (await pg.text_content('#acct')) and 'admins' not in (await pg.text_content('#acct')).lower(), ''))
        await pg.screenshot(path='/tmp/accounts.png', full_page=True); await br.close()
    srv.shutdown()
    for n, ok, d in res: print(f"  {'PASS' if ok else 'FAIL'}  {n:46} {d}")
    if errs: print('  page errors:', errs)
    ok = all(r[1] for r in res) and not errs; print('OVERALL:', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)
asyncio.run(main())
