/// <reference types="vite/client" />
import * as THREE from 'three';
import { MANSION_LIGHT, SHARED_AMBIENT_TINT, ink, portrait } from './celShader';
import fragment from './atelier.glsl?raw';

function family(name:string) {
  if (/Fringe|Starlight|Silk|Under|Braid|Crown|Wisp/.test(name)) return 'HAIR';
  if (/Nape|Neck/.test(name)) return 'THROAT';
  if (/Rose|Skin|Clavicle/.test(name)) return 'SKIN';
  if (/Glint|Silver|Steel|Onyx|Champagne|Platinum|Palladium|Sapphire|Enamel|Gold/.test(name)) return 'JEWEL';
  if (/White|Liner|Lashes|Brows|Extra/.test(name)) return 'INK';
  if (['Mouth','Porcelain','Obsidian','Catchlight'].includes(name)) return name.toUpperCase();
  return 'TEXTILE';
}

/** Centre of the lip opening in the same, pre-skinning space as the fragment.
 * UV landmarks survive GLB vertex reordering. Follow actual deformation even
 * when vowels and expressions are combined, independently of camera angle. */
function lipHeight(mesh: THREE.Mesh, v: number) {
  const {attributes, morphAttributes} = mesh.geometry;
  let index=0, distance=Infinity;
  for (let i=0;i<attributes.uv.count;i++) {
    const d=Math.hypot(attributes.uv.getX(i)-.5,attributes.uv.getY(i)-v);
    if (d<distance) {index=i;distance=d;}
  }
  const rest=attributes.position.getY(index)*1000;
  const morphs=morphAttributes.position.map(a=>a.getY(index)*1000);
  return ()=>{
    let y=rest;
    const weights=mesh.morphTargetInfluences!;
    for (let i=0;i<morphs.length;i++) y+=morphs[i]*weights[i];
    return y;
  };
}

export class AtelierSurface {
  readonly starlight=new THREE.Vector4(0,0,0,0);
  private lips?:[()=>number,()=>number];
  private mouth=new THREE.Vector2(1352,1352);
  private expression=new THREE.Vector3();
  private oralView=new THREE.Vector3();
  update(smile:number, eyeX:number, eyeY:number, rounding=0) {
    this.expression.set(smile,eyeX,eyeY);
    if (this.lips) this.mouth.set(this.lips[0](),this.lips[1]());
    this.oralView.z=THREE.MathUtils.smoothstep(rounding,.09,.45);
  }

  shade(src:THREE.MeshBasicMaterial, mesh:THREE.Mesh){
    const name=src.name;
    const kind=family(name);
    if(name==='Porcelain')this.lips=[lipHeight(mesh,.7553),lipHeight(mesh,.7566)];
    if(name==='Mouth' && mesh instanceof THREE.SkinnedMesh) {
      const head=mesh.skeleton.getBoneByName('J_Bip_C_Head')!;
      const ray=new THREE.Vector3();
      mesh.onBeforeRender=(_,__,camera)=>{
        head.worldToLocal(camera.getWorldPosition(ray));
        this.oralView.x=THREE.MathUtils.clamp(ray.x/Math.max(.24,ray.z-.096),-1.4,1.4);
        this.oralView.y=THREE.MathUtils.clamp((ray.y+.023)/Math.max(.24,ray.z-.096),-.55,.55);
      };
    }
    const cutout = /Lashes|Brows|Liner|Extra|Catchlight|Obsidian|Penny/.test(name);
    const m=new THREE.MeshLambertMaterial({
      name,map:src.map,color:src.color,side:THREE.DoubleSide,vertexColors:src.vertexColors,
      alphaTest:cutout?.35:0,alphaToCoverage:cutout,
    });
    if(m.map)m.map.anisotropy=8;
    m.onBeforeCompile=s=>{
      Object.assign(s.uniforms,{
        tint:{value:SHARED_AMBIENT_TINT},night:MANSION_LIGHT,ink,portrait,
        expression:{value:this.expression},lips:{value:this.mouth},oralView:{value:this.oralView},
        starlight:{value:this.starlight},
      });
      s.vertexShader='varying vec3 modelMm, litPoint;\n'+s.vertexShader.replace(
        '#include <morphtarget_vertex>','#include <morphtarget_vertex>\nmodelMm=transformed*1000.;').replace(
        '#include <project_vertex>','#include <project_vertex>\nlitPoint=(modelMatrix*vec4(transformed,1.)).xyz;');
      const flags='#define STYLE_'+kind+'\n#define MAT_'+name.replace(/[^a-zA-Z0-9_]/g,'_')+'\n';
      s.fragmentShader=flags+
        'uniform vec3 tint,expression,oralView; uniform vec2 lips; uniform vec4 starlight; uniform float night,ink,portrait; varying vec3 modelMm,litPoint;\n'+
        'float bell(float x){return exp(-x*x);}\n'+
        'float spot(vec2 p){return exp(-dot(p,p));}\n'+
        s.fragmentShader.replace('#include <opaque_fragment>',fragment+'\n#include <opaque_fragment>');
    };
    m.customProgramCacheKey=()=> 'atelier/'+name;
    return m;
  }
}
