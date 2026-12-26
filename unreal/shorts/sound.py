"""Synthesize the 204-frame wing chun cue. Run with Python + NumPy, no samples needed."""

from pathlib import Path
import wave

import numpy as np

RATE, FPS, FRAMES = 48_000, 24, 204
COUNT = RATE * FRAMES // FPS
OUT = Path(__file__).resolve().parents[1] / "work" / "short" / "sound.wav"
TAU = 2 * np.pi
rng = np.random.default_rng(59164)
mix = np.zeros((COUNT, 2))
room = np.zeros_like(mix)


def timebase(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def envelope(t, attack, decay):
    return -np.expm1(-t / attack) * np.exp(-t / decay)


def noise(t, low, high):
    """Aperiodic excitation with a soft 24 dB/octave passband skirt."""
    f = np.fft.rfftfreq(t.size, 1 / RATE)
    color = 1 / np.sqrt((1 + (low / np.maximum(f, 1)) ** 8) * (1 + (f / high) ** 8))
    color[0] = 0
    y = np.fft.irfft(np.fft.rfft(rng.standard_normal(t.size)) * color, n=t.size)
    return y / np.std(y)


def add(frame, sound, gain, pan=0, send=0.15):
    """Pan with constant power. Frame 1 starts at sample zero. Fractional cues are allowed."""
    start = round((frame - 1) * RATE / FPS)
    n = min(240, len(sound) // 3)
    sound = sound.copy()
    sound[-n:] *= np.linspace(1, 0, n)
    a, b = max(0, start), min(COUNT, start + len(sound))
    if b <= a:
        return
    angle = (1 + np.asarray(pan)) * np.pi / 4
    stereo = np.column_stack((sound * np.cos(angle), sound * np.sin(angle)))
    chunk = gain * stereo[a - start:b - start]
    mix[a:b] += chunk
    room[a:b] += send * chunk


def strings(frame, beats, notes, level):
    """Detuned bows with a slow opening filter and a breath of rosin."""
    t = timebase(beats / FPS + 0.48)
    arch = np.minimum(1, t / 0.13) * np.clip((t[-1] - t) / 0.5, 0, 1) ** 2
    for i, note in enumerate(notes):
        speed = rng.uniform(0.48, 1.2)
        for side in (-1, 1):
            phase = TAU * hz(note) * (t * (1 + side * 0.002)
                    + 0.00023 * np.sin(TAU * speed * t + i)) + rng.uniform(0, TAU)
            y = sum(np.sin(k * phase + k * 0.2) / k ** 1.36 for k in range(1, 8))
            y += 0.068 * noise(t, 500, 2500)
            add(frame, arch * (0.84 + 0.16 * np.sin(TAU * 1.71 * t + i)) * y,
                level / np.sqrt(len(notes)), side * (0.27 + i * 0.14), 0.52)


def chime(frame, note, level, pan=0, decay=0.47):
    """Picked metal string with a short pitch flex, paired courses and a wood cavity."""
    t = timebase(min(2.4, decay * 6))
    phase = TAU * hz(note) * (t - 0.00061 * np.exp(-48 * t))
    y = np.zeros_like(t)
    for k, strength in enumerate((1.0, 0.48, 0.38, 0.11, 0.16, 0.071, 0.03), 1):
        p = phase * k * (1 + 0.00021 * k * k)
        partial = np.sin(p) + 0.46 * np.sin(p * 1.004)
        y += strength * partial * envelope(t, 0.002, decay / k ** 0.85)
    y += 0.33 * noise(t, 1160, 4300) * envelope(t, 0.001, 0.009)
    y += 0.57 * np.sin(TAU * 193 * t) * envelope(t, 0.003, 0.035)
    add(frame, y, level, pan, 0.66)


def pulse(frame, note, level, decay):
    t = timebase(decay * 5)
    p = TAU * hz(note) * (t - 0.0017 * np.exp(-49 * t))
    y = np.tanh(1.35 * np.sin(p) + 0.49 * np.sin(2 * p) + 0.22 * np.sin(3 * p))
    add(frame, y * envelope(t, 0.014, decay), level, 0, 0.04)


def wind(frame, frames, level, pan, pitch=1):
    """Air pressure peaks just before the contact frame, crossing the stereo field."""
    t = timebase((frames + 1.8) / FPS)
    u = t * FPS / frames
    rush = noise(t, 96 * pitch, 500 * pitch) + 0.42 * noise(t, 720 * pitch, 2550 * pitch)
    y = rush * u ** 1.8 * np.exp(-np.maximum(u - 0.91, 0) * frames * 2.8)
    add(frame - frames, y, level, pan * np.tanh((u - 0.7) * 3), 0.24)


def lock(frame, level, pan, tone):
    """Two interlocking metal plates with a dry latch and damped ringing modes."""
    for shift, scale in ((0, 1), (0.67, 0.49)):
        t = timebase(0.31)
        click = noise(t, 1100, 5400) * envelope(t, 0.00055, 0.006)
        body = noise(t, 270, 1100) * envelope(t, 0.0013, 0.023)
        ring = sum(np.sin(TAU * tone * ratio * t * (1 + 0.17 * shift))
                   * envelope(t, 0.0008, 0.066 / np.sqrt(ratio)) / ratio ** 0.66
                   for ratio in (1, 1.48, 2.19, 3.72, 5.1))
        add(frame + shift, click + 0.82 * body + 0.67 * ring, level * scale, pan, 0.32)


def hit(frame, level, note, length=0.15, pan=0, metal=0):
    """Layer a hollow drum, impact crack and low-frequency wavefront."""
    t = timebase(max(0.65, 5 * length))
    f = hz(note)
    # Integrated exponential pitch drops start at the impact, regardless of playback fps.
    p = TAU * (f * t + 2.6 * (1 - np.exp(-41 * t)) + 0.63 * (1 - np.exp(-265 * t)))
    drum = np.tanh(1.42 * np.sin(p) + 0.35 * np.sin(2 * p + 0.24))
    add(frame, drum * envelope(t, 0.0028, length), level, 0, 0.053)
    knock = np.sin(2.19 * p + 0.2) * envelope(t, 0.0016, 0.053)
    knock += noise(t, 170, 840) * envelope(t, 0.0012, 0.044)
    crack = noise(t, 1350, 4800) * envelope(t, 0.0008, 0.012)
    add(frame, 0.50 * knock + 0.42 * crack, level, pan, 0.32)
    if metal:
        lock(frame + 0.1, level * metal, pan, rng.uniform(520, 820))


def rise(first, end, level, reverse=False):
    t = timebase((end - first) / FPS)
    u = t / t[-1]
    for side in (-1, 1):
        p = TAU * (95 * t + 195 * t * u ** 2) * (1 + side * 0.009)
        motor = np.sin(p + 2.8 * np.sin(p * 1.51)) * (0.7 + 0.3 * np.cos(0.34 * p))
        y = motor + noise(t, 165, 1850) + 0.19 * noise(t, 3200, 6600)
        y *= u ** 2.4 * np.clip((1 - u) * 24, 0, 1)
        add(first, y[::-1] if reverse else y, level, 0.68 * side, 0.41)


def armour():
    """A bright rim resonance and a counter-rotating pair of tapered servos."""
    t = timebase(0.55)
    for side in (-1, 1):
        p = TAU * hz(78) * (1 + side * .003) * t
        shimmer = sum(np.sin(p * r) * envelope(t, .004, .25 / r ** .45) / r ** .63
                      for r in (1, 1.98, 2.76, 4.21, 5.47))
        add(73.32, shimmer, .117, .63 * side, .37)
        for pos in (72.7, 75.6):
            phase = TAU * (685 * t + 1025 * t * t) * (1 + .035 * side)
            motor = np.sin(phase + 2.8 * np.sin(phase * .71)) * envelope(t, .021, .066)
            add(pos, motor, .121, side * .7, .18)


def compose():
    # The first few notes return as a higher, slower figure when the armour releases.
    strings(-1, 31, (42, 49, 57, 68), 0.094)
    strings(30, 14, (40, 47, 56, 66), 0.082)
    strings(44, 15, (38, 45, 54, 64), 0.09)
    strings(59, 8, (37, 44, 52, 63), 0.11)
    strings(73, 42, (42, 49, 57, 68), 0.086)
    strings(115, 17, (40, 47, 56, 64), 0.09)
    strings(135, 16, (38, 45, 54, 64), 0.10)
    strings(164, 15, (42, 49, 57, 66), 0.097)
    strings(179, 16, (49, 57, 64, 68), 0.084)
    for f, key, gain, pos in [
        (1, 66, .16, -.26), (8, 73, .093, .32), (17, 69, .112, -.17),
        (24, 68, .075, .31), (31, 64, .115, -.30), (38, 66, .09, .27),
        (45, 69, .115, -.25), (52, 73, .11, .35), (59, 76, .111, -.19),
        (66, 75, .08, .33), (73, 78, .107, -.30), (101, 73, .116, .32),
        (117, 71, .114, -.28), (124, 68, .089, .32), (135, 69, .126, -.21),
        (149, 64, .096, .40), (164, 54, .17, -.16), (179, 78, .135, -.33),
        (182.5, 85, .066, .5), (186, 81, .083, .12), (193, 78, .083, -.1),
    ]:
        chime(f, key, gain, pos)

    # Every second punch is a beat. The low line breaks off before the final strike.
    for f, key in [(2, 30), (17, 30), (31, 28), (45, 38), (59, 37), (66, 37),
                   (74, 30), (87, 30), (101, 30), (116, 28), (123, 28),
                   (135, 38), (149, 37), (166, 30), (179, 30)]:
        pulse(f, key, .226, .25 if f < 60 or f >= 164 else .16)
    for i, key in enumerate((54, 61, 66, 61, 57, 61, 66, 69, 52, 59, 64, 68)):
        chime(76.5 + 3.5 * i, key, .069 if i % 2 else .045, (-1) ** i * .41, .081)

    hit(1, .79, 30, .32)
    wind(14, 6.5, .142, -.58)
    hit(14, .35, 45, .084, -.10)
    for frame, side, size in ((34, 1, .19), (42, -1, .14), (51, 1, .184), (61, -1, .17)):
        wind(frame, 6, size, side * .65, 1.26)
        hit(frame, .32, 42 if side == 1 else 37, .097, side * .29)
    rise(52, 72.6, .111)
    for f, side in ((64, -1), (67, 1), (69.5, -1), (71, 1)):
        lock(f, .115, .41 * side, 547 + (f - 64) * 42)

    # Armour closes on F73. Alternating off-centre attacks stay mono in the sub band.
    for i, (f, amount, key) in enumerate(zip(
        (73, 80, 87, 94, 101, 108, 116),
        (1.01, .55, .72, .57, .76, .62, .88), (30, 40, 35, 42, 30, 40, 28)
    )):
        side = (-1) ** i
        wind(f, 4.9 if i == 0 else 3.7, .196, side * .68, 1.17 + .12 * side)
        hit(f, amount, key, .164 if i in (0, 6) else .113, side * .27, .37)
    rise(73, 81, .118, True)
    lock(74.4, .19, -.62, 604)
    lock(76, .135, .59, 935)
    armour()

    wind(125, 4.4, .129, -.53)
    rise(121, 134.6, .112)
    wind(135, 8.8, .33, .84, .71)
    hit(135, 1.02, 30, .25, .05, .28)
    lock(136.5, .16, -.54, 452)
    wind(146, 5, .16, -.46, .78)
    hit(146, .51, 38, .093, -.19, .26)
    lock(151, .096, .41, 510)
    rise(148, 159, .10)
    # Brief vacuum leaves room for the one-inch punch.
    wind(164, 2.2, .266, .25, .82)
    hit(164, 1.35, 30, .375, 0, .29)
    for side in (-1, 1):
        t = timebase(1.14)
        shock = (noise(t, 85, 470) + .33 * noise(t, 770, 2630))
        add(164.3, shock * envelope(t, .021, .18), .285, side * .69, .55)
    lock(166.5, .15, -.6, 577)
    lock(169, .091, .5, 739)
    wind(179, 5.3, .175, -.67)
    rise(179, 190, .094, True)
    wind(191, 6.1, .113, .57, .79)
    hit(195, .24, 42, .115)


def master():
    # Diffuse reflection field with early side-wall returns and a darkening tail.
    t = timebase(1.75)
    for channel in (0, 1):
        ir = noise(t, 175, 2200) * envelope(t, .032, .23)
        ir += .46 * noise(t, 2300, 5700) * envelope(t, .029, .099)
        ir[t < .019] = 0
        ir /= np.linalg.norm(ir)
        for ms, strength in ((24, .36), (46, -.22), (78, .18)):
            ir[round((ms + channel * 7) * RATE / 1000)] += strength
        feed = room[:, channel] * .68 + room[:, 1 - channel] * .32
        n = 1 << (len(ir) + len(feed) - 1).bit_length()
        mix[:, channel] += np.fft.irfft(np.fft.rfft(feed, n) * np.fft.rfft(ir, n), n)[:COUNT]

    # Subsonic roll-off, gentle shared compression and a soft peak ceiling.
    freq = np.fft.rfftfreq(COUNT, 1 / RATE)
    eq = 1 / np.sqrt(1 + (30 / np.maximum(freq, 0.1)) ** 8)
    eq *= 1 + .14 * np.exp(-((freq - 1450) / 870) ** 2)
    mixed = np.fft.irfft(np.fft.rfft(mix, axis=0) * eq[:, None], axis=0)
    power = (mixed ** 2).mean(axis=1)
    smooth = np.convolve(np.hanning(1921) / 960, power, mode="same")
    mixed *= (1 + smooth[:, None] / .13) ** -.23
    mixed = np.tanh(.86 * mixed)
    mixed[:96] *= np.linspace(0, 1, 96)[:, None]
    mixed[-12000:] *= np.linspace(1, 0, 12000)[:, None]
    return mixed * (10 ** (-1.9 / 20) / np.abs(mixed).max())


if __name__ == "__main__":
    compose()
    track = master()
    assert track.shape == (408000, 2) and np.isfinite(track).all() and np.abs(track).max() < 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT), "wb") as wav:
        wav.setparams((2, 3, RATE, COUNT, "NONE", "not compressed"))
        samples = np.rint(track * (2**23 - 1)).astype("<i4", order="C")
        wav.writeframes(samples.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
    print(OUT, f"{COUNT / RATE:g}s, {RATE} Hz, stereo PCM24")
