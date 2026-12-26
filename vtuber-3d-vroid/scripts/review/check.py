"""Exercise the offline review controls in Edge without a dev server or media devices."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
qa=ROOT/'qa/atelier'
lab=Path(__file__).with_name('component-lab.html')
out=ROOT/'work/atelier_viewer'
out.mkdir(exist_ok=True)
parser=argparse.ArgumentParser()
parser.add_argument('--page',action='store_true')
options=parser.parse_args()
entry=qa/'index.html' if options.page else lab
mode='review' if options.page else 'lab'

with sync_playwright() as p:
    b=p.chromium.launch(headless=True,channel='msedge')
    page=b.new_page(viewport={'width':1366,'height':804})
    errors=[]
    external=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda rq:external.append(rq.url) if rq.url.startswith('http') else None)
    page.goto(entry.as_uri())
    page.wait_for_function('document.querySelector("video")?.readyState>=1',timeout=12000)
    def snapshot(name,full=False):
        page.screenshot(path=out/f'{mode}-{name}.png',full_page=full)
    def check_width():
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),page.viewport_size
    choices=page.locator('.choice')
    viewer=page.locator('film-viewer')
    video=page.locator('video')
    assert choices.count()==5
    for i,name in enumerate(['movie','vertical','compare','alpha','wipe']):
        choices.nth(i).click()
        assert choices.nth(i).get_attribute('aria-pressed')=='true'
        viewer.scroll_into_view_if_needed()
        if i<4:
            page.wait_for_function('document.querySelector("video").readyState>=1')
            duration=video.evaluate('el=>el.duration')
            assert abs(duration-[14.4,3.8,5.2,3.8][i])<.045,duration
            page.wait_for_function('Array.from(document.images).every(i=>i.complete&&i.naturalWidth)')
            if i==0: snapshot(name,full=not options.page)
            page.locator('.play').focus()
            page.keyboard.press('Enter')
            page.wait_for_function('document.querySelector("video").currentTime>.18')
            page.keyboard.press('Space')
            assert video.evaluate('v=>v.paused')
            page.locator('.seek').evaluate("el=>{el.value=1.2;el.dispatchEvent(new Event('input'))}")
            page.wait_for_function('!document.querySelector("video").seeking')
            assert abs(video.evaluate('v=>v.currentTime')-1.2)<.04
            if i==2:
                page.locator('.expand').click()
                page.wait_for_function('!!document.fullscreenElement')
                snapshot('full')
                page.locator('.expand').click()
                page.wait_for_function('!document.fullscreenElement')
            if i==3:
                for mat in ['dark','light','grid']:
                    page.locator(f'button[data-mat="{mat}"]').click()
                    assert page.locator('.screen').get_attribute('data-mat')==mat
                    if mat=='light': snapshot('light')
            if i>0:snapshot(name)
        else:
            assert not video.is_visible()
            slider=page.locator('.wipe input')
            slider.focus()
            page.keyboard.press('ArrowLeft')
            assert slider.input_value()=='49'
            box=slider.bounding_box()
            page.mouse.click(box['x']+.31*box['width'],box['y']+box['height']*.6)
            assert 25<int(slider.input_value())<37
            snapshot(name)
        check_width()
    # A malformed local clip must have a usable next selection.
    choices.nth(0).click()
    video.evaluate("el=>el.src='comparison.png'")
    page.locator('.failure').wait_for(state='visible')
    choices.nth(1).click()
    page.wait_for_function('document.querySelector("video").readyState>=1')
    assert page.locator('.failure').is_hidden()
    choices.nth(0).click()
    page.emulate_media(reduced_motion='reduce')
    for w,h in [(1920,1080),(1024,600),(820,880),(640,400),(390,844),(320,568)]:
        page.set_viewport_size({'width':w,'height':h})
        page.evaluate('scrollTo(0,0)')
        page.wait_for_timeout(70)
        check_width()
        snapshot(str(w),full=True)
    if options.page:
        choices.last.click()
        page.wait_for_function("document.querySelector('film-viewer').getBoundingClientRect().top>=-1")
        assert page.locator('.wipe').is_visible()
        snapshot('small-wipe')
        choices.nth(3).click()
        page.wait_for_function('document.querySelector("video").readyState>=1')
        page.locator('button[data-mat="light"]').click()
        snapshot('small-alpha')
        check_width()
        paths=page.locator('a').evaluate_all('links=>links.map(el=>el.getAttribute("href"))')
        for f in paths:
            if not f.startswith('http'): assert (qa/f).is_file(),f
    assert not errors and not external,(errors,external)
    b.close()
print('Verified',mode,'playback, seeking, fullscreen, backgrounds, wipe and recovery on',entry)
