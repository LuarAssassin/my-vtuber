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
import { ACTION_META } from './engine/actionLibrary';
import { StarGift } from './engine/starGift';
import { blendFrame, fixedFrame, gestureFrame, turntableYaw } from './engine/actionCamera';

type CameraPreset = 'portrait' | 'bust' | 'face' | 'full' | 'threeQuarter' | 'side' | 'back';
type BgMode = 'studio3d' | 'studio3d_loop' | 'lightStudio' | 'transparent' | 'green';

const CAMERA_PRESETS: Record<CameraPreset, { pos: [number, number, number]; target: [number, number, number]; fov: number }> = {
  portrait:     { pos: [.312, 1.472, 1.646], target: [0, 1.335, .028], fov: 20.55 },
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
  const atelier = params.has('edition') ? params.get('edition')==='atelier' : params.get('look')!=='classic';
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
  // Standard PBR on the clasp needs actual lights. The cel materials keep their own ramps.
  const softbox = new THREE.DirectionalLight(0xfff0dc, 2.3);
  softbox.position.set(2, 3, 4);
  const edge = new THREE.DirectionalLight(0x99ccff, 1.65);
  edge.position.set(-3, 1, 1);
  scene.add(softbox, edge);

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

  let framing:CameraPreset=atelier && !obsMode?'portrait':'bust';
  const composition=fixedFrame();
  let outgoingFrame:ReturnType<typeof fixedFrame>|undefined;
  let trackGestures=false;
  function resetComposition() {
    outgoingFrame=undefined;
    Object.assign(composition,fixedFrame());
    camera.zoom=1;
    camera.clearViewOffset();
  }
  function composeGesture(dt:number) {
    if(!avatar)return;
    const act=avatar.getAction();
    const target=trackGestures?gestureFrame(framing,camera.aspect,act,
        avatar.getActionTime(),ACTION_META[act].duration):fixedFrame();
    const blend=avatar.getGestureBlend();
    if(trackGestures && blend<1) {
      if(!outgoingFrame || !blend)outgoingFrame={...composition};
      for(const key of ['x','y','scale'] as const){
        target[key]=THREE.MathUtils.lerp(outgoingFrame[key],target[key],blend);
      }
    }else outgoingFrame=undefined;
    blendFrame(composition,target,dt);
    const {x,y,scale}=composition;
    if(scale===1 && !x && !y) {
      if(camera.view?.enabled)resetComposition();
      return;
    }
    camera.zoom=1/scale;
    camera.setViewOffset(camera.aspect,1,x/scale,y/scale,camera.aspect,1);
  }
  function applyCameraPreset(preset: CameraPreset) {
    if(!Object.hasOwn(CAMERA_PRESETS,preset))preset=atelier?'portrait':'bust';
    framing=preset;
    trackGestures=atelier && params.get('reframe')!=='0';
    resetComposition();
    avatar?.setPortraitFraming(preset==='portrait');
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
  applyCameraPreset((params.get('cam') as CameraPreset) || framing);

  const folder = atelier ? 'atelier/' : '';
  const textures=await Promise.all(['Ivory','Winter','Tie','TieWinter'].map(async name=>{
    const tex=await new THREE.TextureLoader().loadAsync('/textures/'+folder+name+'.png');
    tex.flipY=false;tex.colorSpace=THREE.SRGBColorSpace;tex.anisotropy=4;return tex;
  }));
  const gltfLoader = new GLTFLoader();
  const [gltf, pin] = await Promise.all([
    gltfLoader.loadAsync('/model/'+folder+'azure_magus_vroid.glb'),
    atelier ? null : gltfLoader.loadAsync('/model/astrolabe.glb').catch(err => {
      console.warn('Hair clasp unavailable', err);
      return null;
    }),
  ]);

  avatar = new AvatarController(gltf.scene, textures, atelier);
  avatar.setPortraitFraming(framing==='portrait');
  controls.addEventListener('start',()=>{
    trackGestures=false;
    avatar?.setPortraitFraming(false);
  });
  scene.add(avatar.root);
  const gift=avatar.starlight && params.get('gift')!=='0'
      ? new StarGift(avatar.root,avatar.starlight) : null;
  if(gift)scene.add(gift.root);
  if(gift)document.querySelector<HTMLButtonElement>('[data-action="cast"]')!.textContent='T · 送星';
  if (pin) avatar.attachClasp(pin.scene);
  const portraitChk = document.querySelector<HTMLInputElement>('#portraitChk')!;
  if(atelier && portraitChk.nextElementSibling)portraitChk.nextElementSibling.textContent='直播光影 · 晶瞳与发丝反光';
  portraitChk.checked = params.get('look') !== 'classic';
  avatar.setPortrait(portraitChk.checked);
  portraitChk.addEventListener('change', () => avatar?.setPortrait(portraitChk.checked));

  const initialOutfit: OutfitName = (params.get('outfit') ?? (atelier?'navy':'ivory')) === 'navy' ? 'navy' : 'ivory';
  avatar.setOutfit(initialOutfit);
  updateOutfitButtons(initialOutfit);

  // Include the transparent glow and the faceted metal in shader compilation.
  if(gift){
    gift.update(1.28,camera);
    await renderer.compileAsync(scene,camera);
    gift.update(0,camera);
  }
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
    updateActionButtons(avatar.getAction());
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
  const calibrateBtn = document.querySelector<HTMLButtonElement>('#calibrateBtn')!;
  const followBtn = document.querySelector<HTMLButtonElement>('#followBtn')!;
  let follow = params.get('follow') === '1';
  function syncFollow() {
    followBtn.classList.toggle('active', follow);
    followBtn.setAttribute('aria-pressed', String(follow));
    followBtn.textContent = follow ? '停止鼠标跟随' : '鼠标跟随';
    if (!follow) avatar?.lookAtPointer(0, 0);
  }
  syncFollow();
  followBtn.addEventListener('click', () => { follow = !follow; syncFollow(); });
  canvas.addEventListener('pointermove', ev => {
    if (!follow || ev.buttons || tracker.active) return;
    const r = canvas.getBoundingClientRect();
    avatar?.lookAtPointer(2 * (ev.clientX - r.left) / r.width - 1, 1 - 2 * (ev.clientY - r.top) / r.height);
  });
  canvas.addEventListener('pointerleave', () => avatar?.lookAtPointer(0, 0));
  let resetCalibration = 0;
  calibrateBtn.addEventListener('click', () => {
    calibrateBtn.textContent = tracker.calibrate() ? '已校准' : '正视镜头后重试';
    window.clearTimeout(resetCalibration);
    resetCalibration = window.setTimeout(() => { calibrateBtn.textContent = '正脸校准'; }, 1900);
  });

  const updatePrivacyVisibility = () => {
    camVideo.style.display = privacyChk.checked ? 'none' : 'block';
    privacyCanvas.style.display = privacyChk.checked ? 'block' : 'none';
  };
  privacyChk.addEventListener('change', updatePrivacyVisibility);
  updatePrivacyVisibility();

  function resetCameraUI(message: string) {
    avatar?.setTrackingEnabled(false);
    calibrateBtn.disabled = true;
    calibrateBtn.textContent = '正脸校准';
    followBtn.disabled = false;
    camPreviewWrap.classList.add('hidden');
    startCamBtn.textContent = message;
    startCamBtn.classList.remove('active');
  }
  tracker.onDisconnect = () => resetCameraUI('摄像头已断开，重试');
  startCamBtn.addEventListener('click', async () => {
    if (tracker.active) {
      tracker.stop();
      resetCameraUI('开启本地面捕');
      return;
    }
    try {
      startCamBtn.disabled = true;
      startCamBtn.textContent = '启动面捕中...';
      await tracker.start();
      follow = false;
      syncFollow();
      followBtn.disabled = true;
      calibrateBtn.disabled = false;
      avatar?.setTrackingEnabled(true);
      camPreviewWrap.classList.remove('hidden');
      startCamBtn.textContent = '停止本地面捕';
      startCamBtn.classList.add('active');
    } catch (err) {
      console.error(err);
      startCamBtn.textContent = '摄像头不可用';
    } finally {
      startCamBtn.disabled = false;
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
  let preparing = false;
  let captureId = 0;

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
    playRecordAudioBtn.disabled = preparing;
  });

  const syncRecBtn = () => {
    recordBtn.disabled = preparing;
    playRecordAudioBtn.disabled = preparing || !audioFileInput.files?.length;
    recordBtn.classList.toggle('recording', recorder.isRecording);
    recordBtn.textContent = preparing ? '准备录制…' :
      recorder.isRecording ? '■ 停止并保存 WebM' : '● 开始 60FPS 录制';
  };

  const beginCapture = async () => {
    if (preparing || recorder.isRecording) return false;
    preparing = true;
    syncRecBtn();
    try {
      await recorder.prepare(canvas);
      recorder.start(canvas, lipSync.getAudioStream(), syncRecBtn);
      captureId++;
      return true;
    } catch {
      audioStatus.textContent = '无法开始录制，请检查浏览器的 WebM 录制支持';
      return false;
    } finally {
      preparing = false;
      syncRecBtn();
    }
  };

  recordBtn.addEventListener('click', () => {
    if (recorder.isRecording) {
      recorder.stop();
    } else {
      void beginCapture();
    }
  });

  playRecordAudioBtn.addEventListener('click', async () => {
    const startedHere = !recorder.isRecording;
    if (startedHere && !await beginCapture()) return;
    const id = captureId;
    try {
      await lipSync.playLoadedFile(() => {
        if (recorder.isRecording && id === captureId) recorder.stop();
      });
    } catch {
      if (startedHere && id === captureId) recorder.stop();
      audioStatus.textContent = '配音播放失败，请检查音频文件';
    }
  });

  document.getElementById('copyObsBtn')?.addEventListener('click', () => {
    const obsUrl = `${window.location.origin}/?obs=1&bg=transparent&outfit=${avatar?.getOutfit() ?? 'ivory'}&cam=${framing}`
      + (atelier ? '&edition=atelier' : '&edition=original')
      + (portraitChk.checked ? '' : '&look=classic');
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
    if (e.repeat || e.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target instanceof HTMLElement && (e.target.isContentEditable || e.target.matches('input,select,textarea'))) return;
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
      avatar.setLipSync(lipSync.sample(dt));
      avatar.update(dt);
      avatar.root.rotation.y = turntableYaw(avatar.root.rotation.y, turntableChk.checked, dt);
    }
    controls.update();
    composeGesture(dt);
    if(gift&&avatar)gift.update(avatar.getAction()==='cast'?avatar.getActionTime():0,camera);
    renderer.render(scene, camera);
  }

  let replaying = false;
  function animate(now: number) {
    requestAnimationFrame(animate);
    if (replaying) return;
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

  if(params.has('qa')) Object.assign(window,{
    rigForQa:()=>({avatar,camera,composeGesture,resetComposition,renderOneFrame,gift}),
    probe:(x:number,y:number)=>{
      if(!avatar)return [];
      const ray=new THREE.Raycaster();
      ray.setFromCamera(new THREE.Vector2(2*x-1,1-2*y),camera);
      const hits=ray.intersectObject(avatar.root,true);
      return hits.flatMap(h=>{
        const m=h.object;
        if(!(m instanceof THREE.SkinnedMesh)||!h.face||!m.material.name)return [];
        const ids=[h.face.a,h.face.b,h.face.c];
        const triangle=ids.map(i=>new THREE.Vector3().fromBufferAttribute(m.geometry.attributes.position,i));
        const at=new THREE.Vector3().add(triangle[0]).add(triangle[1]).add(triangle[2]).multiplyScalar(1000/3);
        return [{id:m.material.name,face:h.faceIndex,bind:at.toArray().map(n=>Math.round(n)),
                 uv:h.uv?.toArray().map(n=>Number(n.toFixed(3))),dist:Math.round(1000*h.distance)}];
      }).slice(0,6);
    },
    sampleAction:(action:ActionName,time:number)=>{
      if(!avatar || tracker.active)return;
      replaying=true;
      avatar.setManualPoseOverride(null);
      avatar.setTrackingEnabled(false);
      avatar.setExpression('neutral');
      avatar.resetClock();
      avatar.setAction(action);
      resetComposition();
      for(let i=0;i<Math.round(time*60);i++){
        avatar.update(1/60);
        if(trackGestures)composeGesture(1/60);
      }
      renderOneFrame(0);
    },
    // Deterministic capture of synthetic tracking samples without acquiring devices.
    replayPose:(pose:TrackingPose|null,dt=1/30)=>{
      if (tracker.active || !avatar) return;
      if (replaying !== !!pose) {
        avatar.setTrackingEnabled(!!pose);
        avatar.resetClock();
      }
      replaying = !!pose;
      if (pose) avatar.setTrackingPose(pose);
      else lastFrame=performance.now();
      renderOneFrame(dt);
    },
    frame:(yaw:number,el:number,y:number,span:number,z=0,read=true,x=0)=>{
    trackGestures=false;
    resetComposition();
    const dist=span>1?4.8:1.65;
    camera.fov=360/Math.PI*Math.atan(span/(2*dist));
    controls.target.set(x,y,z);
    camera.position.set(x+dist*Math.sin(yaw)*Math.cos(el),y+dist*Math.sin(el),z+dist*Math.cos(yaw)*Math.cos(el));
    camera.updateProjectionMatrix();controls.update();renderOneFrame(0);
    return read?canvas.toDataURL():'';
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
