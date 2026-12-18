import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision';
import type { TrackingPose } from '../engine/avatarController';

class OneEuroFilter {
  private prevVal: number | null = null;
  private prevDeriv = 0;

  constructor(private minCutoff = 1.6, private beta = 0.03, private dCutoff = 1.0) {}

  private alpha(cutoff: number, dt: number): number {
    const tau = 1 / (2 * Math.PI * cutoff);
    return 1 / (1 + tau / Math.max(dt, 1e-4));
  }

  filter(val: number, dt: number): number {
    if (this.prevVal === null) {
      this.prevVal = val;
      return val;
    }
    const deriv = (val - this.prevVal) / Math.max(dt, 1e-4);
    const ad = this.alpha(this.dCutoff, dt);
    const smoothDeriv = ad * deriv + (1 - ad) * this.prevDeriv;
    this.prevDeriv = smoothDeriv;

    const cutoff = this.minCutoff + this.beta * Math.abs(smoothDeriv);
    const a = this.alpha(cutoff, dt);
    const filtered = a * val + (1 - a) * this.prevVal;
    this.prevVal = filtered;
    return filtered;
  }
}

export class LocalFaceTracker {
  private landmarker: FaceLandmarker | null = null;
  private stream: MediaStream | null = null;
  private running = false;
  private lastTs = 0;

  private filters = {
    yaw: new OneEuroFilter(1.5, 0.04),
    pitch: new OneEuroFilter(1.5, 0.04),
    roll: new OneEuroFilter(1.5, 0.04),
    blinkL: new OneEuroFilter(2.5, 0.06),
    blinkR: new OneEuroFilter(2.5, 0.06),
    jawOpen: new OneEuroFilter(2.2, 0.06),
    smile: new OneEuroFilter(1.8, 0.04),
    browUp: new OneEuroFilter(1.8, 0.04),
  };

  constructor(
    private videoEl: HTMLVideoElement,
    private privacyCanvas: HTMLCanvasElement,
    private onPose: (pose: Partial<TrackingPose>) => void,
  ) {}

  get active(): boolean {
    return this.running;
  }

  async start(): Promise<void> {
    if (this.running) return;
    if (!this.landmarker) {
      const fileset = await FilesetResolver.forVisionTasks(
        '/wasm',
      );
      this.landmarker = await FaceLandmarker.createFromOptions(fileset, {
        baseOptions: {
          modelAssetPath:
            '/face_landmarker.task',
          delegate: 'GPU',
        },
        runningMode: 'VIDEO',
        numFaces: 1,
        outputFaceBlendshapes: true,
        outputFacialTransformationMatrixes: true,
      });
    }

    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 360, facingMode: 'user' },
      audio: false,
    });
    this.videoEl.srcObject = this.stream;
    await this.videoEl.play();
    this.running = true;
    this.lastTs = performance.now();
    requestAnimationFrame(() => this.loop());
  }

  stop(): void {
    this.running = false;
    if (this.stream) {
      this.stream.getTracks().forEach((t) => t.stop());
      this.stream = null;
    }
    this.videoEl.srcObject = null;
  }

  private loop(): void {
    if (!this.running || !this.landmarker) return;
    const now = performance.now();
    const dt = Math.max((now - this.lastTs) / 1000, 0.008);
    this.lastTs = now;

    if (this.videoEl.readyState >= 2) {
      const res = this.landmarker.detectForVideo(this.videoEl, now);
      this.drawPrivacyCloud(res.faceLandmarks?.[0] ?? null);

      const cats = res.faceBlendshapes?.[0]?.categories;
      const mat = res.facialTransformationMatrixes?.[0]?.data;

      const bs = (name: string): number => {
        if (!cats) return 0;
        const found = cats.find((c) => c.categoryName === name);
        return found ? found.score : 0;
      };

      let yaw = 0;
      let pitch = 0;
      let roll = 0;
      if (mat && mat.length >= 16) {
        // Extract Euler from 4x4 column-major transform matrix
        yaw = Math.atan2(mat[8], mat[10]);
        pitch = Math.asin(Math.max(-1, Math.min(1, -mat[9])));
        roll = Math.atan2(mat[1], mat[5]);
      }

      const jaw = this.filters.jawOpen.filter(bs('jawOpen'), dt);
      const pucker = Math.max(bs('mouthPucker'),bs('mouthFunnel')*.78);
      const spread = Math.max(bs('mouthStretchLeft'),bs('mouthStretchRight'),bs('mouthSmileLeft')*.72,bs('mouthSmileRight')*.72);
      const close = Math.min(1,bs('mouthClose'));
      const speak = Math.min(1,Math.max(0,jaw-.04)*1.75)*(1-close);
      const width = Math.min(1,spread*1.6);
      const rounded = Math.min(1,pucker*1.62);
      const smile = this.filters.smile.filter(
        0.5 * (bs('mouthSmileLeft') + bs('mouthSmileRight')),
        dt,
      );

      this.onPose({
        headYaw: this.filters.yaw.filter(yaw * 0.9, dt),
        headPitch: this.filters.pitch.filter(-pitch * 0.85, dt),
        headRoll: this.filters.roll.filter(-roll * 0.85, dt),
        blinkL: this.filters.blinkL.filter(bs('eyeBlinkRight') * 1.15, dt),
        blinkR: this.filters.blinkR.filter(bs('eyeBlinkLeft') * 1.15, dt),
        browUp: this.filters.browUp.filter(bs('browInnerUp') * 1.2, dt),
        browAngry: 0.5 * (bs('browDownLeft') + bs('browDownRight')),
        smile,
        aa: speak*(1-width)*(1-rounded),
        ih: width*(1-speak)*(1-rounded)*.67,
        ee: width*speak*(1-rounded),
        oh: speak*rounded,
        ou: rounded*(1-speak)*.83,
        eyeX: (bs('eyeLookOutLeft') - bs('eyeLookInLeft')) * 0.8,
        eyeY: (bs('eyeLookUpLeft') - bs('eyeLookDownLeft')) * 0.8,
      });
    }

    requestAnimationFrame(() => this.loop());
  }

  private drawPrivacyCloud(landmarks: Array<{ x: number; y: number }> | null): void {
    const ctx = this.privacyCanvas.getContext('2d');
    if (!ctx) return;
    const w = this.privacyCanvas.width;
    const h = this.privacyCanvas.height;
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#0a0f1d';
    ctx.fillRect(0, 0, w, h);
    if (!landmarks) return;
    ctx.fillStyle = '#7cb3f5';
    for (let i = 0; i < landmarks.length; i += 3) {
      const lm = landmarks[i];
      ctx.fillRect(lm.x * w, lm.y * h, 1.8, 1.8);
    }
  }
}
