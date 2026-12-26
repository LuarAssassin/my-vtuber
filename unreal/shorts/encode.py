"""Mux NeonGuard with its original 48 kHz score, publishing only a verified MP4."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import time
import wave

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / "work" / "short"
AUDIO = WORK / "sound.wav"
FPS, COUNT = 24, 204
SECONDS = COUNT / FPS
NAMES = {"fast": "NeonGuard-preview.mp4", "master": "NeonGuard-1080p.mp4"}


def png_size(path):
    # A renderer may have created the file but not yet flushed its final chunk.
    try:
        with path.open("rb") as f:
            header = f.read(24)
            if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
                return None
            f.seek(-12, 2)
            if f.read() == b"\0\0\0\0IEND\xaeB\x60\x82":
                return struct.unpack(">II", header[16:])
    except OSError:
        pass
    return None


def frames(mode, wait):
    expected = (1080, 1920) if mode == "master" else None
    files = [WORK / mode / f"{i:04d}.png" for i in range(1, COUNT + 1)]
    best, last = 0, time.monotonic()
    while True:
        pending = []
        for path in files:
            size = png_size(path)
            if size is None:
                pending.append(path)
                continue
            expected = expected or size
            if size != expected or any(n < 2 or n % 2 for n in size):
                raise SystemExit(f"{path}: {size}, expected equal even dimensions {expected}")
        if not pending:
            return expected
        ready = COUNT - len(pending)
        status = f"{ready}/{COUNT} frames ready. First missing or incomplete: {pending[0]}"
        if not wait:
            raise SystemExit(status)
        if ready > best:
            best, last = ready, time.monotonic()
        if time.monotonic() - last >= 600:
            raise SystemExit(f"No progress for 10 minutes. {status}")
        print(status, flush=True)
        time.sleep(10)


def verify(path, size):
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", str(path)
    ])
    streams = json.loads(probe)["streams"]
    video, audio = streams
    if not (
        video["codec_name"] == "h264" and video["pix_fmt"] == "yuv420p"
        and (video["width"], video["height"]) == size
        and int(video["nb_read_frames"]) == COUNT and Fraction(video["avg_frame_rate"]) == FPS
        and audio["codec_name"] == "aac" and audio["channels"] == 2
        and int(audio["sample_rate"]) == 48000
        and all(abs(float(s["duration"]) - SECONDS) < 0.002 for s in streams)
    ):
        raise SystemExit(f"Unexpected encoded streams: {streams}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=NAMES)
    parser.add_argument("--wait", action="store_true", help="Poll every 10s until complete, stop after 10 idle minutes")
    args = parser.parse_args()
    output = HERE / NAMES[args.mode]
    with wave.open(str(AUDIO), "rb") as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getnframes()) != (48000, 2, 408000):
            raise SystemExit(f"Expected 8.5 seconds of 48 kHz stereo audio: {AUDIO}")
    size = frames(args.mode, args.wait)
    with tempfile.NamedTemporaryFile(dir=HERE, suffix=".mp4", delete=False) as f:
        staged = Path(f.name)
    try:
        subprocess.run([
            "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error", "-xerror",
            "-framerate", str(FPS), "-start_number", "1", "-start_number_range", "1",
            "-t", str(SECONDS), "-i", str(WORK / args.mode / "%04d.png"),
            "-i", str(AUDIO), "-map", "0:v:0", "-map", "1:a:0", "-t", str(SECONDS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(staged),
        ], check=True)
        verify(staged, size)
        staged.replace(output)
    finally:
        staged.unlink(missing_ok=True)
    print(f"Verified {output} ({size[0]}x{size[1]}, {COUNT} frames, {FPS} fps, {SECONDS}s)")


if __name__ == "__main__":
    main()
