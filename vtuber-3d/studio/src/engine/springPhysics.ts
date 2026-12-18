import * as THREE from 'three';

interface SpringChain {
  bone: THREE.Object3D;
  restQuat: THREE.Quaternion;
  stiffness: number;
  damping: number;
  inertiaScale: number;
  breezeScale: number;
  breezePhase: number;
  angleX: number;
  angleZ: number;
  velX: number;
  velZ: number;
  maxAngle: number;
}

const SPRING_PARAMS: Record<string, { stiff: number; damp: number; inertia: number; breeze: number; maxDeg: number }> = {
  spring_ahoge:       { stiff: 58, damp: 6.2, inertia: 1.55, breeze: 0.055, maxDeg: 22 },
  spring_bangs:       { stiff: 68, damp: 8.5, inertia: 0.55, breeze: 0.015, maxDeg: 8 },
  spring_sideHairL:   { stiff: 36, damp: 6.4, inertia: 0.95, breeze: 0.025, maxDeg: 14 },
  spring_sideHairR:   { stiff: 36, damp: 6.4, inertia: 0.95, breeze: 0.025, maxDeg: 14 },
  spring_ribbonL:     { stiff: 46, damp: 6.8, inertia: 1.15, breeze: 0.035, maxDeg: 16 },
  spring_ribbonR:     { stiff: 46, damp: 6.8, inertia: 1.15, breeze: 0.035, maxDeg: 16 },
  spring_backHairC:   { stiff: 26, damp: 5.8, inertia: 1.05, breeze: 0.028, maxDeg: 14 },
  spring_backHairL:   { stiff: 28, damp: 6.0, inertia: 1.10, breeze: 0.030, maxDeg: 15 },
  spring_backHairR:   { stiff: 28, damp: 6.0, inertia: 1.10, breeze: 0.030, maxDeg: 15 },
  spring_neckerchief: { stiff: 44, damp: 7.4, inertia: 0.75, breeze: 0.020, maxDeg: 10 },
};

export class SpringBoneSystem {
  private chains: SpringChain[] = [];
  private prevHeadYaw = 0;
  private prevHeadPitch = 0;
  private prevHeadRoll = 0;
  private time = 0;

  registerFromRoot(root: THREE.Object3D): void {
    this.chains = [];
    let idx = 0;
    root.traverse((obj) => {
      const cfg = SPRING_PARAMS[obj.name];
      if (!cfg) return;
      this.chains.push({
        bone: obj,
        restQuat: obj.quaternion.clone(),
        stiffness: cfg.stiff,
        damping: cfg.damp,
        inertiaScale: cfg.inertia,
        breezeScale: cfg.breeze,
        breezePhase: idx * 1.13,
        angleX: 0,
        angleZ: 0,
        velX: 0,
        velZ: 0,
        maxAngle: THREE.MathUtils.degToRad(cfg.maxDeg),
      });
      idx++;
    });
  }

  update(dt: number, headYaw: number, headPitch: number, headRoll: number): void {
    const safeDt = Math.min(Math.max(dt, 0.001), 0.033);
    this.time += safeDt;

    const dYaw = (headYaw - this.prevHeadYaw) / safeDt;
    const dPitch = (headPitch - this.prevHeadPitch) / safeDt;
    const dRoll = (headRoll - this.prevHeadRoll) / safeDt;

    this.prevHeadYaw = headYaw;
    this.prevHeadPitch = headPitch;
    this.prevHeadRoll = headRoll;

    const deltaEuler = new THREE.Euler(0, 0, 0, 'XYZ');
    const deltaQuat = new THREE.Quaternion();

    for (const c of this.chains) {
      // Target sway from gravity + head inertia + gentle idle breeze
      const breezeZ = Math.sin(this.time * 1.65 + c.breezePhase) * c.breezeScale;
      const breezeX = Math.cos(this.time * 1.25 + c.breezePhase * 0.7) * c.breezeScale * 0.65;

      const targetZ = (-headRoll * 0.45 - dYaw * 0.025 * c.inertiaScale - dRoll * 0.03 * c.inertiaScale) + breezeZ;
      const targetX = (-headPitch * 0.35 - dPitch * 0.025 * c.inertiaScale) + breezeX;

      const accX = (targetX - c.angleX) * c.stiffness - c.velX * c.damping;
      const accZ = (targetZ - c.angleZ) * c.stiffness - c.velZ * c.damping;

      c.velX += accX * safeDt;
      c.velZ += accZ * safeDt;
      c.angleX = THREE.MathUtils.clamp(c.angleX + c.velX * safeDt, -c.maxAngle, c.maxAngle);
      c.angleZ = THREE.MathUtils.clamp(c.angleZ + c.velZ * safeDt, -c.maxAngle, c.maxAngle);

      deltaEuler.set(c.angleX, 0, c.angleZ);
      deltaQuat.setFromEuler(deltaEuler);
      c.bone.quaternion.copy(c.restQuat).multiply(deltaQuat);
    }
  }

  get chainCount(): number {
    return this.chains.length;
  }
}
