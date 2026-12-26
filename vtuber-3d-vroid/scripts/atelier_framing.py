"""Look at gesture entry, hold, and exit in actual camera presets at two aspect ratios."""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from lookbook import ROOT, montage

ap=argparse.ArgumentParser()
ap.add_argument('folder')
ap.add_argument('--camera',choices=['portrait','bust','face'],default='portrait')
ap.add_argument('--port',type=int,default=5178)
ap.add_argument('--channel',default='msedge')
ap.add_argument('--scan',action='store_true')
ap.add_argument('--quick',action='store_true')
ap.add_argument('--action',choices=['wave','think','cast','cheer','bow'])
args=ap.parse_args()
shots=dict(wave=[.35,1.19,1.46,2.39,3.03],think=[.36,.82,1.81,3.28,3.5],
           cheer=[.37,.86,1.31,2.15,2.8],cast=[.41,.9,1.91,2.4,3.14],bow=[.35,.66,1.18,1.7,2.02])
folder=ROOT/'work'/args.folder
folder.mkdir(exist_ok=True,parents=True)
errors=[]
AUDIT="""async name=>{
    const {avatar,camera,composeGesture,resetComposition}=window.rigForQa();
    const {ACTION_META}=await import('/src/engine/actionLibrary.ts');
    const hands=[];
    avatar.root.traverse(o=>{
        if(o.isSkinnedMesh&&o.material.name==='Skin')hands.push(o);
    });
    if(!hands.length)throw Error('No hand mesh');
    const p=camera.position.clone(),result={};
    for(const [action,meta] of Object.entries(ACTION_META)){
      if(action==='idle'||(name && action!==name))continue;
      avatar.resetClock();resetComposition();avatar.setAction(action);
      const stats={};
      for(let i=1;i<meta.duration*30;i++){
        avatar.update(1/30);composeGesture(1/30);avatar.root.updateMatrixWorld(true);
        const t=i/30;
        for(const mesh of hands){
          const coords=mesh.geometry.attributes.position;
          for(let j=0;j<coords.count;++j){
            const side=coords.getX(j)>0?'L':'R';
            if(side==='L'&&action==='wave')continue;
            mesh.getVertexPosition(j,p).applyMatrix4(mesh.matrixWorld).project(camera);
            if(![p.x,p.y,p.z].every(Number.isFinite))throw Error('Invalid projection');
            const measure=(field,value)=>{
              if(!(field in stats)||value<stats[field][0])
                stats[field]=[+value.toFixed(4),+t.toFixed(3),side];
            };
            if(t>.495&&meta.duration-t>.565)
              measure('hold',Math.min(1-Math.abs(p.y),1-Math.abs(p.x))/2);
            if(p.y>-1&&p.y<1&&t>.21&&meta.duration-t>.24){
              measure('left',(1+p.x)/2);measure('right',(1-p.x)/2);
            }
          }
        }
      }
      result[action]=stats;
    }
    return result;
}"""
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,channel=args.channel,args=['--enable-webgl','--use-angle=d3d11'])
    page=browser.new_page(viewport={'width':720,'height':720})
    page.on('pageerror',lambda err: errors.append(str(err)))
    page.on('console',lambda msg: errors.append(msg.text) if msg.type=='error' else None)
    page.goto(f'http://127.0.0.1:{args.port}/?obs=1&bg=studio3d&qa=1&cam={args.camera}')
    page.wait_for_function('window.__vtuber3dStudio?.ready',timeout=30000)
    for width,height,label in [(720,720,'square'),(432,768,'tall')]:
        page.set_viewport_size({'width':width,'height':height})
        page.wait_for_function('()=>document.querySelector("canvas").width===innerWidth')
        names=[]
        for key,poses in ({} if args.quick else shots).items():
            if args.action and key!=args.action:
                continue
            for i,at in enumerate(poses):
                page.evaluate('p=>window.sampleAction(...p)',[key,at])
                name=f'{label}_{key}_{i}'
                page.screenshot(path=folder/(name+'.png'))
                names.append(name)
        if args.scan:
            stats=page.evaluate(AUDIT,args.action)
            (folder/(label+'.json')).write_text(json.dumps(stats,indent=2))
            print(label,stats)
        if names:
            montage(folder,names,166 if label=='square' else 126)
            (folder/'review.png').replace(folder/(label+'.png'))
        assert not errors,errors
    browser.close()
print(folder)
