"""Capture a short, silent WebGL test. Synthetic detector samples only, no camera or mic."""
from pathlib import Path
import argparse
import subprocess
import json
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--channel', default='msedge')
parser.add_argument('--port', type=int, default=5178)
parser.add_argument('--edition', choices=['original','atelier'],default='original')
parser.add_argument('--out', type=Path)
parser.add_argument('--size', type=int,default=800)
parser.add_argument('--cam',choices=['face','bust'],default='face')
parser.add_argument('--outfit',choices=['navy','ivory'],default='navy')
opt = parser.parse_args()
destination = opt.out or (ROOT/'qa'/('portrait-motion.mp4' if opt.edition=='original' else 'atelier-motion.mp4'))
destination.parent.mkdir(exist_ok=True,parents=True)

# Generate measurements before filtering, so closure, gaze, head and torso use
# the same processing as a detected face. Synthetic jaw pulses have no soundtrack.
REPLAY = """async () => {
  const {newPoseState,stepPose,readFace}=await import('/src/tracking/poseFilter.ts');
  let state=newPoseState();
  window.takeFrame=(i)=>{
    const t=i/30;
    const bell=(a,w)=>Math.exp(-(((t-a)/w)**2));
    const yaw=-.49*bell(1.03,.54)+.37*bell(2.96,.63);
    const roll=.144*bell(1.32,.55)-.144*bell(4.14,.51);
    const pitch=.1*bell(1.75,.21)-.073*bell(3.85,.28);
    const gaze=.58*bell(.91,.44)-.45*bell(2.78,.48);
    const blink=bell(.48,.054)+bell(2.49,.07)+bell(4.87,.053);
    const grin=.69*bell(1.28,.4)+.69*bell(4.17,.46);
    const values={
      eyeLookInLeft: -gaze, eyeLookOutLeft:gaze, eyeLookInRight:gaze, eyeLookOutRight:-gaze,
      eyeBlinkLeft:blink, eyeBlinkRight:blink+bell(4.08,.124),
      browInnerUp:.49*bell(1.89,.3), mouthSmileLeft:grin, mouthSmileRight:grin,
      jawOpen:.025+.46*bell(1.94,.116)+.32*bell(2.21,.127)+.32*bell(3.27,.135),
      mouthFunnel:.88*bell(2.21,.145),mouthStretchLeft:.66*bell(3.3,.18),
    };
    const matrix=new Float32Array(16);
    matrix[1]=-Math.sin(roll)*Math.cos(pitch);
    matrix[5]=Math.cos(roll)*Math.cos(pitch);
    matrix[8]=Math.sin(yaw)*Math.cos(pitch);
    matrix[9]=Math.sin(pitch);
    matrix[10]=Math.cos(yaw)*Math.cos(pitch);
    const scores=Object.entries(values).map(([categoryName,score])=>({categoryName,score:Math.max(0,score)}));
    state=stepPose(state,readFace(scores,matrix),t*1000);
    window.replayPose(state.pose,1/30);
    return state.pose;
  };
}"""

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=opt.channel, headless=True, args=['--enable-webgl','--use-angle=d3d11'])
    page = browser.new_page(viewport={'width':opt.size, 'height':opt.size})
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type=='error' else None)
    page.goto(f'http://127.0.0.1:{opt.port}/?qa=1&obs=1&cam={opt.cam}&bg=studio3d&outfit={opt.outfit}&edition={opt.edition}')
    page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=30000)
    page.evaluate(REPLAY)
    samples=[]
    with subprocess.Popen([
        'ffmpeg','-v','error','-y','-f','image2pipe','-framerate','30','-c:v','mjpeg','-i','pipe:0',
        '-c:v','libx264','-threads','4','-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',str(destination)
    ], stdin=subprocess.PIPE) as encoder:
        for i in range(156):
            p = page.evaluate('i=>window.takeFrame(i)', i)
            samples.append(p)
            if i==39:
                assert p['smile']>.56 and sum(p[k] for k in ['aa','ih','ou','ee','oh'])<.01
            if i==122:
                assert p['blinkL']>.96 and p['blinkR']<.1
            encoder.stdin.write(page.screenshot(type='jpeg',quality=96))
        encoder.stdin.close()
        assert encoder.wait(timeout=15)==0
    assert not errors, errors
    stats=page.evaluate('()=>window.__vtuber3dStudio.getStats()')
    if opt.edition=='atelier':
        assert stats['springs']==35,stats
    (ROOT/'work'/(destination.stem+'.json')).write_text(json.dumps(dict(stats=stats,poses=samples)))
    browser.close()
print(destination)
