import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  AvatarController,
  type ActionName,
  type ExpressionName,
  type OutfitName,
  type TrackingPose,
} from './engine/avatarController';
import { MANSION_LIGHT, SHARED_AMBIENT_TINT } from './engine/celShader';
import { AudioLipSync } from './tracking/audioLipSync';
import { LocalFaceTracker } from './tracking/faceTracker';
import { StudioRecorder } from './recording/recorder';

type CameraPreset = 'bust' | 'face' | 'full' | 'threeQuarter' | 'side' | 'back';
type BgMode = 'studio3d' | 'studio3d_loop' | 'lightStudio' | 'transparent' | 'green';

const CAMERA_PRESETS: Record<CameraPreset, { pos: [number, number, number]; target: [number, number, number]; fov: number }> = {
  bust:         { pos: [0.00, 1.335, 1.31], target: [0.00, 1.292, 0.00], fov: 33 },
  face:         { pos: [0.00, 1.43, 0.80], target: [0.00, 1.43, 0.00], fov: 32 },
  full:         { pos: [0.00, 0.82, 2.86], target: [0.00, 0.81, 0.00], fov: 35 },
  threeQuarter: { pos: [0.74, 1.31, 1.14], target: [0.00, 1.27, 0.00], fov: 33 },
  side:         { pos: [1.14, 1.38, 0.06], target: [0.00, 1.36, 0.00], fov: 31 },
  back:         { pos: [0.00, 1.26, -1.62], target: [0.00, 1.22, 0.00], fov: 34 },
};

declare global {
  interface Window {
    __vtuber3dStudio?: {
      ready: boolean;
      setCameraPreset: (preset: CameraPreset) => void;
      setOutfit: (outfit: OutfitName) => void;
      setExpression: (expr: ExpressionName) => void;
      setAction: (action: ActionName, atTime?: number) => void;
      setBackground: (bg: BgMode) => void;
      setOutlines: (on: boolean) => void;
      setManualPose: (pose: Partial<TrackingPose> | null) => void;
      setPanelHidden: (hidden: boolean) => void;
      stepFrame: () => void;
      getStats: () => { ready: boolean; springs: number; outfit: OutfitName; expression: ExpressionName; action: ActionName };
    };
  }
}

async function bootstrap() {
  const params = new URLSearchParams(window.location.search);
  const obsMode = params.get('obs') === '1';
  if (obsMode) {
    document.documentElement.classList.add('obs-mode');
    document.body.classList.add('obs-mode');
  }

  const stageWrap = document.getElementById('stageWrap') as HTMLDivElement;
  const bgImage = document.getElementById('bgImage') as HTMLImageElement;
  const bgVideo = document.getElementById('bgVideo') as HTMLVideoElement;
  const canvas = document.getElementById('glCanvas') as HTMLCanvasElement;
  const statusText = document.getElementById('statusText') as HTMLSpanElement;
  const fpsText = document.getElementById('fpsText') as HTMLSpanElement;
  const controlPanel = document.getElementById('controlPanel') as HTMLElement;
  const togglePanelBtn = document.getElementById('togglePanelBtn') as HTMLButtonElement;
  const bgSelect = document.getElementById('bgSelect') as HTMLSelectElement;
  const aspectSelect = document.getElementById('aspectSelect') as HTMLSelectElement;
  const turntableChk = document.getElementById('turntableChk') as HTMLInputElement;
  const outlineChk = document.getElementById('outlineChk') as HTMLInputElement;
  const privacyChk = document.getElementById('privacyChk') as HTMLInputElement;
  const camPreviewWrap = document.getElementById('camPreviewWrap') as HTMLDivElement;
  const camVideo = document.getElementById('camVideo') as HTMLVideoElement;
  const privacyCanvas = document.getElementById('privacyCanvas') as HTMLCanvasElement;

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();

  const camera = new THREE.PerspectiveCamera(32, 16 / 9, 0.05, 50);
  const controls = new OrbitControls(camera, canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 0.42;
  controls.maxDistance = 5.0;
  controls.target.set(0, 1.28, 0);

  // Subtle ambient + directional fallback (our custom cel shader handles lighting analytically)
  scene.add(new THREE.AmbientLight(0xffffff, 1.0));

  let avatar: AvatarController | null = null;
  let currentBg: BgMode = (params.get('bg') as BgMode) || (obsMode ? 'transparent' : 'studio3d');

  function resize() {
    const rect = stageWrap.getBoundingClientRect();
    let w = Math.max(320, Math.floor(rect.width));
    let h = Math.max(240, Math.floor(rect.height));

    const aspectMode = aspectSelect.value;
    if (aspectMode === '9:16') {
      w = Math.min(w, Math.floor(h * (9 / 16)));
    } else if (aspectMode === '1:1') {
      const side = Math.min(w, h);
      w = side;
      h = side;
    }

    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function applyCameraPreset(preset: CameraPreset) {
    const cfg = CAMERA_PRESETS[preset] ?? CAMERA_PRESETS.bust;
    camera.fov = cfg.fov;
    camera.position.set(...cfg.pos);
    controls.target.set(...cfg.target);
    camera.updateProjectionMatrix();
    controls.update();

    document.querySelectorAll<HTMLButtonElement>('.camBtn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.cam === preset);
    });
  }

  function applyBackground(bg: BgMode) {
    currentBg = bg;
    MANSION_LIGHT.value = bg === 'studio3d' || bg === 'studio3d_loop' ? 1 : 0;
    stageWrap.classList.toggle('mansion', MANSION_LIGHT.value === 1);
    bgSelect.value = bg;
    stageWrap.classList.remove('bg-transparent', 'bg-lightStudio', 'bg-green');
    bgImage.style.display = 'none';
    bgVideo.style.display = 'none';
    bgVideo.pause();

    if (bg === 'studio3d') {
      bgImage.style.display = 'block';
      // Subtle atmospheric cool-midnight harmony on avatar inside the 3D mansion
      SHARED_AMBIENT_TINT.setRGB(0.84, 0.865, 0.95);
    } else if (bg === 'studio3d_loop') {
      bgVideo.style.display = 'block';
      bgVideo.play().catch(() => {});
      SHARED_AMBIENT_TINT.setRGB(0.84, 0.865, 0.95);
    } else if (bg === 'lightStudio') {
      stageWrap.classList.add('bg-lightStudio');
      SHARED_AMBIENT_TINT.setRGB(1.0, 1.0, 1.0);
    } else if (bg === 'transparent') {
      stageWrap.classList.add('bg-transparent');
      SHARED_AMBIENT_TINT.setRGB(1.0, 1.0, 1.0);
    } else if (bg === 'green') {
      stageWrap.classList.add('bg-green');
      SHARED_AMBIENT_TINT.setRGB(1.0, 1.0, 1.0);
    }
  }

  window.addEventListener('resize', resize);
  resize();
  applyBackground(currentBg);
  applyCameraPreset((params.get('cam') as CameraPreset) || 'bust');

  const textures=await Promise.all(['Ivory','Winter','Tie','TieWinter'].map(async name=>{
    const tex=await new THREE.TextureLoader().loadAsync('/textures/'+name+'.png');
    tex.flipY=false;tex.colorSpace=THREE.SRGBColorSpace;tex.anisotropy=4;return tex;
  }));
  const gltfLoader = new GLTFLoader();
  const gltf = await gltfLoader.loadAsync('/model/azure_magus_vroid.glb');

  avatar = new AvatarController(gltf.scene, textures);
  scene.add(avatar.root);

  const initialOutfit: OutfitName = params.get('outfit') === 'navy' ? 'navy' : 'ivory';
  avatar.setOutfit(initialOutfit);
  updateOutfitButtons(initialOutfit);

  statusText.textContent = `VRoid 3D Ready · ${avatar.boneCount} VRM Bones`;

  // Wire UI Controls
  function updateOutfitButtons(o: OutfitName) {
    document.getElementById('outfitIvoryBtn')?.classList.toggle('active', o === 'ivory');
    document.getElementById('outfitNavyBtn')?.classList.toggle('active', o === 'navy');
  }

  function updateExprButtons(expr: ExpressionName) {
    document.querySelectorAll<HTMLButtonElement>('.exprBtn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.expr === expr);
    });
  }

  function updateActionButtons(act: ActionName) {
    document.querySelectorAll<HTMLButtonElement>('.actionBtn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.action === act);
    });
  }

  avatar.setActionListener((next) => updateActionButtons(next));
  const initialAction = (params.get('action') as ActionName) || 'idle';
  if (initialAction !== 'idle') {
    avatar.setAction(initialAction);
    updateActionButtons(initialAction);
  }

  document.querySelectorAll<HTMLButtonElement>('.camBtn').forEach((btn) => {
    btn.addEventListener('click', () => {
      applyCameraPreset((btn.dataset.cam as CameraPreset) || 'bust');
    });
  });

  document.getElementById('outfitIvoryBtn')?.addEventListener('click', () => {
    avatar?.setOutfit('ivory');
    updateOutfitButtons('ivory');
  });
  document.getElementById('outfitNavyBtn')?.addEventListener('click', () => {
    avatar?.setOutfit('navy');
    updateOutfitButtons('navy');
  });

  outlineChk.addEventListener('change', () => {
    avatar?.setOutlinesVisible(outlineChk.checked);
  });

  document.querySelectorAll<HTMLButtonElement>('.exprBtn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const expr = (btn.dataset.expr as ExpressionName) || 'neutral';
      avatar?.setExpression(expr);
      updateExprButtons(expr);
    });
  });

  document.querySelectorAll<HTMLButtonElement>('.actionBtn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const act = (btn.dataset.action as ActionName) || 'idle';
      const next: ActionName = act !== 'idle' && avatar?.getAction() === act ? 'idle' : act;
      avatar?.setAction(next, 0);
      updateActionButtons(next);
    });
  });

  bgSelect.addEventListener('change', () => applyBackground(bgSelect.value as BgMode));
  aspectSelect.addEventListener('change', () => resize());

  togglePanelBtn.addEventListener('click', () => {
    controlPanel.classList.toggle('collapsed');
    setTimeout(resize, 30);
  });

  // Local MediaPipe Face Tracking
  const tracker = new LocalFaceTracker(camVideo, privacyCanvas, (pose) => {
    avatar?.setTrackingPose(pose);
  });
  const startCamBtn = document.getElementById('startCamBtn') as HTMLButtonElement;

  const updatePrivacyVisibility = () => {
    camVideo.style.display = privacyChk.checked ? 'none' : 'block';
    privacyCanvas.style.display = privacyChk.checked ? 'block' : 'none';
  };
  privacyChk.addEventListener('change', updatePrivacyVisibility);
  updatePrivacyVisibility();

  startCamBtn.addEventListener('click', async () => {
    if (tracker.active) {
      tracker.stop();
      avatar?.setTrackingEnabled(false);
      camPreviewWrap.classList.add('hidden');
      startCamBtn.textContent = '开启本地面捕';
      startCamBtn.classList.remove('active');
      return;
    }
    try {
      startCamBtn.textContent = '启动面捕中...';
      await tracker.start();
      avatar?.setTrackingEnabled(true);
      camPreviewWrap.classList.remove('hidden');
      startCamBtn.textContent = '停止本地面捕';
      startCamBtn.classList.add('active');
    } catch (err) {
      console.error(err);
      startCamBtn.textContent = '摄像头不可用';
    }
  });

  // Dual Audio Lip-Sync + 60FPS Recording
  const lipSync = new AudioLipSync();
  const recorder = new StudioRecorder();
  const startMicBtn = document.getElementById('startMicBtn') as HTMLButtonElement;
  const audioFileInput = document.getElementById('audioFileInput') as HTMLInputElement;
  const playRecordAudioBtn = document.getElementById('playRecordAudioBtn') as HTMLButtonElement;
  const audioStatus = document.getElementById('audioStatus') as HTMLDivElement;
  const recordBtn = document.getElementById('recordBtn') as HTMLButtonElement;

  startMicBtn.addEventListener('click', async () => {
    try {
      const on = await lipSync.toggleMic();
      startMicBtn.textContent = on ? '关闭麦克风口型' : '实时麦克风口型';
      startMicBtn.classList.toggle('active', on);
    } catch (err) {
      console.error(err);
      startMicBtn.textContent = '麦克风权限失败';
    }
  });

  audioFileInput.addEventListener('change', () => {
    const f = audioFileInput.files?.[0];
    if (!f) return;
    const name = lipSync.loadFile(f);
    audioStatus.textContent = `已加载配音: ${name}`;
    playRecordAudioBtn.disabled = false;
  });

  const syncRecBtn = () => {
    recordBtn.classList.toggle('recording', recorder.isRecording);
    recordBtn.textContent = recorder.isRecording ? '■ 停止并保存 WebM' : '● 开始 60FPS 录制';
  };

  recordBtn.addEventListener('click', () => {
    if (recorder.isRecording) {
      recorder.stop();
    } else {
      recorder.start(canvas, lipSync.getAudioStream(), syncRecBtn);
    }
    syncRecBtn();
  });

  playRecordAudioBtn.addEventListener('click', async () => {
    if (!recorder.isRecording) {
      recorder.start(canvas, lipSync.getAudioStream(), syncRecBtn);
      syncRecBtn();
    }
    await lipSync.playLoadedFile(() => {
      if (recorder.isRecording) recorder.stop();
    });
  });

  document.getElementById('copyObsBtn')?.addEventListener('click', () => {
    const obsUrl = `${window.location.origin}/?obs=1&bg=transparent&outfit=${avatar?.getOutfit() ?? 'ivory'}&cam=bust`;
    navigator.clipboard?.writeText(obsUrl).catch(() => {});
    const btn = document.getElementById('copyObsBtn')!;
    btn.textContent = '已复制 OBS 链接!';
    setTimeout(() => (btn.textContent = '复制 OBS 透明源'), 1800);
  });

  // Keyboard shortcuts (1-8 expressions, Q-Y actions, O outfit toggle, H hide UI)
  const keyExprMap: Record<string, ExpressionName> = {
    '1': 'neutral',
    '2': 'happy',
    '3': 'surprised',
    '4': 'stern',
    '5': 'blink',
    '6': 'winkL',
    '7': 'talkA',
    '8': 'talkO',
  };
  const keyActionMap: Record<string, ActionName> = {
    q: 'idle',
    w: 'wave',
    e: 'think',
    r: 'cheer',
    t: 'cast',
    y: 'bow',
  };
  window.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return;
    const k = e.key.toLowerCase();
    if (e.key in keyExprMap) {
      const expr = keyExprMap[e.key];
      avatar?.setExpression(expr);
      updateExprButtons(expr);
    } else if (k in keyActionMap) {
      const act = keyActionMap[k];
      avatar?.setAction(act, 0);
      updateActionButtons(act);
    } else if (k === 'o') {
      const next: OutfitName = avatar?.getOutfit() === 'ivory' ? 'navy' : 'ivory';
      avatar?.setOutfit(next);
      updateOutfitButtons(next);
    } else if (k === 'h') {
      controlPanel.classList.toggle('collapsed');
      setTimeout(resize, 30);
    }
  });

  // Render Loop
  let lastFrame = performance.now();
  let frameCount = 0;
  let fpsTimer = lastFrame;

  function renderOneFrame(dt: number) {
    if (avatar) {
      avatar.setLipSync(lipSync.sample());
      avatar.update(dt);
      if (turntableChk.checked) {
        avatar.root.rotation.y += dt * 0.55;
      } else {
        avatar.root.rotation.y = THREE.MathUtils.lerp(avatar.root.rotation.y, 0, Math.min(1, dt * 8));
      }
    }
    controls.update();
    renderer.render(scene, camera);
  }

  function animate(now: number) {
    requestAnimationFrame(animate);
    const dt = (now - lastFrame) / 1000;
    lastFrame = now;

    renderOneFrame(dt);

    frameCount++;
    if (now - fpsTimer >= 500) {
      const fps = Math.round((frameCount * 1000) / (now - fpsTimer));
      fpsText.textContent = `${fps} FPS`;
      frameCount = 0;
      fpsTimer = now;
    }
  }
  requestAnimationFrame(animate);

  if(params.has('qa')) Object.assign(window,{frame:(yaw:number,el:number,y:number,span:number,z=0)=>{
    const dist=span>1?4.8:1.65;
    camera.fov=360/Math.PI*Math.atan(span/(2*dist));
    controls.target.set(0,y,z);
    camera.position.set(dist*Math.sin(yaw)*Math.cos(el),y+dist*Math.sin(el),z+dist*Math.cos(yaw)*Math.cos(el));
    camera.updateProjectionMatrix();controls.update();renderOneFrame(0);
    return canvas.toDataURL();
  }});
  // Expose deterministic QA hook for Playwright visual inspection
  window.__vtuber3dStudio = {
    ready: true,
    setCameraPreset: (preset) => {
      applyCameraPreset(preset);
      renderOneFrame(0.016);
    },
    setOutfit: (o) => {
      avatar?.setOutfit(o);
      updateOutfitButtons(o);
      renderOneFrame(0.016);
    },
    setExpression: (expr) => {
      avatar?.setExpression(expr);
      updateExprButtons(expr);
      renderOneFrame(0.016);
    },
    setAction: (act, atTime = 0) => {
      avatar?.setAction(act, atTime);
      updateActionButtons(act);
      renderOneFrame(0.016);
    },
    setBackground: (bg) => {
      applyBackground(bg);
      renderOneFrame(0.016);
    },
    setOutlines: (on) => {
      outlineChk.checked = on;
      avatar?.setOutlinesVisible(on);
      renderOneFrame(0.016);
    },
    setManualPose: (pose) => {
      avatar?.setManualPoseOverride(pose);
      renderOneFrame(0.016);
    },
    setPanelHidden: (hidden) => {
      controlPanel.classList.toggle('collapsed', hidden);
      document.getElementById('hudBadge')!.style.display = hidden ? 'none' : 'flex';
      togglePanelBtn.style.display = hidden ? 'none' : 'block';
      resize();
      renderOneFrame(0.016);
    },
    stepFrame: () => renderOneFrame(0.016),
    getStats: () => ({
      ready: Boolean(avatar),
      springs: avatar?.springCount ?? 0,
      outfit: avatar?.getOutfit() ?? 'ivory',
      expression: avatar?.getExpression() ?? 'neutral',
      action: avatar?.getAction() ?? 'idle',
    }),
  };
}

bootstrap().catch((err) => {
  console.error('3D Studio init failed:', err);
  const el = document.getElementById('statusText');
  if (el) el.textContent = `Init Error: ${String(err)}`;
});
