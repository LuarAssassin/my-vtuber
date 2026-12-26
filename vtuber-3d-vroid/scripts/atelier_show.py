"""Short, silent captures of the live studio scene with controlled frame times.

The gift clip uses the same action key and camera as the live homepage.
The reel adds a synthetic glance and controlled camera angles between cuts.
No device permission, downloaded media or offline 3D animation render is used.
"""
import argparse
import json
import subprocess
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--take',choices=['gift','reel','hands'],default='gift')
parser.add_argument('--channel',default='msedge')
parser.add_argument('--port',type=int,default=5178)
parser.add_argument('--out',type=Path,required=True)
parser.add_argument('--size',type=int,default=900)
parser.add_argument('--tall',action='store_true')
parser.add_argument('--alpha',action='store_true',help='encode a transparent VP9 WebM')
parser.add_argument('--supersample',type=int,choices=[1,2],default=1)
parser.add_argument('--skip',type=int,default=1)
opt=parser.parse_args()
assert opt.size%2==0 and opt.skip in [1,2,3,5,6,10]
assert opt.out.suffix.lower()==('.webm' if opt.alpha else '.mp4')
w,h=(round(opt.size*9/32)*2,opt.size) if opt.tall else (opt.size,opt.size)
opt.out.parent.mkdir(exist_ok=True,parents=True)

# Duration in frames. Zero is the start of the action, not the first idle frame.
clips={
  'gift':[('live',114,0,'navy')],
  'reel':[('hook',24,0,'navy'),('gaze',53,0,'navy'),('wave',59,5,'navy'),
          ('think',59,17,'ivory'),('cheer',52,8,'ivory'),
          ('bow',70,0,'navy'),('cast',115,0,'navy')],
  'hands':[('wave',104,0,'navy'),('think',116,0,'ivory'),('cheer',98,0,'navy'),
           ('bow',72,0,'ivory'),('cast',110,0,'navy')],
}[opt.take]
assert not opt.tall or opt.take=='gift'

step="""()=>{
  const {avatar,renderOneFrame,gift,camera}=window.rigForQa();
  const api=window.__vtuber3dStudio;
  const smooth=(t,a,b)=>{const v=Math.min(1,Math.max(0,(t-a)/(b-a)));return v*v*(3-2*v)};
  const bell=(t,a,b)=>Math.exp(-(((t-a)/b)**2));
  window.startClip=([action,outfit])=>{
    api.setCameraPreset('portrait');
    api.setOutfit(outfit);
    window.sampleAction('idle',1.029);
    if(action==='gaze'){
      avatar.setTrackingEnabled(true);
      avatar.resetClock();
    }else if(action!=='live'){
      avatar.setPortraitFraming(false);
      if(action==='hook')avatar.setAction('cast',1.93);
      else avatar.setAction(action,0);
    }
  };
  window.frameClip=([action,i])=>{
    const t=i/30;
    if(action==='live'){
      renderOneFrame(1/30);
    }else{
      let yaw,el,y,span,z,x=0;
      if(action==='hook'){
        yaw=6.7;el=4.4;y=1.33;span=.657;z=.082;x=-.081;
      }else if(action==='gaze'){
        const eye=smooth(t,.18,.327);
        const look=smooth(t,.235,1.045);
        const blink=bell(t,.265,.056);
        avatar.setTrackingPose({
          headYaw:-.186+.243*look,headRoll:-.047+.168*look,
          headPitch:.079-.082*look+.02*bell(t,1.39,.23),
          eyeX:.34-.66*(1-eye),eyeY:.1-.26*(1-eye),
          blinkL:blink+bell(t,1.408,.125),blinkR:blink,
          smile:.17+.314*look+.112*bell(t,1.4,.23),
          browUp:.179*bell(t,.5,.26),aa:0,ih:0,ou:0,oh:0,ee:0,
        });
        yaw=15-6*look;el=4;y=1.418-.008*look;span=.426+.042*look;z=.055;
      } else if(action==='wave'){
        const ease=smooth(t,0,2.96);
        yaw=1.64-6.41*ease;el=1.4;y=1.253+.021*ease;span=.827-.055*ease;z=.052;x=-.055;
      } else if(action==='think'){
        const ease=smooth(t,.28,2.8);
        yaw=-16.7+8.8*ease;el=3.7;y=1.29+.071*ease;span=.768-.217*ease;z=.054;
      } else if(action==='cheer'){
        yaw=2+2.7*Math.sin(1.2*t);el=2.3;y=1.259;span=.806;z=.052;
      } else if(action==='bow'){
        const k=smooth(t,1.48,2.56);
        yaw=3.6+1.41*t;el=3;y=1.122+.096*k;span=1.064-.19*k;z=.061;
      } else {
        const k=smooth(t,2.59,3.78);
        yaw=5.7-2.7*smooth(t,.1,1.89)+7.4*k;el=4;y=1.244+.091*k;span=.862-.262*k;z=.064;
        x=-.066*smooth(t,.07,.66)*(1-k);
        if(t>3.27)avatar.setPortraitFraming(true);
      }
      // Move the photographic camera in real space before advancing the rig.
      window.frame(yaw*Math.PI/180,el*Math.PI/180,y,span,z,false,x);
      renderOneFrame(1/30);
    }
    const result={};
    if(gift?.root.visible) {
      const ring=gift.root.children[1];
      const size=ring.geometry.parameters.width*.622/2;
      const extent=[1,1,-1,-1];
      for(let i=0;i<48;i++){
        const angle=i*Math.PI/24;
        const pos=ring.position.clone().set(size*Math.cos(angle),size*Math.sin(angle),0);
        ring.localToWorld(pos).project(camera);
        extent[0]=Math.min(extent[0],pos.x);extent[1]=Math.min(extent[1],pos.y);
        extent[2]=Math.max(extent[2],pos.x);extent[3]=Math.max(extent[3],pos.y);
      }
      if(ring.material.uniforms.strength.value>.1)result.ring=extent;
    }
    return result;
  };
}"""

start=time.perf_counter()
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,channel=opt.channel,args=[
        '--enable-webgl','--use-angle=d3d11','--disable-background-timer-throttling'])
    page=browser.new_page(viewport={'width':w,'height':h},device_scale_factor=opt.supersample)
    errors=[]
    page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else None)
    page.on('pageerror',lambda err:errors.append(str(err)))
    bg='transparent' if opt.alpha else 'studio3d'
    page.goto(f'http://127.0.0.1:{opt.port}/?qa=1&obs=1&edition=atelier&cam=portrait&bg={bg}&outfit=navy')
    page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=30000)
    page.evaluate(step)
    report={'size':[w,h],'fps':30//opt.skip,'clips':clips,'frames':0,'ring':[],'background':bg}
    if opt.alpha:
        capture=dict(type='png',omit_background=True)
        codec=['-c:v','libvpx-vp9','-deadline','good','-cpu-used','4','-row-mt','1','-threads','4',
               '-b:v','0','-crf','18','-auto-alt-ref','0','-pix_fmt','yuva420p']
    else:
        capture=dict(type='jpeg',quality=97)
        codec=['-c:v','libx264','-preset','fast','-threads','4','-crf','15','-pix_fmt','yuv420p',
               '-movflags','+faststart']
    with subprocess.Popen(['ffmpeg','-y','-v','error','-f','image2pipe','-framerate',str(30//opt.skip),
         '-c:v','png' if opt.alpha else 'mjpeg','-i','pipe:0','-vf',f'scale={w}:{h}:flags=lanczos,setsar=1',
         *codec,str(opt.out)],stdin=subprocess.PIPE) as enc:
        for action,count,offset,outfit in clips:
            page.evaluate('a=>window.startClip(a)',[action,outfit])
            if action=='live':
                page.keyboard.press('t')
                assert page.evaluate('()=>window.__vtuber3dStudio.getStats().action')=='cast'
            for i in range(offset+count):
                result=page.evaluate('a=>window.frameClip(a)',[action,i])
                if i<offset or (i-offset)%opt.skip:
                    continue
                if 'ring' in result:
                    report['ring'].append([report['frames'],*result['ring']])
                enc.stdin.write(page.screenshot(**capture))
                report['frames']+=1
                if errors:
                    raise RuntimeError(errors[:2])
            print(action,count,'frames',round(time.perf_counter()-start,1),'s elapsed',flush=True)
        enc.stdin.close()
        assert enc.wait(timeout=45)==0
    browser.close()
    report['ringClearance']=round(min(1-abs(c) for f,*extent in report['ring'] for c in extent)/2,4)
    print('Nearest ring clearance',report['ringClearance'])
    (root/'work'/(opt.out.stem+'_audit.json')).write_text(json.dumps(report,indent=2))
    print(opt.out)
