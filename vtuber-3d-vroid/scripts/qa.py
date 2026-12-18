"""Playwright live render capture. No external compositing on character pixels."""
from playwright.sync_api import sync_playwright
from PIL import Image,ImageDraw,ImageFont,ImageOps
from pathlib import Path
import sys,json,base64,io,math,shutil,time
out=Path('qa')/('pass-'+sys.argv[1]);out.mkdir(exist_ok=True)
errors=[];pageerrors=[];bad=[];info={}
def sheet(name,w,h):
 a=Image.new('RGB',(w,h),'#17253a');return a,ImageDraw.Draw(a)
def box(sheet,a,x,y,w,h,label,fs=18):
 s,d=sheet;b=ImageOps.fit(a,(w,h-32),method=Image.Resampling.LANCZOS)
 s.paste(b,(x,y+32));d.text((x+10,y+3),label,font=ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',fs),fill='#deebfa')
def finish(sheet,n):
 fn='qa_vroid_'+n+'.png';sheet[0].save(out/fn);shutil.copy(out/fn,'qa/')
 a=sheet[0].copy();a.thumbnail((1110,895));a.save('work/'+n+'.png')
def white(a):
 r=Image.new('RGB',a.size,'#e7ebf3');r.paste(a,mask=a.getchannel('A'));return r
with sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,args=['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader','--use-angle=d3d11','--disable-background-timer-throttling'])
 page=browser.new_page(viewport={'width':1280,'height':720},accept_downloads=True)
 page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
 page.on('pageerror',lambda m:pageerrors.append(str(m)))
 page.on('response',lambda r:bad.append(r.url) if r.status>=400 else None)
 def load(suffix):
  page.goto('http://127.0.0.1:5178/?qa=1'+suffix)
  try:page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=30000)
  except Exception:print(errors,pageerrors,bad);raise
 def snap():return Image.open(io.BytesIO(page.screenshot())).convert('RGB')
 def api(s):return page.evaluate('()=>{const a=window.__vtuber3dStudio;'+s+'}')
 def view(deg=0,el=0,y=1.412,h=.244,z=.045,expr='neutral',outfit='ivory',**pose):
  page.wait_for_function("document.querySelector('canvas').width===innerWidth && document.querySelector('canvas').height===innerHeight")
  s=api(f"a.setManualPose({json.dumps(pose)});a.setExpression('{expr}');a.setOutfit('{outfit}');return window.frame({math.radians(deg)},{math.radians(el)},{y},{h},{z})")
  return Image.open(io.BytesIO(base64.b64decode(s.split(',')[1]))).convert('RGBA')
 load('')
 page.wait_for_timeout(2650)
 info['renderer']=api("const g=document.querySelector('#glCanvas').getContext('webgl2');return g.getParameter(g.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)")
 info['fps_display']=page.locator('#fpsText').inner_text();print(info,flush=True)
 ui=snap();api('a.setPanelHidden(true);a.setManualPose({})')
 def live(cam='bust',o='ivory',e='neutral',**pose):
  api(f"a.setCameraPreset('{cam}');a.setExpression('{e}');a.setManualPose({json.dumps(pose)});a.setOutfit('{o}');")
  return snap()
 iv=live();nv=live(o='navy')
 iv.save(out/'ivory_1280.png');nv.save(out/'navy_1280.png')
 feeds=[ui,live('threeQuarter',e='happy',aa=.8),live(o='navy',headYaw=-.35,oh=.95),live('face',blinkL=.8,blinkR=.8),live('back')]
 api("a.setBackground('lightStudio')")
 page.set_viewport_size({'width':800,'height':800})
 macro=sheet('macro',1800,1264)
 cases=[('Rest',{}),('Wink + I',dict(blinkL=1,ih=.92)),('Low + Happy + E',dict(el=-24,expr='happy',ee=.86)),('Wink + U',dict(blinkR=1,ou=.95)),('45% blink + A/O',dict(blinkL=.45,blinkR=.45,aa=.5,oh=.5)),('Profile + blink + A',dict(deg=90,blinkL=1,blinkR=1,aa=.95))]
 panels=[]
 for i,(n,kw) in enumerate(cases):
  a=white(view(**kw));panels.append(a);box(macro,a,i%3*600,i//3*632,600,632,n)
 finish(macro,'macro');print('macro',flush=True)
 # Alias and tracking smile must reproduce the same landmark pose as the button.
 happy=view(expr='happy',aa=.8)
 for alias in [view(expr='smile',aa=.8),view(smile=1,aa=.8)]:
  assert alias.tobytes()==happy.tobytes()
 assert happy.tobytes()!=view(aa=.8).tobytes()
 info['smile_alias_and_tracking_match']=True
 happy.save(out/'happy_A.png')
 acc=sheet('acceptance',1800,1696)
 ref=Image.open('../assets/master/master_ivory.jpg').crop((200,60,664,524))
 box(acc,ref,0,0,450,482,'01   /   LOCKED IVORY');box(acc,white(view(y=1.444,h=.36)),450,0,450,482,'01   /   STUDIO')
 for j,i in enumerate([2,1]):box(acc,panels[i],900+j*450,0,450,482,'04   /   '+cases[i][0])
 for j in range(5):
  t=j/4;box(acc,white(view(y=1.405,h=.18,blinkL=t,blinkR=t)),j*360,482,360,282,'02   /   BLINK    %d%%'%(25*j))
 for j in range(6):
  d=j%3*45;v='aa' if j<3 else 'oh';box(acc,white(view(deg=d,y=1.361,h=.135,z=.079,**{v:1})),j*300,764,300,394,'03   /   '+v.upper()+'    '+str(d)+' deg')
 for j,a in enumerate([iv,nv]):box(acc,a,j*900,1158,900,538,'05   /   MIDNIGHT MANSION   1280 x 720     '+['IVORY','WINTER NAVY'][j])
 finish(acc,'acceptance')
 # Save the calibrated side-by-side profile poses independently at full resolution.
 for key in ('aa','oh','ou'):
  white(view(deg=90,y=1.361,h=.135,z=.079,**{key:1})).save(out/(key+'_profile.png'))
 turn=sheet('turnaround',1800,1132)
 page.set_viewport_size({'width':480,'height':1100})
 for j,d in enumerate([0,36,90,180]):
  box(turn,white(view(deg=d,y=.804,h=1.717,z=0)),j*450,0,450,1132,'%02d   /   %d deg'%(j+1,d))
 finish(turn,'turnaround')
 page.set_viewport_size({'width':1100,'height':900})
 a=white(view(y=1.144,h=.365,z=.08,outfit='navy'))
 detail=sheet('navy',1660,932);box(detail,Image.open('../assets/master/master_navy.jpg').crop((208,426,656,1146)),0,0,560,932,'LOCKED   /   WINTER NAVY');box(detail,a,560,0,1100,932,'WINTER NAVY    /    LIVE MODEL');finish(detail,'navy_detail')
 page.set_viewport_size({'width':1280,'height':720});load('&obs=1&cam=full')
 alpha=view(y=.805,h=1.72,z=0)
 info.update(cornerAlpha=alpha.getpixel((0,0))[3],bodyAlpha=alpha.getpixel((640,360))[3],stats=api('return a.getStats()'))
 alpha.save(out/'obs.png')
 feeds.append(white(alpha))
 live_sheet=sheet('studio',1600,1446)
 for i,(a,n) in enumerate(zip(feeds,['STUDIO   /   Midnight Mansion','Three-quarter   /   Happy + A','Winter Navy   /   Head turn + O','Calm blink','Orbit   /   Back','OBS   /   Alpha    corner %s    body %s'%(info['cornerAlpha'],info['bodyAlpha'])])):box(live_sheet,a,i%2*800,i//2*482,800,482,n)
 finish(live_sheet,'studio_live')
 info.update(console_errors=len(errors),page_errors=len(pageerrors),console=errors,exceptions=pageerrors,bad_requests=bad)
 print(info,flush=True);(out/'playwright.json').write_text(json.dumps(info,indent=2));shutil.copy(out/'playwright.json','qa/');browser.close()
 assert not errors+pageerrors+bad and info['cornerAlpha']==0 and info['bodyAlpha']==255


