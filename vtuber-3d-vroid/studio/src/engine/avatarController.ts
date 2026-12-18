import * as THREE from 'three';
import joy from './joy.json';
import { ink, shade } from './celShader';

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
import {ACTION_META, evaluateActionPose, type ActionName} from './actionLibrary';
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
 private manual:Partial<TrackingPose>|null=null;
 private lips={aa:0,ih:0,ou:0,ee:0,oh:0};
 constructor(readonly root:THREE.Object3D,private textile:THREE.Texture[]){
  root.traverse(o=>{
   if(o instanceof THREE.Bone)this.bones.set(o.name,o);
   if(!(o instanceof THREE.Mesh))return;
   o.frustumCulled=false;
   const m=shade(o.material);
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
    line.opacity=.47*THREE.MathUtils.smoothstep(front.dot(cam.getWorldDirection(this.forward).negate()),.78,.98);
   };
   brow.parent!.add(veil);
  }
  // Keep these hulls outside the material walk. All skinned features share the same rig.
  const shells:THREE.SkinnedMesh[]=[];
  root.traverse(o=>{
   if(!(o instanceof THREE.SkinnedMesh))return;
   const name=o.material.name;
   if(!['Porcelain','Rose','Skin','Nape','Stocking','Penny'].includes(name))return;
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
 get springCount(){return this.springs.chainCount}
 setTrackingEnabled(on:boolean){this.enabled=on}
 setTrackingPose(p:Partial<TrackingPose>){Object.assign(this.live,p)}
 setManualPoseOverride(p:Partial<TrackingPose>|null){this.manual=p}
 setOutlinesVisible(b:boolean){ink.value=Number(b);this.shells.forEach(o=>o.visible=b)}
 setLipSync(s:typeof this.lips){this.lips=s}
 setExpression(e:ExpressionName){this.expression=e}
 getExpression(){return this.expression}
 getAction(){return this.action}
 setActionListener(fn:((next:ActionName)=>void)|null){this.onActionEnd=fn}
 setAction(a:ActionName,atTime=0){
  this.action=a;
  this.actionTime=atTime;
 }
 getOutfit(){return this.outfit}
 setOutfit(o:OutfitName){
  this.outfit=o;
  for(const m of this.fabrics)m.map=this.textile[(m.name==='Tie'?2:0)+(o==='navy'?1:0)];
  const a=document.querySelector<HTMLAnchorElement>('#downloadVrmBtn')!;
  a.download='azure_magus_vroid'+(o==='navy'?'_navy':'')+'.vrm';a.href='/model/'+a.download;
 }
 update(dt:number){
  const step=Math.min(dt,.05);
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
  const act=this.manual?evaluateActionPose('idle',0,0):evaluateActionPose(this.action,this.actionTime,t);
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
  const auto=idle&&e==='neutral'&&this.action==='idle'?Math.max(0,1-Math.abs((t%4.35)-3.8)/.115):0;
  const p={...DEFAULT_POSE,...(this.enabled?this.live:{}),...this.manual};
  const clamp=(v:number)=>THREE.MathUtils.clamp(v,0,1);
  const yaw=THREE.MathUtils.clamp(p.headYaw+act.headYaw,-.68,.68)+(idle&&this.action==='idle'?.032*Math.sin(t*1.22):0);
  const pitch=THREE.MathUtils.clamp(p.headPitch+act.headPitch,-.35,.38)+(idle&&this.action==='idle'?.013*Math.cos(t):0);
  const roll=THREE.MathUtils.clamp(p.headRoll+act.headRoll,-.35,.35)+(idle&&this.action==='idle'?.018*Math.sin(t*.81):0);
  this.bones.get('J_Bip_C_Head')!.rotation.set(pitch,yaw,roll,'YXZ');
  for(const s of ['L','R'])this.bones.get('J_Adj_'+s+'_FaceEye')!.rotation.set(-.105*p.eyeY,.135*p.eyeX,0);
  if(!this.manual)this.springs.update(dt,yaw,pitch,roll);
  let l=clamp(Math.max(auto,p.blinkL,act.blinkBoost,+(e==='winkL'||e==='blink')));
  let r=clamp(Math.max(auto,p.blinkR,act.blinkBoost,+(e==='blink')));
  const wink=THREE.MathUtils.smoothstep(Math.abs(l-r),.42,.96);
  const smile=clamp(Math.max(p.smile,act.smileBoost,+(e==='happy'||e==='smile')));
  const v=vowels.map(k=>clamp(Math.max(p[k],this.manual?0:this.lips[k],k==='aa'?act.talkABoost:0,+(k==='aa'&&e==='talkA'||k==='oh'&&e==='talkO'))));
  const sum=v.reduce((a,b)=>a+b,0);
  const speech=clamp(sum);
  // Full joy and a blink each close the lids. Crossfade them, never add them.
  const crescent=THREE.MathUtils.smoothstep(smile,.32,.94);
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
   MTH_Fun:lift*(joy.MTH_Fun-.17*speech),MTH_Joy:lift*(joy.MTH_Joy-.16*speech-.26*wink*v[2]),
   MTH_Surprised:e==='surprised'?.65:0,
  };
  // Co-articulation reduces the aperture between open and rounded vowels.
  const aperture=1-.52*Math.min(v[0],v[4])/Math.max(1,sum);
  v.forEach((a,i)=>weights['MTH_'+'AIUEO'[i]]=a/Math.max(1,sum)*[.87,.85,1,.93,.91][i]*(1-.54*lift)*aperture);
  for(const m of this.morphs){
   const dict=m.morphTargetDictionary!,out=m.morphTargetInfluences!;
   out.fill(0);for(const [name,w] of Object.entries(weights)){const i=dict['Fcl_'+name];if(i===undefined)throw Error('Missing expression '+name);out[i]=clamp(w);}
  }
 }
}
