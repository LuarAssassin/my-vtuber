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
  bow:   { label: 'Y · 优雅致谢', key: 'y', duration: 3.2, loop: false },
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

  const dur = ACTION_META[action].duration;
  const env = envelope(t, dur);
  if (env <= 1e-4) return out;

  if (action === 'wave') {
    // Graceful raised right-hand wave cleanly framed beside cheek + warm smile
    const waveOsc = Math.sin(t * 9.0) * env;
    add('J_Bip_C_Spine', -0.02, -0.06, -0.03, env);
    add('J_Bip_C_Chest', -0.02, -0.05, -0.03, env);
    add('J_Bip_R_Shoulder', 0.0, 0.04, -0.10, env);
    add('J_Bip_R_UpperArm', -0.26, -0.32, -1.06, env);
    add('J_Bip_R_LowerArm', -0.10, -0.35, -1.02 + 0.24 * waveOsc, env);
    add('J_Bip_R_Hand', 0.08, -0.10, -0.12 + 0.26 * waveOsc, env);
    for (const finger of ['Index', 'Middle', 'Ring', 'Little']) {
      for (let i = 1; i <= 3; i++) {
        add(`J_Bip_R_${finger}${i}`, 0, 0, -0.16, env);
      }
    }
    add('J_Bip_L_UpperArm', 0.06, -0.08, -0.04, env);
    add('J_Bip_L_LowerArm', -0.08, 0.16, 0.10, env);
    out.headYaw = 0.06 * env;
    out.headPitch = -0.03 * env;
    out.headRoll = 0.13 * env + 0.03 * waveOsc;
    out.smileBoost = 0.92 * env;
    out.rootY = 0.006 * Math.abs(Math.sin(t * 4.5)) * env;
  } else if (action === 'think') {
    // Serene TYPE-MOON / INFP thinker: right elbow lifted forward & folded up near cheek/chin, calm head tilt!
    const pulse = Math.sin(t * 2.2) * env;
    add('J_Bip_C_Spine', 0.03, 0.06, 0.03, env);
    add('J_Bip_C_Chest', 0.03, 0.05, 0.03, env);
    add('J_Bip_R_Shoulder', 0.02, -0.14, -0.06, env);
    add('J_Bip_R_UpperArm', -0.24, -0.88, -0.66, env);
    add('J_Bip_R_LowerArm', -0.18, -0.22, -1.85 + 0.04 * pulse, env);
    add('J_Bip_R_Hand', 0.10, 0.16, -0.10, env);
    // Relaxed curled fingers near chin
    for (const finger of ['Middle', 'Ring', 'Little']) {
      for (let i = 1; i <= 3; i++) {
        add(`J_Bip_R_${finger}${i}`, 0, 0, 0.34, env);
      }
    }
    // Left arm gently tucked inward near waist
    add('J_Bip_L_UpperArm', -0.12, 0.36, 0.08, env);
    add('J_Bip_L_LowerArm', -0.12, -0.35, 0.62, env);
    out.headYaw = -0.10 * env;
    out.headPitch = 0.06 * env + 0.02 * pulse;
    out.headRoll = -0.16 * env;
    out.smileBoost = 0.12 * env;
  } else if (action === 'cheer') {
    // Joyful dual-arm bounce cheer cleanly framed beside face + radiant crescent smile!
    const bounce = Math.sin(t * 8.2);
    const bounceUp = Math.max(0, bounce);
    add('J_Bip_C_Spine', -0.04 - 0.025 * bounceUp, 0, 0.04 * Math.sin(t * 4.1), env);
    add('J_Bip_C_Chest', -0.04, 0, -0.03 * Math.sin(t * 4.1), env);
    for (const [side, s] of [['L', 1], ['R', -1]] as const) {
      add(`J_Bip_${side}_Shoulder`, 0, 0, s * (0.12 + 0.04 * bounceUp), env);
      add(`J_Bip_${side}_UpperArm`, -0.32, -s * 0.22, s * (1.16 + 0.12 * bounce), env);
      add(`J_Bip_${side}_LowerArm`, -0.12, s * 0.48, s * (0.88 - 0.10 * bounce), env);
      add(`J_Bip_${side}_Hand`, 0.06, 0, s * 0.10, env);
      // Cute relaxed fist curl for cheer!
      for (const finger of ['Index', 'Middle', 'Ring', 'Little']) {
        for (let i = 1; i <= 3; i++) {
          add(`J_Bip_${side}_${finger}${i}`, 0, 0, -s * 0.36, env);
        }
      }
    }
    out.headPitch = (-0.06 - 0.03 * bounceUp) * env;
    out.headRoll = 0.07 * Math.sin(t * 4.1) * env;
    out.smileBoost = 1.0 * env;
    out.talkABoost = 0.45 * env;
    out.rootY = 0.015 * bounceUp * env;
  } else if (action === 'cast') {
    // Cool TYPE-MOON mage arcane flourish: left hand poised over brooch, right hand raised forward-out casting
    const swell = Math.sin(t * 3.1) * env;
    add('J_Bip_C_Spine', -0.03, 0.16, -0.03, env);
    add('J_Bip_C_Chest', -0.03, 0.16, -0.02, env);
    // Right casting arm poised forward & gracefully elevated
    add('J_Bip_R_Shoulder', 0.0, 0.14, -0.08, env);
    add('J_Bip_R_UpperArm', -0.58, 0.82, -0.78 + 0.06 * swell, env);
    add('J_Bip_R_LowerArm', -0.06, -0.42, -0.36 - 0.05 * swell, env);
    add('J_Bip_R_Hand', -0.22, -0.18, -0.24, env);
    for (const finger of ['Index', 'Middle', 'Ring', 'Little']) {
      for (let i = 1; i <= 3; i++) {
        add(`J_Bip_R_${finger}${i}`, 0, 0, -0.15, env);
      }
    }
    // Left arm poised neatly over chest/brooch
    add('J_Bip_L_Shoulder', 0, -0.10, 0.04, env);
    add('J_Bip_L_UpperArm', -0.36, -0.58, 0.32, env);
    add('J_Bip_L_LowerArm', -0.10, 1.48, 0.46, env);
    add('J_Bip_L_Hand', 0.10, 0.18, -0.12, env);
    out.headYaw = -0.22 * env;
    out.headPitch = -0.04 * env;
    out.headRoll = 0.07 * env;
    out.sternBoost = 0.72 * env;
    out.rootY = 0.006 * Math.sin(t * 2.2) * env;
  } else if (action === 'bow') {
    // Graceful VTuber debut / stream-ending bow with soft closed eyes & gentle smile
    const holdEnv = envelope(t, dur, 0.72, 0.80);
    add('J_Bip_C_Spine', 0.24, 0, 0, holdEnv);
    add('J_Bip_C_Chest', 0.22, 0, 0, holdEnv);
    add('J_Bip_C_Neck', 0.10, 0, 0, holdEnv);
    for (const [side, s] of [['L', 1], ['R', -1]] as const) {
      add(`J_Bip_${side}_Shoulder`, 0.08, -s * 0.08, -s * 0.04, holdEnv);
      add(`J_Bip_${side}_UpperArm`, -0.24, s * 0.34, -s * 0.08, holdEnv);
      add(`J_Bip_${side}_LowerArm`, -0.10, -s * 0.65, s * 0.14, holdEnv);
    }
    out.headPitch = 0.16 * holdEnv;
    out.blinkBoost = 0.95 * holdEnv;
    out.smileBoost = 0.48 * holdEnv;
    out.rootY = -0.014 * holdEnv;
  }

  return out;
}
