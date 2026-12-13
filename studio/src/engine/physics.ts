/**
 * Coupled Multi-Segment Spring-Pendulum Physics Engine (Live2D Physics3 inspired)
 * Drives silky secondary motion for ahoge, bangs, side locks, braids, ribbons,
 * long cascading back hair, sailor neckerchief, skirt, and subtle iris bounce.
 */
import { clamp } from './math';
import type { Live2DParams } from './types';

interface PendulumChain {
  // Two coupled segments: [upperAngle, lowerAngle]
  a1: number;
  v1: number;
  a2: number;
  v2: number;
  stiffness1: number;
  damping1: number;
  stiffness2: number;
  damping2: number;
  inputScale: number;
  gravityCoupling: number;
  maxAngle: number;
}

export interface PhysicsState {
  ahoge: [number, number];
  bangs: [number, number];
  hairSideL: [number, number];
  hairSideR: [number, number];
  backHairL: [number, number];
  backHairR: [number, number];
  backHairCenter: [number, number];
  ribbonL: [number, number];
  ribbonR: [number, number];
  neckerchief: [number, number];
  skirt: [number, number];
  eyeBounce: number;
}

function makeChain(
  stiffness1: number,
  damping1: number,
  stiffness2: number,
  damping2: number,
  inputScale: number,
  gravityCoupling: number,
  maxAngle: number
): PendulumChain {
  return {
    a1: 0,
    v1: 0,
    a2: 0,
    v2: 0,
    stiffness1,
    damping1,
    stiffness2,
    damping2,
    inputScale,
    gravityCoupling,
    maxAngle,
  };
}

export class PhysicsSystem {
  private chains: Record<string, PendulumChain>;
  private prevHeadYaw = 0;
  private prevHeadPitch = 0;
  private prevHeadRoll = 0;
  private prevBodyX = 0;
  private prevEyeOpen = 1;
  private eyeBouncePos = 0;
  private eyeBounceVel = 0;
  private time = 0;

  constructor() {
    this.chains = {
      ahoge: makeChain(145, 7.5, 190, 9.0, 2.2, 0.35, 0.65),
      bangs: makeChain(120, 10.5, 150, 12.0, 0.85, 0.45, 0.28),
      hairSideL: makeChain(72, 6.2, 92, 7.0, 1.35, 0.72, 0.48),
      hairSideR: makeChain(72, 6.2, 92, 7.0, 1.35, 0.72, 0.48),
      backHairL: makeChain(52, 5.4, 68, 6.0, 1.45, 0.85, 0.52),
      backHairR: makeChain(52, 5.4, 68, 6.0, 1.45, 0.85, 0.52),
      backHairCenter: makeChain(48, 6.0, 62, 6.5, 1.0, 0.65, 0.32),
      ribbonL: makeChain(95, 6.8, 125, 7.5, 1.6, 0.55, 0.55),
      ribbonR: makeChain(95, 6.8, 125, 7.5, 1.6, 0.55, 0.55),
      neckerchief: makeChain(82, 7.0, 105, 8.0, 1.2, 0.65, 0.38),
      skirt: makeChain(64, 7.2, 80, 7.8, 0.9, 0.5, 0.22),
    };
  }

  private stepChain(c: PendulumChain, accel: number, gravityTarget: number, dt: number): [number, number] {
    // Substep twice for rock-solid numerical stability at any frame rate
    const subDt = Math.min(dt, 0.05) * 0.5;
    for (let s = 0; s < 2; s++) {
      const target1 = gravityTarget * c.gravityCoupling;
      const f1 = (target1 - c.a1) * c.stiffness1 - c.v1 * c.damping1 - accel * c.inputScale;
      c.v1 += f1 * subDt;
      c.a1 = clamp(c.a1 + c.v1 * subDt, -c.maxAngle, c.maxAngle);

      const target2 = c.a1 * 1.15;
      const f2 = (target2 - c.a2) * c.stiffness2 - c.v2 * c.damping2 - f1 * 0.045;
      c.v2 += f2 * subDt;
      c.a2 = clamp(c.a2 + c.v2 * subDt, -c.maxAngle * 1.35, c.maxAngle * 1.35);
    }
    return [c.a1, c.a2];
  }

  update(params: Live2DParams, dt: number): PhysicsState {
    const safeDt = clamp(dt, 0.001, 0.05);
    this.time += safeDt;

    const headYawVel = (params.headYaw - this.prevHeadYaw) / safeDt;
    const headPitchVel = (params.headPitch - this.prevHeadPitch) / safeDt;
    const headRollVel = (params.headRoll - this.prevHeadRoll) / safeDt;
    const bodyXVel = (params.bodyAngleX - this.prevBodyX) / safeDt;

    this.prevHeadYaw = params.headYaw;
    this.prevHeadPitch = params.headPitch;
    this.prevHeadRoll = params.headRoll;
    this.prevBodyX = params.bodyAngleX;

    // Subtle organic ambient breeze so hair never feels frozen like plastic
    const breeze = Math.sin(this.time * 1.15) * 0.028 + Math.sin(this.time * 2.3 + 1.1) * 0.012;
    const headGravity = -params.headRoll * 0.55 - params.bodyAngleZ * 0.25 + breeze;
    const headLateralAccel = headYawVel * 0.55 + headRollVel * 0.8 + bodyXVel * 0.45;
    const ahogeAccel = headLateralAccel + headPitchVel * 0.95;

    // Subtle iris elasticity when eyes pop open after blink
    const eyeAvg = 0.5 * (params.eyeLOpen + params.eyeROpen);
    const eyeVel = (eyeAvg - this.prevEyeOpen) / safeDt;
    this.prevEyeOpen = eyeAvg;
    const eyeForce = -this.eyeBouncePos * 260 - this.eyeBounceVel * 16 + eyeVel * 0.35;
    this.eyeBounceVel += eyeForce * safeDt;
    this.eyeBouncePos = clamp(this.eyeBouncePos + this.eyeBounceVel * safeDt, -0.15, 0.15);

    return {
      ahoge: this.stepChain(this.chains.ahoge, ahogeAccel, headGravity + Math.sin(this.time * 2.1) * 0.04, safeDt),
      bangs: this.stepChain(this.chains.bangs, headLateralAccel * 0.65, headGravity * 0.6, safeDt),
      hairSideL: this.stepChain(this.chains.hairSideL, headLateralAccel + 0.08 * Math.sin(this.time * 1.4), headGravity, safeDt),
      hairSideR: this.stepChain(this.chains.hairSideR, headLateralAccel - 0.08 * Math.sin(this.time * 1.4 + 0.7), headGravity, safeDt),
      backHairL: this.stepChain(this.chains.backHairL, headLateralAccel * 0.85 + bodyXVel * 0.6, headGravity * 1.05, safeDt),
      backHairR: this.stepChain(this.chains.backHairR, headLateralAccel * 0.85 + bodyXVel * 0.6, headGravity * 1.05, safeDt),
      backHairCenter: this.stepChain(this.chains.backHairCenter, headLateralAccel * 0.5 + bodyXVel * 0.5, headGravity * 0.7, safeDt),
      ribbonL: this.stepChain(this.chains.ribbonL, headLateralAccel * 1.15, headGravity * 0.9 + Math.sin(this.time * 1.9) * 0.03, safeDt),
      ribbonR: this.stepChain(this.chains.ribbonR, headLateralAccel * 1.15, headGravity * 0.9 - Math.sin(this.time * 1.9) * 0.03, safeDt),
      neckerchief: this.stepChain(this.chains.neckerchief, bodyXVel * 1.2 + headYawVel * 0.2, -params.bodyAngleZ * 0.6 + breeze * 0.6, safeDt),
      skirt: this.stepChain(this.chains.skirt, bodyXVel * 0.8, -params.bodyAngleZ * 0.35 + breeze * 0.4, safeDt),
      eyeBounce: this.eyeBouncePos,
    };
  }
}
