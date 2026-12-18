import * as THREE from 'three';
import { createAnimeCelMaterial, createInvertedOutlineMesh } from './celShader';

export type ExpressionName =
  | 'neutral'
  | 'happy'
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

export class AvatarController {
  readonly root: THREE.Object3D;
  readonly boneCount: number;

  private bones = new Map<string, { obj: THREE.Object3D; restQuat: THREE.Quaternion; restWorldQuat: THREE.Quaternion }>();
  private morphMeshes: THREE.Mesh[] = [];
  private outlineObjects: THREE.Object3D[] = [];

  private bodyMesh: THREE.Mesh | null = null;
  private matIvory!: THREE.Material;
  private matNavy!: THREE.Material;
  private currentOutfit: OutfitName = 'ivory';

  private expression: ExpressionName = 'neutral';
  private trackingEnabled = false;
  private livePose: TrackingPose = { ...DEFAULT_POSE };
  private smoothPose: TrackingPose = { ...DEFAULT_POSE };
  private lipSyncWeights = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
  private manualPoseOverride: Partial<TrackingPose> | null = null;

  private irisMaps = new Set<THREE.Texture>();
  private elapsed = 0;
  private nextBlinkAt = 2.6;
  private blinkAnim = 0;

  constructor(gltfScene: THREE.Object3D, texIvory: THREE.Texture, texNavy: THREE.Texture) {
    this.root = gltfScene;

    const toAddOutlines: Array<{ parent: THREE.Object3D; outline: THREE.Object3D }> = [];
    let bodyStdMat: THREE.MeshStandardMaterial | null = null;
    let boneTotal = 0;

    this.root.updateMatrixWorld(true);
    this.root.traverse((obj) => {
      if ((obj as THREE.Bone).isBone || obj.name.startsWith('J_Bip_') || obj.name.startsWith('J_Adj_')) {
        boneTotal++;
        const rwq = new THREE.Quaternion();
        obj.getWorldQuaternion(rwq);
        this.bones.set(obj.name, {
          obj,
          restQuat: obj.quaternion.clone(),
          restWorldQuat: rwq,
        });
      }

      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        mesh.frustumCulled = false;

        if (mesh.morphTargetDictionary && mesh.morphTargetInfluences) {
          this.morphMeshes.push(mesh);
        }

        const upgradeOne = (orig: THREE.Material): THREE.Material => {
          const std = orig as THREE.MeshStandardMaterial;
          const mName = std.name || mesh.name;
          if (mName === 'Mat_Iris' && std.map) this.irisMaps.add(std.map);
          if (mName === 'Mat_TripoAnimeBody' && !bodyStdMat) {
            bodyStdMat = std;
          }
          return createAnimeCelMaterial(std, mName);
        };

        if (Array.isArray(mesh.material)) {
          mesh.material = mesh.material.map(upgradeOne);
        } else if (mesh.material) {
          const origName = (mesh.material as THREE.Material).name || mesh.name;
          mesh.material = upgradeOne(mesh.material);
          if (origName === 'Mat_TripoAnimeBody') {
            this.bodyMesh = mesh;
          }
          const outline = createInvertedOutlineMesh(mesh, origName);
          if (outline && mesh.parent) {
            toAddOutlines.push({ parent: mesh.parent, outline });
          }
        }
      }
    });

    for (const { parent, outline } of toAddOutlines) {
      parent.add(outline);
      this.outlineObjects.push(outline);
    }

    this.boneCount = boneTotal;

    const dummyStd = bodyStdMat ?? new THREE.MeshStandardMaterial({ color: 0xffffff });
    this.matIvory = createAnimeCelMaterial(dummyStd, 'Mat_TripoAnimeBody', texIvory);
    this.matNavy = createAnimeCelMaterial(dummyStd, 'Mat_TripoAnimeBody', texNavy);

    this.setOutfit('ivory');
  }

  setOutfit(outfit: OutfitName): void {
    this.currentOutfit = outfit;
    if (this.bodyMesh) {
      this.bodyMesh.material = outfit === 'navy' ? this.matNavy : this.matIvory;
    }
  }

  getOutfit(): OutfitName {
    return this.currentOutfit;
  }

  setOutlinesVisible(visible: boolean): void {
    for (const o of this.outlineObjects) {
      o.visible = visible;
    }
  }

  setExpression(expr: ExpressionName): void {
    this.expression = expr;
  }

  getExpression(): ExpressionName {
    return this.expression;
  }

  setTrackingEnabled(enabled: boolean): void {
    this.trackingEnabled = enabled;
  }

  setTrackingPose(pose: Partial<TrackingPose>): void {
    Object.assign(this.livePose, pose);
  }

  setLipSync(weights: { aa: number; ih: number; ou: number; ee: number; oh: number }): void {
    this.lipSyncWeights = weights;
  }

  setManualPoseOverride(pose: Partial<TrackingPose> | null): void {
    this.manualPoseOverride = pose;
  }

  private setMorph(targetName: string, value: number): void {
    const v = THREE.MathUtils.clamp(value, 0, 1);
    for (const mesh of this.morphMeshes) {
      const dict = mesh.morphTargetDictionary;
      const infl = mesh.morphTargetInfluences;
      if (dict && infl && targetName in dict) {
        infl[dict[targetName]] = v;
      }
    }
  }

  private applyBoneRot(name: string, rx: number, ry: number, rz: number): void {
    const b = this.bones.get(name);
    if (!b) return;
    // Apply world-aligned (character-space) Pitch(X), Yaw(Y), Roll(Z) regardless of UniRig bone rest tilt!
    const dqWorld = new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz, 'YXZ'));
    const invW = b.restWorldQuat.clone().invert();
    const dqLocal = invW.multiply(dqWorld).multiply(b.restWorldQuat);
    b.obj.quaternion.copy(b.restQuat).multiply(dqLocal);
  }

  update(dt: number): void {
    const safeDt = Math.min(Math.max(dt, 0.001), 0.05);
    this.elapsed += safeDt;

    const target: TrackingPose = { ...DEFAULT_POSE };

    if (!this.manualPoseOverride && !this.trackingEnabled) {
      target.headYaw = Math.sin(this.elapsed * 0.55) * 0.055;
      target.headPitch = Math.sin(this.elapsed * 0.85) * 0.028;
      target.headRoll = Math.sin(this.elapsed * 0.42 + 0.7) * 0.03;

      // Short refixations between longer camera-facing holds.
      const glance = Math.sin(this.elapsed * 1.13 + .4);
      target.eyeX = -.85 * target.headYaw + .19 * THREE.MathUtils.smoothstep(glance, .79, .97);
      target.eyeY = .06 * Math.sin(this.elapsed * .87) + .32 * target.headPitch;
      target.browUp = .045 + .045 * Math.sin(this.elapsed * 1.19);
      if (this.elapsed >= this.nextBlinkAt) {
        this.blinkAnim += safeDt * 12.0;
        if (this.blinkAnim >= Math.PI) {
          this.blinkAnim = 0;
          this.nextBlinkAt = this.elapsed + 2.8 + Math.random() * 2.8;
        }
      }
      const autoBlink = Math.sin(this.blinkAnim);
      target.blinkL = Math.min(1, autoBlink * 1.6);
      target.blinkR = Math.min(1, autoBlink * 1.6);
    }

    if (this.trackingEnabled) {
      Object.assign(target, this.livePose);
    }

    switch (this.expression) {
      case 'happy':
        target.smile = 1.0;
        target.aa = Math.max(target.aa, 0.38);
        target.blinkL = 0;
        target.blinkR = 0;
        break;
      case 'surprised':
        target.browUp = .7;
        target.oh = Math.max(target.oh, 0.95);
        target.headPitch = -0.05;
        target.blinkL = 0;
        target.blinkR = 0;
        break;
      case 'stern':
        target.browAngry = .8;
        target.headPitch = 0.05;
        break;
      case 'blink':
        target.blinkL = 1.0;
        target.blinkR = 1.0;
        break;
      case 'winkL':
        target.blinkL = 1.0;
        target.blinkR = 0.0;
        target.smile = 0.3;
        break;
      case 'talkA':
        target.aa = 1.0;
        break;
      case 'talkO':
        target.oh = 1.0;
        break;
      case 'neutral':
      default:
        break;
    }

    target.aa = Math.max(target.aa, this.lipSyncWeights.aa);
    target.ih = Math.max(target.ih, this.lipSyncWeights.ih);
    target.ou = Math.max(target.ou, this.lipSyncWeights.ou);
    target.ee = Math.max(target.ee, this.lipSyncWeights.ee);
    target.oh = Math.max(target.oh, this.lipSyncWeights.oh);

    if (this.manualPoseOverride) {
      Object.assign(target, this.manualPoseOverride);
      Object.assign(this.smoothPose, target);
    } else {
      const k = 1 - Math.exp(-14 * safeDt);
      for (const key of Object.keys(target) as (keyof TrackingPose)[]) {
        this.smoothPose[key] = THREE.MathUtils.lerp(this.smoothPose[key], target[key], key.startsWith('blink') ? 1 - Math.exp(-46 * safeDt) : k);
      }
    }

    const p = this.smoothPose;
    // Both UV islands use the same camera-space orientation. Only the painted
    // gaze moves, so a blink cannot distort the iris or displace the eyeball.
    for (const map of this.irisMaps) {
      map.offset.set(-.082 * THREE.MathUtils.clamp(p.eyeX, -1, 1),
                      .072 * THREE.MathUtils.clamp(p.eyeY, -1, 1));
    }

    // 1) Natural 55-Bone VRM Humanoid Driving (Spine -> Chest -> UpperChest -> Neck -> Head + Gentle Breathing)
    const breath = this.manualPoseOverride ? 0 : .008 * Math.sin(this.elapsed * 1.49) + .002 * Math.sin(this.elapsed * 2.73);
    const sway = this.manualPoseOverride ? 0 : .009 * Math.sin(this.elapsed * .63);
    this.applyBoneRot('J_Bip_C_Hips', 0, -.014, .009 + sway);
    this.applyBoneRot('J_Bip_C_Spine', breath, p.headYaw * 0.12, p.headRoll * 0.08 - .011 - sway * .65);
    this.applyBoneRot('J_Bip_C_Chest', breath * 0.8, p.headYaw * 0.16, p.headRoll * 0.10);
    this.applyBoneRot('J_Bip_C_UpperChest', breath * 0.5, p.headYaw * 0.14, p.headRoll * 0.08);
    this.applyBoneRot('J_Bip_C_Neck', p.headPitch * 0.35, p.headYaw * 0.30, p.headRoll * 0.28);
    this.applyBoneRot('J_Bip_C_Head', p.headPitch * 0.65, p.headYaw * 0.65, p.headRoll * 0.65);

    // Rest rotations stay untouched in the exported rig.
    for (const side of ['L', 'R'] as const) {
      const sign = side === 'L' ? 1 : -1;
      const bone = 'J_Bip_' + side + '_';
      this.applyBoneRot(bone + 'Shoulder', 0, 0, -sign * (.038 - breath));
      this.applyBoneRot(bone + 'UpperArm', .056, .025 * sign, -sign * (.080 + breath + sign * .012));
      this.applyBoneRot(bone + 'LowerArm', -.225 + sign * .032 + breath, 0, sign * .036);
      this.applyBoneRot(bone + 'Hand', -.045, sign * .075, -sign * .132);
      for (const [digit, finger] of ['Index', 'Middle', 'Ring', 'Little'].entries()) {
        const curl = .105 + .034 * digit;
        this.applyBoneRot(bone + finger + '1', .025 * (1.5 - digit), 0, -sign * curl);
        this.applyBoneRot(bone + finger + '2', 0, 0, -sign * curl * 1.34);
        this.applyBoneRot(bone + finger + '3', 0, 0, -sign * curl * .64);
      }
      this.applyBoneRot(bone + 'Thumb1', .08, sign * .105, -sign * .07);
    }

    // Reset ALL morph targets cleanly every frame so no residual glTF default weights ever stack!
    for (const mesh of this.morphMeshes) {
      const infl = mesh.morphTargetInfluences;
      if (infl) {
        for (let i = 0; i < infl.length; i++) infl[i] = 0;
      }
    }

    // Closed and open surfaces share contours, so intermediate poses are valid.
    const smile = THREE.MathUtils.smoothstep(p.smile, 0.32, 0.9);
    this.setMorph('browUp', p.browUp);
    this.setMorph('browAngry', p.browAngry);
    for (const side of ['L', 'R'] as const) {
      const closure = (1 - smile) * (side === 'L' ? p.blinkL : p.blinkR);
      this.setMorph('happy_' + side, smile);
      this.setMorph('blink_' + side, closure);
      this.setMorph('arc_blink_' + side, 4 * closure * (1 - closure));
      this.setMorph('arc_happy_' + side, 4 * smile * (1 - smile));
    }
    const keys = ['aa', 'ih', 'ou', 'ee', 'oh'] as const;
    const total = keys.reduce((sum, key) => sum + Math.max(0, p[key]), 0);
    this.setMorph('happy', smile * Math.max(0, 1 - total));
    for (const key of keys) this.setMorph(key, p[key] / Math.max(1, total));
  }
}
