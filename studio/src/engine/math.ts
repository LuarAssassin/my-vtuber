/**
 * Core Mathematical Utilities for Zero-SDK WebGL2 Live2D Engine:
 * - 4x4 Cubic Bezier Surface Free-Form Deformation (FFD)
 * - One-Euro Adaptive Low-Pass Filter for low-latency jitter-free face tracking
 * - 2D affine & kinematic helpers
 */

export function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function smoothstep(edge0: number, edge1: number, x: number): number {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

/**
 * Precomputed Bernstein basis weights for a 4x4 Cubic Bezier surface
 * evaluated on an (N+1) x (N+1) grid.
 */
export interface BezierGridCache {
  cols: number;
  rows: number;
  vertexCount: number;
  indexCount: number;
  uvs: Float32Array;
  indices: Uint16Array;
  /** Flattened [vertexIndex * 16 + cpIndex] weights */
  weights: Float32Array;
}

function bernstein3(t: number): [number, number, number, number] {
  const mt = 1 - t;
  const mt2 = mt * mt;
  const t2 = t * t;
  return [mt2 * mt, 3 * mt2 * t, 3 * mt * t2, t2 * t];
}

export function createBezierGridCache(cols = 10, rows = 10): BezierGridCache {
  const vxCount = (cols + 1) * (rows + 1);
  const uvs = new Float32Array(vxCount * 2);
  const weights = new Float32Array(vxCount * 16);
  const indices = new Uint16Array(cols * rows * 6);

  let vi = 0;
  for (let r = 0; r <= rows; r++) {
    const v = r / rows;
    const bv = bernstein3(v);
    for (let c = 0; c <= cols; c++) {
      const u = c / cols;
      const bu = bernstein3(u);
      uvs[vi * 2] = u;
      uvs[vi * 2 + 1] = v;
      const base = vi * 16;
      for (let j = 0; j < 4; j++) {
        for (let i = 0; i < 4; i++) {
          weights[base + j * 4 + i] = bu[i] * bv[j];
        }
      }
      vi++;
    }
  }

  let ii = 0;
  const stride = cols + 1;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const a = r * stride + c;
      const b = a + 1;
      const d = a + stride;
      const e = d + 1;
      indices[ii++] = a;
      indices[ii++] = b;
      indices[ii++] = d;
      indices[ii++] = b;
      indices[ii++] = e;
      indices[ii++] = d;
    }
  }

  return { cols, rows, vertexCount: vxCount, indexCount: indices.length, uvs, indices, weights };
}

/**
 * 16 control points [x0,y0, x1,y1, ..., x15,y15] in 4x4 row-major order (j=0..3 top->bottom, i=0..3 left->right).
 */
export function initControlGrid(out: Float32Array, x: number, y: number, w: number, h: number): void {
  for (let j = 0; j < 4; j++) {
    const py = y + (h * j) / 3;
    for (let i = 0; i < 4; i++) {
      const px = x + (w * i) / 3;
      const idx = (j * 4 + i) * 2;
      out[idx] = px;
      out[idx + 1] = py;
    }
  }
}

/**
 * Evaluate 4x4 Cubic Bezier surface control points into vertex positions (canvas pixel coordinates).
 */
export function evaluateBezierMesh(
  cache: BezierGridCache,
  cp: Float32Array,
  outPositions: Float32Array
): void {
  const n = cache.vertexCount;
  const w = cache.weights;
  for (let v = 0; v < n; v++) {
    let sx = 0;
    let sy = 0;
    const base = v * 16;
    for (let k = 0; k < 16; k++) {
      const wk = w[base + k];
      sx += wk * cp[k * 2];
      sy += wk * cp[k * 2 + 1];
    }
    outPositions[v * 2] = sx;
    outPositions[v * 2 + 1] = sy;
  }
}

export function rotatePointAround(
  px: number,
  py: number,
  cx: number,
  cy: number,
  rad: number
): [number, number] {
  const dx = px - cx;
  const dy = py - cy;
  const c = Math.cos(rad);
  const s = Math.sin(rad);
  return [cx + dx * c - dy * s, cy + dx * s + dy * c];
}

/**
 * One-Euro Adaptive Low-Pass Filter (Casiez et al., CHI 2012)
 * Ultra-smooth when still, snappy and zero-lag during rapid head/eye motion.
 */
export class OneEuroFilter {
  private minCutoff: number;
  private beta: number;
  private dCutoff: number;
  private xPrev: number | null = null;
  private dxPrev = 0;

  constructor(minCutoff = 1.4, beta = 0.08, dCutoff = 1.0) {
    this.minCutoff = minCutoff;
    this.beta = beta;
    this.dCutoff = dCutoff;
  }

  private alpha(cutoff: number, dt: number): number {
    const tau = 1.0 / (2.0 * Math.PI * cutoff);
    return 1.0 / (1.0 + tau / Math.max(dt, 1e-4));
  }

  filter(x: number, dt: number): number {
    if (this.xPrev === null) {
      this.xPrev = x;
      this.dxPrev = 0;
      return x;
    }
    const dx = (x - this.xPrev) / Math.max(dt, 1e-4);
    const aD = this.alpha(this.dCutoff, dt);
    const dxHat = aD * dx + (1 - aD) * this.dxPrev;
    const cutoff = this.minCutoff + this.beta * Math.abs(dxHat);
    const aX = this.alpha(cutoff, dt);
    const xHat = aX * x + (1 - aX) * this.xPrev;
    this.xPrev = xHat;
    this.dxPrev = dxHat;
    return xHat;
  }

  reset(val?: number): void {
    this.xPrev = val ?? null;
    this.dxPrev = 0;
  }
}
