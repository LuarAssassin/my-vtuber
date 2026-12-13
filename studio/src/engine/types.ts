export type OutfitId = 'ivory' | 'navy';
export type MouthVowel = 'closed' | 'smile' | 'a' | 'i' | 'u' | 'e' | 'o';
export type BackdropMode = 'studio3d_loop' | 'studio3d_still' | 'transparent' | 'dark' | 'green';
export type AspectPreset = '16:9' | '9:16' | '1:1';

export interface LayerMeta {
  id: string;
  file: string;
  x: number;
  y: number;
  w: number;
  h: number;
  fullCanvas: [number, number];
  outfit: 'shared' | OutfitId;
  role: string;
  pivot: [number, number];
  zOrder: number;
}

export interface RigManifest {
  characterName: string;
  canvas: { width: number; height: number };
  outfits: OutfitId[];
  defaultOutfit: OutfitId;
  pivots: {
    body: [number, number];
    neck: [number, number];
    head: [number, number];
    eyeL: [number, number];
    eyeR: [number, number];
    mouth: [number, number];
  };
  layers: LayerMeta[];
}

export interface Live2DParams {
  // Head & Body Angles (-1..1 normalized, roughly +-28 deg yaw, +-20 deg pitch, +-18 deg roll)
  headYaw: number;
  headPitch: number;
  headRoll: number;
  bodyAngleX: number;
  bodyAngleZ: number;
  breath: number; // 0..1

  // Eyes
  eyeLOpen: number; // 0 (closed) .. 1 (open) .. 1.15 (wide)
  eyeROpen: number;
  eyeSmile: number; // 0..1 (switches closed state to smiling arc)
  eyeBallX: number; // -1..1
  eyeBallY: number; // -1..1

  // Eyebrows
  browLY: number; // -1..1
  browRY: number;
  browAngle: number; // -1 (angry/serious) .. 0 .. 1 (worried/gentle)

  // Mouth
  mouthOpen: number; // 0..1
  mouthForm: number; // -1 (sad/o) .. 0 .. 1 (happy smile)
  mouthVowel: MouthVowel;

  // Expression overlays (0..1 opacity)
  fxBlush: number;
  fxSparkle: number;
  fxDizzy: number;
  fxSweat: number;
  fxAnger: number;
  fxGloom: number;
}

export interface ExpressionPreset {
  id: string;
  key: string;
  label: string;
  overrides: Partial<Live2DParams>;
}

export function createDefaultParams(): Live2DParams {
  return {
    headYaw: 0,
    headPitch: 0,
    headRoll: 0,
    bodyAngleX: 0,
    bodyAngleZ: 0,
    breath: 0.5,
    eyeLOpen: 1,
    eyeROpen: 1,
    eyeSmile: 0,
    eyeBallX: 0,
    eyeBallY: 0,
    browLY: 0,
    browRY: 0,
    browAngle: 0,
    mouthOpen: 0,
    mouthForm: 0,
    mouthVowel: 'closed',
    fxBlush: 0,
    fxSparkle: 0,
    fxDizzy: 0,
    fxSweat: 0,
    fxAnger: 0,
    fxGloom: 0,
  };
}

export const EXPRESSION_PRESETS: ExpressionPreset[] = [
  {
    id: 'neutral',
    key: '1',
    label: '凛冽常态',
    overrides: {
      eyeSmile: 0,
      browLY: 0,
      browRY: 0,
      browAngle: 0,
      mouthForm: 0,
      fxBlush: 0,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 0,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'gentle_smile',
    key: '2',
    label: '温柔微笑',
    overrides: {
      eyeSmile: 1,
      eyeLOpen: 0,
      eyeROpen: 0,
      browLY: 0.35,
      browRY: 0.35,
      browAngle: 0.25,
      mouthForm: 0.9,
      mouthVowel: 'smile',
      fxBlush: 0.65,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 0,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'airhead',
    key: '3',
    label: '天然呆放空',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 0.92,
      eyeROpen: 0.92,
      browLY: 0.45,
      browRY: 0.45,
      browAngle: 0.3,
      mouthOpen: 0.35,
      mouthVowel: 'o',
      fxBlush: 0.2,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 0,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'sparkle',
    key: '4',
    label: '惊艳星星眼',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 1.08,
      eyeROpen: 1.08,
      browLY: 0.55,
      browRY: 0.55,
      browAngle: 0.2,
      mouthOpen: 0.5,
      mouthVowel: 'o',
      fxBlush: 0.5,
      fxSparkle: 1,
      fxDizzy: 0,
      fxSweat: 0,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'blush',
    key: '5',
    label: '害羞脸红',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 0.88,
      eyeROpen: 0.88,
      browLY: 0.25,
      browRY: 0.25,
      browAngle: 0.55,
      mouthForm: 0.4,
      mouthVowel: 'smile',
      fxBlush: 1,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 0.35,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'sweat',
    key: '6',
    label: '无语流汗',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 0.68,
      eyeROpen: 0.68,
      browLY: -0.2,
      browRY: -0.2,
      browAngle: 0.45,
      mouthForm: -0.2,
      fxBlush: 0,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 1,
      fxAnger: 0,
      fxGloom: 0.25,
    },
  },
  {
    id: 'dizzy',
    key: '7',
    label: '蚊香宕机',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 1,
      eyeROpen: 1,
      browLY: 0.3,
      browRY: -0.2,
      browAngle: 0.6,
      mouthOpen: 0.45,
      mouthVowel: 'o',
      fxBlush: 0.45,
      fxSparkle: 0,
      fxDizzy: 1,
      fxSweat: 0.9,
      fxAnger: 0,
      fxGloom: 0,
    },
  },
  {
    id: 'serious',
    key: '8',
    label: '魔术师威压',
    overrides: {
      eyeSmile: 0,
      eyeLOpen: 0.82,
      eyeROpen: 0.82,
      browLY: -0.45,
      browRY: -0.45,
      browAngle: -0.85,
      mouthForm: -0.4,
      fxBlush: 0,
      fxSparkle: 0,
      fxDizzy: 0,
      fxSweat: 0,
      fxAnger: 0,
      fxGloom: 0.95,
    },
  },
];
