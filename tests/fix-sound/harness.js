/* Fix my sound – signal test.
   Builds a synthetic singer (vowels, s/t/p consonants, breaths, vibrato, a quiet section),
   records it 'badly' (fan noise + hiss, small-room echo, boxy phone tone, dull mic),
   runs the app's own clean-up (window.BRFX) and measures every change against the clean original. */
async ([lv,seed])=>{let _s=seed>>>0||1;const rnd=()=>{_s=(Math.imul(_s,1664525)+1013904223)>>>0;return _s/4294967296};
const sr=44100,T=12,OC=OfflineAudioContext;
// ---------- dry "singer": formant vowels, consonants, breaths, vibrato, uneven phrases
async function singer(){const oc=new OC(1,sr*T,sr);const V={a:[[800,80,1],[1150,90,.5],[2900,120,.25],[3900,140,.1]],e:[[400,60,1],[1600,80,.45],[2700,120,.3],[3800,140,.1]],o:[[450,70,1],[800,80,.55],[2830,100,.15],[3800,140,.07]],i:[[300,50,1],[2300,90,.4],[3000,120,.3],[3900,140,.12]],u:[[325,50,1],[700,60,.3],[2530,100,.1],[3500,140,.05]]};
 const nb=oc.createBuffer(1,sr*T,sr),nd=nb.getChannelData(0);for(let i=0;i<nd.length;i++)nd[i]=rnd()*2-1;
 const out=oc.createGain();out.connect(oc.destination);
 // phrase list: [start, midi (with off-key cents), length, vowel, volume, consonant]
 const P=[[.4,57.3,.45,'a',1,'s'],[.9,59.8,.4,'e',.95,'t'],[1.35,60.35,.7,'o',1,'p'],[2.2,62.2,.5,'i',.9,'s'],[2.75,60.1,.9,'a',1,''],
  [4.6,64.4,.4,'e',.3,'s'],[5.05,62.3,.45,'o',.32,'t'],[5.55,60.4,.8,'u',.35,'p'],
  [7.4,57.35,.5,'i',.8,'s'],[7.95,60.25,.5,'a',.85,'t'],[8.5,62.3,.6,'e',.9,''],[9.2,64.2,1.3,'o',1,'s']];
 for(const [t,midi,len,vw,vol,cons] of P){
  const o=oc.createOscillator();o.type='sawtooth';const f=440*Math.pow(2,(midi-69)/12);o.frequency.setValueAtTime(f*.96,t);o.frequency.exponentialRampToValueAtTime(f,t+.07);
  const lfo=oc.createOscillator(),lg=oc.createGain();lfo.frequency.value=5.3;lg.gain.setValueAtTime(0,t);lg.gain.linearRampToValueAtTime(f*.013,t+len);lfo.connect(lg);lg.connect(o.frequency);lfo.start(t);lfo.stop(t+len+.1);
  const src=oc.createGain();o.connect(src);const br=oc.createBufferSource();br.buffer=nb;const bg=oc.createGain();bg.gain.value=.08;br.connect(bg);bg.connect(src);br.start(t,rnd()*3);br.stop(t+len+.05);
  const env=oc.createGain();env.gain.setValueAtTime(0,t);env.gain.linearRampToValueAtTime(.3*vol,t+.035);env.gain.setValueAtTime(.3*vol,t+len-.07);env.gain.linearRampToValueAtTime(0,t+len);src.connect(env);
  const lp=oc.createBiquadFilter();lp.type='lowpass';lp.frequency.value=5000;env.connect(lp);
  for(const [ff,bw,g] of V[vw]){const bp=oc.createBiquadFilter();bp.type='bandpass';bp.frequency.value=ff;bp.Q.value=ff/bw;const gg=oc.createGain();gg.gain.value=g*3.2;lp.connect(bp);bp.connect(gg);gg.connect(out)}
  o.start(t);o.stop(t+len+.05);
  if(cons){const s=oc.createBufferSource();s.buffer=nb;const fl=oc.createBiquadFilter();const g=oc.createGain();
   if(cons==='s'){fl.type='bandpass';fl.frequency.value=7000;fl.Q.value=1.2;g.gain.setValueAtTime(0,t-.16);g.gain.linearRampToValueAtTime(.55*vol,t-.06);g.gain.linearRampToValueAtTime(0,t)}
   else if(cons==='t'){fl.type='highpass';fl.frequency.value=3000;g.gain.setValueAtTime(.6*vol,t-.03);g.gain.exponentialRampToValueAtTime(.001,t)}
   else{fl.type='lowpass';fl.frequency.value=180;g.gain.setValueAtTime(1.6*vol,t-.02);g.gain.exponentialRampToValueAtTime(.001,t+.05)}
   s.connect(fl);fl.connect(g);g.connect(out);s.start(t-.17,rnd()*3);s.stop(t+.06)}}
 // breaths between phrases
 for(const t of [3.9,6.7]){const s=oc.createBufferSource();s.buffer=nb;const fl=oc.createBiquadFilter();fl.type='bandpass';fl.frequency.value=1800;fl.Q.value=.5;const g=oc.createGain();g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.06,t+.2);g.gain.linearRampToValueAtTime(0,t+.45);s.connect(fl);fl.connect(g);g.connect(out);s.start(t,1);s.stop(t+.5)}
 return (await oc.startRendering()).getChannelData(0).slice()}
// ---------- bad bedroom phone recording
async function degrade(dry){const oc=new OC(1,sr*T,sr);const b=oc.createBuffer(1,dry.length,sr);b.getChannelData(0).set(dry);const s=oc.createBufferSource();s.buffer=b;
 const room=oc.createConvolver(),il=Math.floor(sr*.7),ib=oc.createBuffer(1,il,sr),id=ib.getChannelData(0);
 for(const [d,g] of [[.004,.6],[.009,.45],[.013,.4],[.019,.3],[.027,.25]])id[Math.floor(d*sr)]+=g;for(let i=Math.floor(sr*.02);i<il;i++)id[i]+=(rnd()*2-1)*Math.exp(-6.9*(i/sr)/.55)*.09;room.buffer=ib;
 const dg=oc.createGain();dg.gain.value=.85;const wg=oc.createGain();wg.gain.value=.9;
 const box=oc.createBiquadFilter();box.type='peaking';box.frequency.value=380;box.Q.value=1.2;box.gain.value=6; // boxy phone tone
 const mic=oc.createBiquadFilter();mic.type='highshelf';mic.frequency.value=4000;mic.gain.value=-5;
 s.connect(dg);s.connect(room);room.connect(wg);dg.connect(box);wg.connect(box);box.connect(mic);mic.connect(oc.destination);s.start();
 const nb=oc.createBuffer(1,sr*T,sr),nd=nb.getChannelData(0);let br=0;for(let i=0;i<nd.length;i++){br=br*.98+(rnd()*2-1)*.2;nd[i]=br*.5+(rnd()*2-1)*.25}
 const n=oc.createBufferSource();n.buffer=nb;const ng=oc.createGain();ng.gain.value=.035;n.connect(ng);ng.connect(oc.destination);n.start();
 const out=(await oc.startRendering()).getChannelData(0).slice();let pk=0;for(const v of out)pk=Math.max(pk,Math.abs(v));for(let i=0;i<out.length;i++)out[i]*=.5/pk;return out}
const dry=await singer(),bad=await degrade(dry);
const ab=new AudioBuffer({length:bad.length,sampleRate:sr,numberOfChannels:1});ab.getChannelData(0).set(bad);
const F=window.BRFX;const a=F.fxAnalyse(bad,sr),set=F.fxAuto(a,lv);delete set.pitch;
let y=await F.fxClean(bad,sr,set,a,()=>{});const mid=y.slice();y=F.fxLevel(y,sr,set,a);
// ---------- measurements
const dB=v=>10*Math.log10(v+1e-12),seg=(x,t0,t1)=>{let e=0,n=0;for(let i=Math.floor(t0*sr);i<Math.min(x.length,t1*sr);i++){e+=x[i]*x[i];n++}return e/(n||1)};
const gapsOnly=1;const notes=[[2.25,3.0],[7.45,8.0],[9.3,10.3]],gaps=[[.02,.2],[6.4,6.65],[11.3,11.9]],tails=[[3.75,3.9],[10.55,10.75]],quiet=[[4.65,4.95],[5.6,6.2]];
const m=x=>{const N=notes.map(([a,b])=>seg(x,a,b)).reduce((p,q)=>p+q)/notes.length;const r=(L)=>dB(L.map(([a,b])=>seg(x,a,b)).reduce((p,q)=>p+q)/L.length)-dB(N);return{noise:r(gaps).toFixed(1),echoTail:r(tails).toFixed(1),quietPhrase:r(quiet).toFixed(1)}};
// spectrum shape of sung notes (bands relative to 600-2k)
const band=(x)=>{const Nf=4096,re=new Float64Array(Nf),im=new Float64Array(Nf),fft=F.fxFFT(Nf),acc=new Float64Array(5);
 for(const [a0,b0] of notes)for(let t=a0;t+Nf/sr<b0;t+=.05){const i0=Math.floor(t*sr);for(let j=0;j<Nf;j++){re[j]=x[i0+j]*(.5-.5*Math.cos(2*Math.PI*j/Nf));im[j]=0}fft(re,im,false);
  for(let k=1;k<Nf/2;k++){const f=k*sr/Nf,p=re[k]*re[k]+im[k]*im[k];const bi=f<150?-1:f<600?0:f<2000?1:f<5000?2:f<10000?3:-1;if(bi>=0)acc[bi]+=p}}
 return {low:(dB(acc[0])-dB(acc[1])).toFixed(1),pres:(dB(acc[2])-dB(acc[1])).toFixed(1),air:(dB(acc[3])-dB(acc[1])).toFixed(1)}};
// how much the voice itself was damaged: envelope correlation with the dry voice during notes
const envc=(x)=>{const w=441,ex=[],ed=[];for(const [a0,b0] of [[.4,3.6],[7.4,10.5]])for(let i=Math.floor(a0*sr);i+w<b0*sr;i+=w){let p=0,q=0;for(let j=0;j<w;j++){p+=x[i+j]**2;q+=dry[i+j]**2}ex.push(Math.sqrt(p));ed.push(Math.sqrt(q))}
 const mu=v=>v.reduce((a,b)=>a+b)/v.length,mx=mu(ex),md=mu(ed);let c=0,sx=0,sd=0;for(let i=0;i<ex.length;i++){c+=(ex[i]-mx)*(ed[i]-md);sx+=(ex[i]-mx)**2;sd+=(ed[i]-md)**2}return (c/Math.sqrt(sx*sd)).toFixed(3)};
const wav16=x=>{const n=x.length,b=new ArrayBuffer(44+n*2),v=new DataView(b);let p=0;const S=t=>{for(const c of t)v.setUint8(p++,c.charCodeAt(0))},U=q=>{v.setUint32(p,q,true);p+=4},U2=q=>{v.setUint16(p,q,true);p+=2};S('RIFF');U(36+n*2);S('WAVE');S('fmt ');U(16);U2(1);U2(1);U(sr);U(sr*2);U2(2);U2(16);S('data');U(n*2);for(let i=0;i<n;i++){const q=Math.max(-1,Math.min(1,x[i]));v.setInt16(p,q<0?q*32768:q*32767,true);p+=2}return new Blob([b])};
const toWav=x=>{const b=new AudioBuffer({length:x.length,sampleRate:sr,numberOfChannels:1});b.getChannelData(0).set(x);return b};
const b64=async x=>{const bl=wav16(x);const buf=new Uint8Array(await bl.arrayBuffer());let s='';for(let i=0;i<buf.length;i+=32768)s+=String.fromCharCode.apply(null,buf.subarray(i,i+32768));return btoa(s)};
let pk=0,hot=0;for(const v of y){pk=Math.max(pk,Math.abs(v));if(Math.abs(v)>.9)hot++}const squashed=hot/y.length*100;
return {peak:pk,squashed,settings:set,dry:{...m(dry),...band(dry)},before:{...m(bad),...band(bad),envCorr:envc(bad)},after:{...m(y),...band(y),envCorr:envc(y)},clean:{...m(mid),...band(mid)},wavBefore:await b64(bad),wavAfter:await b64(y),wavDry:await b64(dry)}}
