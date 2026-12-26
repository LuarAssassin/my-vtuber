import * as THREE from 'three';
import joy from './joy.json';
import { ink, portrait, shade } from './celShader';
import { AtelierSurface } from './atelierShader';

export type ExpressionName =
  | 'neutral'
  | 'happy'
  | 'smile'
  | 'surprised'
  | 'stern'
  | 'blink'
  | 'winkL'
  | 'talkA'
  | 'talkO';

export type OutfitName = 'ivory' | 'navy';

export interface TrackingPose {
  headYaw: number;
  headPitch: number;
  headRoll: number;
  eyeX: number;
  eyeY: number;
  blinkL: number;
  blinkR: number;
  browUp: number;
  browAngry: number;
  smile: number;
  aa: number;
  ih: number;
  ou: number;
  ee: number;
  oh: number;
}

const DEFAULT_POSE: TrackingPose = {
  headYaw: 0,
  headPitch: 0,
  headRoll: 0,
  eyeX: 0,
  eyeY: 0,
  blinkL: 0,
  blinkR: 0,
  browUp: 0,
  browAngry: 0,
  smile: 0,
  aa: 0,
  ih: 0,
  ou: 0,
  ee: 0,
  oh: 0,
};


import {SpringBoneSystem} from './springPhysics';
import {ACTION_META, crossfadeGesture, evaluateActionPose, type ActionName, type ActionPoseOutput} from './actionLibrary';
export type {ActionName};
const vowels=['aa','ih','ou','ee','oh'] as const;
export class AvatarController {
 private bones=new Map<string,THREE.Bone>();
 private restRot=new Map<string,THREE.Euler>();
 private morphs:THREE.Mesh[]=[];
 private fabrics:THREE.MeshLambertMaterial[]=[];
 private elapsed=0;
 private action:ActionName='idle';
 private actionTime=0;
 private lastGesture?:ActionPoseOutput;
 private outgoing?:ActionPoseOutput;
 private switchTime=0;
 private previousFace?:number[];
 private faceStart=0;
 private onActionEnd:((next:ActionName)=>void)|null=null;
 private baseRootY=0;
 private shells:THREE.SkinnedMesh[]=[];
 private forward=new THREE.Vector3();
 private gaze=new THREE.Vector3();
 private springs=new SpringBoneSystem();
 private outfit:OutfitName='ivory';
 private expression:ExpressionName='neutral';
 private enabled=false;
 private live={...DEFAULT_POSE};
 private clasp?:THREE.Object3D;
 private cursor=new THREE.Vector2();
 private aim=new THREE.Vector2();
 private followRotation=new THREE.Vector3();
 private heroFrame=false;
 private greeting=0;
 private manual:Partial<TrackingPose>|null=null;
 private lips={aa:0,ih:0,ou:0,ee:0,oh:0};
 private surface?: AtelierSurface;
 constructor(readonly root:THREE.Object3D,private textile:THREE.Texture[], private atelier=false){
  if(atelier)this.surface=new AtelierSurface();
  root.traverse(o=>{
   if(o instanceof THREE.Bone)this.bones.set(o.name,o);
   if(!(o instanceof THREE.Mesh))return;
   o.frustumCulled=false;
   const m=this.surface?this.surface.shade(o.material,o):shade(o.material);
   o.material=m;
   if(m.name==='Ivory'||m.name==='Tie')this.fabrics.push(m);
   if(o.morphTargetDictionary)this.morphs.push(o);
  });
  // Reuse the skinned eyebrow geometry for the ink visible through fringe.
  const brow=this.morphs.find(m=>(m.material as THREE.Material).name==='Brows') as THREE.SkinnedMesh;
  if(brow){
   const line=new THREE.MeshBasicMaterial({map:(brow.material as THREE.MeshLambertMaterial).map,depthTest:false,depthWrite:false,transparent:true});
   const veil=new THREE.SkinnedMesh(brow.geometry,line);veil.bind(brow.skeleton,brow.bindMatrix);
   veil.morphTargetInfluences=brow.morphTargetInfluences;veil.frustumCulled=false;veil.renderOrder=8;
   veil.onBeforeRender=(_,__,cam)=>{
    const front=this.bones.get('J_Bip_C_Head')!.getWorldDirection(this.gaze);
    line.opacity=(this.atelier?.14:.47)*THREE.MathUtils.smoothstep(front.dot(cam.getWorldDirection(this.forward).negate()),.78,.98);
   };
   brow.parent!.add(veil);
  }
  // Keep these hulls outside the material walk. All skinned features share the same rig.
  const shells:THREE.SkinnedMesh[]=[];
  root.traverse(o=>{
   if(!(o instanceof THREE.SkinnedMesh))return;
   const name=o.material.name;
   if(!['Porcelain','Rose','Skin','Nape','Stocking','Penny'].includes(name))return;
   if(this.atelier&&name==='Nape')return;
   const isFace=name==='Porcelain'||name==='Nape';
   const line=new THREE.MeshBasicMaterial({color:isFace?0x784f52:0x454156,side:THREE.BackSide});
   line.onBeforeCompile=shader=>{
    shader.vertexShader=shader.vertexShader.replace('#include <begin_vertex>',
      '#include <begin_vertex>\n transformed+= normal * '+(isFace?'0.00042':'0.0006')+';');
   };
   line.customProgramCacheKey=()=>isFace?'faceInk':'bodyInk';
   const shell=new THREE.SkinnedMesh(o.geometry,line);shell.bind(o.skeleton,o.bindMatrix);
   shell.morphTargetInfluences=o.morphTargetInfluences;shell.frustumCulled=false;
   shells.push(shell);
  });
  shells.forEach(s=>root.add(s));this.shells=shells;
  this.springs.registerFromRoot(root);
  for(const [side,s] of [['L',1],['R',-1]] as const){
   const left=side==='L';
   this.bones.get('J_Bip_'+side+'_Shoulder')!.rotation.z=-s*(left?.055:.046);
   this.bones.get('J_Bip_'+side+'_UpperArm')!.rotation.set(.025,s*.11,-s*(left?1.205:1.181));
   this.bones.get('J_Bip_'+side+'_LowerArm')!.rotation.set(-.075,-s*(left?.333:.287),-s*(left?.042:.021));
   this.bones.get('J_Bip_'+side+'_Hand')!.rotation.set(left?-.12:-.09,s*.044,s*(left?.07:.085));
   this.bones.get('J_Bip_'+side+'_Thumb2')!.rotation.z=-s*.17;
   for(const [j,finger] of ['Index','Middle','Ring','Little'].entries()){
    for(let i=1;i<=3;i++)this.bones.get('J_Bip_'+side+'_'+finger+i)!.rotation.z=-s*(.085+.042*j)*(i===2?1.65:.87);
   }
  }
  this.baseRootY=root.position.y;
  for(const [name,bone] of this.bones){
   this.restRot.set(name,bone.rotation.clone());
  }
 }
 get boneCount(){return this.bones.size}
 get starlight(){return this.surface?.starlight}
 get springCount(){return this.springs.chainCount}
 setPortraitFraming(on:boolean){this.heroFrame=on}
 resetClock(){
  this.elapsed=0;
  this.actionTime=0;
  this.outgoing=undefined;
  this.lastGesture=undefined;
  this.previousFace=undefined;
  this.greeting=0;
  this.followRotation.set(0,0,0);
  this.springs.reset();
 }
 attachClasp(clasp:THREE.Object3D){
  const head=this.bones.get('J_Bip_C_Head')!;
  // Anchor to the braid in bind space, so the clasp inherits head pose exactly once.
  clasp.position.copy(head.worldToLocal(this.root.localToWorld(new THREE.Vector3(.085,1.465,.071))));
  clasp.rotation.set(-.08,.84,-.19,'YXZ');
  head.add(clasp);
  this.clasp=clasp;
  // Close the open centre where the radial strands meet above the scalp.
  const underlay=new THREE.Mesh(new THREE.SphereGeometry(.004,12,8),new THREE.MeshBasicMaterial({color:0x304b74}));
  underlay.scale.y=.37;
  underlay.position.copy(head.worldToLocal(this.root.localToWorld(new THREE.Vector3(0,1.557,-.01))));
  head.add(underlay);
 }
 setPortrait(on:boolean){
  portrait.value=Number(on);
  if(this.clasp)this.clasp.visible=on;
 }
 lookAtPointer(x:number,y:number){this.cursor.set(x,y).clampScalar(-1,1)}
 setTrackingEnabled(on:boolean){
  this.enabled=on;
  this.live={...DEFAULT_POSE};
  this.cursor.set(0,0);
  this.aim.set(0,0);
  this.followRotation.set(0,0,0);
  this.springs.reset();
 }
 setTrackingPose(p:Partial<TrackingPose>){Object.assign(this.live,p)}
 setManualPoseOverride(p:Partial<TrackingPose>|null){
  if(!!this.manual!==!!p){
   this.springs.reset();
   this.followRotation.set(0,0,0);
  }
  this.manual=p;
  if(p){
   this.previousFace=undefined;
   this.outgoing=undefined;
  }
 }
 setOutlinesVisible(b:boolean){ink.value=Number(b);this.shells.forEach(o=>o.visible=b)}
 setLipSync(s:typeof this.lips){this.lips=s}
 setExpression(e:ExpressionName){
  // Only manual expression buttons ease into place. A captured blink or
  // phoneme still reaches the rig directly at the next display frame.
  if(this.atelier && !this.manual && this.expression!==e && this.morphs.length){
   this.previousFace=this.morphs[0].morphTargetInfluences?.slice();
   this.faceStart=this.elapsed;
  }
  this.expression=e;
 }
 getExpression(){return this.expression}
 getAction(){return this.action}
 getActionTime(){return this.actionTime}
 getGestureBlend(){return this.outgoing ? THREE.MathUtils.smoothstep(this.elapsed-this.switchTime,.093,.31) : 1}
 setActionListener(fn:((next:ActionName)=>void)|null){this.onActionEnd=fn}
 setAction(a:ActionName,atTime=0){
  this.outgoing=this.atelier && !this.manual && (!atTime) && (this.action!=='idle'||this.outgoing)
    ? this.lastGesture : undefined;
  this.switchTime=this.elapsed;
  this.action=Object.hasOwn(ACTION_META,a)?a:'idle';
  this.actionTime=Number.isFinite(atTime)?Math.max(0,atTime):0;
 }
 getOutfit(){return this.outfit}
 setOutfit(o:OutfitName){
  this.outfit=o;
  for(const m of this.fabrics)m.map=this.textile[(m.name==='Tie'?2:0)+(o==='navy'?1:0)];
  const a=document.querySelector<HTMLAnchorElement>('#downloadVrmBtn')!;
  const file='azure_magus_vroid'+(o==='navy'?'_navy':'')+'.vrm';
  a.download=(this.atelier?'atelier_':'')+file;
  a.href='/model/'+(this.atelier?'atelier/':'')+file;
 }
 update(dt:number){
  const step=THREE.MathUtils.clamp(dt,0,.05);
  this.elapsed+=step;
  const e=this.expression,t=this.elapsed,idle=!(this.manual||this.enabled);
  if(this.action!=='idle'){
   this.actionTime+=step;
   const meta=ACTION_META[this.action];
   if(!meta.loop&&meta.duration>0&&this.actionTime>=meta.duration){
    this.action='idle';
    this.actionTime=0;
    this.onActionEnd?.('idle');
   }
  }
  let act=this.manual?evaluateActionPose('idle',0,0):evaluateActionPose(this.action,this.actionTime,t);
  if(this.outgoing && !this.manual) {
   const age=t-this.switchTime;
   act=crossfadeGesture(this.outgoing,act,age);
   if(age>=.31)this.outgoing=undefined;
  }
  this.lastGesture=act;
  for(const [name,base] of this.restRot){
   if(name==='J_Bip_C_Head'||name.startsWith('J_Adj_')||name.startsWith('J_Sec_'))continue;
   const bone=this.bones.get(name)!;
   const d=act.bones[name];
   if(d){
    bone.rotation.set(base.x+d[0],base.y+d[1],base.z+d[2],base.order);
   }else{
    bone.rotation.copy(base);
   }
  }
  this.root.position.y=this.baseRootY+(this.manual?0:act.rootY);
  const free=idle&&e==='neutral'&&this.action==='idle';
  const blink=(at:number)=>{
    const d=(t%12.83)-at;
    return THREE.MathUtils.smoothstep(d,-.079,-.017)*(1-THREE.MathUtils.smoothstep(d,.023,.153));
  };
  const auto=free?Math.max(blink(2.63),blink(6.91),.83*blink(7.247),blink(11.79)):0;
  const p={...DEFAULT_POSE,...(this.enabled?this.live:{}),...this.manual};
  if(idle){
   this.aim.lerp(this.cursor,1-Math.exp(-step*10));
   p.headYaw=.43*this.aim.x;
   p.headPitch=-.245*this.aim.y;
   p.eyeX=.48*this.aim.x+.38*this.cursor.x;
   p.eyeY=.46*this.aim.y+.32*this.cursor.y;
   if(free&&this.atelier){
    // Long, steady fixations and a quick glance. Real tracking and explicit
    // pointer input always take precedence over the idle performance.
    const pause=(a:number,b:number)=>THREE.MathUtils.smoothstep(t%12.83,a,a+.084)
      *(1-THREE.MathUtils.smoothstep(t%12.83,b,b+.114));
    const away=1-THREE.MathUtils.smoothstep(this.cursor.length(),.015,.28);
    p.eyeX+=away*(.14*pause(1.18,1.77)-.21*pause(4.47,5.59)+.108*pause(9.28,9.88));
    p.eyeY+=away*(.047*pause(1.19,1.78)-.06*pause(4.48,5.58));
   }
   const intro=this.atelier&&this.heroFrame&&this.action==='idle'?
     1-THREE.MathUtils.smoothstep(this.cursor.length(),.065,.46):0;
   this.greeting+=(intro-this.greeting)*(1-Math.exp(-step/.18));
   p.headYaw+=this.greeting*.045;
   p.headRoll+=this.greeting*(.076+.012*Math.cos(t*.71));
   p.eyeX+=this.greeting*.43;
   p.eyeY+=this.greeting*.078;
   if(this.atelier&&this.action==='cast'){
    // A quick look at the brooch, then the cupped palm, then the viewer.
    const at=this.actionTime;
    const rise=(a:number,b:number)=>THREE.MathUtils.smoothstep(at,a,b);
    const down=rise(.065,.235)*(1-rise(.46,.78));
    const hand=rise(.49,.7)*(1-rise(1.593,1.748));
    const lens=rise(1.646,1.784)*(1-rise(2.89,3.38));
    p.eyeX+=-.56*hand+(this.heroFrame?.44:.07)*lens;
    p.eyeY+=-.605*down-.23*hand+.087*lens;
    p.headPitch+=.124*down+.041*hand;
    p.headYaw-=.069*hand;
    if(e==='neutral'){
     p.blinkR=.185*down;
     p.blinkL=p.blinkR+rise(2.207,2.335)*(1-rise(2.603,2.806));
    }
   }
  }else{
   this.greeting=0;
  }
  const clamp=(v:number)=>THREE.MathUtils.clamp(v,0,1);
  const yaw=THREE.MathUtils.clamp(p.headYaw+act.headYaw,-.68,.68)+(idle&&this.action==='idle'?.032*Math.sin(t*1.22):0);
  const pitch=THREE.MathUtils.clamp(p.headPitch+act.headPitch,-.35,.38)+(idle&&this.action==='idle'?.013*Math.cos(t):0);
  const roll=THREE.MathUtils.clamp(p.headRoll+act.headRoll,-.35,.35)+(idle&&this.action==='idle'?.018*Math.sin(t*.81):0);
  // Distribute only live input. The existing action already animates the torso.
  const move=this.manual?0:1;
  const dy=move*THREE.MathUtils.clamp(p.headYaw,-.68,.68);
  const dx=move*THREE.MathUtils.clamp(p.headPitch,-.35,.38);
  const dz=move*THREE.MathUtils.clamp(p.headRoll,-.35,.35);
  const neck=this.bones.get('J_Bip_C_Neck')!.rotation;
  const chest=this.bones.get('J_Bip_C_UpperChest')!.rotation;
  const lean=this.followRotation;
  const follow=1-Math.exp(-step/.161);
  lean.x+=follow*(dx-lean.x);
  lean.y+=follow*(dy-lean.y);
  lean.z+=follow*(dz-lean.z);
  const mid=this.bones.get('J_Bip_C_Chest')!.rotation;
  // Two overlapping joints, with a slower ribcage than head. Subtract that
  // distribution from the skull to keep the measured gaze direction intact.
  const tilt=.215*lean.z-.048*lean.y;
  mid.x+=.034*lean.x;mid.y+=.083*lean.y;mid.z+=.57*tilt;
  chest.x+=.067*lean.x;chest.y+=.174*lean.y;chest.z+=.43*tilt;
  for(const side of ['L','R']){
   const shoulder=this.bones.get('J_Bip_'+side+'_Shoulder')!.rotation;
   shoulder.z+=.063*lean.z-.048*lean.y;
   shoulder.y+=.051*lean.y;
  }
  neck.x+=.24*dx;neck.y+=.214*dy;neck.z+=.213*dz;
  this.bones.get('J_Bip_C_Head')!.rotation.set(
   pitch-.24*dx-.101*lean.x,yaw-.214*dy-.257*lean.y,roll-.213*dz-tilt,'YXZ');
  for(const s of ['L','R'])this.bones.get('J_Adj_'+s+'_FaceEye')!.rotation.set(-.113*p.eyeY,.169*p.eyeX,0);
  if(!this.manual)this.springs.update(dt,yaw,pitch,roll);
  let l=clamp(Math.max(auto,p.blinkL,act.blinkBoost,+(e==='winkL'||e==='blink')));
  let r=clamp(Math.max(auto,p.blinkR,act.blinkBoost,+(e==='blink')));
  const wink=THREE.MathUtils.smoothstep(Math.abs(l-r),.42,.96);
  const smile=clamp(Math.max(p.smile,act.smileBoost,+(e==='happy'||e==='smile')));
  // Crossfade complete vowel vectors instead of taking five independent maxima.
  const audioLevel=vowels.reduce((sum,k)=>sum+this.lips[k],0);
  const voice=this.manual?0:this.enabled?THREE.MathUtils.smoothstep(audioLevel,.025,.25):1;
  const v=vowels.map(k=>{
   if(e==='talkA'||e==='talkO')return Number(k===(e==='talkA'?'aa':'oh'));
   const weight=THREE.MathUtils.lerp(p[k],this.lips[k],voice);
   return clamp(Math.max(weight,k==='aa'?act.talkABoost*(1-voice*audioLevel):0));
  });
  const sum=v.reduce((a,b)=>a+b,0);
  const speech=clamp(sum);
  // Full joy and a blink each close the lids. Crossfade them, never add them.
  const liveSmile=(this.enabled||!!this.manual)&&e==='neutral'&&!act.smileBoost;
  const crescent=THREE.MathUtils.smoothstep(smile,.32,.94)*(liveSmile?Math.min(l,r):1);
  const close=(1-crescent)*(1-wink*.76);
  const lift=Math.max(smile, wink*(.67-.57*v[2]));
  const weights:Record<string,number>={
   EYE_Close:Math.min(l,r)*close,EYE_Close_L:Math.max(l-r,0)*close,EYE_Close_R:Math.max(r-l,0)*close,
   EYE_Joy:crescent*joy.EYE_Joy,EYE_Joy_L:l*wink*.76*(1-crescent),EYE_Joy_R:r*wink*.76*(1-crescent),
   Eye_Fun:.32*smile*(1-crescent)*(1-Math.max(l,r)),
   BRW_Joy:joy.BRW_Joy*lift,BRW_Fun:joy.BRW_Fun*lift,
   BRW_Angry:Math.max(p.browAngry,act.sternBoost,e==='stern'?.78:0),
   BRW_Surprised:Math.max(p.browUp,e==='surprised'?.75:0),
   EYE_Surprised:e==='surprised'?.54:0,EYE_Angry:Math.max(act.sternBoost*.5,e==='stern'?.4:0),
   MTH_Fun:lift*(joy.MTH_Fun-.17*speech+(liveSmile?.32*(1-speech):0))+(idle&&portrait.value&&e==='neutral'?(this.atelier?.233:.14)*(1-lift)*(1-speech):0),
   // The native Joy shape drops the jaw by 18 mm. A closed smile only lifts the corners.
   MTH_Joy:lift*(joy.MTH_Joy-.16*speech-.26*wink*v[2])*(liveSmile?speech:1),
   MTH_Surprised:e==='surprised'?.65:0,
  };
  // Co-articulation reduces the aperture between open and rounded vowels.
  const aperture=1-.52*Math.min(v[0],v[4])/Math.max(1,sum);
  v.forEach((a,i)=>weights['MTH_'+'AIUEO'[i]]=a/Math.max(1,sum)*[.87,.85,1,.93,.91][i]*(1-.54*lift)*aperture);
  const faceMix=THREE.MathUtils.smoothstep(t-this.faceStart,0,.114);
  if(faceMix===1)this.previousFace=undefined;
  for(const m of this.morphs){
   const dict=m.morphTargetDictionary!,out=m.morphTargetInfluences!;
   out.fill(0);for(const [name,w] of Object.entries(weights)){const i=dict['Fcl_'+name];if(i===undefined)throw Error('Missing expression '+name);out[i]=clamp(w);}
   if(this.previousFace){
    for(let i=0;i<out.length;i++)out[i]=THREE.MathUtils.lerp(this.previousFace[i],out[i],faceMix);
   }
  }
  this.surface?.update(lift,p.eyeX,p.eyeY,v[2]+v[4]);
 }
}
