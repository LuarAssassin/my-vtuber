export interface LipSyncWeights {
  aa: number;
  ih: number;
  ou: number;
  ee: number;
  oh: number;
}

export class AudioLipSync {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private freqData: Uint8Array | null = null;
  private micStream: MediaStream | null = null;
  private audioEl: HTMLAudioElement | null = null;
  private audioUrl: string | null = null;
  private mediaDest: MediaStreamAudioDestinationNode | null = null;
  private smooth: LipSyncWeights = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 1024;
      this.analyser.smoothingTimeConstant = 0.6;
      this.freqData = new Uint8Array(this.analyser.frequencyBinCount);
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

  sample(): LipSyncWeights {
    if (!this.analyser || !this.freqData || (!this.micStream && (!this.audioEl || this.audioEl.paused))) {
      for (const k of Object.keys(this.smooth) as (keyof LipSyncWeights)[]) {
        this.smooth[k] *= 0.78;
      }
      return { ...this.smooth };
    }

    this.analyser.getByteFrequencyData(this.freqData as Uint8Array<ArrayBuffer>);
    const d = this.freqData;
    const avg = (a: number, b: number) => {
      let sum = 0;
      for (let i = a; i < Math.min(b, d.length); i++) sum += d[i];
      return sum / Math.max(1, b - a) / 255;
    };

    const low = avg(4, 16);   // ~170-700 Hz (O/U)
    const mid = avg(16, 42);  // ~700-1800 Hz (A)
    const hi = avg(42, 96);   // ~1800-4100 Hz (I/E)
    const energy = low * 0.35 + mid * 0.45 + hi * 0.2;

    const target: LipSyncWeights = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
    if (energy > 0.055) {
      const gain = Math.min(1, (energy - 0.05) * 3.8);
      if (mid >= low && mid >= hi) {
        target.aa = gain;
      } else if (hi > mid && hi > low) {
        target.ee = gain * 0.75;
        target.ih = gain * 0.55;
      } else {
        target.oh = gain * 0.8;
        target.ou = gain * 0.45;
      }
    }

    for (const k of Object.keys(this.smooth) as (keyof LipSyncWeights)[]) {
      this.smooth[k] = this.smooth[k] * 0.62 + target[k] * 0.38;
    }
    return { ...this.smooth };
  }
}
