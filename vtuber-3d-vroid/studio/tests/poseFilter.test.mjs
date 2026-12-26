import assert from 'node:assert/strict';
import test from 'node:test';
import { calibratePose, newPoseState, readFace, stepPose } from '../src/tracking/poseFilter.ts';
import { LocalFaceTracker } from '../src/tracking/faceTracker.ts';
import { FaceLandmarker, FilesetResolver } from '@mediapipe/tasks-vision';

const matrix = yaw => [Math.cos(yaw), 0, -Math.sin(yaw), 0, 0, 1, 0, 0, Math.sin(yaw), 0, Math.cos(yaw), 0, 0, 0, 0, 1];
const face = (scores = {}, yaw = 0) => readFace(
  Object.entries({ jawOpen: 0, ...scores }).map(([categoryName, score]) => ({ categoryName, score })),
  matrix(yaw),
);
const voice = p => p.aa + p.ih + p.ou + p.ee + p.oh;

test('both eyes drive the same gaze and blinking freezes gaze without losing winks', () => {
  const left = face({ eyeLookOutLeft: .8, eyeLookUpLeft: .5 });
  const right = face({ eyeLookInRight: .8, eyeLookUpRight: .5 });
  assert.equal(left.eyeX, right.eyeX);
  assert.equal(left.eyeY, right.eyeY);
  const both = face({ eyeLookOutLeft: .8, eyeLookInRight: .8 });
  assert.equal(both.eyeX, 2 * left.eyeX);
  let s = stepPose(newPoseState(), both, 0);
  const originalX = s.pose.eyeX;
  s = stepPose(s, face({ eyeBlinkRight: .9, eyeLookOutRight: 1 }), 17);
  assert.equal(s.pose.eyeX, originalX);
  assert.equal(s.pose.blinkL, 1);
  assert.equal(s.pose.blinkR, 0);
  s = stepPose(s, face({ eyeBlinkLeft: .8, eyeBlinkRight: .8 }), 33);
  assert.equal(s.pose.blinkR, 1);
  assert.equal(s.pose.blinkL, 1);
  s = stepPose(s, face(), 66);
  assert.ok(s.pose.blinkR > 0 && s.pose.blinkR < .4);
});

test('closed-lip smiles and puckering are silent, while open vowels remain distinct', () => {
  const pose = scores => stepPose(newPoseState(), face(scores), 0).pose;
  const smile = pose({ mouthSmileLeft: .85, mouthSmileRight: .85, mouthStretchLeft: .7 });
  assert.ok(smile.smile > .5);
  assert.equal(voice(smile), 0);
  assert.equal(voice(pose({ mouthPucker: .95 })), 0);
  assert.equal(voice(pose({ jawOpen: .6, mouthClose: .9, mouthFunnel: .82 })), 0);
  assert.ok(pose({ jawOpen: .6 }).aa > .85);
  assert.ok(pose({ jawOpen: .6, mouthPucker: .9 }).oh > .85);
  assert.ok(pose({ jawOpen: .6, mouthStretchRight: .9 }).ee > .85);
});

test('calibration uses recent accepted samples only and resets head, gaze and rest jaw', () => {
  const offset = y => face({ eyeLookInRight: .25, jawOpen: .155, mouthPucker: .21 }, y);
  let s = stepPose(newPoseState(), offset(-.2), 0);
  s = stepPose(s, offset(.16), 500);
  s = stepPose(s, offset(.18), 533);
  assert.equal(stepPose(s, offset(.31), 533), s);
  assert.equal(calibratePose(s, 540), null);
  s = stepPose(s, offset(.2), 566);
  assert.ok(voice(s.pose) > 0);
  assert.equal(calibratePose(stepPose(s, face({ eyeBlinkLeft: .99 }), 599), 600), null);
  assert.equal(calibratePose(stepPose(s, null, 599), 600), null);
  assert.equal(calibratePose(s, 790), null);
  const centered = calibratePose(s, 570);
  assert.ok(Math.abs(centered.center.headYaw - .18 * .9) < 1e-6);
  s = stepPose(centered, offset(.18), 599);
  assert.equal(s.pose.headYaw, 0);
  assert.equal(s.pose.eyeX, 0);
  assert.equal(voice(s.pose), 0);
  assert.ok(stepPose(s, offset(.4), 640).pose.headYaw > .1);
});

test('brief missing detections hold, then decay towards rest independently of frame rate', () => {
  assert.equal(readFace(undefined, matrix(0)), null);
  assert.equal(readFace([{ categoryName: 'jawOpen', score: .2 }], matrix(NaN)), null);
  const active = stepPose(newPoseState(), face({ jawOpen: .4 }, .3), 0);
  const held = stepPose(active, null, 100);
  assert.deepEqual(held.pose, active.pose);
  const fading = stepPose(held, null, 250);
  assert.ok(fading.pose.headYaw > 0 && fading.pose.headYaw < active.pose.headYaw / 2);
  const moreSteps = stepPose(stepPose(held, null, 150), null, 250);
  assert.ok(Math.abs(moreSteps.pose.headYaw - fading.pose.headYaw) < 1e-9);
  assert.deepEqual(stepPose(fading, null, 800).pose, newPoseState().pose);
});

test('camera lifecycle uses distinct video frames, clears stale callbacks and releases resources', async t => {
  let now = 0, tick, watchdog;
  let detected = 0, stopped = 0, closed = 0, cancelled = 0;
  const poses = [];
  const video = {
    readyState: 2, play: async () => {},
    requestVideoFrameCallback(cb) { tick = cb; return 3; },
    cancelVideoFrameCallback(id) { assert.equal(id, 3); cancelled++; },
  };
  const stream = { active: true, getTracks: () => [{ stop: () => stopped++ }] };
  t.mock.method(performance, 'now', () => now);
  t.mock.method(FilesetResolver, 'forVisionTasks', async () => ({}));
  t.mock.method(FaceLandmarker, 'createFromOptions', async () => ({
    close() { closed++; },
    detectForVideo() {
      detected++;
      return {
        faceBlendshapes: [{ categories: [{ categoryName: 'jawOpen', score: .13 }] }],
        facialTransformationMatrixes: [{ data: matrix(.2) }],
      };
    },
  }));
  globalThis.window = {
    setInterval(cb) { watchdog = cb; return 1; },
    clearInterval() { watchdog = null; },
  };
  navigator.mediaDevices = { getUserMedia: async () => stream };
  t.after(() => { delete globalThis.window; delete navigator.mediaDevices; });
  const tracker = new LocalFaceTracker(video, { getContext: () => null }, p => poses.push(p));
  assert.equal(tracker.calibrate(), false);
  await Promise.all([tracker.start(), tracker.start()]);
  for (const mediaTime of [0, 0, .033, .066]) {
    now += 33;
    tick(now, { mediaTime });
  }
  assert.equal(detected, 3);
  assert.equal(tracker.calibrate(), true);
  const stale = tick;
  tracker.stop();
  assert.equal(watchdog, null);
  assert.equal(video.srcObject, null);
  assert.equal(tracker.active, false);
  assert.deepEqual(poses.at(-1), newPoseState().pose);
  await tracker.start();
  now += 33;
  stale(now, { mediaTime: .1 });
  tick(now, { mediaTime: 0 });
  assert.equal(detected, 4);
  assert.ok(poses.at(-1).headYaw > .1);
  assert.equal(tracker.calibrate(), false);
  now += 805;
  watchdog();
  assert.deepEqual(poses.at(-1), newPoseState().pose);
  let disconnected = 0;
  tracker.onDisconnect = () => disconnected++;
  stream.active = false;
  watchdog();
  assert.equal(disconnected, 1);
  assert.equal(tracker.active, false);
  assert.equal(watchdog, null);
  assert.deepEqual([stopped, closed, cancelled], [2, 2, 2]);
});
