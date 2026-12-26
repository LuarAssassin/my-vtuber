import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import { gestureFrame, blendFrame, fixedFrame, turntableYaw } from '../src/engine/actionCamera.ts';
import { ACTION_META, crossfadeGesture, evaluateActionPose } from '../src/engine/actionLibrary.ts';
import { StarGift, starTiming } from '../src/engine/starGift.ts';

test('the turntable takes the short arc home even after many full turns',()=>{
  for(const hz of [24,30,60,120]){
    let yaw=0;
    for(let i=0;i<120*hz;i++) {
      const prev=yaw;
      yaw=turntableYaw(yaw,true,1/hz);
      assert.ok(Math.abs(yaw)<=Math.PI);
      const step=Math.atan2(Math.sin(yaw-prev),Math.cos(yaw-prev));
      assert.ok(Math.abs(step-.55/hz)<1e-12);
    }
    for(const start of [yaw,Math.PI,-3.1,38*Math.PI-.35,-104*Math.PI+.59]){
      let pos=start;
      for(let i=0;i<3*hz;i++){
        const prev=Math.atan2(Math.sin(pos),Math.cos(pos));
        pos=turntableYaw(pos,false,1/hz);
        assert.ok(Math.abs(pos)<=Math.abs(prev) && pos*prev>=0);
        assert.ok(Math.abs(pos-prev)<=2.95/hz+1e-9);
      }
      assert.equal(pos,0);
    }
  }
});

test('framing returns to the exact preset at 30, 60 and 120 Hz',()=>{
  for(const hz of [30,60,120]){
    for(const cam of ['portrait','bust','face','back','full','side','threeQuarter']){
      for(const aspect of [9/16,1,16/9]){
        for(const [name,{duration}] of Object.entries(ACTION_META)){
          const frame=fixedFrame();
          let max=1;
          for(let j=0;j<(duration+1)*hz;j++){
            const target=gestureFrame(cam,aspect,name,j/hz,duration);
            blendFrame(frame,target,1/hz);
            max=Math.max(max,frame.scale);
            assert.ok(frame.scale>=1 && frame.scale<2.6);
          }
          assert.deepEqual(frame,fixedFrame());
          if(name==='idle'||!['portrait','bust'].includes(cam))assert.equal(max,1);
          if(cam==='portrait' && name!=='idle')assert.ok(max>1);
        }
      }
    }
  }
});

test('a gesture interruption blends every arm and finger, with no stale pose at completion',()=>{
  for(const from of Object.keys(ACTION_META))for(const to of Object.keys(ACTION_META)){
    const a=evaluateActionPose(from,1.19,1.19);
    const b=evaluateActionPose(to,.284,1.474);
    const start=crossfadeGesture(a,b,0);
    for(const [name,value] of Object.entries(a.bones))assert.deepEqual(start.bones[name],value);
    const halfway=crossfadeGesture(a,b,.155);
    for(const [name,v] of Object.entries(halfway.bones)){
      v.forEach((component,j)=>{
        const expected=((a.bones[name]?.[j]??0)+(b.bones[name]?.[j]??0))*.5;
        assert.ok(Math.abs(expected-component)<1e-7);
      });
    }
    assert.deepEqual(crossfadeGesture(a,b,.31),b);
  }
});

test('wave and cheer reopen the eyes before the wrist drops',()=>{
  for(const name of ['wave','cheer']){
    assert.ok(evaluateActionPose(name,1,0).smileBoost>.8);
    assert.ok(evaluateActionPose(name,1.9,0).smileBoost<.39);
    assert.ok(evaluateActionPose(name,1.9,0).bones.J_Bip_R_LowerArm[1]>1.3);
  }
});

test('star comes from the actual accessory, advances through the wink and clears when cancelled',()=>{
  const root=new THREE.Group();
  for(const name of ['J_Bip_C_Chest','J_Bip_C_Head','J_Bip_R_Hand']){
    const bone=new THREE.Bone();
    bone.name=name;
    root.add(bone);
  }
  const pin=new THREE.Mesh(new THREE.OctahedronGeometry(.01),new THREE.MeshBasicMaterial());
  pin.name='Compass_Clasp';
  pin.material.name='Sapphire';
  root.add(pin);
  const before=pin.geometry.attributes.position.array.slice();
  const light=new THREE.Vector4(0,0,0,0);
  const gift=new StarGift(root,light);
  assert.deepEqual(pin.geometry.attributes.position.array,before);
  assert.notEqual(gift.root.children[0].children[0].geometry,pin.geometry);
  const camera=new THREE.PerspectiveCamera(30,1,.01,10);
  camera.position.set(0,1.31,1.6);
  const hand=root.getObjectByName('J_Bip_R_Hand');
  hand.position.set(-.2,1.28,.42);
  gift.update(1.5,camera);
  assert.ok(light.w>.5);
  const p=light.clone();
  hand.position.x-=.032;
  gift.update(1.5,camera);
  assert.ok(Math.abs(light.x-p.x+.032)<1e-6);
  gift.update(2.4,camera);
  const atWink=light.z;
  gift.update(2.62,camera);
  assert.ok(light.z>atWink);
  assert.ok(starTiming(2.4).show>.99 && starTiming(2.62).show<.7);
  assert.ok(starTiming(2.847).answer>.99);
  gift.update(0,camera);
  assert.equal(light.w,0);
  assert.equal(gift.root.visible,false);
});
