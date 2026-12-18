from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json,base64,io,wave,struct,math,subprocess
out=Path('qa');report={};errors=[];warnings=[]
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader','--use-angle=d3d11','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'],downloads_path=str(Path('work/downloads').absolute()))
 page=browser.new_page(viewport={'width':1280,'height':720},accept_downloads=True)
 page.on('console',lambda m:errors.append(m.text) if m.type=='error' else warnings.append(m.text) if m.type=='warning' else None)
 page.on('pageerror',lambda m:errors.append(str(m)))
 url='http://127.0.0.1:5178/'
 page.goto(url+'check-vrm.html');page.wait_for_function('!!window.checkModel')
 for name in ['azure_magus_vroid','azure_magus_vroid_navy']:
  result=page.evaluate('n=>window.checkModel(n)',name)
  print(result['stats'],errors[:1],warnings[:1],flush=True);report[name]=result['stats']
  assert result['stats']['frames']==56
  a=Image.new('RGB',(8*240,7*266),'#e2e9f4');draw=ImageDraw.Draw(a)
  for i,(label,img) in enumerate(result['frames']):
   b=Image.open(io.BytesIO(base64.b64decode(img.split(',')[1]))).resize((240,240),Image.Resampling.LANCZOS)
   x=i%8*240;y=i//8*266;a.paste(b,(x,y),b);draw.text((x+6,y+241),label,fill='#142542',font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',15))
  a.save(out/(name+'_native56.png'));a.thumbnail((1250,1250));a.save('work/'+name+'_56.png')
 page.goto(url);page.wait_for_function('window.__vtuber3dStudio?.ready');page.wait_for_timeout(2400)
 report['fps']=page.evaluate("""async()=>{let a=[]; for(let j=0;j<150;j++)a.push(await new Promise(requestAnimationFrame));return 149000/(a[149]-a[0]);}""")
 page.click('#outfitNavyBtn');assert page.locator('#downloadVrmBtn').get_attribute('href').endswith('_navy.vrm')
 page.click('#startMicBtn');page.wait_for_selector('#startMicBtn.active');page.click('#startMicBtn')
 page.click('#startCamBtn')
 try:
  page.wait_for_selector('#startCamBtn.active',timeout=15000);page.wait_for_timeout(1000);report['mock_camera']=True;page.click('#startCamBtn')
 except Exception:report['mock_camera']=False;print(errors)
 with wave.open('work/tone.wav','w') as w:
  w.setparams((1,2,44100,0,'NONE',''));w.writeframes(b''.join(struct.pack('<h',int(16000*math.sin(i*2*math.pi*620/44100))) for i in range(88200)))
 page.evaluate('window.__vtuber3dStudio.setPanelHidden(true)')
 page.set_input_files('#audioFileInput','work/tone.wav')
 with page.expect_download(timeout=30000) as download:page.evaluate("document.getElementById('playRecordAudioBtn').click()")
 f=out/'alpha_audio.webm';download.value.save_as(f)
 cmd=['ffprobe','-loglevel','error','-show_entries','stream=codec_name,width,height,avg_frame_rate,r_frame_rate:stream_tags=alpha_mode','-of','json',str(f)]
 report['recording']=json.loads(subprocess.check_output(cmd))
 raw=subprocess.check_output(['ffmpeg','-v','error','-c:v','libvpx-vp9','-i',str(f),'-frames:v','1','-pix_fmt','rgba','-f','rawvideo','-'])
 stream=report['recording']['streams'][0];w=stream['width'];h=stream['height']
 report['decodedAlpha']=[raw[3],raw[4*(w*(h//2)+w//2)+3]]
 def alpha_sequence(x,y):
  return list(subprocess.check_output(['ffmpeg','-v','error','-c:v','libvpx-vp9','-i',str(f),'-vf',f'alphaextract,crop=2:2:{x}:{y},setpts=N/(60*TB)','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'])[::4])
 corner=alpha_sequence(0,0);body=alpha_sequence(w//2,h//2)
 pts=[float(r['pts_time']) for r in json.loads(subprocess.check_output(['ffprobe','-loglevel','error','-select_streams','v:0','-show_entries','packet=pts_time','-of','json',str(f)]))['packets']]
 assert len(corner)==len(pts)
 report['fps_from_packet_timestamps']=(len(pts)-1)/(pts[-1]-pts[0])
 report.update(recorded_frames=len(corner),decoded_corner_range=[min(corner),max(corner)],decoded_body_range=[min(body),max(body)])
 assert max(corner)<12 and min(body)>242
 report.update(raw_error_channel=errors,warnings=warnings)
 report['errors']=[v for v in errors if v!='INFO: Created TensorFlow Lite XNNPACK delegate for CPU.']
 (out/'runtime.json').write_text(json.dumps(report,indent=2));print(str(report)[:1500]);browser.close()
 assert not report['errors'] and report['mock_camera']

