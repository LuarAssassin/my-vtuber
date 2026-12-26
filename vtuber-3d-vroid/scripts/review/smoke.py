"""Test the real viewer link and the production bundle, with no media devices."""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'work/atelier_viewer'
OUT.mkdir(exist_ok=True)
ap=argparse.ArgumentParser()
ap.add_argument('--local',action='store_true',help='also follow the viewer link into Vite on port 5178')
options=ap.parse_args()

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

def exercise(page,key):
    page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=30000)
    api='window.__vtuber3dStudio.getStats()'
    state=page.evaluate(api)
    assert state['springs']==35 and state['outfit']=='navy' and state['action']=='cast',state
    assert page.locator('#followBtn').get_attribute('aria-pressed')=='true'
    page.mouse.move(430,304)
    page.wait_for_timeout(1940)
    page.screenshot(path=OUT/(key+'-cast.png'))
    page.wait_for_function(api+".action=='idle'",timeout=9000)
    page.keyboard.press('e')
    page.evaluate("""()=>{
       document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'w',repeat:true,bubbles:true}));
       document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'r',ctrlKey:true,bubbles:true}));
    }""")
    assert page.evaluate(api)['action']=='think'
    for name,value in [('y','bow'),('w','wave'),('t','cast'),('r','cheer'),('q','idle')]:
        page.keyboard.press(name)
        assert page.evaluate(api)['action']==value
        page.wait_for_timeout(130)
    page.keyboard.press('o')
    assert page.evaluate(api)['outfit']=='ivory'
    page.keyboard.press('6')
    assert page.evaluate(api)['expression']=='winkL'
    page.keyboard.press('1')
    page.locator('[data-cam=side]').click()
    page.wait_for_timeout(500)
    page.screenshot(path=OUT/(key+'-side.png'))
    assert not page.evaluate('window.deviceCalls')
    print(key,'passed with',state,flush=True)
    return state

report={}
with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'studio/dist'))) as httpd:
    worker=Thread(target=httpd.serve_forever,daemon=True)
    worker.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True,args=['--enable-webgl','--use-angle=d3d11'])
            context=browser.new_context(viewport={'width':1400,'height':840})
            context.add_init_script("""window.deviceCalls=0;
            if(navigator.mediaDevices)navigator.mediaDevices.getUserMedia=async()=>{
              window.deviceCalls++;throw Error('Device requested during smoke test');
            };""")
            errors=[]
            context.on('page',lambda page:page.on('pageerror',lambda err:errors.append(str(err))))
            context.on('response',lambda resp:errors.append(resp.url) if resp.status>=400 else None)
            context.on('request',lambda rq:errors.append(rq.url)
                       if urlparse(rq.url).hostname not in (None,'127.0.0.1') else None)
            viewer=context.new_page()
            viewer.goto((ROOT/'qa/atelier/index.html').as_uri())
            link=viewer.locator('.live a')
            query=urlparse(link.get_attribute('href')).query
            if options.local:
                with viewer.expect_popup() as popup:
                    link.click()
                report['live']=exercise(popup.value,'live')
                popup.value.close()
            prod=context.new_page()
            prod.goto(f'http://127.0.0.1:{httpd.server_port}/?{query}')
            report['production']=exercise(prod,'production')
            assert not errors,errors
            report['errors']=errors
            (OUT/'smoke.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
            browser.close()
    finally:
        httpd.shutdown()
        worker.join()
