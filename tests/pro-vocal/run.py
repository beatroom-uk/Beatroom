#!/usr/bin/env python3
"""Pro vocal test: runs the same test voice through the OLD vocal chain (last commit) and the NEW one and measures:
 - level consistency (loud vs quiet phrase gap, dB)   -> smaller = more even, like a pro vocal
 - harsh S sounds (sibilance vs vowels, dB)            -> lower = smoother
 - rumble below 60 Hz                                   -> removed
 - stereo width (L/R correlation)                       -> wider but still mono-safe
 - loudness at the same peak (RMS, dB)                  -> louder = more 'finished'
 - peaks (no clipping) + the beat dips ~3 dB under the voice and comes back in gaps.
Run: python3 tests/daytime.py tests/pro-vocal/run.py      (needs git for the old version)"""
import asyncio, base64, functools, http.server, os, subprocess, sys, threading
import numpy as np
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'));PORT=8803;SB='https://motyclrfubkxfhetvvdk.supabase.co'
OLD=os.path.join(ROOT,"_old_vocal_test.html")
ref=os.environ.get('OLD_REF','HEAD')
old=subprocess.run(['git','-C',ROOT,'show',f'{ref}:index.html'],capture_output=True,text=True).stdout
if 'window.BRVOX' not in old: old=old.replace('route();renderPicker();renderTakes();ui();loadLocal();','window.BRVOX={buildVox};route();renderPicker();renderTakes();ui();loadLocal();',1)
open(OLD,'w').write(old)
SR=44100
JS="""async()=>{const SR=44100,N=SR*8,x=new Float32Array(N);let seed=7;const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647*2-1};
 const phr=[[0.3,1.6,.6],[2.0,3.3,.12],[3.7,5.0,.6],[5.4,6.7,.12]];const sib=[0.8,2.6,4.4,6.0];
 for(let i=0;i<N;i++){const t=i/SR;let a=0;for(const[p0,p1,g]of phr)if(t>=p0&&t<p1){const r=Math.min(1,(t-p0)/.03,(p1-t)/.03);a=g*r}
  let v=0;if(a){const f0=180*(1+.02*Math.sin(t*5));for(let k=1;k<=14;k++){const fk=f0*k,fm=Math.exp(-(((fk-700)/350)**2))*1.6+Math.exp(-(((fk-2600)/600)**2))*.9+.25;v+=Math.sin(2*Math.PI*fk*t+k)*fm/k}v*=a*.5}
  x[i]=v+.05*Math.sin(2*Math.PI*40*t)+.002*rnd()}
 let h1=0,h2=0,pv=0;for(const s0 of sib){const i0=Math.round(s0*SR),n=Math.round(.09*SR);for(let i=0;i<n;i++){const w=rnd();h1=w-pv;pv=w;h2=h1-h2*.2;const env=Math.sin(Math.PI*i/n);x[i0+i]+=.22*h2*env}}
 const c=new OfflineAudioContext(2,N,SR),b=c.createBuffer(1,N,SR);b.getChannelData(0).set(x);const src=c.createBufferSource();src.buffer=b;
 const fx=BRVOX.buildVox(c);fx.raw.gain.value=0;fx.proc.gain.value=1;fx.wet.gain.value=0;src.connect(fx.in);fx.out.connect(c.destination);src.start();
 const r=await c.startRendering();const enc=a=>{const u=new Uint8Array(a.buffer.slice(0));let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)};
 let duck=null;if(BRVOX.duckCurve){const vb=c.createBuffer(1,SR*6,SR),d=vb.getChannelData(0);for(let i=SR;i<SR*3;i++)d[i]=.4*Math.sin(i/9);duck=Array.from(BRVOX.duckCurve(vb,0,6))}
 return {inp:enc(x),L:enc(r.getChannelData(0)),R:enc(r.getChannelData(1)),duck}}"""
def dec(s): return np.frombuffer(base64.b64decode(s),dtype=np.float32)
def band(x,lo,hi):
    X=np.fft.rfft(x*np.hanning(len(x)));f=np.fft.rfftfreq(len(x),1/SR);m=(f>=lo)&(f<hi);return float(np.sum(np.abs(X[m])**2))+1e-20
def rms_db(x): return 20*np.log10(np.sqrt(np.mean(x**2))+1e-12)
def seg(x,t0,t1): return x[int(t0*SR):int(t1*SR)]
def metrics(y):
    loud=np.mean([rms_db(seg(y,1.1,1.5)),rms_db(seg(y,4.5,4.9))]);quiet=np.mean([rms_db(seg(y,2.8,3.2)),rms_db(seg(y,6.2,6.6))])
    vow=seg(y,1.1,1.5);sibs=[seg(y,t+.025,t+.065) for t in (0.8,4.4)]
    sib=10*np.log10(np.mean([band(s,4500,12000)/len(s) for s in sibs])/(band(vow,150,4000)/len(vow)))
    rum=10*np.log10(band(y,20,60)/band(y,150,4000))
    return dict(gap=loud-quiet,sib=sib,rum=rum)
async def main():
    from playwright.async_api import async_playwright
    h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT);h.log_message=lambda *a:None
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',PORT),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
    out={};errs=[]
    async with async_playwright() as pw:
        br=await pw.chromium.launch(executable_path='/usr/bin/google-chrome')
        for name,page in [('old','_old_vocal_test.html'),('new','index.html')]:
            pg=await br.new_page();pg.on('pageerror',lambda e:errs.append(f'{name}: {e}'))
            await pg.route(SB+'/**',lambda r:r.fulfill(status=200,body='[]',content_type='application/json',headers={'access-control-allow-origin':'*'}))
            await pg.goto(f'http://127.0.0.1:{PORT}/{page}#studio');await pg.wait_for_timeout(800)
            out[name]=await pg.evaluate(JS);await pg.close()
        await br.close()
    srv.shutdown();os.remove(OLD)
    inp=dec(out['new']['inp']);mi=metrics(inp);res=[]
    rows={}
    for k in ('old','new'):
        L,R=dec(out[k]['L']),dec(out[k]['R']);mono=(L+R)/2;m=metrics(mono)
        pk=float(max(np.max(np.abs(L)),np.max(np.abs(R))));m['peak']=pk;m['loud']=rms_db(mono)-20*np.log10(pk+1e-9)
        m['corr']=float(np.corrcoef(L,R)[0,1]) if np.std(L-R)>1e-6 else 1.0;rows[k]=m
    print(f"  {'':22}{'input':>9}{'old':>9}{'new':>9}")
    for key,lab in [('gap','loud-quiet gap dB'),('sib','harsh S vs vowel dB'),('rum','rumble <60Hz dB'),('loud','loudness vs peak dB'),('corr','L/R correlation'),('peak','peak level')]:
        iv=mi.get(key,'');print(f"  {lab:22}{(f'{iv:9.2f}' if iv!='' else ' '*9)}{rows['old'][key]:9.2f}{rows['new'][key]:9.2f}")
    o,n=rows['old'],rows['new'];add=lambda t,ok,d='':res.append((t,bool(ok),d))
    add('More even level than before (smaller loud/quiet gap)',n['gap']<o['gap']-1.0,f"{o['gap']:.1f} -> {n['gap']:.1f} dB")
    add('Smoother S sounds than before (de-esser)',n['sib']<o['sib']-2.0,f"{o['sib']:.1f} -> {n['sib']:.1f} dB")
    add('Rumble removed (>= 12 dB below input, less than before)',n['rum']<mi['rum']-12 and n['rum']<o['rum'],f"{mi['rum']:.1f} -> {n['rum']:.1f} dB")
    add('Sounds louder / more finished at the same peak',n['loud']>o['loud']+0.5,f"{o['loud']:.1f} -> {n['loud']:.1f} dB")
    add('Wider (doubler) but still mono-safe',0.6<n['corr']<0.99 and o['corr']>0.99,f"{o['corr']:.3f} -> {n['corr']:.3f}")
    add('No clipping',n['peak']<1.0,f"peak {n['peak']:.2f}")
    d=out['new']['duck']
    if d:
        sing=np.mean(d[60:140]);gap=np.mean(d[200:290]);before=np.mean(d[:40])
        add('Beat dips ~3 dB while you sing',-4.0<20*np.log10(sing)<-2.0,f"{20*np.log10(sing):.1f} dB")
        add('Beat comes back when you stop',20*np.log10(gap)>-0.5 and 20*np.log10(before)>-0.5,f"{20*np.log10(gap):.2f} dB")
    else: add('Beat ducking available',False)
    for t,ok,dd in res:print(f"  {'PASS' if ok else 'FAIL'}  {t:52} {dd}")
    if errs:print('  page errors:',errs)
    ok=all(r[1] for r in res) and not errs;print('OVERALL:','PASS' if ok else 'FAIL');sys.exit(0 if ok else 1)
asyncio.run(main())
