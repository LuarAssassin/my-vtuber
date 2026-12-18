import * as THREE from 'three';
export const MANSION_LIGHT = {value:0};
export const SHARED_AMBIENT_TINT = new THREE.Color(1,1,1);
export const ink = {value:1};
export function shade(src:THREE.MeshBasicMaterial){
 const name=src.name;
 const isSkin=/Porcelain|Skin|Nape|Neck|Rose/.test(name);
 const hair=/Fringe|Under|Silk|Braid|Crown/.test(name);
 const cloth=/Ivory|Winter|Collar|Cuff|Serge|Rib|Tie|Bandeau|Trim|Cravat/.test(name);
 const metal=/Glint|Silver|Steel|Onyx/.test(name);
 const flat=/Mouth|White|Liner|Lashes|Brows|Obsidian|Catchlight|Extra/.test(name);
 const m=new THREE.MeshLambertMaterial({name,map:src.map,color:src.color,side:THREE.DoubleSide,alphaTest:src.alphaTest});
 m.alphaToCoverage=!!src.alphaTest && !hair;
 if(m.map) m.map.anisotropy=8;
 m.onBeforeCompile=s=>{
  Object.assign(s.uniforms,{tint:{value:SHARED_AMBIENT_TINT},night:MANSION_LIGHT,ink});
  s.fragmentShader='uniform vec3 tint; uniform float night,ink;\n'+s.fragmentShader;
  s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`
    vec3 N=normalize(normal);
    float ndl=dot(N, normalize(vec3(-.4,.65,.71)));
    float facing=abs(dot(N,normalize(vViewPosition)));
    float band=smoothstep(.28,.37,ndl);
    float rim=pow(clamp(1.-facing,0.,1.),2.6);
    vec3 albedo=diffuseColor.rgb;
    vec3 light=mix(vec3(.54,.55,.66),vec3(.98,1.,1.),band)*(.89+.13*ndl);
    ${isSkin?'light=mix(vec3(.95,.77,.76),vec3(1.),smoothstep(-.54,-.15,ndl));':''}
    ${hair?'light=mix(vec3(.64,.69,.78),vec3(1.06),smoothstep(-.15,.39,ndl));':''}
    ${cloth?'light=mix(vec3(.64,.61,.695),vec3(.99,.98,.98),smoothstep(-.22,.62,ndl));':''}
    ${metal?'light=vec3(.68+.43*ndl)+vec3(1.45)*pow(max(0.,dot(N,normalize(vec3(-.34,.52,.86)))),18.);':''}
    vec3 lit=albedo*light;
    float window=smoothstep(.22,.94,-N.x);
    float bounce=smoothstep(.3,.96,N.x);
    lit+=night*(.029+.105*rim)*window*vec3(.43,.67,1.);
    lit+=night*(.022+.054*rim)*bounce*vec3(1.,.53,.24);
    lit+=rim*.009*vec3(.48,.67,1.);
    lit*=1.-ink*${hair?'.4':isSkin?'.23':'.52'}*(1.-smoothstep(.015,.13,facing));
    outgoingLight=${flat?'albedo':'lit'}*tint;
    #include <opaque_fragment>`);
 };
 m.customProgramCacheKey=()=>[isSkin,hair,flat,cloth,metal].join('/');
 return m;
}
