import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision';
import type { TrackingPose } from '../engine/avatarController';
import { calibratePose, newPoseState, readFace, stepPose } from './poseFilter.ts';

export class LocalFaceTracker {
  private landmarker: FaceLandmarker | null = null;
  private stream: MediaStream | null = null;
  private running = false;
  private opening: Promise<void> | null = null;
  private session = 0;
  private state = newPoseState();
  private callback: number | null = null;
  private watchdog: number | null = null;
  private lastVideoTime = -1;
  private lastFrameAt = -Infinity;
  onDisconnect?: () => void;

  private readonly videoEl: HTMLVideoElement;
  private readonly privacyCanvas: HTMLCanvasElement;
  private readonly onPose: (pose: Partial<TrackingPose>) => void;

  constructor(videoEl: HTMLVideoElement, privacyCanvas: HTMLCanvasElement, onPose: (pose: Partial<TrackingPose>) => void) {
    this.videoEl = videoEl;
    this.privacyCanvas = privacyCanvas;
    this.onPose = onPose;
  }

  get active(): boolean { return this.running; }

  calibrate(): boolean {
    if (!this.running) return false;
    const centered = calibratePose(this.state, performance.now());
    if (!centered) return false;
    this.state = centered;
    this.onPose(centered.pose);
    return true;
  }

  start(): Promise<void> {
    if (this.running) return Promise.resolve();
    if (this.opening) return this.opening;
    const session = ++this.session;
    this.opening = this.open(session).catch(err => {
      if (session === this.session) this.stop();
      throw err;
    }).finally(() => {
      if (session === this.session) this.opening = null;
    });
    return this.opening;
  }

  private async open(session: number): Promise<void> {
    const aborted = () => new DOMException('Camera start cancelled', 'AbortError');
    const fileset = await FilesetResolver.forVisionTasks('/wasm');
    if (session !== this.session) throw aborted();
    const detector = await FaceLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: '/face_landmarker.task', delegate: 'GPU' },
      runningMode: 'VIDEO',
      numFaces: 1,
      outputFaceBlendshapes: true,
      outputFacialTransformationMatrixes: true,
    });
    if (session !== this.session) {
      detector.close();
      throw aborted();
    }
    this.landmarker = detector;
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 360, facingMode: 'user' },
      audio: false,
    });
    if (session !== this.session) {
      stream.getTracks().forEach(track => track.stop());
      throw aborted();
    }
    this.stream = stream;
    this.videoEl.srcObject = stream;
    await this.videoEl.play();
    if (session !== this.session) throw aborted();
    if (stream.active === false) throw new Error('Camera disconnected during startup');
    this.running = true;
    this.lastFrameAt = performance.now();
    this.schedule(session);
    // A stalled webcam produces no video callbacks, including no "face lost" result.
    this.watchdog = window.setInterval(() => {
      const now = performance.now();
      if (session !== this.session) return;
      if (stream.active === false) {
        this.stop();
        this.onDisconnect?.();
        return;
      }
      if (now - this.lastFrameAt <= 115 || now - this.state.updatedAt < 24) return;
      this.drawPrivacyCloud(null);
      this.state = stepPose(this.state, null, now);
      this.onPose(this.state.pose);
    }, 50);
  }

  stop(): void {
    ++this.session;
    this.running = false;
    this.opening = null;
    if (this.callback !== null) {
      if (typeof this.videoEl.cancelVideoFrameCallback === 'function') this.videoEl.cancelVideoFrameCallback(this.callback);
      else cancelAnimationFrame(this.callback);
      this.callback = null;
    }
    if (this.watchdog !== null) window.clearInterval(this.watchdog);
    this.watchdog = null;
    this.stream?.getTracks().forEach(track => track.stop());
    this.stream = null;
    this.videoEl.srcObject = null;
    this.landmarker?.close();
    this.landmarker = null;
    this.lastVideoTime = -1;
    this.state = newPoseState();
    this.drawPrivacyCloud(null);
    this.onPose(this.state.pose);
  }

  private schedule(session: number): void {
    if (typeof this.videoEl.requestVideoFrameCallback === 'function') {
      this.callback = this.videoEl.requestVideoFrameCallback((_, info) => this.process(session, info.mediaTime));
    } else {
      this.callback = requestAnimationFrame(() => this.process(session, this.videoEl.currentTime));
    }
  }

  private process(session: number, videoTime: number): void {
    if (!this.running || session !== this.session || !this.landmarker) return;
    this.schedule(session);
    if (this.videoEl.readyState < 2 || videoTime === this.lastVideoTime) return;
    this.lastVideoTime = videoTime;
    const now = performance.now();
    const result = this.landmarker.detectForVideo(this.videoEl, now);
    this.lastFrameAt = now;
    this.drawPrivacyCloud(result.faceLandmarks?.[0] ?? null);
    const face = readFace(result.faceBlendshapes?.[0]?.categories, result.facialTransformationMatrixes?.[0]?.data);
    this.state = stepPose(this.state, face, now);
    this.onPose(this.state.pose);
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
