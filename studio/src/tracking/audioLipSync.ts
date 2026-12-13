/**
 * Dual Audio Lip-Sync Engine for Self-Media Creators:
 * 1. Live Microphone real-time AIUEO vowel estimation
 * 2. Uploaded Voiceover Audio (.wav / .mp3 / .ogg / .m4a) synced playback + automatic AIUEO lip-sync
 *    plus subtle natural speaking head-nod accentuation!
 */
import { clamp, lerp } from '../engine/math';
import type { MouthVowel } from '../engine/types';

export interface LipSyncState {
  active: boolean;
  mode: 'off' | 'mic' | 'file';
  mouthOpen: number;
  vowel: MouthVowel;
  energy: number;
  speakingNod: number;
}

export class AudioLipSync {
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private freqData: Uint8Array<ArrayBuffer> | null = null;
  private timeData: Uint8Array<ArrayBuffer> | null = null;

  private micStream: MediaStream | null = null;
  private micSource: MediaStreamAudioSourceNode | null = null;

  private audioEl: HTMLAudioElement | null = null;
  private fileSource: MediaElementAudioSourceNode | null = null;
  private mediaDest: MediaStreamAudioDestinationNode | null = null;
  private fileObjectUrl: string | null = null;

  private mode: 'off' | 'mic' | 'file' = 'off';
  private smoothOpen = 0;
  private smoothEnergy = 0;
  private vowelHoldTimer = 0;
  private currentVowel: MouthVowel = 'closed';
  public gainSensitivity = 1.6;

  private ensureContext(): AudioContext {
    if (!this.ctx) {
      this.ctx = new AudioContext();
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 1024;
      this.analyser.smoothingTimeConstant = 0.55;
      this.freqData = new Uint8Array(new ArrayBuffer(this.analyser.frequencyBinCount));
      this.timeData = new Uint8Array(new ArrayBuffer(this.analyser.fftSize));
      this.mediaDest = this.ctx.createMediaStreamDestination();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume();
    }
    return this.ctx;
  }

  /** Expose mixed audio stream so the video recorder captures voiceover / mic audio too! */
  getRecordingAudioStream(): MediaStream | null {
    return this.mediaDest ? this.mediaDest.stream : null;
  }

  async startMic(): Promise<void> {
    this.stop();
    const ctx = this.ensureContext();
    this.micStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    this.micSource = ctx.createMediaStreamSource(this.micStream);
    this.micSource.connect(this.analyser!);
    this.micSource.connect(this.mediaDest!);
    this.mode = 'mic';
  }

  loadAudioFile(file: File): HTMLAudioElement {
    this.stopMicOnly();
    const ctx = this.ensureContext();
    if (this.fileObjectUrl) URL.revokeObjectURL(this.fileObjectUrl);
    this.fileObjectUrl = URL.createObjectURL(file);

    if (!this.audioEl) {
      this.audioEl = new Audio();
      this.audioEl.crossOrigin = 'anonymous';
      this.fileSource = ctx.createMediaElementSource(this.audioEl);
      this.fileSource.connect(this.analyser!);
      this.fileSource.connect(ctx.destination);
      this.fileSource.connect(this.mediaDest!);
    }
    this.audioEl.src = this.fileObjectUrl;
    this.audioEl.load();
    this.mode = 'file';
    return this.audioEl;
  }

  getAudioElement(): HTMLAudioElement | null {
    return this.audioEl;
  }

  private stopMicOnly(): void {
    if (this.micSource) {
      this.micSource.disconnect();
      this.micSource = null;
    }
    if (this.micStream) {
      for (const t of this.micStream.getTracks()) t.stop();
      this.micStream = null;
    }
  }

  stop(): void {
    this.stopMicOnly();
    if (this.audioEl) {
      this.audioEl.pause();
      this.audioEl.currentTime = 0;
    }
    this.mode = 'off';
    this.smoothOpen = 0;
    this.smoothEnergy = 0;
    this.currentVowel = 'closed';
  }

  getMode(): 'off' | 'mic' | 'file' {
    return this.mode;
  }

  update(dt: number): LipSyncState {
    const filePlaying = this.mode === 'file' && !!this.audioEl && !this.audioEl.paused && !this.audioEl.ended;
    const active = this.mode === 'mic' || filePlaying;

    if (!active || !this.analyser || !this.freqData || !this.timeData || !this.ctx) {
      this.smoothOpen = lerp(this.smoothOpen, 0, clamp(dt * 14, 0, 1));
      this.smoothEnergy = lerp(this.smoothEnergy, 0, clamp(dt * 10, 0, 1));
      return {
        active: false,
        mode: this.mode,
        mouthOpen: this.smoothOpen,
        vowel: this.smoothOpen < 0.08 ? 'closed' : this.currentVowel,
        energy: this.smoothEnergy,
        speakingNod: 0,
      };
    }

    this.analyser.getByteTimeDomainData(this.timeData);
    this.analyser.getByteFrequencyData(this.freqData);

    // RMS amplitude
    let sumSq = 0;
    for (let i = 0; i < this.timeData.length; i++) {
      const n = (this.timeData[i] - 128) / 128;
      sumSq += n * n;
    }
    const rms = Math.sqrt(sumSq / this.timeData.length);
    const rawOpen = clamp((rms - 0.015) * 6.5 * this.gainSensitivity, 0, 1);

    // 3-band spectral energy estimation for Japanese AIUEO vowel shaping
    const binHz = this.ctx.sampleRate / this.analyser.fftSize;
    const bandAvg = (fLo: number, fHi: number) => {
      const i0 = Math.max(1, Math.floor(fLo / binHz));
      const i1 = Math.min(this.freqData!.length - 1, Math.ceil(fHi / binHz));
      let s = 0;
      for (let i = i0; i <= i1; i++) s += this.freqData![i];
      return s / Math.max(1, i1 - i0 + 1);
    };

    const low = bandAvg(180, 520); // U / O formant F1
    const mid = bandAvg(550, 1350); // A / O formant F1-F2
    const high = bandAvg(1600, 3600); // I / E formant F2-F3

    this.vowelHoldTimer -= dt;
    if (rawOpen < 0.1) {
      this.currentVowel = 'closed';
    } else if (this.vowelHoldTimer <= 0) {
      const total = low + mid + high + 1e-4;
      const rLow = low / total;
      const rMid = mid / total;
      const rHigh = high / total;

      if (rHigh > 0.34) {
        this.currentVowel = rawOpen > 0.48 ? 'e' : 'i';
      } else if (rLow > 0.48 && rMid < 0.36) {
        this.currentVowel = rawOpen > 0.42 ? 'o' : 'u';
      } else if (rawOpen > 0.55 || rMid > 0.38) {
        this.currentVowel = 'a';
      } else {
        this.currentVowel = 'e';
      }
      this.vowelHoldTimer = 0.075;
    }

    const attack = rawOpen > this.smoothOpen ? 24 : 14;
    this.smoothOpen = lerp(this.smoothOpen, rawOpen, clamp(dt * attack, 0, 1));
    this.smoothEnergy = lerp(this.smoothEnergy, clamp(rms * 5, 0, 1), clamp(dt * 8, 0, 1));

    // Gentle organic speaking emphasis nod
    const speakingNod = Math.sin(performance.now() * 0.007) * this.smoothEnergy * 0.14;

    return {
      active: true,
      mode: this.mode,
      mouthOpen: this.smoothOpen,
      vowel: this.currentVowel,
      energy: this.smoothEnergy,
      speakingNod,
    };
  }
}
