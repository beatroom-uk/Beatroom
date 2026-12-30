"""Run any BeatRoom test as if it were daytime, so the nightly maintenance screen (14:00-16:00 UK) doesn't block it.
Usage: python3 tests/daytime.py tests/shop/run.py"""
import runpy, sys
from playwright.async_api import Browser
SHIFT = """(()=>{const p=new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/London',hour:'numeric',hourCycle:'h23'}).format(new Date());
 if(+p<14||+p>=16)return;const off=6*3600e3,RD=Date,N=RD.now.bind(RD);
 class D extends RD{constructor(...a){a.length?super(...a):super(N()+off)}static now(){return N()+off}}window.Date=D})();"""
_nc, _np = Browser.new_context, Browser.new_page
async def nc(self, *a, **k):
    c = await _nc(self, *a, **k); await c.add_init_script(SHIFT); return c
async def np(self, *a, **k):
    p = await _np(self, *a, **k); await p.add_init_script(SHIFT); return p
Browser.new_context, Browser.new_page = nc, np
sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')
