"""Smoke-test the packaged VRMs with the standard three-vrm runtime and live downloads."""
import argparse
import base64
import io
from pathlib import Path
import json
import subprocess
import wave
import numpy as np
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
opt=argparse.ArgumentParser()
opt.add_argument('--channel',default='msedge')
opt.add_argument('--port',default=5178,type=int)
opt.add_argument('--native-only',action='store_true')
opt.add_argument('--record',action='store_true',help='test silent and local synthetic audio recordings')
args=opt.parse_args()
url=f'http://127.0.0.1:{args.port}/'
tmp=ROOT/'work/atelier_runtime'
qa=ROOT/'qa/atelier'
for folder in (tmp,qa):
    folder.mkdir(exist_ok=True,parents=True)
report={}

def check_audio_recording(page):
    """Play two local test tones through the same file input as a voiceover."""
    rate=48000
    t=np.arange(2*rate)/rate
    active=((t>.3)&(t<.63)) | ((t>1.04)&(t<1.52))
    signal=np.where(active,12000*np.sin(2*np.pi*620*t),0).astype('<i2')
    buf=io.BytesIO()
    with wave.open(buf,'wb') as audio:
        audio.setparams((1,2,rate,0,'NONE','NONE'))
        audio.writeframes(signal.tobytes())
    page.set_input_files('#audioFileInput',dict(name='pulses.wav',mimeType='audio/wav',buffer=buf.getvalue()))
    with page.expect_download(timeout=10000) as request:
        page.locator('#playRecordAudioBtn').evaluate('(el)=>el.click()')
        page.wait_for_function('!!document.querySelector("#recordBtn.recording")')
    file=tmp/'audio-check.webm'
    request.value.save_as(file)
    meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_name,start_time','-of','json',str(file)]))
    streams={s['codec_name']:float(s['start_time']) for s in meta['streams']}
    assert set(streams)=={'vp9','opus'},streams
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(file),'-vn','-ac','1',
        '-ar',str(rate),'-f','f32le','-'])
    samples=np.frombuffer(raw,dtype='<f4')
    level=np.sqrt(np.mean(samples[:len(samples)//480*480].reshape(-1,480)**2,axis=1))
    edges=(np.flatnonzero(np.diff(np.r_[False,level>.055,False]))*10).tolist()
    # Account for encoder padding while checking both pulses and the pause.
    assert len(edges)==4 and max(abs(np.array(edges)-[300,630,1040,1520]))<105,edges
    start_delta=round((streams['opus']-streams['vp9'])*1000)
    assert abs(start_delta)<105,start_delta
    return dict(codecs=sorted(streams),audioMinusVideoMs=start_delta,
                pulseEdgesMs=edges,decodedDuration=round(len(samples)/rate,3))

with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,channel=args.channel,
        args=['--enable-webgl','--use-angle=d3d11','--disable-background-timer-throttling'],
        downloads_path=tmp)
    page=browser.new_page(viewport={'width':1280,'height':800},accept_downloads=True)
    errors=[]
    warnings=set()
    page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else
            warnings.add(msg.text.splitlines()[0][:185]) if msg.type=='warning' else None)
    page.on('pageerror',lambda err: errors.append(str(err)))
    page.on('response',lambda res: errors.append(f'{res.status} {res.url}') if res.status>=400 else None)
    page.goto(url+'check-vrm.html')
    page.wait_for_function('!!window.checkModel')
    for suffix in ('','_navy'):
        name='atelier/azure_magus_vroid'+suffix
        result=page.evaluate('n=>window.checkModel(n,true)',name)
        stats=result['stats']
        assert stats['frames']==56 and stats['humanoid']==54 and stats['expressions']==70,stats
        labels=[]
        folder=tmp/('navy' if suffix else 'ivory')
        folder.mkdir(exist_ok=True)
        for i,(expression,data) in enumerate(result['frames']):
            assert data.startswith('data:image/png;base64,')
            labels.append(expression)
            (folder/f'{i:02d}.png').write_bytes(base64.b64decode(data.split(',')[1]))
        assert len(set(labels))==56
        stats['labels']=labels
        stats['angledPresets']=[]
        for i,(preset,data) in enumerate(result['turns']):
            stats['angledPresets'].append(preset)
            (folder/f'view{i:02d}.png').write_bytes(base64.b64decode(data.split(',')[1]))
        assert len(stats['angledPresets'])==5
        subprocess.run(['ffmpeg','-y','-v','error','-i',str(folder/'view%02d.png'),
                        '-vf','scale=246:246:flags=lanczos,tile=5x1:padding=1:color=0x333954',
                        '-frames:v','1',str(qa/('views'+suffix+'.png'))],check=True)
        report[name]=stats
        subprocess.run(['ffmpeg','-y','-v','error','-i',str(folder/'%02d.png'),
                        '-vf','scale=144:144:flags=lanczos,tile=8x7:padding=1:color=0x333954',
                        '-frames:v','1',str(qa/('native56'+suffix+'.png'))],check=True)
        print(name,stats['frames'],'morphs',stats['springs'],'springs',flush=True)
    if not args.native_only:
        page.goto(url)
        page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=45000)
        page.wait_for_timeout(500)
        stats=page.evaluate('()=>window.__vtuber3dStudio.getStats()')
        assert stats['springs']==35 and stats['outfit']=='navy'
        assert page.locator('.camBtn.active').get_attribute('data-cam')=='portrait'
        report['studio']=stats
        stats['fps']=page.evaluate("""async()=>{
            const t=[];for(let i=0;i<90;i++)t.push(await new Promise(requestAnimationFrame));
            return Math.round(89000/(t.at(-1)-t[0])*10)/10;
        }""")
        page.screenshot(path=tmp/'ui.png')
        page.keyboard.press('w')
        assert page.evaluate('()=>window.__vtuber3dStudio.getStats().action')=='wave'
        page.keyboard.press('q')
        page.locator('[data-cam="face"]').click()
        page.locator('[data-expr="winkL"]').click()
        assert page.evaluate('()=>window.__vtuber3dStudio.getStats().expression')=='winkL'
        page.keyboard.press('1')
        stats['downloads']={}
        for btn,suffix in [('Navy','_navy'),('Ivory','')]:
            page.locator('#outfit'+btn+'Btn').click()
            with page.expect_download() as request:
                page.locator('#downloadVrmBtn').click()
            artifact=request.value
            file=tmp/artifact.suggested_filename
            artifact.save_as(file)
            source=ROOT/f'studio/public/model/atelier/azure_magus_vroid{suffix}.vrm'
            assert file.read_bytes()==source.read_bytes()
            stats['downloads'][btn]=file.stat().st_size
        page.evaluate("""()=>{
            let a=window.__vtuber3dStudio;
            a.setCameraPreset('bust');a.setBackground('transparent');
            a.setManualPose({});a.setExpression('neutral');
        }""")
        alpha=page.evaluate("""()=>{
           const canvas=document.querySelector('#glCanvas');
           const gl=canvas.getContext('webgl2');
           const pixel=(x,y)=>{const p=new Uint8Array(4);gl.readPixels(x,y,1,1,gl.RGBA,gl.UNSIGNED_BYTE,p);return p[3]};
           return [pixel(0,0),pixel(canvas.width/2,canvas.height/2)];
        }""")
        assert alpha==[0,255],alpha
        stats['alpha']=alpha
        if args.record:
            page.set_viewport_size({'width':720,'height':720})
            page.evaluate("""()=>{
                const api=window.__vtuber3dStudio;
                api.setManualPose(null);
                api.setOutfit('navy');
                api.setCameraPreset('portrait');
                api.setPanelHidden(true);
            }""")
            page.wait_for_function('document.querySelector("#glCanvas").width===720')
            page.wait_for_timeout(710)
            with page.expect_download(timeout=20000) as request:
                page.locator('#recordBtn').evaluate('(el)=>el.click()')
                page.wait_for_function('!!document.querySelector("#recordBtn.recording")')
                page.keyboard.press('t')
                page.wait_for_function("window.__vtuber3dStudio.getStats().action==='cast'")
                page.wait_for_function("window.__vtuber3dStudio.getStats().action==='idle'",timeout=9500)
                page.wait_for_timeout(138)
                page.locator('#recordBtn').evaluate('(el)=>el.click()')
            captured=tmp/'recorded.webm'
            request.value.save_as(captured)
            meta=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                'stream=codec_name,width,height:stream_tags=alpha_mode:packet=pts_time',
                '-of','json',str(captured)]))
            stream=meta['streams'][0]
            assert stream['width']==stream['height']==720 and stream['codec_name']=='vp9'
            pts=[float(p['pts_time']) for p in meta['packets']]
            raw=subprocess.check_output(['ffmpeg','-v','error','-c:v','libvpx-vp9','-i',str(captured),
                '-vf','scale=180:180,setpts=N/(60*TB)','-fps_mode','passthrough','-pix_fmt','rgba','-f','rawvideo','-'])
            frames=np.frombuffer(raw,np.uint8).reshape(-1,180,180,4)
            assert len(frames)==len(pts) and len(pts)>36
            corner=int(frames[:,0,0,3].max())
            body=int(frames[:,90,90,3].min())
            # Sample the left side of the transparent canvas where the star
            # crosses the palm. Gold pixels must occur in a decoded video.
            r,g,b,a=np.moveaxis(frames[:,32:129,:84],-1,0)
            gold=int(((r>219)&(g>122)&(b<125)&(a>180)).sum(axis=(1,2)).max())
            assert corner<13 and body>241 and gold>14,(corner,body,gold)
            (qa/'star-alpha.webm').write_bytes(captured.read_bytes())
            gaps=np.diff(pts)*1000
            assert min(gaps)>0
            stats['capture']=dict(stream=stream,frames=len(pts),cornerAlphaMax=corner,bodyAlphaMin=body,
                goldPixels=gold,averageFPS=round((len(pts)-1)/(pts[-1]-pts[0]),2),
                longestGapMs=round(float(max(gaps))),p95GapMs=round(float(np.percentile(gaps,95))))
            # Re-enter the app to exercise the first record click with audio too.
            page.goto(url+'?obs=1&cam=portrait')
            page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=35000)
            stats['audioCheck']=check_audio_recording(page)
        stats['routes']={}
        for query,expected in [('?edition=original&cam=face&outfit=navy',20),
                               ('?look=classic',20),('?obs=1&cam=portrait',35),
                               ('?obs=1&bg=green&action=invalid',35)]:
            page.goto(url+query)
            page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=35000)
            item=page.evaluate('''()=>{
                const stage=document.querySelector('#stageWrap');
                const api=window.__vtuber3dStudio;
                return {...api.getStats(),camera:document.querySelector('.camBtn.active').dataset.cam,
                        background:getComputedStyle(stage).backgroundColor,
                        look:document.querySelector('#portraitChk').checked};
            }''')
            assert item['springs']==expected and item['action']=='idle',item
            if 'classic' in query:
                assert not item['look']
            if 'green' in query:
                assert item['background']=='rgb(0, 177, 64)',item
            elif 'obs=1' in query:
                assert item['background']=='rgba(0, 0, 0, 0)',item
            stats['routes'][query]=item
        print(stats,flush=True)
    report.update(errors=errors,warnings=sorted(warnings))
    (qa/'runtime.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Warnings',len(warnings),list(warnings)[:2],flush=True)
    browser.close()
    assert not errors,errors[:2]
