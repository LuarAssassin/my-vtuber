import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import { SpringBoneSystem } from '../src/engine/springPhysics.ts';
import { ACTION_META, evaluateActionPose } from '../src/engine/actionLibrary.ts';

function fixture() {
  const stage=new THREE.Group();
  const system=new SpringBoneSystem();
  for(const name of ['Cascade_0','Cascade_1','Cascade_2','Cascade_3','Cascade_4',
                     'Curl','Temple_L','Temple_R','Sash_L','Sash_R']) {
    let parent=stage;
    for(let i=0;i<(name.startsWith('Cascade')?4:3);i++) {
      const bone=new THREE.Bone();
      bone.name=name+'_'+i;
      parent.add(bone);
      parent=bone;
    }
  }
  const extra=new THREE.Bone();extra.name='J_Bip_R_Hand';stage.add(extra);
  system.registerFromRoot(stage);
  return {stage,system};
}

test('all 35 hair and ribbon controls respond, settle, and reset without affecting the hands',()=>{
  const {stage,system}=fixture();
  assert.equal(system.chainCount,35);
  for(let i=0;i<=20;i++)system.update(1/60,-.48*i/20,.06,.02);
  const read=name=>stage.getObjectByName(name).rotation.z;
  assert.ok(read('Sash_L_0')<read('Cascade_0_0'));
  assert.ok(read('Temple_L_0')>0);
  const v=read('Curl_0');
  system.update(0,-.48,.06,.02);
  assert.equal(read('Curl_0'),v);
  for(let i=0;i<120;i++)system.update(1/60,0,0,0);
  assert.ok(Math.abs(read('Sash_L_0'))<.012);
  assert.equal(read('J_Bip_R_Hand'),0);
  system.reset();
  stage.traverse(o=>assert.ok(o.quaternion.equals(new THREE.Quaternion())));
});

test('short and long frame times stay finite and bounded, including tab resume',()=>{
  const {system,stage}=fixture();
  for(const dt of [0,1/240,.02,.17,1.3,.05,.2,0]) {
    system.update(dt,.61,-.33,.3);system.update(dt,-.61,.31,-.29);
    stage.traverse(o=>assert.ok(Number.isFinite(o.rotation.z)&&Math.abs(o.rotation.z)<.2));
  }
});

test('same motion has similar deflection at 30, 60 and 120 fps',()=>{
  const run=fps=>{
    const {system,stage}=fixture();
    for(let i=0;i<=fps;i++)system.update(1/fps,.47*Math.sin(i/fps*4.6),.09,.063);
    return stage.getObjectByName('Sash_L_0').rotation.z;
  };
  assert.ok(Math.abs(run(30)-run(60))<.012);
  assert.ok(Math.abs(run(60)-run(120))<.008);
});

test('each gesture returns to idle and its finger curves stay continuous',()=>{
  for(const name of Object.keys(ACTION_META)) {
    if(name==='idle')continue;
    let previous={};
    for(let i=0;i<=Math.ceil(ACTION_META[name].duration*60);i++) {
      const state=evaluateActionPose(name,i/60,0);
      for(const key of new Set([...Object.keys(previous),...Object.keys(state.bones)])) {
        const prev=previous[key]??[0,0,0];
        const next=state.bones[key]??[0,0,0];
        for(let k=0;k<3;k++)assert.ok(Math.abs(next[k]-prev[k])<.196,name+' '+key+' at '+i);
      }
      previous=state.bones;
    }
    for(const value of Object.values(previous))assert.ok(value.every(n=>Math.abs(n)<1e-6));
  }
});
