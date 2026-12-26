import fs from 'node:fs';
import validator from 'gltf-validator';
import Ajv from 'ajv/dist/2020.js';
import assert from 'node:assert/strict';
const ajv=new Ajv({strict:false,allErrors:true,validateSchema:false});
const dir='../scripts/schemas/';
for (const file of fs.readdirSync(dir).filter(f=>f.endsWith('.json'))) {
 const schema=JSON.parse(fs.readFileSync(dir+file));
 delete schema.$id;
 ajv.addSchema(schema,file);
}
const report={};
const atelier=process.argv.includes('--atelier');
const modelPath=atelier?'public/model/atelier/':'public/model/';
const qa=atelier?'../qa/atelier/':'../qa/';
fs.mkdirSync(qa,{recursive:true});
for(const name of fs.readdirSync(modelPath).filter(n=>/^azure_magus_vroid(_navy)?\.(glb|vrm)$/.test(n))){
 const src=fs.readFileSync(modelPath+name);
 if(!atelier)assert(src.equals(fs.readFileSync('../blender/'+name)));
 const r=await validator.validateBytes(new Uint8Array(src),{uri:name,maxIssues:5000});
 fs.writeFileSync(qa+name+'.validation.json',JSON.stringify(r,null,2));
 const g=JSON.parse(src.toString('utf8',20,20+src.readUInt32LE(12)));
 const result=report[name]={errors:r.issues.numErrors,warnings:r.issues.numWarnings,infos:r.issues.numInfos,triangles:r.info.totalTriangleCount};
 const ext=g.extensions;
 if(atelier){
  for(const node of ['Compass_Clasp','Compass_Brooch']){
   const part=g.nodes.find(n=>n.name===node);
   assert(part?.skin!==undefined && part.mesh!==undefined);
  }
  const face=g.meshes[g.nodes.find(n=>n.name==='Face').mesh];
  assert.equal(new Set(face.extras.targetNames).size,56);
  assert(face.primitives.every(p=>p.targets.length===56));
  assert.equal(g.nodes.filter(n=>/^(Curl|Temple|Sash|Cascade)_/.test(n.name)).length,35);
  assert(!g.cameras && !g.animations);
 }
 if(ext){
  const issues=[];
  function check(type,obj){
   const v=ajv.getSchema(type+'.schema.json');
   if(!v(obj))issues.push(...v.errors);
  }
  check('VRMC_vrm',ext.VRMC_vrm);
  check('VRMC_springBone',ext.VRMC_springBone);
  g.materials.forEach(m=>check('VRMC_materials_mtoon',m.extensions.VRMC_materials_mtoon));
  const vrm=ext.VRMC_vrm,bones=Object.values(vrm.humanoid.humanBones).map(j=>j.node);
  if(atelier){
   assert.equal(ext.VRMC_springBone.springs.length,10);
   assert.equal(Object.keys(vrm.expressions.custom).length,56);
   assert.equal(Object.keys(vrm.expressions.preset).length,14);
  }
  assert.equal(new Set(bones).size,54);
  assert(bones.every(x=>g.skins[0].joints.includes(x)));
  for(const s of ext.VRMC_springBone.springs)s.joints.slice(1).forEach((j,i)=>assert(g.nodes[s.joints[i].node].children.includes(j.node)));
  for(const e of Object.values(vrm.expressions))for(const exp of Object.values(e))for(const bind of exp.morphTargetBinds){
   const mesh=g.meshes[g.nodes[bind.node].mesh];assert(mesh.primitives.every(p=>p.targets.length===56&&p.targets[bind.index]));
  }
  Object.assign(result,{vrmSchemaErrors:issues.length,vrmSchemaIssues:issues,humanoid:bones.length,native:Object.keys(vrm.expressions.custom).length,presets:Object.keys(vrm.expressions.preset).length,springChains:ext.VRMC_springBone.springs.length});
 }
 console.log(name,result);
 if(result.errors||result.warnings||result.vrmSchemaErrors)process.exitCode=1;
}
assert.equal(Object.keys(report).length,atelier?3:4);
fs.writeFileSync(qa+'validation.json',JSON.stringify(report,null,2));
