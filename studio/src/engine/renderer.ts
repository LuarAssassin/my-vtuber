/**
 * Zero-SDK WebGL2 Live2D Rendering Engine (v3 — Commercial Broadcast Grade)
 * - Premultiplied-alpha WebGL2 pipeline + RGB-bled textures (zero bilinear dark/white fringes)
 * - Unified model-space ambient lighting gradient (v_modelUv — zero per-layer UV seams!)
 * - Two-pass Hardware Stencil Eye Masking (stencil-only pass + silky anti-aliased sclera pass!)
 * - True Live2D upper-eyelid-drop Bezier deformation on BOTH sclera & arch-flattening upper lash
 * - Crisp zero-ghosting blink crossfade strictly in [0.03..0.09] (zero double lashes at 0.18!)
 * - Framed anime dizzy eyes (spinning centered spiral clipped cleanly inside sclera + lashes)
 * - True WebGL Multiply shading pass for head-masked Magus Gloom (luminous anime shadow, never flat gray!)
 * - Tightly coupled braid/ribbon depth + neck counter-tracking (zero chin/braid detachment)
 */
import {
  type BezierGridCache,
  clamp,
  createBezierGridCache,
  evaluateBezierMesh,
  initControlGrid,
  lerp,
  rotatePointAround,
} from './math';
import type { PhysicsState } from './physics';
import type { LayerMeta, Live2DParams, OutfitId, RigManifest } from './types';

const VERT_SRC = `#version 300 es
precision highp float;
in vec2 a_pos;
in vec2 a_uv;
uniform vec2 u_modelSize;
uniform vec2 u_viewSize;
uniform vec2 u_offset;
uniform float u_scale;
out vec2 v_uv;
out vec2 v_modelUv;

void main() {
  vec2 centered = a_pos - u_modelSize * 0.5;
  vec2 screen = centered * u_scale + u_viewSize * 0.5 + u_offset;
  vec2 ndc = vec2(
    (screen.x / u_viewSize.x) * 2.0 - 1.0,
    1.0 - (screen.y / u_viewSize.y) * 2.0
  );
  gl_Position = vec4(ndc, 0.0, 1.0);
  v_uv = a_uv;
  v_modelUv = clamp(a_pos / u_modelSize, 0.0, 1.0);
}
`;

// Premultiplied-alpha fragment shader with unified model-space ambient light harmony!
const FRAG_SRC = `#version 300 es
precision highp float;
in vec2 v_uv;
in vec2 v_modelUv;
uniform sampler2D u_tex;
uniform float u_opacity;
uniform float u_stencilWrite;
uniform float u_ambientHarmony;
uniform float u_deskShadow;
out vec4 outColor;

void main() {
  vec4 tex = texture(u_tex, v_uv);
  float a = tex.a * u_opacity;
  if (u_stencilWrite > 0.5) {
    if (tex.a < 0.35) discard;
  } else {
    if (a < 0.003) discard;
  }
  vec3 pmRgb = tex.rgb * u_opacity;
  if (u_ambientHarmony > 0.001) {
    // Unified model-space warm-left desk lamp -> cool-right midnight library light gradient
    vec3 coolMidnight = pmRgb * vec3(0.89, 0.93, 1.03);
    float warmFactor = clamp(1.0 - v_modelUv.x * 1.25, 0.0, 1.0) * 0.28;
    vec3 warmLamp = pmRgb * vec3(1.04, 0.96, 0.88);
    vec3 harmonized = mix(coolMidnight, warmLamp, warmFactor);
    // Subtle lower-body contact shadow behind foreground desk when enabled
    if (u_deskShadow > 0.5) {
      float lowerFade = smoothstep(0.66, 0.92, v_modelUv.y);
      harmonized *= mix(1.0, 0.78, lowerFade * 0.85);
    }
    pmRgb = mix(pmRgb, harmonized, u_ambientHarmony);
  }
  outColor = vec4(pmRgb, a);
}
`;

interface LoadedLayer {
  meta: LayerMeta;
  tex: WebGLTexture;
}

export interface CameraView {
  zoom: number;
  panX: number;
  panY: number;
  ambientHarmony: number; // 0..1
  deskShadow?: boolean;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

export class WebGL2Live2DRenderer {
  private gl: WebGL2RenderingContext;
  private program: WebGLProgram;
  private vao: WebGLVertexArrayObject;
  private posBuf: WebGLBuffer;
  private gridCache: BezierGridCache;
  private cpScratch: Float32Array;
  private posScratch: Float32Array;

  private uModelSize: WebGLUniformLocation;
  private uViewSize: WebGLUniformLocation;
  private uOffset: WebGLUniformLocation;
  private uScale: WebGLUniformLocation;
  private uTex: WebGLUniformLocation;
  private uOpacity: WebGLUniformLocation;
  private uStencilWrite: WebGLUniformLocation;
  private uAmbientHarmony: WebGLUniformLocation;
  private uDeskShadow: WebGLUniformLocation;

  public manifest!: RigManifest;
  private layers: LoadedLayer[] = [];
  private layerMap = new Map<string, LoadedLayer>();

  constructor(private canvas: HTMLCanvasElement) {
    const gl = canvas.getContext('webgl2', {
      alpha: true,
      stencil: true,
      antialias: true,
      premultipliedAlpha: true,
      preserveDrawingBuffer: true,
    });
    if (!gl) {
      throw new Error('WebGL2 with Stencil Buffer is required but unavailable.');
    }
    this.gl = gl;

    this.program = this.createProgram(VERT_SRC, FRAG_SRC);
    this.uModelSize = gl.getUniformLocation(this.program, 'u_modelSize')!;
    this.uViewSize = gl.getUniformLocation(this.program, 'u_viewSize')!;
    this.uOffset = gl.getUniformLocation(this.program, 'u_offset')!;
    this.uScale = gl.getUniformLocation(this.program, 'u_scale')!;
    this.uTex = gl.getUniformLocation(this.program, 'u_tex')!;
    this.uOpacity = gl.getUniformLocation(this.program, 'u_opacity')!;
    this.uStencilWrite = gl.getUniformLocation(this.program, 'u_stencilWrite')!;
    this.uAmbientHarmony = gl.getUniformLocation(this.program, 'u_ambientHarmony')!;
    this.uDeskShadow = gl.getUniformLocation(this.program, 'u_deskShadow')!;

    this.gridCache = createBezierGridCache(12, 12);
    this.cpScratch = new Float32Array(32);
    this.posScratch = new Float32Array(this.gridCache.vertexCount * 2);

    const vao = gl.createVertexArray()!;
    gl.bindVertexArray(vao);

    const posBuf = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, posBuf);
    gl.bufferData(gl.ARRAY_BUFFER, this.posScratch.byteLength, gl.DYNAMIC_DRAW);
    const aPos = gl.getAttribLocation(this.program, 'a_pos');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    const uvBuf = gl.createBuffer()!;
    gl.bindBuffer(gl.ARRAY_BUFFER, uvBuf);
    gl.bufferData(gl.ARRAY_BUFFER, this.gridCache.uvs, gl.STATIC_DRAW);
    const aUv = gl.getAttribLocation(this.program, 'a_uv');
    gl.enableVertexAttribArray(aUv);
    gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 0, 0);

    const idxBuf = gl.createBuffer()!;
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, idxBuf);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, this.gridCache.indices, gl.STATIC_DRAW);

    gl.bindVertexArray(null);
    this.vao = vao;
    this.posBuf = posBuf;
  }

  private compileShader(type: number, src: string): WebGLShader {
    const gl = this.gl;
    const sh = gl.createShader(type)!;
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
      throw new Error(`Shader compile error: ${gl.getShaderInfoLog(sh)}`);
    }
    return sh;
  }

  private createProgram(vs: string, fs: string): WebGLProgram {
    const gl = this.gl;
    const p = gl.createProgram()!;
    gl.attachShader(p, this.compileShader(gl.VERTEX_SHADER, vs));
    gl.attachShader(p, this.compileShader(gl.FRAGMENT_SHADER, fs));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      throw new Error(`Program link error: ${gl.getProgramInfoLog(p)}`);
    }
    return p;
  }

  async loadModel(manifestUrl = '/model/rig_manifest.json'): Promise<RigManifest> {
    const res = await fetch(`${manifestUrl}?v=${Date.now()}`);
    if (!res.ok) throw new Error(`Failed to load rig manifest: ${res.status}`);
    this.manifest = (await res.json()) as RigManifest;

    const gl = this.gl;
    const baseUrl = manifestUrl.substring(0, manifestUrl.lastIndexOf('/') + 1);
    const cacheBust = `?v=${Date.now()}`;

    const loaded = await Promise.all(
      this.manifest.layers.map(async (meta) => {
        const img = await new Promise<HTMLImageElement>((resolve, reject) => {
          const el = new Image();
          el.crossOrigin = 'anonymous';
          el.onload = () => resolve(el);
          el.onerror = () => reject(new Error(`Failed to load layer texture: ${meta.file}`));
          el.src = baseUrl + meta.file + cacheBust;
        });
        const tex = gl.createTexture()!;
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.generateMipmap(gl.TEXTURE_2D);
        return { meta, tex } as LoadedLayer;
      })
    );

    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    loaded.sort((a, b) => a.meta.zOrder - b.meta.zOrder);
    this.layers = loaded;
    this.layerMap.clear();
    for (const l of loaded) this.layerMap.set(l.meta.id, l);
    return this.manifest;
  }

  private drawLayerGrid(layer: LoadedLayer, cp: Float32Array, opacity: number, stencilWrite = false): void {
    if (opacity <= 0.004) return;
    const gl = this.gl;
    evaluateBezierMesh(this.gridCache, cp, this.posScratch);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.posBuf);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.posScratch);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, layer.tex);
    gl.uniform1i(this.uTex, 0);
    gl.uniform1f(this.uOpacity, clamp(opacity, 0, 1));
    gl.uniform1f(this.uStencilWrite, stencilWrite ? 1.0 : 0.0);
    gl.drawElements(gl.TRIANGLES, this.gridCache.indexCount, gl.UNSIGNED_SHORT, 0);
  }

  private transformControlGrid(
    cp: Float32Array,
    tx: number,
    ty: number,
    pivotX: number,
    pivotY: number,
    rotRad: number,
    scaleX = 1,
    scaleY = 1
  ): void {
    for (let k = 0; k < 16; k++) {
      let x = pivotX + (cp[k * 2] - pivotX) * scaleX;
      let y = pivotY + (cp[k * 2 + 1] - pivotY) * scaleY;
      if (Math.abs(rotRad) > 1e-5) {
        [x, y] = rotatePointAround(x, y, pivotX, pivotY, rotRad);
      }
      cp[k * 2] = x + tx;
      cp[k * 2 + 1] = y + ty;
    }
  }

  private applyPendulumBend(
    cp: Float32Array,
    seg1: number,
    seg2: number,
    bendAmpPx: number,
    verticalLiftPx = 0,
    invertVertical = false
  ): void {
    const rowFactors = invertVertical ? [1.0, 0.55, 0.18, 0.0] : [0.0, 0.18, 0.58, 1.0];
    for (let j = 0; j < 4; j++) {
      const f = rowFactors[j];
      const dx = (seg1 * f * 0.65 + seg2 * f * f * 0.85) * bendAmpPx;
      const dy = -Math.abs(seg1) * f * bendAmpPx * 0.1 + verticalLiftPx * f;
      for (let i = 0; i < 4; i++) {
        const idx = (j * 4 + i) * 2;
        cp[idx] += dx;
        cp[idx + 1] += dy;
      }
    }
  }

  /**
   * True Live2D upper-eyelid-drop Bezier deformation for the sclera mask:
   * Strictly anchors ONLY row j===3 at the lower lash line, while rows j=0, 1, 2
   * smoothly collapse down toward the closed eyelid line!
   */
  private applyEyelidDropToSclera(cp: Float32Array, closeFrac: number, smileLift: number, wideBoost: number): void {
    const topY = cp[1];
    const bottomY = cp[3 * 4 * 2 + 1];
    const h = Math.max(1, bottomY - topY);
    const closedLineY = bottomY - h * (0.24 + smileLift * 0.12);

    for (let j = 0; j < 4; j++) {
      const v = j / 3; // 0 = top, 1/3, 2/3, 1 = bottom
      for (let i = 0; i < 4; i++) {
        const u = i / 3;
        const idx = (j * 4 + i) * 2;
        const archCenter = 1.0 - Math.pow((u - 0.5) * 2, 2);
        const yOrig = cp[idx + 1];

        if (j === 3) {
          // Bottom row stays anchored on lower lash line (slight upward smile lift only)
          cp[idx + 1] = yOrig - smileLift * 2.5 * archCenter;
        } else {
          // Rows j=0, 1, 2 collapse smoothly down to closedLineY as closeFrac -> 1!
          const targetY = lerp(closedLineY - 1.2 * archCenter, bottomY - smileLift * 2.2 * archCenter, v * 0.35);
          let yNew = lerp(yOrig, targetY, closeFrac);
          if (wideBoost > 0 && j < 2) {
            yNew -= wideBoost * (1.0 - v) * 4.2 * (0.4 + 0.6 * archCenter);
          }
          cp[idx + 1] = yNew;
        }
      }
    }
  }

  /**
   * Arch-flattening Bezier upper-eyelash deformation:
   * Drops center columns (i=1, 2) MORE than outer/inner corners (i=0, 3), smoothly
   * flattening the open-eye rainbow arch into a sleek horizontal/gently-curved closing lid
   * that tracks the top contour of the sclera with zero droopy corner poke!
   */
  private applyEyelidDropToUpperLash(cp: Float32Array, closeFrac: number, wideBoost: number): void {
    const topY = cp[1];
    const bottomY = cp[3 * 4 * 2 + 1];
    const h = Math.max(1, bottomY - topY);
    const midY = (topY + bottomY) * 0.5;

    for (let j = 0; j < 4; j++) {
      const v = j / 3;
      for (let i = 0; i < 4; i++) {
        const u = i / 3;
        const idx = (j * 4 + i) * 2;
        const archCenter = 1.0 - Math.pow((u - 0.5) * 2, 2); // 1 at center, 0 at corners
        // Compensate cubic Bezier Bernstein averaging so upper lash bottom ALWAYS overlaps sclera top by +1.4px!
        const dropPx = closeFrac * (13.5 + 16.8 * archCenter) - wideBoost * (1.8 + 2.4 * archCenter);
        // Compress vertical height of lash arch gently around its local center as it flattens
        const yCentered = cp[idx + 1] - midY;
        const localScaleY = lerp(1.0, 0.52 + 0.12 * (1.0 - archCenter), closeFrac) + wideBoost * 0.08;
        // Slightly tuck lower-outer corners upward as lid closes so outer wing stays sleek
        const cornerLift = (1.0 - archCenter) * v * closeFrac * h * 0.14;
        cp[idx + 1] = midY + yCentered * localScaleY + dropPx - cornerLift;
      }
    }
  }

  private applyHead25D(
    cp: Float32Array,
    headCx: number,
    headCy: number,
    yaw: number,
    pitch: number,
    depthZ: number
  ): void {
    const yawShift = yaw * (7.5 + depthZ * 17.5);
    const pitchShift = pitch * (8.5 + depthZ * 10.5);
    const perspX = 1.0 - Math.abs(yaw) * (0.042 - depthZ * 0.012);
    const perspY = 1.0 - Math.abs(pitch) * 0.032;

    for (let k = 0; k < 16; k++) {
      const x = cp[k * 2];
      const y = cp[k * 2 + 1];
      const dx = x - headCx;
      const dy = y - headCy;
      const curveY = (dx / 115) * yaw * pitch * 3.8 + ((dx * dx) / 26000) * pitch * 4.2;
      const curveX = (dy / 140) * yaw * 2.4;
      const sideScale = 1.0 - clamp((dx / 125) * yaw * 0.125, -0.14, 0.14);
      cp[k * 2] = headCx + dx * perspX * sideScale + yawShift + curveX;
      cp[k * 2 + 1] = headCy + dy * perspY + pitchShift + curveY;
    }
  }

  render(params: Live2DParams, physics: PhysicsState, outfit: OutfitId, camera: CameraView): void {
    if (!this.manifest || this.layers.length === 0) return;

    const gl = this.gl;
    const vw = this.canvas.width;
    const vh = this.canvas.height;
    gl.viewport(0, 0, vw, vh);
    gl.clearColor(0, 0, 0, 0);
    gl.clearStencil(0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);

    gl.useProgram(this.program);
    gl.bindVertexArray(this.vao);
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    const mw = this.manifest.canvas.width;
    const mh = this.manifest.canvas.height;
    const baseScale = (vh / mh) * 0.98 * camera.zoom;

    gl.uniform2f(this.uModelSize, mw, mh);
    gl.uniform2f(this.uViewSize, vw, vh);
    gl.uniform2f(this.uOffset, camera.panX * vw * 0.5, camera.panY * vh * 0.5);
    gl.uniform1f(this.uScale, baseScale);
    gl.uniform1f(this.uAmbientHarmony, camera.ambientHarmony);
    gl.uniform1f(this.uDeskShadow, camera.deskShadow ? 1.0 : 0.0);

    const [bodyPx, bodyPy] = this.manifest.pivots.body;
    const [neckPx, neckPy] = this.manifest.pivots.neck;
    const [headPx, headPy] = this.manifest.pivots.head;
    const headCx = 432;
    const headCy = 340;

    const breathPhase = (params.breath - 0.5) * 2.0;
    const bodyRot = params.bodyAngleZ * 0.08 + params.headRoll * 0.03;
    const bodyTx = params.bodyAngleX * 13.0 + params.headYaw * 5.5;
    const bodyTy = -breathPhase * 4.2;
    const bodyScaleX = 1.0 + breathPhase * 0.008;
    const bodyScaleY = 1.0 + breathPhase * 0.01;

    const [neckBaseX, neckBaseY] = rotatePointAround(neckPx, neckPy, bodyPx, bodyPy, bodyRot);
    const neckTx = neckBaseX - neckPx + bodyTx;
    const neckTy = neckBaseY - neckPy + bodyTy;
    const neckRot = bodyRot + params.headRoll * 0.08;

    const [headBaseX, headBaseY] = rotatePointAround(headPx, headPy, neckPx, neckPy, neckRot);
    const headTx = headBaseX - headPx + neckTx + params.headYaw * 2.5;
    const headTy = headBaseY - headPy + neckTy + params.headPitch * 4.0 - breathPhase * 1.4;
    const headRot = neckRot + params.headRoll * 0.22;

    const cp = this.cpScratch;

    const applyBodyChain = (layer: LoadedLayer, extraDx = 0, extraDy = 0, extraRot = 0) => {
      initControlGrid(cp, layer.meta.x, layer.meta.y, layer.meta.w, layer.meta.h);
      if (Math.abs(extraRot) > 1e-4) {
        this.transformControlGrid(cp, 0, 0, layer.meta.pivot[0], layer.meta.pivot[1], extraRot);
      }
      this.transformControlGrid(cp, bodyTx + extraDx, bodyTy + extraDy, bodyPx, bodyPy, bodyRot, bodyScaleX, bodyScaleY);
    };

    const applyHeadChain = (layer: LoadedLayer, depthZ: number, preDeform?: () => void) => {
      initControlGrid(cp, layer.meta.x, layer.meta.y, layer.meta.w, layer.meta.h);
      if (preDeform) preDeform();
      this.applyHead25D(cp, headCx, headCy, params.headYaw, params.headPitch, depthZ);
      this.transformControlGrid(cp, headTx, headTy, headPx, headPy, headRot);
    };

    const EYE_DEPTH = 0.36;

    const drawRiggedEye = (side: 'l' | 'r') => {
      const open = clamp(side === 'l' ? params.eyeLOpen : params.eyeROpen, 0, 1.15);
      const [ecx, ecy] = side === 'l' ? this.manifest.pivots.eyeL : this.manifest.pivots.eyeR;
      const scleraLayer = this.layerMap.get(`eye_sclera_${side}`);
      const irisLayer = this.layerMap.get(`eye_iris_${side}`);
      const sparkleLayer = this.layerMap.get(`eye_sparkle_${side}`);
      const dizzyLayer = this.layerMap.get(`fx_dizzy_${side}`);
      const lowerLashLayer = this.layerMap.get(`eye_lower_lash_${side}`);
      const upperLashLayer = this.layerMap.get(`eye_upper_lash_${side}`);
      const closedNeutralLayer = this.layerMap.get(`eye_closed_neutral_${side}`);
      const closedSmileLayer = this.layerMap.get(`eye_closed_smile_${side}`);

      const dizzyAmt = clamp(params.fxDizzy, 0, 1);

      // Narrow, ultra-clean blink crossfade strictly in [0.03..0.09] so 0.18 has ZERO double lashes!
      const closedFade = dizzyAmt > 0.5 ? 0.0 : 1.0 - smoothstep(0.03, 0.09, open);
      const openEyeVis = 1.0 - closedFade;
      const closedEyeVis = closedFade;

      const effectiveOpen = dizzyAmt > 0.5 ? Math.max(open, 1.0) : open;
      const closeFrac = clamp((1.0 - Math.min(effectiveOpen, 1.0)) / 0.92, 0, 1);
      const wideBoost = Math.max(0, effectiveOpen - 1.0);
      const smileLift = clamp(params.eyeSmile, 0, 1);

      // 1) OPEN / HALF-CLOSED / FRAMED-DIZZY EYE (Two-Pass Stencil + Anti-Aliased Sclera!)
      if (openEyeVis > 0.01 && scleraLayer && irisLayer) {
        gl.enable(gl.STENCIL_TEST);
        gl.clearStencil(0);
        gl.clear(gl.STENCIL_BUFFER_BIT);

        // Pass A1: Stencil-only write (colorMask=false -> zero jagged discard on visible sclera!)
        gl.colorMask(false, false, false, false);
        gl.stencilFunc(gl.ALWAYS, 1, 0xff);
        gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE);
        applyHeadChain(scleraLayer, EYE_DEPTH, () => {
          this.applyEyelidDropToSclera(cp, closeFrac, smileLift, wideBoost);
        });
        this.drawLayerGrid(scleraLayer, cp, 1.0, true);

        // Pass A2: Silky anti-aliased sclera color draw (u_stencilWrite = 0.0!)
        gl.colorMask(true, true, true, true);
        gl.stencilFunc(gl.ALWAYS, 1, 0xff);
        gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);
        this.drawLayerGrid(scleraLayer, cp, openEyeVis, false);

        // Pass B: Clipped interior strictly where Stencil == 1!
        gl.stencilFunc(gl.EQUAL, 1, 0xff);
        gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);

        const irisVis = openEyeVis * (1.0 - dizzyAmt);
        if (irisVis > 0.01) {
          // Tamed natural gaze travel so iris stays gracefully framed inside the eye opening!
          const gazeX = clamp(params.eyeBallX, -1, 1) * 5.6 + params.headYaw * 1.8;
          const gazeY = clamp(params.eyeBallY, -1, 1) * 3.6 + params.headPitch * 1.2;
          const irisBounce = 1.0 + physics.eyeBounce * 0.14;

          applyHeadChain(irisLayer, EYE_DEPTH, () => {
            this.transformControlGrid(cp, gazeX, gazeY + closeFrac * 1.8, ecx, ecy, 0, irisBounce, irisBounce);
          });
          this.drawLayerGrid(irisLayer, cp, irisVis);

          if (params.fxSparkle > 0.02 && sparkleLayer) {
            const pulse = 0.94 + 0.09 * Math.sin(performance.now() * 0.008);
            applyHeadChain(sparkleLayer, EYE_DEPTH, () => {
              this.transformControlGrid(cp, gazeX, gazeY + closeFrac * 1.8, ecx, ecy, 0, pulse, pulse);
            });
            this.drawLayerGrid(sparkleLayer, cp, irisVis * params.fxSparkle);
          }
        }

        // Framed Anime Dizzy Swirl clipped cleanly inside the white sclera!
        if (dizzyAmt > 0.02 && dizzyLayer) {
          applyHeadChain(dizzyLayer, EYE_DEPTH, () => {
            const spin = performance.now() * 0.005 * (side === 'l' ? 1 : -1);
            this.transformControlGrid(cp, 0, 0, ecx, ecy, spin);
          });
          this.drawLayerGrid(dizzyLayer, cp, openEyeVis * dizzyAmt);
        }

        gl.disable(gl.STENCIL_TEST);

        // Pass C: Anchored crisp lower lash
        if (lowerLashLayer) {
          applyHeadChain(lowerLashLayer, EYE_DEPTH, () => {
            this.transformControlGrid(cp, 0, -smileLift * 2.0, ecx, ecy + 13, 0, 1.0, 1.0);
          });
          this.drawLayerGrid(lowerLashLayer, cp, openEyeVis);
        }

        // Pass D: Arch-flattening Bezier upper lash tracking top sclera edge smoothly!
        if (upperLashLayer) {
          applyHeadChain(upperLashLayer, EYE_DEPTH, () => {
            this.applyEyelidDropToUpperLash(cp, closeFrac, wideBoost);
          });
          this.drawLayerGrid(upperLashLayer, cp, openEyeVis);
        }
      }

      // 2) FULLY CLOSED EYE: Symmetric calm neutral blink OR happy curved smile eye!
      if (closedEyeVis > 0.01) {
        const smileWeight = smoothstep(0.25, 0.75, smileLift);
        const neutralWeight = 1.0 - smileWeight;
        if (neutralWeight > 0.01 && closedNeutralLayer) {
          applyHeadChain(closedNeutralLayer, EYE_DEPTH);
          this.drawLayerGrid(closedNeutralLayer, cp, closedEyeVis * neutralWeight);
        }
        if (smileWeight > 0.01 && closedSmileLayer) {
          applyHeadChain(closedSmileLayer, EYE_DEPTH);
          this.drawLayerGrid(closedSmileLayer, cp, closedEyeVis * smileWeight);
        }
      }
    };

    const drawEyebrow = (layer: LoadedLayer, opacity: number) => {
      const isLeft = layer.meta.role === 'eyebrow_l';
      const val = isLeft ? params.browLY : params.browRY;
      // Asymmetric vertical range so angry lowered brows stay fierce WITHOUT colliding into upper eyelid crease!
      const browY = val < 0 ? val * -4.0 : val * -7.0;
      const browRot = params.browAngle * 0.088 * (isLeft ? -1 : 1);
      applyHeadChain(layer, 0.39, () => {
        this.transformControlGrid(cp, 0, browY, layer.meta.pivot[0], layer.meta.pivot[1], browRot);
      });
      this.drawLayerGrid(layer, cp, opacity);
    };

    let drewEyeL = false;
    let drewEyeR = false;
    let browLLayer: LoadedLayer | undefined;
    let browRLayer: LoadedLayer | undefined;

    for (const layer of this.layers) {
      const { outfit: otag, role, pivot } = layer.meta;
      if (otag !== 'shared' && otag !== outfit) continue;

      switch (role) {
        case 'back_hair': {
          applyHeadChain(layer, -0.48, () => {
            this.applyPendulumBend(cp, physics.backHairCenter[0], physics.backHairCenter[1], 30);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'back_hair_l': {
          applyHeadChain(layer, -0.40, () => {
            this.applyPendulumBend(cp, physics.backHairL[0], physics.backHairL[1], 40);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'back_hair_r': {
          applyHeadChain(layer, -0.40, () => {
            this.applyPendulumBend(cp, physics.backHairR[0], physics.backHairR[1], 40);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'ribbon_l': {
          // Tighter depth coupling to hair_braid (+0.14 vs -0.10) so ribbon knot stays anchored on yaw!
          applyHeadChain(layer, -0.10, () => {
            this.applyPendulumBend(cp, physics.ribbonL[0], physics.ribbonL[1], 18);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'ribbon_r': {
          applyHeadChain(layer, -0.10, () => {
            this.applyPendulumBend(cp, physics.ribbonR[0], physics.ribbonR[1], 18);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'skirt': {
          applyBodyChain(layer);
          this.applyPendulumBend(cp, physics.skirt[0], physics.skirt[1], 18);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'arm_l': {
          applyBodyChain(layer, -breathPhase * 1.8, breathPhase * 1.3, -breathPhase * 0.012 - params.bodyAngleZ * 0.022);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'arm_r': {
          applyBodyChain(layer, breathPhase * 1.8, breathPhase * 1.3, breathPhase * 0.012 - params.bodyAngleZ * 0.022);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'neck': {
          initControlGrid(cp, layer.meta.x, layer.meta.y, layer.meta.w, layer.meta.h);
          for (let j = 0; j < 4; j++) {
            const topW = 1.0 - j / 3;
            for (let i = 0; i < 4; i++) {
              cp[(j * 4 + i) * 2] += params.headYaw * 5.0 * topW;
            }
          }
          this.transformControlGrid(cp, neckTx, neckTy, neckPx, neckPy, neckRot, 1.0, 1.0);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'torso': {
          applyBodyChain(layer);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'neckerchief': {
          applyBodyChain(layer, 0, -breathPhase * 1.6);
          this.applyPendulumBend(cp, physics.neckerchief[0], physics.neckerchief[1], 22);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'brooch': {
          applyBodyChain(layer, physics.neckerchief[0] * 2.2, -breathPhase * 1.8);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'ear_l':
        case 'ear_r': {
          applyHeadChain(layer, -0.34);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'head': {
          applyHeadChain(layer, 0.0);
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'fx_blush': {
          if (params.fxBlush > 0.01) {
            applyHeadChain(layer, 0.30);
            this.drawLayerGrid(layer, cp, params.fxBlush);
          }
          break;
        }
        case 'eye_sclera_l': {
          if (!drewEyeL) {
            drawRiggedEye('l');
            drewEyeL = true;
          }
          break;
        }
        case 'eye_sclera_r': {
          if (!drewEyeR) {
            drawRiggedEye('r');
            drewEyeR = true;
          }
          break;
        }
        case 'eye_iris_l':
        case 'eye_iris_r':
        case 'eye_sparkle_l':
        case 'eye_sparkle_r':
        case 'fx_dizzy_l':
        case 'fx_dizzy_r':
        case 'eye_lower_lash_l':
        case 'eye_lower_lash_r':
        case 'eye_upper_lash_l':
        case 'eye_upper_lash_r':
        case 'eye_closed_neutral_l':
        case 'eye_closed_neutral_r':
        case 'eye_closed_smile_l':
        case 'eye_closed_smile_r':
          break;

        case 'mouth_closed':
        case 'mouth_smile':
        case 'mouth_a':
        case 'mouth_i':
        case 'mouth_u':
        case 'mouth_e':
        case 'mouth_o': {
          let activeRole = 'mouth_closed';
          const open = clamp(params.mouthOpen, 0, 1);
          if (open < 0.12) {
            activeRole = params.mouthForm > 0.35 || params.mouthVowel === 'smile' ? 'mouth_smile' : 'mouth_closed';
          } else {
            if (
              params.mouthVowel === 'o' ||
              params.mouthVowel === 'u' ||
              params.mouthVowel === 'i' ||
              params.mouthVowel === 'e' ||
              params.mouthVowel === 'a'
            ) {
              activeRole = `mouth_${params.mouthVowel}`;
            } else {
              activeRole = open > 0.55 ? 'mouth_a' : open > 0.3 ? 'mouth_e' : 'mouth_i';
            }
          }
          if (role !== activeRole) break;

          const [mcx, mcy] = this.manifest.pivots.mouth;
          const isClosed = activeRole === 'mouth_closed' || activeRole === 'mouth_smile';
          const isA = activeRole === 'mouth_a';
          // Preserve crisp vowel proportions (no squashing I/O/U flat or ballooning horizontally!)
          const openScaleY = isClosed
            ? 1.0
            : isA
              ? lerp(0.55, 1.12, clamp((open - 0.1) / 0.85, 0, 1))
              : lerp(0.78, 1.08, clamp((open - 0.1) / 0.85, 0, 1));
          const formScaleX = 1.0 + params.mouthForm * 0.04;
          applyHeadChain(layer, 0.36, () => {
            this.transformControlGrid(cp, 0, 0, mcx, mcy, 0, formScaleX, openScaleY);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }

        case 'eyebrow_l': {
          browLLayer = layer;
          drawEyebrow(layer, 1.0);
          break;
        }
        case 'eyebrow_r': {
          browRLayer = layer;
          drawEyebrow(layer, 1.0);
          break;
        }

        case 'fx_gloom': {
          if (params.fxGloom > 0.01) {
            // True WebGL Multiply blend: RGB_out = DST * (1 - a + tint * a), preserving canvas alpha!
            gl.blendFuncSeparate(gl.DST_COLOR, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
            applyHeadChain(layer, 0.36);
            this.drawLayerGrid(layer, cp, params.fxGloom);
            // Restore standard premultiplied alpha blend!
            gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          }
          break;
        }

        case 'hair_braid_l': {
          applyHeadChain(layer, 0.14, () => {
            this.applyPendulumBend(cp, physics.hairSideL[0] * 0.3, physics.hairSideL[1] * 0.3, 12);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'hair_braid_r': {
          applyHeadChain(layer, 0.14, () => {
            this.applyPendulumBend(cp, physics.hairSideR[0] * 0.3, physics.hairSideR[1] * 0.3, 12);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'hair_side_l': {
          applyHeadChain(layer, 0.34, () => {
            this.applyPendulumBend(cp, physics.hairSideL[0], physics.hairSideL[1], 30);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'hair_side_r': {
          applyHeadChain(layer, 0.34, () => {
            this.applyPendulumBend(cp, physics.hairSideR[0], physics.hairSideR[1], 30);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'hair_bangs': {
          applyHeadChain(layer, 0.42, () => {
            this.applyPendulumBend(cp, physics.bangs[0], physics.bangs[1], 15);
          });
          this.drawLayerGrid(layer, cp, 1);
          // Classic TYPE-MOON anime translucent eyebrow-over-bangs pass!
          if (browLLayer) drawEyebrow(browLLayer, 0.34);
          if (browRLayer) drawEyebrow(browRLayer, 0.34);
          break;
        }
        case 'hair_ahoge': {
          applyHeadChain(layer, 0.42, () => {
            this.applyPendulumBend(cp, physics.ahoge[0], physics.ahoge[1], 36, -params.headPitch * 5, true);
          });
          this.drawLayerGrid(layer, cp, 1);
          break;
        }
        case 'fx_sweat': {
          if (params.fxSweat > 0.01) {
            const dropY = Math.sin(performance.now() * 0.004) * 3.0;
            applyHeadChain(layer, 0.48, () => {
              this.transformControlGrid(cp, 0, dropY, pivot[0], pivot[1], 0);
            });
            this.drawLayerGrid(layer, cp, params.fxSweat);
          }
          break;
        }
        case 'fx_anger': {
          if (params.fxAnger > 0.01) {
            const throb = 1.0 + 0.1 * Math.sin(performance.now() * 0.012);
            applyHeadChain(layer, 0.48, () => {
              this.transformControlGrid(cp, 0, 0, pivot[0], pivot[1], 0, throb, throb);
            });
            this.drawLayerGrid(layer, cp, params.fxAnger);
          }
          break;
        }
        default: {
          applyHeadChain(layer, 0.1);
          this.drawLayerGrid(layer, cp, 1);
        }
      }
    }
  }
}
