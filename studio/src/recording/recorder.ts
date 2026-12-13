/**
 * Self-Media 60 FPS Video & Transparent Alpha WebM Recorder
 * Captures the composite canvas (or pure WebGL2 transparent character canvas for Alpha WebM)
 * with optional mixed audio stream (uploaded voiceover or live mic).
 */

export class StudioRecorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private startTime = 0;

  isRecording(): boolean {
    return this.recorder !== null && this.recorder.state === 'recording';
  }

  getElapsedSec(): number {
    if (!this.isRecording()) return 0;
    return (performance.now() - this.startTime) / 1000;
  }

  start(
    sourceCanvas: HTMLCanvasElement,
    audioStream: MediaStream | null,
    preferAlpha: boolean,
    onDone: (blob: Blob, filename: string) => void
  ): void {
    if (this.isRecording()) return;

    const videoStream = sourceCanvas.captureStream(60);
    const tracks: MediaStreamTrack[] = [...videoStream.getVideoTracks()];
    if (audioStream) {
      for (const t of audioStream.getAudioTracks()) {
        tracks.push(t);
      }
    }
    const combined = new MediaStream(tracks);

    const candidates = preferAlpha
      ? ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm']
      : ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];

    let mimeType = '';
    for (const c of candidates) {
      if (MediaRecorder.isTypeSupported(c)) {
        mimeType = c;
        break;
      }
    }

    this.chunks = [];
    this.recorder = new MediaRecorder(combined, {
      mimeType: mimeType || undefined,
      videoBitsPerSecond: 14_000_000,
    });

    this.recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) this.chunks.push(ev.data);
    };

    this.recorder.onstop = () => {
      const blob = new Blob(this.chunks, { type: mimeType || 'video/webm' });
      const ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
      const tag = preferAlpha ? 'alpha' : 'studio';
      onDone(blob, `vtuber_${tag}_${ts}.webm`);
      this.recorder = null;
    };

    this.startTime = performance.now();
    this.recorder.start(250);
  }

  stop(): void {
    if (this.recorder && this.recorder.state === 'recording') {
      this.recorder.stop();
    }
  }
}

export function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
