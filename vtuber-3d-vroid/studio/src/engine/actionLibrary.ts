import * as THREE from 'three';

export type ActionName = 'idle' | 'wave' | 'think' | 'cheer' | 'cast' | 'bow';

export interface ActionPoseOutput {
  /** Per-bone local Euler XYZ deltas added onto the relaxed broadcast rest pose */
  bones: Record<string, [number, number, number]>;
  /** Optional additive head yaw/pitch/roll in radians */
  headYaw: number;
  headPitch: number;
  headRoll: number;
  /** Optional expression boosts (0..1) blended cleanly during the action */
  smileBoost: number;
  blinkBoost: number;
  sternBoost: number;
  talkABoost: number;
  /** Optional subtle vertical root bounce (meters) */
  rootY: number;
}

export const ACTION_META: Record<ActionName, { label: string; key: string; duration: number; loop: boolean }> = {
  idle:  { label: 'Q · 待机呼吸', key: 'q', duration: 0,   loop: true },
  wave:  { label: 'W · 挥手招呼', key: 'w', duration: 3.4, loop: false },
  think: { label: 'E · 歪头思考', key: 'e', duration: 3.8, loop: false },
  cheer: { label: 'R · 开心欢呼', key: 'r', duration: 3.2, loop: false },
  cast:  { label: 'T · 魔术施法', key: 't', duration: 3.6, loop: false },
  bow:   { label: 'Y · 优雅致谢', key: 'y', duration: 2.32, loop: false },
};

function smooth(x: number): number {
  const c = THREE.MathUtils.clamp(x, 0, 1);
  return c * c * (3 - 2 * c);
}

function envelope(t: number, duration: number, fadeIn = 0.42, fadeOut = 0.52): number {
  if (duration <= 0) return 1;
  const a = smooth(t / fadeIn);
  const b = smooth((duration - t) / fadeOut);
  return a * b;
}

/** A hotkey can interrupt any gesture. Hold a snapshot of that pose until
 * the next wrist trajectory has taken over, including fingers and expression. */
export function crossfadeGesture(previous:ActionPoseOutput,next:ActionPoseOutput,age:number) {
  const amount=smooth(age/.31);
  if(amount<=0)return previous;
  if(amount>=1)return next;
  const mix=(x:number,y:number)=>THREE.MathUtils.lerp(x,y,amount);
  const bones:ActionPoseOutput['bones']={};
  for(const name of new Set([...Object.keys(previous.bones),...Object.keys(next.bones)])){
    const a=previous.bones[name]??[0,0,0];
    const b=next.bones[name]??[0,0,0];
    bones[name]=[mix(a[0],b[0]),mix(a[1],b[1]),mix(a[2],b[2])];
  }
  return {bones,headYaw:mix(previous.headYaw,next.headYaw),headPitch:mix(previous.headPitch,next.headPitch),
    headRoll:mix(previous.headRoll,next.headRoll),smileBoost:mix(previous.smileBoost,next.smileBoost),
    sternBoost:mix(previous.sternBoost,next.sternBoost),blinkBoost:mix(previous.blinkBoost,next.blinkBoost),
    talkABoost:mix(previous.talkABoost,next.talkABoost),rootY:mix(previous.rootY,next.rootY)};
}

/**
 * Evaluates procedural broadcast-friendly 3D bone deltas for VRoid humanoid bones.
 * Sign conventions verified against AvatarSample_A / azure_magus_vroid rest pose:
 *  - Left UpperArm lowered rest is z ≈ -1.205 -> raising arm UP adds +z
 *  - Right UpperArm lowered rest is z ≈ +1.181 -> raising arm UP adds -z
 *  - Forward chest/spine lean is +x on Spine/Chest/UpperChest
 */
export function evaluateActionPose(action: ActionName, t: number, idleClock: number): ActionPoseOutput {
  const out: ActionPoseOutput = {
    bones: {},
    headYaw: 0,
    headPitch: 0,
    headRoll: 0,
    smileBoost: 0,
    blinkBoost: 0,
    sternBoost: 0,
    talkABoost: 0,
    rootY: 0,
  };

  const add = (name: string, x: number, y: number, z: number, weight = 1) => {
    if (weight <= 1e-4) return;
    const prev = out.bones[name];
    if (prev) {
      prev[0] += x * weight;
      prev[1] += y * weight;
      prev[2] += z * weight;
    } else {
      out.bones[name] = [x * weight, y * weight, z * weight];
    }
  };

  // Base subtle organic breathing (always gently present in idle)
  const breath = Math.sin(idleClock * 1.75);
  const sway = Math.sin(idleClock * 0.85);
  add('J_Bip_C_Spine', 0.008 * breath, 0.018 * sway, 0.012 * sway);
  add('J_Bip_C_Chest', 0.010 * breath, 0.012 * sway, -0.008 * sway);
  add('J_Bip_L_Shoulder', 0, 0, 0.014 * breath);
  add('J_Bip_R_Shoulder', 0, 0, -0.014 * breath);

  if (action === 'idle') {
    return out;
  }

  const dur=ACTION_META[action].duration;
  // A 90 ms anticipation lets the gaze and lens lead the reaching hand.
  const env=envelope(t-.09,dur-.14,.54,.64);
  const wrist=envelope(t-.152,dur-.246,.57,.58);
  const curl=envelope(t-.186,dur-.30,.45,.51);
  const trailing=envelope(t-.25,dur-.36,.45,.45);

  // Local XYZ offsets fitted against wrist and fingertip positions on the
  // bind skeleton. A short follow-through keeps the hand off the torso.
  type Angles=[number,number,number];
  function arm(side:'L'|'R', shoulder:Angles, upper:Angles, forearm:Angles, hand:Angles) {
    const mirror=side==='R'?1:-1;
    const offset=(name:string,[x,y,z]:Angles,k:number)=>
      add('J_Bip_'+side+'_'+name,x,mirror*y,mirror*z,k);
    offset('Shoulder',shoulder,env);
    const raise=(side==='R' && (action==='wave'||action==='cast'))||action==='cheer';
    if(raise){
      // Pass the wrist just in front of the ribs on the way up and down.
      // Interpolating directly from rest takes the hand beyond the frame.
      // Let the hand by the brooch begin first and finish last. This gives
      // the outward sweep room as the portrait camera changes its framing.
      const k=action==='cast'
        ? .81*envelope(t-.181,dur-.317,.54,.64)+.19*envelope(t-.243,dur-.423,.57,.58)
        : .81*env+.19*wrist;
      const bend=4*k*(1-k);
      offset('UpperArm',upper,k*k);
      offset('UpperArm',[-.385,.194,-.055],.59*bend);
      offset('LowerArm',forearm,k*k);
      offset('LowerArm',[-.041,1.261,-.064],.675*bend);
      offset('Hand',hand,.35*wrist+.65*curl);
    }else{
      offset('UpperArm',upper,env);
      offset('LowerArm',forearm,.24*env+.76*wrist);
      offset('Hand',hand,.37*wrist+.63*curl);
    }
  }
  // Values are joint angles, not a single curl repeated along a finger.
  function fingers(side:'L'|'R', bends:Angles[], spread:number, thumb:number) {
    const sign=side==='R'?1:-1;
    ['Index','Middle','Ring','Little'].forEach((finger,j)=>{
      for(let i=1;i<=3;i++){
        const relaxed=(.085+.042*j)*(i===2?1.65:.87);
        const splay=i===1?[.15,.036,-.058,-.171][j]*spread:0;
        add('J_Bip_'+side+'_'+finger+i,0,sign*splay,
            sign*(bends[j][i-1]-relaxed),curl);
      }
    });
    add('J_Bip_'+side+'_Thumb1',.38*thumb,-sign*.38*thumb,sign*.36*thumb,curl);
    add('J_Bip_'+side+'_Thumb2',0,-sign*.39*thumb,sign*.14*thumb,curl);
    add('J_Bip_'+side+'_Thumb3',0,-sign*.28*thumb,sign*.13*thumb,curl);
  }
  const open:Angles[]=[[.052,.064,.04],[.036,.073,.046],[.068,.108,.056],[.12,.164,.084]];
  const soft:Angles[]=[[.23,.32,.18],[.31,.51,.27],[.42,.63,.32],[.54,.73,.38]];
  const fist:Angles[]=[[.79,1.06,.55],[.90,1.16,.62],[.98,1.24,.66],[1.06,1.29,.72]];
  if(action==='wave') {
    const swing=Math.sin(7.86*(t-.18));
    const turn=Math.sin(7.86*t);
    const accent=.9+.1*Math.sin(t*2.21);
    add('J_Bip_C_Spine',-.012,-.034,-.027,env);
    add('J_Bip_C_Chest',-.012,-.034,-.035,env);
    arm('R',[0,.04,-.07],[-.88,.08,-.571+.029*turn],
        [-.473,1.686+.084*turn,.145],[.562,-.165+.27*swing*accent,.117+.035*turn]);
    fingers('R',open,.58,.04);
    add('J_Bip_L_UpperArm',.041,.058,-.024,env);
    out.headYaw=.124*env;
    out.headPitch=-.028*env;
    out.headRoll=.121*env+.024*swing*trailing;
    // Recognise the viewer, laugh, then re-establish eye contact.
    const laugh=smooth((t-.57)/.24)*(1-smooth((t-1.432)/.29));
    out.smileBoost=(.294+.585*laugh)*trailing+.032*env;
    out.rootY=.0037*(1-Math.cos(t*4.24))*env;
  } else if(action==='think') {
    const pulse=Math.sin(t*2.2);
    add('J_Bip_C_Spine',.013,.022,.017,env);
    add('J_Bip_C_Chest',.014,.025,.017,env);
    arm('R',[.02,-.15,-.05],[-.137,1.119,-.049],[-.676,2.066+.01*pulse,-.086],
        [-.359,.476,.474]);
    fingers('R',[open[0],soft[2],[.65,1.02,.45],[.83,1.09,.51]],.32,.55);
    arm('L',[-.04,-.09,-.009],[.145,1.137,-.096],[1.837,1.758,-1.536],[-.86,-.41,.73]);
    fingers('L',soft,.21,.12);
    out.headYaw=-.156*trailing;
    out.headPitch=(-.031+.028*pulse)*trailing;
    out.headRoll=-.118*trailing;
    out.smileBoost=.123*env;
  } else if(action==='cheer') {
    const bounce=Math.sin(t*8.2);
    const lift=(bounce+1)/2;
    add('J_Bip_C_Spine',-.014-.022*lift,0,.032*Math.sin(t*4.1),env);
    add('J_Bip_C_Chest',-.024,0,-.015*Math.sin(t*4.1),env);
    for(const side of ['R','L'] as const){
      const pulse=Math.sin(t*8.2+(side==='R'?0:.44));
      arm(side,[.06,.01,-.1-.042*pulse],
          [-.496,.251,(side==='L'?-.175:-.294)-.087*pulse],
          [-.118,1.862+.062*pulse,-.272],[-.205,.258,-.068]);
      fingers(side,fist,.038,.96);
    }
    out.headPitch=(-.052-.024*lift)*env;
    out.headRoll=.085*Math.sin(t*4.1)*env;
    const joy=smooth((t-.66)/.21)*(1-smooth((t-1.309)/.26));
    out.smileBoost=(.366+.634*joy)*env;
    out.talkABoost=(.158+.224*lift)*trailing;
    out.rootY=.016*lift*env;
  } else if(action==='cast') {
    const swell=Math.sin(t*3.1);
    add('J_Bip_C_Spine',-.026,.116,-.027,env);
    add('J_Bip_C_Chest',-.026,.115,-.019,env);
    arm('R',[-.03,.112,-.064],[-.197,.553,-.789+.023*swell],
        [.311,.678,-.619-.026*swell],[.232,-.147,-.544]);
    fingers('R',[open[0],open[2],[.155,.193,.123],[.245,.31,.188]],.82,.24);
    arm('L',[-.08,.24,-.04],[.359,.452,-.288],[-.082,2.007,-.355],[-.62,-.29,1.065]);
    fingers('L',[open[0],open[2],[.153,.184,.09],[.287,.38,.203]],.32,.31);
    const offer=smooth((t-1.58)/.48);
    out.headYaw=(-.32+.177*offer)*env;
    out.headPitch=(-.039+.07*Math.sin(offer*Math.PI))*trailing;
    out.headRoll=(.054+.075*offer)*env;
    out.sternBoost=.315*env*(1-offer);
    out.smileBoost=.319*offer*env;
    out.rootY=.005*swell*env;
  } else if(action==='bow') {
    const hold=envelope(t,dur,.82,.88);
    add('J_Bip_C_Spine',.214,0,0,hold);
    add('J_Bip_C_Chest',.189,0,0,hold);
    add('J_Bip_C_Neck',.082,0,0,hold);
    for(const side of ['L','R'] as const){
      if(side==='R'){
        arm(side,[.03,.09,.035],[-.475,.614,-.234],[.191,.57,.354],[.073,.535,.773]);
      }else{
        arm(side,[.03,.09,.035],[-.337,.729,-.301],[.326,.527,.343],[.115,.54,.52]);
      }
      fingers(side,[open[0],open[1],open[2],open[3]],.011,side==='R'?.493:.71);
    }
    out.headPitch=.149*hold;
    out.blinkBoost=envelope(t-.28,dur-.94,.38,.48);
    out.smileBoost=.396*hold;
    out.rootY=-.013*hold;
  }
  return out;
}
