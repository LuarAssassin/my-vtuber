export interface LipSyncWeights {
  aa: number;
  ih: number;
  ou: number;
  ee: number;
  oh: number;
}

const SILENT: LipSyncWeights = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
const VOWELS = ['aa', 'ih', 'ou', 'ee', 'oh'] as const;

function speechTarget(spectrum: Uint8Array, pcm: Float32Array, rate: number): LipSyncWeights {
  // A quiet room still has nonzero values in a log-scaled FFT. Fade in between
  // -54 and -36 dBFS using the actual waveform's mean square amplitude.
  let sumSquares = 0;
  for (const x of pcm) sumSquares += x * x;
  const db = 10 * Math.log10(Math.max(1e-12, sumSquares / pcm.length));
  const u = Math.min(1, Math.max(0, (db + 54) / 18));
  if (!u) return SILENT;
  const gate = u * u * (3 - 2 * u);
  const bin = (hz: number) => Math.min(spectrum.length, Math.round(hz * pcm.length / rate));
  const band = (startHz: number, endHz: number) => {
    const from = bin(startHz), end = bin(endHz);
    let sum = 0;
    for (let i = from; i < end; i++) sum += spectrum[i];
    return sum / Math.max(1, end - from) / 255;
  };

  const low = band(170, 700), mid = band(700, 1800), high = band(1800, 4100);
  const energy = low * 0.35 + mid * 0.45 + high * 0.2;
  const gain = gate * Math.min(1, Math.max(0, (energy - 0.05) * 3.8));
  if (!gain) return SILENT;

  // Keep the old vowel pairs, but crossfade smoothly near equal band energies.
  const round = low ** 5, open = mid ** 5, wide = high ** 5;
  const scale = Math.min(gain / (round + open + wide), 1 / (1.25 * round + open + 1.3 * wide));
  return {
    aa: scale * open,
    ih: scale * wide * 0.55,
    ou: scale * round * 0.45,
    ee: scale * wide * 0.75,
    oh: scale * round * 0.8,
  };
}

export class AudioLipSync {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private freqData: Uint8Array<ArrayBuffer> | null = null;
  private pcm: Float32Array<ArrayBuffer> | null = null;
  private micStream: MediaStream | null = null;
  private audioEl: HTMLAudioElement | null = null;
  private audioUrl: string | null = null;
  private mediaDest: MediaStreamAudioDestinationNode | null = null;
  private smooth = { ...SILENT };

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.analyser = this.ctx.createAnalyser();
      // Keep a roughly 22 ms analysis window across audio devices.
      this.analyser.fftSize = 2 ** Math.round(Math.log2(this.ctx.sampleRate * 0.022));
      this.analyser.smoothingTimeConstant = 0;
      this.freqData = new Uint8Array(this.analyser.frequencyBinCount);
      this.pcm = new Float32Array(this.analyser.fftSize);
      this.mediaDest = this.ctx.createMediaStreamDestination();
    }
    return this.ctx;
  }

  async toggleMic(): Promise<boolean> {
    if (this.micStream) {
      this.micStream.getTracks().forEach((t) => t.stop());
      this.micStream = null;
      return false;
    }
    const ctx = this.ensureContext();
    await ctx.resume();
    this.micStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    const src = ctx.createMediaStreamSource(this.micStream);
    src.connect(this.analyser!);
    src.connect(this.mediaDest!);
    return true;
  }

  loadFile(file: File): string {
    const ctx = this.ensureContext();
    if (this.audioUrl) URL.revokeObjectURL(this.audioUrl);
    this.audioUrl = URL.createObjectURL(file);

    if (!this.audioEl) {
      this.audioEl = new Audio();
      this.audioEl.crossOrigin = 'anonymous';
      const src = ctx.createMediaElementSource(this.audioEl);
      src.connect(this.analyser!);
      src.connect(ctx.destination);
      src.connect(this.mediaDest!);
    }
    this.audioEl.src = this.audioUrl;
    return file.name;
  }

  async playLoadedFile(onEnded?: () => void): Promise<void> {
    if (!this.audioEl) return;
    const ctx = this.ensureContext();
    await ctx.resume();
    this.audioEl.currentTime = 0;
    this.audioEl.onended = () => onEnded?.();
    await this.audioEl.play();
  }

  getAudioStream(): MediaStream | null {
    return this.mediaDest?.stream ?? null;
  }

  sample(dt = 1 / 60): LipSyncWeights {
    if (!Number.isFinite(dt) || dt <= 0) return { ...this.smooth };
    let target = SILENT;
    const active = this.micStream || (this.audioEl && !this.audioEl.paused);
    if (active && this.ctx && this.analyser && this.freqData && this.pcm) {
      this.analyser.getByteFrequencyData(this.freqData);
      this.analyser.getFloatTimeDomainData(this.pcm);
      target = speechTarget(this.freqData, this.pcm, this.ctx.sampleRate);
    }
    const alpha = 1 - Math.exp(-dt / (target === SILENT ? 0.06 : 0.035));
    for (const k of VOWELS) {
      this.smooth[k] += (target[k] - this.smooth[k]) * alpha;
    }
    return { ...this.smooth };
  }
}
