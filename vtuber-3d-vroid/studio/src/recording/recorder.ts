function encoderOptions(): MediaRecorderOptions {
  const mimeType = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp9']
    .find(type => MediaRecorder.isTypeSupported(type)) ?? 'video/webm';
  return { mimeType, videoBitsPerSecond: 32_000_000 };
}

// The first Chromium VP9 stream can drop a burst of frames at startup.
// Only after a record click, spend that startup on a disposable colour patch.
// Neither the stage nor an audio/device track is ever attached to this stream.
async function warmEncoder(width: number, height: number): Promise<void> {
  const test = document.createElement('canvas');
  test.width = Math.min(960, width);
  test.height = Math.min(960, height);
  const ctx = test.getContext('2d');
  if (!ctx) return;
  const stream = test.captureStream(60);
  let frame = 0;
  let timer = 0;
  try {
    const probe = new MediaRecorder(stream, encoderOptions());
    await new Promise<void>((resolve, reject) => {
      let n = 0;
      const draw = () => {
        ctx.fillStyle = `rgb(${3 * n++},42,99)`;
        ctx.fillRect(0, 0, 320, 300);
        frame = requestAnimationFrame(draw);
      };
      probe.onstop = () => resolve();
      probe.onerror = () => reject(new Error('Encoder warm-up failed'));
      probe.start(250);
      draw();
      timer = window.setTimeout(() => {
        if (probe.state !== 'inactive') probe.stop();
        // Ignore a missing stop event on devices with limited codec support.
        timer = window.setTimeout(resolve, 250);
      }, 460);
    });
  } finally {
    cancelAnimationFrame(frame);
    clearTimeout(timer);
    stream.getTracks().forEach(track => track.stop());
  }
}

export class StudioRecorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private active = false;
  private warmup?: Promise<void>;

  prepare(canvas: HTMLCanvasElement): Promise<void> {
    return this.warmup ??= warmEncoder(canvas.width, canvas.height).catch(() => {
      // A best-effort warm-up must not block ordinary recording.
    });
  }

  get isRecording(): boolean {
    return this.active;
  }

  start(canvas: HTMLCanvasElement, audioStream: MediaStream | null, onStop?: () => void): void {
    if (this.active) return;
    const videoStream = canvas.captureStream(60);
    const tracks: MediaStreamTrack[] = [...videoStream.getVideoTracks()];
    if (audioStream) {
      for (const t of audioStream.getAudioTracks()) {
        tracks.push(t);
      }
    }
    const combined = new MediaStream(tracks);
    const options = encoderOptions();
    this.chunks = [];
    try {
      this.recorder = new MediaRecorder(combined, options);
      this.recorder.start(250);
    } catch (error) {
      videoStream.getTracks().forEach(track => track.stop());
      throw error;
    }

    this.recorder.ondataavailable = (ev) => {
      if (ev.data.size > 0) this.chunks.push(ev.data);
    };
    this.recorder.onstop = () => {
      const blob = new Blob(this.chunks, { type: options.mimeType });
      this.chunks = [];
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
      a.download = `azure_magus_vroid_${stamp}.webm`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      videoStream.getTracks().forEach(track=>track.stop());
      this.active = false;
      onStop?.();
    };

    this.active = true;
  }

  stop(): void {
    if (this.recorder && this.recorder.state !== 'inactive') {
      this.recorder.stop();
    }
  }
}
