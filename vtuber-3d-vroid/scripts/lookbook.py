"""Capture the same poses in the actual WebGL stage, without acquiring any devices."""
from pathlib import Path
import argparse
import json
import subprocess
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
shots = {}


def shot(name, yaw=0, up=0, y=1.4, span=.322, depth=.035, expression='neutral',
         outfit='navy', bg='studio3d', **pose):
    shots[name] = dict(yaw=yaw, up=up, y=y, span=span, z=depth, expression=expression,
                       outfit=outfit, bg=bg, pose=pose)


for i, a in enumerate([0, 38, -38, 90, -90, 180, 75, -75, 150]):
    shot(['front', 'quarter', 'far', 'right', 'left', 'back', 'ear', 'ear_l', 'braid'][i], a,
         depth=.035 if i < 3 else -.015, span=.322 if i < 3 else .376,
         y=1.4 if i < 3 else 1.426)
shot('top', up=89.9, y=1.45, span=.435, depth=-.02, bg='lightStudio')
shot('high', 28, 42, y=1.458, span=.35)
shot('low', -22, -22)
shot('live', y=1.294, span=.648)
shot('ivory', y=1.294, span=.648, outfit='ivory')
shot('light', y=1.294, span=.648, bg='lightStudio')
shot('lapel', 17, 6, 1.166, .396, .052, bg='lightStudio')
shot('tail', 180, 0, 1.24, .83, -.055, bg='lightStudio')
shot('side', 90, 0, 1.24, .83, -.035, bg='lightStudio')
shot('full', y=.81, span=1.74, depth=0, bg='lightStudio')
shot('full_back', 180, y=.81, span=1.74, depth=0, bg='lightStudio')
for label, expr in [('happy','happy'),('wink','winkL'),('a','talkA'),('o','talkO'),
                    ('blink','blink'),('stern','stern'),('surprise','surprised')]:
    shot(label, expression=expr)
shot('lipA', 35, y=1.36, span=.187, depth=.08, expression='talkA')
shot('lipO', -35, y=1.36, span=.187, depth=.08, expression='talkO')
shot('i', -30, ih=.87)
shot('u', 30, ou=.96)
shot('e', 15, ee=.85)
shot('closedSmile', smile=.56, eyeX=-.12)
shot('turn', headYaw=-.49, headRoll=.08, eyeX=.48, oh=.87)
shot('glance', headYaw=.4, headRoll=-.09, eyeX=-.68, eyeY=.3, blinkL=.33)
shot('cover', 11, 5, 1.335, .593, .028, headYaw=.039, eyeX=.3, headRoll=.096, smile=.32)
for action,at in [('idle',1.1),('wave',1.4),('cheer',1.2),('think',1.75),('bow',1.32),('cast',1.94)]:
    shot(action, y=1.285,span=.79 if action in ('idle','think','bow') else 1.04,depth=.04)
    shots[action].update(action=action,time=at)
    if action!='idle':
        for label,time in [('enter',.39),('pose',at),('exit',dict(bow=1.97,think=3.38).get(action,2.85))]:
            key=action+'_'+label
            shot(key,y=1.221 if action!='bow' else 1.11,span=.86 if action!='bow' else 1.06,depth=.063)
            shots[key].update(action=action,time=time)
shot('collar', 63, 5, 1.21, .316, .043,bg='lightStudio')
shot('collar_l',-58, -7, 1.223, .324, .044,bg='lightStudio')
shot('knots',114, 10, 1.37, .311, -.047,bg='lightStudio')
for i,t in enumerate((.38,.66,.91,1.23,1.65,1.94,2.12,2.29,2.48,2.664)):
    name=f'gift{i}'
    shot(name,2,3,1.246,.814,.065)
    shots[name].update(action='cast',time=t)
for name,yaw in [('bowFront',0),('bowTilt',11),('bowOther',-20)]:
    shot(name,yaw,5,1.09,1.107,.052)
    shots[name].update(action='bow',time=1.5)
for name,time in [('offering',1.877),('star',2.398),('spark',2.51)]:
    shot(name,6.7,4.4,1.33,.657,.082)
    shots[name].update(action='cast',time=time,x=-.081)
shot('hello',-1,2,1.271,.802,.052)
shots['hello'].update(action='wave',time=1.136,x=-.055)
shot('welcome',-1,2,1.271,.802,.052)
shots['welcome'].update(action='wave',time=2.125,x=-.055)
shot('ponder',-12,4,1.289,.738,.054,outfit='ivory')
shots['ponder'].update(action='think',time=1.532)
shot('joy',2,2,1.266,.785,.052,outfit='ivory')
shots['joy'].update(action='cheer',time=1.109)
shot('reply',11,5,1.37,.491,.03,headYaw=.067,eyeX=.38,headRoll=.114,smile=.45,blinkL=1)
# The comparison probes above use tight crops. Leave headroom around the
# entire silhouette for the neutral turnaround that ships with the character.
for label,angle in [('leftStudy',39),('frontStudy',0),('rightStudy',-39)]:
    shot(label,angle,2.8,1.414,.448,.032,bg='lightStudio')
shot('ivoryStudy',-17,3.5,1.271,.766,.031,outfit='ivory',bg='lightStudio')
shot('rearStudy',163,2,1.224,.866,-.048,bg='lightStudio')
shot('pinStudy',29,6,1.449,.136,.068,bg='lightStudio')
shots['pinStudy']['x']=.061
shot('broochStudy',10,7,1.123,.163,.133,bg='lightStudio')

def capture(opt):
    out = ROOT / 'work' / opt.edition
    out.mkdir(exist_ok=True, parents=True)
    names = opt.shots or list(shots)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=opt.channel, headless=True, args=[
            '--enable-webgl','--use-angle=d3d11','--disable-background-timer-throttling'])
        page = browser.new_page(viewport={'width':opt.size, 'height':opt.size},
                                device_scale_factor=opt.scale)
        errors = []
        page.on('pageerror', lambda err: errors.append(str(err)))
        page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
        page.goto(f'http://127.0.0.1:{opt.port}/?qa=1&obs=1&cam=face&bg=studio3d&outfit=navy{opt.params}')
        page.wait_for_function('window.__vtuber3dStudio?.ready', timeout=30000)
        page.evaluate('() => window.replayPose({},0)')
        for name in names:
            settings = shots[name]
            page.evaluate("""p=>{
              const api=window.__vtuber3dStudio;
              api.setAction('idle');
              api.setManualPose(p.pose); api.setExpression(p.expression);
              api.setOutfit(p.outfit); api.setBackground(p.bg);
              if (p.action) window.sampleAction(p.action,p.time);
              window.frame(p.yaw*Math.PI/180,p.up*Math.PI/180,p.y,p.span,p.z,false,p.x||0);
            }""", settings)
            for probe in opt.probe:
                view,x,y=probe.split(',')
                if name==view:
                    result=page.evaluate('xy=>window.probe(xy[0]/720,xy[1]/720)',[int(x),int(y)])
                    print(probe, result[:3])
            page.screenshot(path=out/(name+'.png'), scale='device')
            if errors:
                raise RuntimeError(errors)
        stats = page.evaluate('()=>window.__vtuber3dStudio.getStats()')
        browser.close()
        (out/'stage.json').write_text(json.dumps(dict(stats=stats, shots={k:shots[k] for k in names}), indent=2))
        print(out, len(names), stats)
    if opt.sheet:
        montage(out, names, opt.sheet)


def montage(out, names, size):
    header=(out/(names[0]+'.png')).read_bytes()[:24]
    height=round(size*int.from_bytes(header[20:24],'big')/int.from_bytes(header[16:20],'big'))
    inputs = [word for n in names for word in ('-i', str(out/(n+'.png')))]
    columns = min(5,len(names))
    scale = ';'.join(f'[{i}:v]scale={size}:{height}:flags=lanczos[s{i}]' for i in range(len(names)))
    order = ''.join(f'[s{i}]' for i in range(len(names)))
    slots = '|'.join(f'{i%columns*(size+2)}_{i//columns*(height+2)}' for i in range(len(names)))
    subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-filter_complex',
                    f'{scale};{order}xstack=inputs={len(names)}:layout={slots}:fill=0x202333',
                    '-frames:v','1',str(out/'review.png')],check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('edition')
    parser.add_argument('shots',nargs='*',metavar='shot')
    parser.add_argument('--params', default='')
    parser.add_argument('--channel',default='msedge')
    parser.add_argument('--port',type=int,default=5178)
    parser.add_argument('--size',type=int,default=720)
    parser.add_argument('--scale',type=int,default=1)
    parser.add_argument('--sheet',type=int,default=0)
    parser.add_argument('--probe',action='append',default=[])
    capture(parser.parse_args())
