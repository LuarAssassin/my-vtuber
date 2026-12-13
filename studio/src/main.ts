/**
 * Azure Magus Live2D Studio — Application Entry
 * Wires together:
 * - Zero-SDK WebGL2 Live2D Renderer (50 pixel-aligned layers, 4x4 Cubic Bezier FFD, Hardware Stencil)
 * - Coupled Multi-Segment Physics Engine
 * - Local MediaPipe ARKit 52 Face Tracker (with Privacy Mode)
 * - Dual Audio Lip-Sync (Live Mic + Uploaded Voiceover File AIUEO)
 * - Blender 3D Midnight Study Backdrop + Transparent Foreground Antique Desk
 * - 60 FPS Video & Transparent Alpha WebM Recorder + OBS URL Mode
 */
import './styles.css';
import { clamp, lerp } from './engine/math';
import { PhysicsSystem } from './engine/physics';
import { type CameraView, WebGL2Live2DRenderer } from './engine/renderer';
import {
  type AspectPreset,
  type BackdropMode,
  createDefaultParams,
  EXPRESSION_PRESETS,
  type ExpressionPreset,
  type Live2DParams,
  type OutfitId,
} from './engine/types';
import { StudioRecorder, triggerDownload } from './recording/recorder';
import { AudioLipSync } from './tracking/audioLipSync';
import { LocalFaceTracker } from './tracking/faceTracker';

// DOM references
const appEl = document.getElementById('app') as HTMLDivElement;
const stageFrame = document.getElementById('stageFrame') as HTMLDivElement;
const glCanvas = document.getElementById('glCanvas') as HTMLCanvasElement;
const compositeCanvas = document.getElementById('compositeCanvas') as HTMLCanvasElement;
const bgVideo = document.getElementById('bgVideo') as HTMLVideoElement;
const fpsBadge = document.getElementById('fpsBadge') as HTMLSpanElement;
const outfitBadge = document.getElementById('outfitBadge') as HTMLSpanElement;
const recBadge = document.getElementById('recBadge') as HTMLSpanElement;
const statusText = document.getElementById('statusText') as HTMLDivElement;
const toggleUiBtn = document.getElementById('toggleUiBtn') as HTMLButtonElement;

const backdropSelect = document.getElementById('backdropSelect') as HTMLSelectElement;
const deskFgToggle = document.getElementById('deskFgToggle') as HTMLInputElement;
const ambientToggle = document.getElementById('ambientToggle') as HTMLInputElement;
const exprGrid = document.getElementById('exprGrid') as HTMLDivElement;

const camBtn = document.getElementById('camBtn') as HTMLButtonElement;
const micBtn = document.getElementById('micBtn') as HTMLButtonElement;
const privacyToggle = document.getElementById('privacyToggle') as HTMLInputElement;
const mouseFollowToggle = document.getElementById('mouseFollowToggle') as HTMLInputElement;
const camPreviewWrap = document.getElementById('camPreviewWrap') as HTMLDivElement;
const camPreviewCanvas = document.getElementById('camPreviewCanvas') as HTMLCanvasElement;
const camTag = document.getElementById('camTag') as HTMLSpanElement;

const audioFileInput = document.getElementById('audioFileInput') as HTMLInputElement;
const audioFileName = document.getElementById('audioFileName') as HTMLSpanElement;
const audioPlayBtn = document.getElementById('audioPlayBtn') as HTMLButtonElement;
const audioRecBtn = document.getElementById('audioRecBtn') as HTMLButtonElement;
const audioMeter = document.getElementById('audioMeter') as HTMLElement;

const zoomSlider = document.getElementById('zoomSlider') as HTMLInputElement;
const panXSlider = document.getElementById('panXSlider') as HTMLInputElement;
const panYSlider = document.getElementById('panYSlider') as HTMLInputElement;
const zoomVal = document.getElementById('zoomVal') as HTMLSpanElement;
const panXVal = document.getElementById('panXVal') as HTMLSpanElement;
const panYVal = document.getElementById('panYVal') as HTMLSpanElement;

const recBtn = document.getElementById('recBtn') as HTMLButtonElement;
const snapBtn = document.getElementById('snapBtn') as HTMLButtonElement;
const resetPoseBtn = document.getElementById('resetPoseBtn') as HTMLButtonElement;

const yawSlider = document.getElementById('yawSlider') as HTMLInputElement;
const pitchSlider = document.getElementById('pitchSlider') as HTMLInputElement;
const rollSlider = document.getElementById('rollSlider') as HTMLInputElement;
const mouthSlider = document.getElementById('mouthSlider') as HTMLInputElement;
const yawVal = document.getElementById('yawVal') as HTMLSpanElement;
const pitchVal = document.getElementById('pitchVal') as HTMLSpanElement;
const rollVal = document.getElementById('rollVal') as HTMLSpanElement;
const mouthVal = document.getElementById('mouthVal') as HTMLSpanElement;

// Studio Assets (Blender 3D Midnight Mansion BG + Transparent Foreground Desk)
const bgStillImg = new Image();
bgStillImg.src = '/studio/studio_bg.png';
const deskFgImg = new Image();
deskFgImg.src = '/studio/studio_desk_fg.png';

// Core Systems
const renderer = new WebGL2Live2DRenderer(glCanvas);
const physics = new PhysicsSystem();
const tracker = new LocalFaceTracker();
const lipSync = new AudioLipSync();
const recorder = new StudioRecorder();
const compCtx = compositeCanvas.getContext('2d', { alpha: true })!;

// Application State
let currentOutfit: OutfitId = 'ivory';
let currentBackdrop: BackdropMode = 'studio3d_loop';
let currentAspect: AspectPreset = '16:9';
let activeExpr: ExpressionPreset = EXPRESSION_PRESETS[0];
let showDeskFg = true;
let enableAmbientHarmony = true;
let autoStopRecOnAudioEnd = false;

const camera: CameraView = {
  zoom: 1.0,
  panX: 0.0,
  panY: 0.08,
  ambientHarmony: 0.62,
};

const manualPose = {
  yaw: 0,
  pitch: 0,
  roll: 0,
  mouth: 0,
};

const mouseTarget = { x: 0, y: 0 };
const liveParams: Live2DParams = createDefaultParams();

// Natural Autonomous Blink & Idle Saccade State
let blinkTimer = 2.6;
let blinkProgress = 0; // 0 = open, >0 blinking
let blinkDouble = false;
let saccadeTimer = 1.8;
let saccadeX = 0;
let saccadeY = 0;

function setStatus(msg: string): void {
  statusText.textContent = msg;
}

function applyCanvasResolution(): void {
  let rw = 1920;
  let rh = 1080;
  if (currentAspect === '9:16') {
    rw = 1080;
    rh = 1920;
  } else if (currentAspect === '1:1') {
    rw = 1200;
    rh = 1200;
  }
  if (glCanvas.width !== rw || glCanvas.height !== rh) {
    glCanvas.width = rw;
    glCanvas.height = rh;
    compositeCanvas.width = rw;
    compositeCanvas.height = rh;
  }
  stageFrame.classList.remove('aspect-16-9', 'aspect-9-16', 'aspect-1-1');
  stageFrame.classList.add(
    currentAspect === '16:9' ? 'aspect-16-9' : currentAspect === '9:16' ? 'aspect-9-16' : 'aspect-1-1'
  );
}

function setOutfit(outfit: OutfitId): void {
  currentOutfit = outfit;
  outfitBadge.textContent = outfit === 'ivory' ? '象牙白西式水手服 (2B)' : '深藏蓝冬款水手服 (2A)';
  document.querySelectorAll<HTMLButtonElement>('[data-outfit]').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.outfit === outfit);
  });
}

function setBackdrop(mode: BackdropMode): void {
  currentBackdrop = mode;
  backdropSelect.value = mode;
  stageFrame.classList.toggle('is-transparent', mode === 'transparent');
  if (mode === 'studio3d_loop') {
    bgVideo.play().catch(() => {});
  } else {
    bgVideo.pause();
  }
}

function setExpression(presetId: string): void {
  const found = EXPRESSION_PRESETS.find((e) => e.id === presetId);
  if (!found) return;
  activeExpr = found;
  exprGrid.querySelectorAll<HTMLButtonElement>('button').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.expr === presetId);
  });
  setStatus(`当前表情：[${found.key}] ${found.label}`);
}

function buildExpressionButtons(): void {
  exprGrid.innerHTML = '';
  for (const preset of EXPRESSION_PRESETS) {
    const btn = document.createElement('button');
    btn.className = 'chip' + (preset.id === activeExpr.id ? ' active' : '');
    btn.dataset.expr = preset.id;
    btn.textContent = `[${preset.key}] ${preset.label}`;
    btn.addEventListener('click', () => setExpression(preset.id));
    exprGrid.appendChild(btn);
  }
}

function drawCover(
  ctx: CanvasRenderingContext2D,
  source: HTMLImageElement | HTMLVideoElement,
  sw: number,
  sh: number,
  dw: number,
  dh: number
): void {
  if (sw <= 0 || sh <= 0) return;
  const scale = Math.max(dw / sw, dh / sh);
  const w = sw * scale;
  const h = sh * scale;
  ctx.drawImage(source, (dw - w) * 0.5, (dh - h) * 0.5, w, h);
}

function compositeStage(): void {
  const cw = compositeCanvas.width;
  const ch = compositeCanvas.height;
  compCtx.clearRect(0, 0, cw, ch);

  const isStudio3D = currentBackdrop === 'studio3d_loop' || currentBackdrop === 'studio3d_still';

  // 1. Background layer
  if (currentBackdrop === 'studio3d_loop' && bgVideo.readyState >= 2) {
    drawCover(compCtx, bgVideo, bgVideo.videoWidth, bgVideo.videoHeight, cw, ch);
  } else if (isStudio3D && bgStillImg.complete && bgStillImg.naturalWidth > 0) {
    drawCover(compCtx, bgStillImg, bgStillImg.naturalWidth, bgStillImg.naturalHeight, cw, ch);
  } else if (currentBackdrop === 'dark') {
    const grad = compCtx.createRadialGradient(cw * 0.5, ch * 0.35, cw * 0.05, cw * 0.5, ch * 0.5, cw * 0.72);
    grad.addColorStop(0, '#182442');
    grad.addColorStop(1, '#090d18');
    compCtx.fillStyle = grad;
    compCtx.fillRect(0, 0, cw, ch);
  } else if (currentBackdrop === 'green') {
    compCtx.fillStyle = '#00b140';
    compCtx.fillRect(0, 0, cw, ch);
  }
  // Note: 'transparent' intentionally leaves background 100% alpha=0!

  // 2. WebGL2 Live2D Character Layer
  compCtx.drawImage(glCanvas, 0, 0, cw, ch);

  // 3. Blender 3D Transparent Foreground Antique Desk (Lamp + Armillary Astrolabe!)
  if (isStudio3D && showDeskFg && deskFgImg.complete && deskFgImg.naturalWidth > 0) {
    drawCover(compCtx, deskFgImg, deskFgImg.naturalWidth, deskFgImg.naturalHeight, cw, ch);
  }
}

function toggleRecording(forceStart = false): void {
  if (recorder.isRecording() && !forceStart) {
    recorder.stop();
    recBtn.classList.remove('recording');
    recBtn.textContent = '开始录制 60 FPS';
    recBadge.classList.add('hidden');
    setStatus('录制完成，正在导出 WebM 视频文件...');
    return;
  }
  if (recorder.isRecording()) return;

  const isAlpha = currentBackdrop === 'transparent';
  const targetCanvas = isAlpha ? glCanvas : compositeCanvas;
  recorder.start(targetCanvas, lipSync.getRecordingAudioStream(), isAlpha, (blob, filename) => {
    triggerDownload(blob, filename);
    setStatus(`已导出视频：${filename} (${(blob.size / (1024 * 1024)).toFixed(1)} MB)`);
  });

  recBtn.classList.add('recording');
  recBtn.textContent = '停止并保存视频';
  recBadge.classList.remove('hidden');
  setStatus(isAlpha ? '正在录制 60 FPS 透明通道 Alpha WebM...' : '正在录制 60 FPS 3D 演播室成片...');
}

function formatTimer(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

// =========================================================================
// MAIN 60 FPS SIMULATION & RENDER LOOP
// =========================================================================
let lastTime = performance.now();
let fpsFrames = 0;
let fpsAccum = 0;

function tick(now: number): void {
  const qaApi = (window as unknown as Record<string, { isFrozenForQa?: () => boolean }>).__vtuberStudio;
  if (qaApi?.isFrozenForQa?.()) {
    requestAnimationFrame(tick);
    return;
  }

  const dt = clamp((now - lastTime) / 1000, 0.001, 0.05);
  lastTime = now;

  // FPS counter
  fpsFrames++;
  fpsAccum += dt;
  if (fpsAccum >= 0.5) {
    fpsBadge.textContent = `${Math.round(fpsFrames / fpsAccum)} FPS`;
    fpsFrames = 0;
    fpsAccum = 0;
  }
  if (recorder.isRecording()) {
    recBadge.textContent = `● REC ${formatTimer(recorder.getElapsedSec())}`;
  }

  const tSec = now * 0.001;

  // 1. Update Local Face Tracker & Audio Lip-Sync
  const track = tracker.update(camPreviewCanvas, privacyToggle.checked);
  const audio = lipSync.update(dt);
  audioMeter.style.width = `${Math.round(audio.energy * 100)}%`;

  // 2. Organic Breathing & Idle Micro-Motion
  const breath = 0.5 + 0.5 * Math.sin(tSec * 1.65);
  const idleSwayX = Math.sin(tSec * 0.65) * 0.075;
  const idleSwayZ = Math.sin(tSec * 0.48 + 0.8) * 0.06;
  const idlePitch = Math.sin(tSec * 0.92) * 0.045;

  // Natural Autonomous Blinking
  blinkTimer -= dt;
  if (blinkTimer <= 0 && blinkProgress <= 0) {
    blinkProgress = 0.001;
    blinkDouble = Math.random() < 0.22;
    blinkTimer = 2.6 + Math.random() * 3.4;
  }
  let autoBlinkFactor = 1.0;
  if (blinkProgress > 0) {
    blinkProgress += dt * 6.8;
    if (blinkProgress < 0.45) {
      autoBlinkFactor = 1.0 - blinkProgress / 0.45;
    } else if (blinkProgress < 1.0) {
      autoBlinkFactor = (blinkProgress - 0.45) / 0.55;
    } else if (blinkDouble) {
      blinkDouble = false;
      blinkProgress = 0.001;
      autoBlinkFactor = 1.0;
    } else {
      blinkProgress = 0;
      autoBlinkFactor = 1.0;
    }
  }

  // Subtle idle eye saccades when webcam is off
  saccadeTimer -= dt;
  if (saccadeTimer <= 0) {
    saccadeX = (Math.random() - 0.5) * 0.35;
    saccadeY = (Math.random() - 0.5) * 0.2;
    saccadeTimer = 1.6 + Math.random() * 2.8;
  }

  // 3. Fuse Sources: Webcam Tracking / Mouse Follow / Manual Sliders + Expression Preset + Audio Lip-Sync
  const ov = activeExpr.overrides;
  const followFactor = mouseFollowToggle.checked ? 1 : 0;

  let targetYaw = manualPose.yaw + idleSwayX;
  let targetPitch = manualPose.pitch + idlePitch + audio.speakingNod;
  let targetRoll = manualPose.roll + idleSwayZ;
  let targetEyeL = (ov.eyeLOpen ?? 1.0) * autoBlinkFactor;
  let targetEyeR = (ov.eyeROpen ?? 1.0) * autoBlinkFactor;
  let targetGazeX = saccadeX;
  let targetGazeY = saccadeY;
  let targetBrowL = ov.browLY ?? 0;
  let targetBrowR = ov.browRY ?? 0;
  let targetMouthOpen = Math.max(manualPose.mouth, ov.mouthOpen ?? 0);
  let targetMouthForm = ov.mouthForm ?? 0;
  let targetVowel = ov.mouthVowel ?? 'closed';

  if (tracker.isActive() && track.detected) {
    targetYaw = clamp(track.headYaw + manualPose.yaw, -1, 1);
    targetPitch = clamp(track.headPitch + manualPose.pitch + audio.speakingNod, -1, 1);
    targetRoll = clamp(track.headRoll + manualPose.roll, -1, 1);
    targetEyeL = ov.eyeSmile ? Math.min(track.eyeLOpen, ov.eyeLOpen ?? 1) : track.eyeLOpen;
    targetEyeR = ov.eyeSmile ? Math.min(track.eyeROpen, ov.eyeROpen ?? 1) : track.eyeROpen;
    targetGazeX = track.eyeBallX;
    targetGazeY = track.eyeBallY;
    targetBrowL = clamp(track.browLY + (ov.browLY ?? 0) * 0.5, -1, 1);
    targetBrowR = clamp(track.browRY + (ov.browRY ?? 0) * 0.5, -1, 1);
    targetMouthOpen = Math.max(track.mouthOpen, manualPose.mouth);
    targetMouthForm = clamp(track.mouthForm + (ov.mouthForm ?? 0) * 0.4, -1, 1);
    targetVowel = track.mouthVowel;
  } else if (followFactor > 0) {
    targetYaw = clamp(manualPose.yaw + mouseTarget.x * 0.52 + idleSwayX, -1, 1);
    targetPitch = clamp(manualPose.pitch + mouseTarget.y * 0.36 + idlePitch + audio.speakingNod, -1, 1);
    targetRoll = clamp(manualPose.roll + mouseTarget.x * 0.14 + idleSwayZ, -1, 1);
    targetGazeX = clamp(mouseTarget.x * 0.85 + saccadeX * 0.25, -1, 1);
    targetGazeY = clamp(mouseTarget.y * 0.72 + saccadeY * 0.25, -1, 1);
  }

  // Audio Lip-Sync overrides mouth cleanly whenever speaking or playing voiceover!
  if (audio.active) {
    targetMouthOpen = Math.max(audio.mouthOpen, manualPose.mouth);
    targetVowel = audio.vowel;
  } else if (manualPose.mouth > 0.12) {
    targetVowel = manualPose.mouth > 0.55 ? 'a' : manualPose.mouth > 0.3 ? 'e' : 'i';
  }

  const smooth = clamp(dt * 14, 0, 1);
  const exprSmooth = clamp(dt * 9, 0, 1);

  liveParams.breath = breath;
  liveParams.headYaw = lerp(liveParams.headYaw, targetYaw, smooth);
  liveParams.headPitch = lerp(liveParams.headPitch, targetPitch, smooth);
  liveParams.headRoll = lerp(liveParams.headRoll, targetRoll, smooth);
  liveParams.bodyAngleX = lerp(liveParams.bodyAngleX, targetYaw * 0.35 + idleSwayX, clamp(dt * 6, 0, 1));
  liveParams.bodyAngleZ = lerp(liveParams.bodyAngleZ, targetRoll * 0.45 + idleSwayZ, clamp(dt * 6, 0, 1));

  liveParams.eyeLOpen = lerp(liveParams.eyeLOpen, targetEyeL, clamp(dt * 24, 0, 1));
  liveParams.eyeROpen = lerp(liveParams.eyeROpen, targetEyeR, clamp(dt * 24, 0, 1));
  liveParams.eyeSmile = lerp(liveParams.eyeSmile, ov.eyeSmile ?? 0, exprSmooth);
  liveParams.eyeBallX = lerp(liveParams.eyeBallX, targetGazeX, clamp(dt * 16, 0, 1));
  liveParams.eyeBallY = lerp(liveParams.eyeBallY, targetGazeY, clamp(dt * 16, 0, 1));

  liveParams.browLY = lerp(liveParams.browLY, targetBrowL, exprSmooth);
  liveParams.browRY = lerp(liveParams.browRY, targetBrowR, exprSmooth);
  liveParams.browAngle = lerp(liveParams.browAngle, ov.browAngle ?? 0, exprSmooth);

  liveParams.mouthOpen = lerp(liveParams.mouthOpen, targetMouthOpen, clamp(dt * 22, 0, 1));
  liveParams.mouthForm = lerp(liveParams.mouthForm, targetMouthForm, exprSmooth);
  liveParams.mouthVowel = targetVowel;

  liveParams.fxBlush = lerp(liveParams.fxBlush, ov.fxBlush ?? 0, exprSmooth);
  liveParams.fxSparkle = lerp(liveParams.fxSparkle, ov.fxSparkle ?? 0, exprSmooth);
  liveParams.fxDizzy = lerp(liveParams.fxDizzy, ov.fxDizzy ?? 0, exprSmooth);
  liveParams.fxSweat = lerp(liveParams.fxSweat, ov.fxSweat ?? 0, exprSmooth);
  liveParams.fxAnger = lerp(liveParams.fxAnger, ov.fxAnger ?? 0, exprSmooth);
  liveParams.fxGloom = lerp(liveParams.fxGloom, ov.fxGloom ?? 0, exprSmooth);

  // 4. Step Coupled Spring-Pendulum Physics
  const physState = physics.update(liveParams, dt);

  // 5. Render WebGL2 Character + Composite 3D Studio
  const isStudio3D = currentBackdrop === 'studio3d_loop' || currentBackdrop === 'studio3d_still';
  camera.ambientHarmony = isStudio3D && enableAmbientHarmony ? 0.65 : 0.0;
  camera.deskShadow = isStudio3D && showDeskFg;
  renderer.render(liveParams, physState, currentOutfit, camera);
  compositeStage();

  requestAnimationFrame(tick);
}

// =========================================================================
// UI EVENT WIRING
// =========================================================================
function bindEvents(): void {
  // Outfit buttons
  document.querySelectorAll<HTMLButtonElement>('[data-outfit]').forEach((btn) => {
    btn.addEventListener('click', () => setOutfit(btn.dataset.outfit as OutfitId));
  });

  // Aspect preset buttons
  document.querySelectorAll<HTMLButtonElement>('[data-aspect]').forEach((btn) => {
    btn.addEventListener('click', () => {
      currentAspect = btn.dataset.aspect as AspectPreset;
      document.querySelectorAll<HTMLButtonElement>('[data-aspect]').forEach((b) =>
        b.classList.toggle('active', b === btn)
      );
      applyCanvasResolution();
    });
  });

  backdropSelect.addEventListener('change', () => setBackdrop(backdropSelect.value as BackdropMode));
  deskFgToggle.addEventListener('change', () => {
    showDeskFg = deskFgToggle.checked;
  });
  ambientToggle.addEventListener('change', () => {
    enableAmbientHarmony = ambientToggle.checked;
  });

  // Camera Face Tracking
  camBtn.addEventListener('click', async () => {
    if (tracker.isActive()) {
      tracker.stop();
      camBtn.classList.remove('active');
      camBtn.textContent = '开启本地面捕';
      camPreviewWrap.classList.add('hidden');
      setStatus('本地面捕已关闭');
      return;
    }
    try {
      camBtn.disabled = true;
      await tracker.start((msg) => setStatus(msg));
      camBtn.classList.add('active');
      camBtn.textContent = '关闭本地面捕';
      camPreviewWrap.classList.remove('hidden');
    } catch (err) {
      setStatus(`摄像头面捕启动失败：${err instanceof Error ? err.message : String(err)}`);
    } finally {
      camBtn.disabled = false;
    }
  });

  privacyToggle.addEventListener('change', () => {
    camTag.textContent = privacyToggle.checked ? '隐私点云模式' : '实时预览（本地不上传）';
  });

  // Mic Lip-Sync
  micBtn.addEventListener('click', async () => {
    if (lipSync.getMode() === 'mic') {
      lipSync.stop();
      micBtn.classList.remove('active');
      micBtn.textContent = '开启麦克风口型';
      setStatus('麦克风口型已关闭');
      return;
    }
    try {
      await lipSync.startMic();
      micBtn.classList.add('active');
      micBtn.textContent = '关闭麦克风口型';
      setStatus('麦克风 AIUEO 唇形同步运行中');
    } catch (err) {
      setStatus(`麦克风启动失败：${err instanceof Error ? err.message : String(err)}`);
    }
  });

  // Audio File Upload Lip-Sync
  audioFileInput.addEventListener('change', () => {
    const file = audioFileInput.files?.[0];
    if (!file) return;
    const el = lipSync.loadAudioFile(file);
    micBtn.classList.remove('active');
    micBtn.textContent = '开启麦克风口型';
    audioFileName.textContent = file.name;
    audioPlayBtn.disabled = false;
    audioRecBtn.disabled = false;
    el.onended = () => {
      audioPlayBtn.textContent = '播放对口型';
      if (autoStopRecOnAudioEnd && recorder.isRecording()) {
        autoStopRecOnAudioEnd = false;
        toggleRecording(false);
      }
    };
    setStatus(`已载入配音：${file.name}（点击播放即可自动对口型）`);
  });

  audioPlayBtn.addEventListener('click', () => {
    const el = lipSync.getAudioElement();
    if (!el) return;
    if (!el.paused) {
      el.pause();
      audioPlayBtn.textContent = '继续播放';
    } else {
      void el.play();
      audioPlayBtn.textContent = '暂停配音';
      setStatus('配音自动对口型播放中...');
    }
  });

  audioRecBtn.addEventListener('click', () => {
    const el = lipSync.getAudioElement();
    if (!el) return;
    el.currentTime = 0;
    autoStopRecOnAudioEnd = true;
    toggleRecording(true);
    void el.play();
    audioPlayBtn.textContent = '暂停配音';
  });

  // Sliders
  zoomSlider.addEventListener('input', () => {
    camera.zoom = parseFloat(zoomSlider.value);
    zoomVal.textContent = `${camera.zoom.toFixed(2)}x`;
  });
  panXSlider.addEventListener('input', () => {
    camera.panX = parseFloat(panXSlider.value);
    panXVal.textContent = camera.panX.toFixed(2);
  });
  panYSlider.addEventListener('input', () => {
    camera.panY = parseFloat(panYSlider.value);
    panYVal.textContent = camera.panY.toFixed(2);
  });
  yawSlider.addEventListener('input', () => {
    manualPose.yaw = parseFloat(yawSlider.value);
    yawVal.textContent = manualPose.yaw.toFixed(2);
  });
  pitchSlider.addEventListener('input', () => {
    manualPose.pitch = parseFloat(pitchSlider.value);
    pitchVal.textContent = manualPose.pitch.toFixed(2);
  });
  rollSlider.addEventListener('input', () => {
    manualPose.roll = parseFloat(rollSlider.value);
    rollVal.textContent = manualPose.roll.toFixed(2);
  });
  mouthSlider.addEventListener('input', () => {
    manualPose.mouth = parseFloat(mouthSlider.value);
    mouthVal.textContent = manualPose.mouth.toFixed(2);
  });

  resetPoseBtn.addEventListener('click', () => {
    manualPose.yaw = 0;
    manualPose.pitch = 0;
    manualPose.roll = 0;
    manualPose.mouth = 0;
    yawSlider.value = '0';
    pitchSlider.value = '0';
    rollSlider.value = '0';
    mouthSlider.value = '0';
    yawVal.textContent = '0.00';
    pitchVal.textContent = '0.00';
    rollVal.textContent = '0.00';
    mouthVal.textContent = '0.00';
    setExpression('neutral');
  });

  // Recording & Snapshot
  recBtn.addEventListener('click', () => {
    autoStopRecOnAudioEnd = false;
    toggleRecording(false);
  });

  snapBtn.addEventListener('click', () => {
    const isAlpha = currentBackdrop === 'transparent';
    const target = isAlpha ? glCanvas : compositeCanvas;
    target.toBlob((blob) => {
      if (!blob) return;
      const ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
      triggerDownload(blob, `vtuber_snap_${ts}.png`);
      setStatus('已导出高清当前帧 PNG');
    }, 'image/png');
  });

  // Mouse follow over stage
  window.addEventListener('mousemove', (ev) => {
    const nx = (ev.clientX / window.innerWidth) * 2 - 1;
    const ny = (ev.clientY / window.innerHeight) * 2 - 1;
    mouseTarget.x = clamp(nx, -1, 1);
    mouseTarget.y = clamp(ny, -1, 1);
  });

  // UI Hide / Hotkeys (1-8 expressions, H hide panel, O switch outfit)
  const toggleUi = () => {
    const hidden = appEl.classList.toggle('ui-hidden');
    toggleUiBtn.textContent = hidden ? '显示面板 [H]' : '隐藏面板 [H]';
  };
  toggleUiBtn.addEventListener('click', toggleUi);

  window.addEventListener('keydown', (ev) => {
    if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLSelectElement) return;
    if (ev.key === 'h' || ev.key === 'H') {
      toggleUi();
    } else if (ev.key === 'o' || ev.key === 'O') {
      setOutfit(currentOutfit === 'ivory' ? 'navy' : 'ivory');
    } else {
      const preset = EXPRESSION_PRESETS.find((e) => e.key === ev.key);
      if (preset) setExpression(preset.id);
    }
  });
}

// =========================================================================
// BOOTSTRAP
// =========================================================================
async function boot(): Promise<void> {
  applyCanvasResolution();
  buildExpressionButtons();
  bindEvents();

  // Support OBS Browser Source query parameters: ?obs=1&bg=transparent&outfit=navy&desk=0
  const qs = new URLSearchParams(window.location.search);
  if (qs.get('obs') === '1') {
    appEl.classList.add('obs-mode');
    document.body.style.background = 'transparent';
  }
  const qOutfit = qs.get('outfit');
  if (qOutfit === 'navy' || qOutfit === 'ivory') setOutfit(qOutfit);
  const qBg = qs.get('bg') as BackdropMode | null;
  if (qBg && ['studio3d_loop', 'studio3d_still', 'transparent', 'dark', 'green'].includes(qBg)) {
    setBackdrop(qBg);
  }
  if (qs.get('desk') === '0') {
    showDeskFg = false;
    deskFgToggle.checked = false;
  }

  setStatus('正在加载 56 个像素对齐高精度 RGBA 图层...');
  try {
    const manifest = await renderer.loadModel('/model/rig_manifest.json');
    setStatus(`已加载 ${manifest.layers.length} 图层 · 60 FPS WebGL2 + 耦合物理就绪`);
    if (currentBackdrop === 'studio3d_loop') {
      bgVideo.play().catch(() => {});
    }
  } catch (err) {
    setStatus(`模型加载失败：${err instanceof Error ? err.message : String(err)}`);
    console.error(err);
  }

  // Expose automation hook for Playwright Visual QA & deterministic subagent inspection
  let frozenForQa = false;
  (window as unknown as Record<string, unknown>).__vtuberStudio = {
    setOutfit,
    setBackdrop,
    setExpression,
    setPose: (yaw: number, pitch: number, roll: number, mouth = 0) => {
      manualPose.yaw = yaw;
      manualPose.pitch = pitch;
      manualPose.roll = roll;
      manualPose.mouth = mouth;
      mouseFollowToggle.checked = false;
    },
    setDeskFg: (v: boolean) => {
      showDeskFg = v;
      deskFgToggle.checked = v;
    },
    setCamera: (zoom: number, panX = 0, panY = 0) => {
      camera.zoom = zoom;
      camera.panX = panX;
      camera.panY = panY;
    },
    renderExactPose: (
      overrides: Partial<Live2DParams>,
      opts?: { outfit?: OutfitId; backdrop?: BackdropMode; deskFg?: boolean; zoom?: number; panX?: number; panY?: number; settleSteps?: number }
    ) => {
      frozenForQa = true;
      if (opts?.outfit) setOutfit(opts.outfit);
      if (opts?.backdrop) setBackdrop(opts.backdrop);
      if (opts?.deskFg !== undefined) {
        showDeskFg = opts.deskFg;
        deskFgToggle.checked = opts.deskFg;
      }
      camera.zoom = opts?.zoom ?? 1.05;
      camera.panX = opts?.panX ?? 0;
      camera.panY = opts?.panY ?? 0.06;
      Object.assign(liveParams, createDefaultParams(), overrides);
      const steps = opts?.settleSteps ?? 12;
      let physState = physics.update(liveParams, 1 / 60);
      for (let i = 0; i < steps; i++) {
        physState = physics.update(liveParams, 1 / 60);
      }
      const isStudio3D = currentBackdrop === 'studio3d_loop' || currentBackdrop === 'studio3d_still';
      camera.ambientHarmony = isStudio3D && enableAmbientHarmony ? 0.65 : 0.0;
      camera.deskShadow = isStudio3D && showDeskFg;
      renderer.render(liveParams, physState, currentOutfit, camera);
      compositeStage();
    },
    unfreezeQa: () => {
      frozenForQa = false;
    },
    isFrozenForQa: () => frozenForQa,
    getLayerCount: () => renderer.manifest?.layers.length ?? 0,
  };

  requestAnimationFrame(tick);
}

void boot();
