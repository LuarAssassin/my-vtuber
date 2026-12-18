export class StudioRecorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private active = false;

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
    const mime = MediaRecorder.isTypeSupported('video/webm;codecs=vp9,opus')
      ? 'video/webm;codecs=vp9,opus'
      : MediaRecorder.isTypeSupported('video/webm;codecs=vp9')
        ? 'video/webm;codecs=vp9'
        : 'video/webm';

    this.chunks = [];
    this.recorder = new MediaRecorder(combined, {
      mimeType: mime,
      videoBitsPerSecond: 32_000_000,
    });

    this.recorder.ondataavailable = (ev) => {
      if (ev.data.size > 0) this.chunks.push(ev.data);
    };
    this.recorder.onstop = () => {
      const blob = new Blob(this.chunks, { type: mime });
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

    this.recorder.start(250);
    this.active = true;
  }

  stop(): void {
    if (this.recorder && this.active) {
      this.recorder.stop();
    }
  }
}
