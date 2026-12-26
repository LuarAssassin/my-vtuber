import * as THREE from 'three';
export const MANSION_LIGHT = {value:0};
export const SHARED_AMBIENT_TINT = new THREE.Color(1,1,1);
export const ink = {value:1};
export const portrait = {value:1};
export function shade(src:THREE.MeshBasicMaterial){
 const name=src.name;
 const isSkin=/Porcelain|Skin|Nape|Neck|Rose/.test(name);
 const hair=/Fringe|Under|Silk|Braid|Crown/.test(name);
 const cloth=/Ivory|Winter|Collar|Cuff|Serge|Rib|Tie|Bandeau|Trim|Cravat/.test(name);
 const metal=/Glint|Silver|Steel|Onyx/.test(name);
 const flat=/Mouth|White|Liner|Lashes|Brows|Obsidian|Catchlight|Extra/.test(name);
 const iris=name==='Obsidian' && !!src.map;
 const face=name==='Porcelain' && !!src.map;
 const m=new THREE.MeshLambertMaterial({name,map:src.map,color:src.color,side:THREE.DoubleSide,alphaTest:src.alphaTest});
 m.alphaToCoverage=!!src.alphaTest && !hair;
 if(m.map) m.map.anisotropy=8;
 m.onBeforeCompile=s=>{
  Object.assign(s.uniforms,{tint:{value:SHARED_AMBIENT_TINT},night:MANSION_LIGHT,ink,portrait});
  s.fragmentShader='uniform vec3 tint; uniform float night,ink,portrait;\n'+s.fragmentShader;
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
    if (portrait > 0.5) {
      ${iris?`
      // The two iris islands share the analytic UV convention in scripts/maps.py.
      vec2 uv=vec2((fract(vMapUv.x*2.)-.5)*4.75,(vMapUv.y-.506)*3.62);
      float r=length(uv);
      float aperture=length(vec2(uv.x*1.24,uv.y+.035));
      float edge=1.-smoothstep(.70,.92,r);
      float radial=atan(uv.y,uv.x);
      float stria=1.+.095*sin(42.*radial+5.*r)+.07*cos(71.*radial);
      float lower=smoothstep(-.32,.72,uv.y);
      vec3 jewel=mix(vec3(.021,.039,.122),vec3(.049,.39,.73),lower*lower);
      jewel+=vec3(.027,.09,.16)*exp(-pow(abs(r-.48)*14.,2.));
      jewel*=stria*smoothstep(-.71,-.15,uv.y);
      vec3 irisColor=mix(vec3(.005,.009,.029),jewel,edge*smoothstep(.315,.405,aperture));
      irisColor+=vec3(.18,.4,.51)*exp(-pow(abs(r-.672)*21.,2.))*smoothstep(.35,.65,uv.y);
      vec2 spot=uv-vec2(.32,-.29);
      float key=1.-smoothstep(.117,.17,length(spot));
      float gleam=exp(-abs(spot.x*24.)-abs(spot.y*5.))+exp(-abs(spot.y*30.)-abs(spot.x*6.));
      irisColor+=vec3(.87,.96,1.)*(key+.56*gleam);
      irisColor+=vec3(.22,.38,.6)*exp(-pow(abs(uv.y+.30)*15.,2.)-pow(abs(uv.x+.29)*3.5,2.));
      outgoingLight=(irisColor+.18*albedo)*tint;`:''}
      ${face?`
      vec2 cheek=(abs(vMapUv-vec2(.5,.644))-vec2(.15,0.))/vec2(.078,.035);
      float rose=exp(-dot(cheek,cheek));
      vec2 lip=(vMapUv-vec2(.5,.757))/vec2(.048,.009);
      float warmth=exp(-dot(lip,lip));
      outgoingLight*=vec3(1.035,1.015,1.025);
      outgoingLight*=1.-vec3(0.,.17,.135)*rose-vec3(.08,.35,.24)*warmth;
      outgoingLight+=vec3(.061,.033,.024)*rim;`:''}
      ${hair?`
      float sweep=dot(N,normalize(vec3(-.21,.81,.46)));
      float satin=exp(-pow(abs(sweep-.66)*12.,2.))*smoothstep(.38,.87,facing);
      vec3 base=lit*vec3(.62,.773,1.03);
      base+=vec3(.036,.069,.123)*satin;
      base+=vec3(.065,.21,.355)*rim*window+vec3(.235,.106,.13)*rim*bounce;
      outgoingLight=base*tint;`:''}
      ${cloth?'outgoingLight+=vec3(.06,.102,.17)*rim*(.45+.55*window);':''}
      ${metal?'outgoingLight+=vec3(.065,.16,.24)*rim;':''}
    }
    #include <opaque_fragment>`);
 };
 m.customProgramCacheKey=()=>[isSkin,hair,flat,cloth,metal,iris,face].join('/');
 return m;
}
