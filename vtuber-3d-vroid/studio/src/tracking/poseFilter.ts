import type { TrackingPose } from '../engine/avatarController';

type Basis = Pick<TrackingPose, 'headYaw' | 'headPitch' | 'headRoll' | 'eyeX' | 'eyeY'> & {
  jaw: number; width: number; round: number;
};
type Observation = Basis & Pick<TrackingPose, 'blinkL' | 'blinkR' | 'browUp' | 'browAngry' | 'smile'> & {
  mouthClose: number;
};
type State = {
  pose: TrackingPose;
  center: Basis;
  samples: { at: number; face: Observation }[];
  updatedAt: number;
  seenAt: number;
};

const limit = (v: number, max = 1) => Math.min(max, Math.max(0, v));
const smooth = (v: number, lo: number, hi: number) => {
  const t = limit((v - lo) / (hi - lo));
  return t * t * (3 - 2 * t);
};
const quiet = (x: number, dead: number) => Math.sign(x) * Math.max(0, Math.abs(x) - dead);
const approach = (from: number, to: number, dtMs: number, tauMs: number) =>
  to + (from - to) * Math.exp(-dtMs / tauMs);

function restPose(): TrackingPose {
  return {
    headYaw: 0, headPitch: 0, headRoll: 0, eyeX: 0, eyeY: 0, blinkL: 0, blinkR: 0,
    smile: 0, browUp: 0, browAngry: 0, aa: 0, ih: 0, ou: 0, ee: 0, oh: 0,
  };
}

export function newPoseState(): State {
  return {
    pose: restPose(),
    center: { headYaw: 0, headPitch: 0, headRoll: 0, eyeX: 0, eyeY: 0, jaw: 0.025, width: 0, round: 0 },
    samples: [], updatedAt: -Infinity, seenAt: -Infinity,
  };
}

/** MediaPipe returns a column-major facial transform and viewer-relative eyes. */
export function readFace(
  categories?: ReadonlyArray<{ categoryName: string; score: number }>,
  matrix?: ArrayLike<number>,
): Observation | null {
  if (!categories?.length || !matrix || matrix.length < 16 ||
      ![1, 5, 8, 9, 10].every(i => Number.isFinite(matrix[i]))) return null;
  const scores = new Map(categories.map(c => [c.categoryName, c.score]));
  const bs = (key: string) => limit(scores.get(key) || 0);
  return {
    headYaw: Math.atan2(matrix[8], matrix[10]) * .9,
    headPitch: Math.asin(Math.max(-1, Math.min(1, matrix[9]))) * .85,
    headRoll: -Math.atan2(matrix[1], matrix[5]) * .85,
    eyeX: .4 * (bs('eyeLookOutLeft') - bs('eyeLookInLeft') + bs('eyeLookInRight') - bs('eyeLookOutRight')),
    eyeY: .4 * (bs('eyeLookUpLeft') - bs('eyeLookDownLeft') + bs('eyeLookUpRight') - bs('eyeLookDownRight')),
    blinkL: bs('eyeBlinkRight'), blinkR: bs('eyeBlinkLeft'),
    smile: .5 * (bs('mouthSmileLeft') + bs('mouthSmileRight')),
    browUp: limit(bs('browInnerUp') * 1.2),
    browAngry: .5 * (bs('browDownLeft') + bs('browDownRight')),
    jaw: bs('jawOpen'), mouthClose: bs('mouthClose'),
    width: Math.max(bs('mouthStretchLeft'), bs('mouthStretchRight')),
    round: Math.max(bs('mouthPucker'), bs('mouthFunnel') * .78),
  };
}

const windowMs = 450;
const holdMs = 115;
const relaxed = (face: Observation) =>
  Math.max(face.blinkL, face.blinkR) < .28 && face.jaw < .28 &&
  face.width < .38 && face.round < .38 && face.smile < .42;

export function calibratePose(state: State, now: number): State | null {
  const recent = state.samples.filter(s => now - s.at <= windowMs);
  if (recent.length < 3 || now - state.seenAt > holdMs || state.updatedAt !== state.seenAt ||
      recent[recent.length - 1].at !== state.seenAt) return null;
  const center = { ...state.center };
  for (const key of Object.keys(center) as (keyof Basis)[]) {
    center[key] = recent.reduce((sum, s) => sum + s.face[key], 0) / recent.length;
  }
  return { ...state, center, pose: restPose() };
}

export function stepPose(state: State, face: Observation | null, now: number): State {
  if (now <= state.updatedAt) return state;
  const prev = state.pose;
  if (!face) {
    const age = now - state.seenAt;
    if (age <= holdMs) return { ...state, updatedAt: now };
    const pose = restPose();
    if (age < 750) {
      const dt = Math.min(age - holdMs, now - state.updatedAt);
      for (const key of Object.keys(pose) as (keyof TrackingPose)[]) {
        pose[key] = approach(prev[key], 0, dt, 115);
      }
    }
    return { ...state, pose, samples: [], updatedAt: now };
  }
  const samples = state.samples.filter(s => now - s.at <= windowMs);
  if (relaxed(face)) samples.push({ at: now, face });
  const dt = Math.min(100, now - state.updatedAt);
  const c = state.center;
  const head = (axis: 'headYaw' | 'headPitch' | 'headRoll') => {
    const target = quiet(face[axis] - c[axis], .005);
    const speed = smooth(Math.abs(target - prev[axis]), .01, .18);
    return approach(prev[axis], target, dt, 75 - speed * 50);
  };
  const gaze = (axis: 'eyeX' | 'eyeY') => Math.max(face.blinkL, face.blinkR) > .32
    ? prev[axis]
    : approach(prev[axis], quiet(face[axis] - c[axis], .024), dt,
        48 - 29 * smooth(Math.abs(face[axis]-c[axis]-prev[axis]),.028,.18));
  // Do not smooth away a one-frame blink. Ease only the reopening.
  const lid = (prior: number, score: number) => {
    const target = smooth(score, .13, .69);
    return target >= prior ? target : approach(prior, target, dt, 26);
  };
  // A closed smile or pursed lips can be wide or round without speaking.
  const jaw = face.jaw - c.jaw;
  const gate = smooth(jaw, .015, .095) * (1 - smooth(face.mouthClose, .12, .72));
  const open = limit(jaw * 1.85);
  const wide = limit((face.width - c.width) * 1.6 + face.smile * .45);
  const round = limit((face.round - c.round) * 1.62);
  const vowel = (prior: number, target: number) =>
    approach(prior, gate * target, dt, gate === 0 ? 21 : 33);
  const pose = {
    headYaw: head('headYaw'), headPitch: head('headPitch'), headRoll: head('headRoll'),
    eyeX: gaze('eyeX'), eyeY: gaze('eyeY'),
    blinkL: lid(prev.blinkL, face.blinkL), blinkR: lid(prev.blinkR, face.blinkR),
    smile: approach(prev.smile, face.smile, dt, 62),
    browUp: approach(prev.browUp, face.browUp, dt, 55),
    browAngry: approach(prev.browAngry, face.browAngry, dt, 55),
    aa: vowel(prev.aa, open * (1 - wide) * (1 - round)),
    ih: vowel(prev.ih, wide * (1 - open) * (1 - round) * .67),
    ee: vowel(prev.ee, wide * open * (1 - round)),
    oh: vowel(prev.oh, open * round),
    ou: vowel(prev.ou, round * (1 - open) * .83),
  };
  return { pose, samples, center: c, updatedAt: now, seenAt: now };
}
