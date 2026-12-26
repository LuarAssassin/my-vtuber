import assert from 'node:assert/strict';
import test from 'node:test';
import { AudioLipSync } from '../src/tracking/audioLipSync.ts';

// Deterministic analyser fixture. Exercise the file path without a microphone,
// browser, audio hardware or external dependencies.
async function fixture(t, sampleRate = 48000) {
  const input = { db: -24, bands: [0, 255, 0] };
  const analyser = {
    get frequencyBinCount() { return this.fftSize / 2; },
    getFloatTimeDomainData(pcm) {
      const amplitude = 10 ** (input.db / 20);
      for (let i = 0; i < pcm.length; i++) pcm[i] = i % 2 ? amplitude : -amplitude;
    },
    getByteFrequencyData(bins) {
      for (let i = 0; i < bins.length; i++) {
        const hz = i * sampleRate / this.fftSize;
        bins[i] = input.bands[hz < 700 ? 0 : hz < 1800 ? 1 : 2];
      }
    },
  };
  const client = new AudioLipSync();
  const audio = { paused: true, play() { this.paused = false; } };
  const ctx = {
    sampleRate,
    createAnalyser: () => analyser,
    createMediaStreamDestination: () => ({ stream: {} }),
    createMediaElementSource: () => ({ connect() {} }),
    resume() {},
  };
  const { AudioContext, Audio } = globalThis;
  try {
    globalThis.AudioContext = class { constructor() { return ctx; } };
    globalThis.Audio = class { constructor() { return audio; } };
    client.loadFile(new File([], 'fixture.wav'));
    t.after(() => URL.revokeObjectURL(audio.src));
  } finally {
    globalThis.AudioContext = AudioContext;
    globalThis.Audio = Audio;
  }
  await client.playLoadedFile();
  return { input, audio, client, analyser };
}

test('same attack and release over equal time at 24, 30, 60 and 120 fps', async t => {
  for (const fps of [24, 30, 60, 120]) {
    const { client, audio } = await fixture(t);
    for (let n = 0; n < fps / 6; n++) client.sample(1 / fps);
    const attack = client.sample(0).aa;
    assert.ok(Math.abs(attack - (1 - Math.exp(-1 / (6 * 0.035)))) < 1e-6);
    audio.paused = true;
    for (let n = 0; n < fps / 6; n++) client.sample(1 / fps);
    assert.ok(Math.abs(client.sample(0).aa - attack * Math.exp(-1 / (6 * 0.06))) < 1e-6);
  }
});

test('physical frequency bands remain stable across sample rates', async t => {
  for (const hz of [16000, 22050, 32000, 44100, 48000, 96000]) {
    const { client, input, analyser } = await fixture(t, hz);
    assert.ok(Math.abs(analyser.fftSize / hz - 0.022) < 0.008);
    assert.equal(analyser.smoothingTimeConstant, 0);
    for (const [bands, expected] of [[[255,0,0], 'oh'], [[0,255,0], 'aa'], [[0,0,255], 'ee']]) {
      input.bands = bands;
      const weights = client.sample(0.5);
      const values = Object.values(weights);
      assert.equal(weights[expected], Math.max(...values));
      assert.ok(weights[expected] > 0.35);
      assert.ok(values.every(v => Number.isFinite(v) && v >= 0));
      assert.ok(values.reduce((a, b) => a + b, 0) <= 1 + 1e-9);
    }
  }
});

test('quiet waveforms gate noisy FFT readings and fade up smoothly', async t => {
  const { client, input } = await fixture(t);
  input.db = -60;
  assert.equal(client.sample().aa, 0);
  input.db = -45;
  assert.ok(Math.abs(client.sample(1).aa - 0.5) < 1e-5);
  input.db = -35;
  assert.ok(client.sample(1).aa > 0.99);
  input.db = -60;
  assert.ok(client.sample(0.3).aa < 0.01);
});

test('two similar frequency peaks blend rather than flipping the mouth', async t => {
  const { client, input } = await fixture(t);
  input.bands = [181,180,0];
  const a = client.sample(1);
  input.bands = [180,181,0];
  const b = client.sample(1);
  assert.ok(a.oh > 0.2 && b.oh > 0.2 && a.aa > 0.2 && b.aa > 0.2);
  assert.ok(Math.abs(a.aa - b.aa) < 0.05);
});
