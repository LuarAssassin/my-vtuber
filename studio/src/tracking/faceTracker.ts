/**
 * 100% Local MediaPipe FaceLandmarker (ARKit 52 Blendshapes + 3D Head Pose)
 * with One-Euro Adaptive Filtering and Privacy Mode (landmark constellation only).
 */
import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision';
import { clamp, OneEuroFilter } from '../engine/math';
import type { MouthVowel } from '../engine/types';

export interface TrackingOutput {
  detected: boolean;
  headYaw: number;
  headPitch: number;
  headRoll: number;
  eyeLOpen: number;
  eyeROpen: number;
  eyeBallX: number;
  eyeBallY: number;
  browLY: number;
  browRY: number;
  mouthOpen: number;
  mouthForm: number;
  mouthVowel: MouthVowel;
}

export class LocalFaceTracker {
  private landmarker: FaceLandmarker | null = null;
  private video: HTMLVideoElement | null = null;
  private stream: MediaStream | null = null;
  private running = false;
  private lastVideoTime = -1;
  private lastTick = performance.now();

  private filters = {
    yaw: new OneEuroFilter(1.5, 0.08),
    pitch: new OneEuroFilter(1.5, 0.08),
    roll: new OneEuroFilter(1.5, 0.08),
    eyeL: new OneEuroFilter(2.5, 0.12),
    eyeR: new OneEuroFilter(2.5, 0.12),
    gazeX: new OneEuroFilter(2.2, 0.1),
    gazeY: new OneEuroFilter(2.2, 0.1),
    browL: new OneEuroFilter(1.8, 0.08),
    browR: new OneEuroFilter(1.8, 0.08),
    mouthOpen: new OneEuroFilter(3.0, 0.15),
    mouthForm: new OneEuroFilter(2.0, 0.1),
  };

  public latest: TrackingOutput = {
    detected: false,
    headYaw: 0,
    headPitch: 0,
    headRoll: 0,
    eyeLOpen: 1,
    eyeROpen: 1,
    eyeBallX: 0,
    eyeBallY: 0,
    browLY: 0,
    browRY: 0,
    mouthOpen: 0,
    mouthForm: 0,
    mouthVowel: 'closed',
  };

  public isActive(): boolean {
    return this.running;
  }

  async start(onStatus?: (msg: string) => void): Promise<void> {
    if (this.running) return;
    onStatus?.('正在加载本地 MediaPipe ARKit 52 模型...');

    if (!this.landmarker) {
      const fileset = await FilesetResolver.forVisionTasks(
        'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.22-rc.20250304/wasm'
      );
      this.landmarker = await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: {
          modelAssetPath:
            'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task',
          delegate: 'GPU',
        },
        runningMode: 'VIDEO',
        numFaces: 1,
        outputFaceBlendshapes: true,
        outputFacialTransformationMatrixes: true,
      });
    }

    onStatus?.('正在请求本地摄像头权限（仅在浏览器本地运算）...');
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480, facingMode: 'user', frameRate: { ideal: 30 } },
      audio: false,
    });

    const video = document.createElement('video');
    video.srcObject = this.stream;
    video.muted = true;
    video.playsInline = true;
    await video.play();
    this.video = video;
    this.running = true;
    this.lastVideoTime = -1;
    onStatus?.('本地面捕运行中（ARKit 52 + One-Euro 防抖）');
  }

  stop(): void {
    this.running = false;
    if (this.stream) {
      for (const t of this.stream.getTracks()) t.stop();
      this.stream = null;
    }
    if (this.video) {
      this.video.srcObject = null;
      this.video = null;
    }
    this.latest.detected = false;
  }

  update(previewCanvas?: HTMLCanvasElement | null, privacyMode = true): TrackingOutput {
    if (!this.running || !this.landmarker || !this.video || this.video.readyState < 2) {
      return this.latest;
    }

    const now = performance.now();
    const dt = Math.max((now - this.lastTick) / 1000, 0.008);
    this.lastTick = now;

    if (this.video.currentTime === this.lastVideoTime) {
      return this.latest;
    }
    this.lastVideoTime = this.video.currentTime;

    const result = this.landmarker.detectForVideo(this.video, now);
    const hasFace = !!(result.faceLandmarks && result.faceLandmarks.length > 0);
    this.latest.detected = hasFace;

    // Render camera or privacy-mode point cloud preview
    if (previewCanvas) {
      this.drawPreview(previewCanvas, result.faceLandmarks?.[0], privacyMode);
    }

    if (!hasFace) return this.latest;

    // 1. Head Yaw/Pitch/Roll from 4x4 facial transformation matrix
    let rawYaw = 0;
    let rawPitch = 0;
    let rawRoll = 0;
    const mat = result.facialTransformationMatrixes?.[0]?.data;
    if (mat && mat.length >= 16) {
      // Column-major 4x4 rotation matrix extraction
      const r00 = mat[0], r10 = mat[1], r20 = mat[2];
      const r21 = mat[6], r22 = mat[10];
      rawPitch = Math.atan2(r21, r22);
      rawYaw = Math.atan2(-r20, Math.sqrt(r21 * r21 + r22 * r22));
      rawRoll = Math.atan2(r10, r00);
    }

    // 2. ARKit 52 Blendshapes
    const bs = new Map<string, number>();
    const cats = result.faceBlendshapes?.[0]?.categories;
    if (cats) {
      for (const c of cats) bs.set(c.categoryName, c.score);
    }
    const g = (name: string) => bs.get(name) ?? 0;

    // Mirror left/right naturally for selfie camera
    const blinkL = g('eyeBlinkRight');
    const blinkR = g('eyeBlinkLeft');
    const eyeWide = 0.5 * (g('eyeWideLeft') + g('eyeWideRight'));
    const rawEyeL = clamp(1.0 - blinkL * 1.35 + eyeWide * 0.25, 0, 1.12);
    const rawEyeR = clamp(1.0 - blinkR * 1.35 + eyeWide * 0.25, 0, 1.12);

    const lookRight = 0.5 * (g('eyeLookOutRight') + g('eyeLookInLeft'));
    const lookLeft = 0.5 * (g('eyeLookInRight') + g('eyeLookOutLeft'));
    const lookUp = 0.5 * (g('eyeLookUpLeft') + g('eyeLookUpRight'));
    const lookDown = 0.5 * (g('eyeLookDownLeft') + g('eyeLookDownRight'));

    const rawGazeX = clamp((lookLeft - lookRight) * 1.6, -1, 1);
    const rawGazeY = clamp((lookDown - lookUp) * 1.6, -1, 1);

    const browUp = g('browInnerUp');
    const browDownL = g('browDownRight');
    const browDownR = g('browDownLeft');
    const rawBrowL = clamp(browUp * 1.2 - browDownL * 1.2 + g('browOuterUpRight') * 0.6, -1, 1);
    const rawBrowR = clamp(browUp * 1.2 - browDownR * 1.2 + g('browOuterUpLeft') * 0.6, -1, 1);

    const jawOpen = clamp(g('jawOpen') * 1.55, 0, 1);
    const smile = 0.5 * (g('mouthSmileLeft') + g('mouthSmileRight'));
    const funnel = g('mouthFunnel');
    const pucker = g('mouthPucker');
    const frown = 0.5 * (g('mouthFrownLeft') + g('mouthFrownRight'));

    let vowel: MouthVowel = 'closed';
    if (jawOpen < 0.12) {
      vowel = smile > 0.35 ? 'smile' : 'closed';
    } else if (pucker > 0.35) {
      vowel = 'u';
    } else if (funnel > 0.32) {
      vowel = 'o';
    } else if (smile > 0.42 && jawOpen < 0.48) {
      vowel = 'i';
    } else if (jawOpen > 0.55) {
      vowel = 'a';
    } else {
      vowel = 'e';
    }

    this.latest.headYaw = clamp(this.filters.yaw.filter(-rawYaw * 1.85, dt), -1, 1);
    this.latest.headPitch = clamp(this.filters.pitch.filter(-rawPitch * 1.7, dt), -1, 1);
    this.latest.headRoll = clamp(this.filters.roll.filter(rawRoll * 1.4, dt), -1, 1);
    this.latest.eyeLOpen = this.filters.eyeL.filter(rawEyeL, dt);
    this.latest.eyeROpen = this.filters.eyeR.filter(rawEyeR, dt);
    this.latest.eyeBallX = this.filters.gazeX.filter(rawGazeX, dt);
    this.latest.eyeBallY = this.filters.gazeY.filter(rawGazeY, dt);
    this.latest.browLY = this.filters.browL.filter(rawBrowL, dt);
    this.latest.browRY = this.filters.browR.filter(rawBrowR, dt);
    this.latest.mouthOpen = this.filters.mouthOpen.filter(jawOpen, dt);
    this.latest.mouthForm = this.filters.mouthForm.filter(clamp(smile * 1.3 - frown * 1.2, -1, 1), dt);
    this.latest.mouthVowel = vowel;

    return this.latest;
  }

  private drawPreview(
    canvas: HTMLCanvasElement,
    landmarks: Array<{ x: number; y: number; z: number }> | undefined,
    privacyMode: boolean
  ): void {
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!privacyMode && this.video) {
      ctx.save();
      ctx.scale(-1, 1);
      ctx.drawImage(this.video, -w, 0, w, h);
      ctx.restore();
    } else {
      // Sleek Privacy Mode backdrop — zero camera pixels shown!
      ctx.fillStyle = '#0c1222';
      ctx.fillRect(0, 0, w, h);
      ctx.strokeStyle = 'rgba(110, 165, 255, 0.12)';
      ctx.lineWidth = 1;
      for (let x = 24; x < w; x += 24) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = 24; y < h; y += 24) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }
    }

    if (!landmarks) return;
    ctx.fillStyle = privacyMode ? '#7ec8ff' : 'rgba(126, 200, 255, 0.75)';
    for (let i = 0; i < landmarks.length; i += 2) {
      const lm = landmarks[i];
      const px = (1 - lm.x) * w;
      const py = lm.y * h;
      ctx.fillRect(px - 1, py - 1, 2, 2);
    }
  }
}
