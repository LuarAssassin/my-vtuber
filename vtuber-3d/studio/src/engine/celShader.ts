import * as THREE from 'three';

interface CelProfile {
  shadowTint: THREE.Color;
  celEdge: number;
  celSoft: number;
  rimColor: THREE.Color;
  rimStrength: number;
  unlit?: boolean;
  alphaBlend?: boolean;
  outlineColor?: THREE.Color;
  outlineThick?: number;
  noOutline?: boolean;
}

function srgb(r: number, g: number, b: number): THREE.Color {
  return new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace);
}

const OUTLINE_ANIME = srgb(0.14, 0.14, 0.22);

const CEL_PROFILES: Record<string, CelProfile> = {
  Mat_TripoAnimeBody: {
    shadowTint: srgb(0.91, 0.87, 0.92),
    celEdge: 0.585,
    celSoft: 0.07,
    rimColor: srgb(0.88, 0.93, 1.0),
    rimStrength: 0.035,
    outlineColor: OUTLINE_ANIME,
    outlineThick: 0.0011,
  },
};

export const MANSION_LIGHT = { value: 0 };
export const SHARED_KEY_DIR = new THREE.Vector3(-0.34, 0.46, 0.82).normalize();
export const SHARED_AMBIENT_TINT = new THREE.Color(1, 1, 1);

export function createAnimeCelMaterial(
  baseMat: THREE.MeshStandardMaterial,
  matName: string,
  overrideMap?: THREE.Texture | null,
): THREE.Material {
  const prof = CEL_PROFILES[matName] ?? {
    shadowTint: srgb(0.90, 0.86, 0.92),
    celEdge: 0.32,
    celSoft: 0.14,
    rimColor: srgb(0.90, 0.94, 1.0),
    rimStrength: 0.06,
    outlineColor: OUTLINE_ANIME,
    outlineThick: 0.0011,
  };

  const map = overrideMap !== undefined ? overrideMap : baseMat.map;
  if (map) {
    map.colorSpace = THREE.SRGBColorSpace;
  }

  if (matName === 'Mat_Porcelain') {
    // Share the scene tint with the jaw, including the night studio environment.
    const skin = new THREE.MeshBasicMaterial({ name: matName, map: map ?? null, side: THREE.DoubleSide });
    skin.color = SHARED_AMBIENT_TINT;
    return skin;
  }
  if (prof.unlit || /^(Mat_(ProfileInk|Cheek|Silver.*|EyeLash|EyeBrow|Crease|Iris|Lip.*|Mucosa|Throat|Teeth|Tongue|Lid|Fold))$/.test(matName)) {
    const feature = new THREE.MeshBasicMaterial({
      name: matName,
      color: map ? new THREE.Color(1, 1, 1) : baseMat.color.clone(),
      map: map ?? null,
      side: THREE.DoubleSide,
    });
    if (matName === 'Mat_ProfileInk') feature.side = THREE.FrontSide;
    if (/^Mat_(LipSkin|Lid|Cheek)$/.test(matName)) {
      const tint = feature.color.clone();
      feature.onBeforeRender = () => { feature.color.copy(tint).multiply(SHARED_AMBIENT_TINT); };
    }
    return feature;
  }

  const celMat = new THREE.MeshLambertMaterial({
    name: matName,
    color: map ? new THREE.Color(1, 1, 1) : baseMat.color.clone(),
    map: map ?? null,
    transparent: Boolean(prof.alphaBlend),
    depthWrite: !prof.alphaBlend,
    side: THREE.FrontSide,
  });

  const uniforms = {
    uMansion: MANSION_LIGHT,
    uKeyDir: { value: SHARED_KEY_DIR },
    uShadowTint: { value: prof.shadowTint.clone() },
    uCelEdge: { value: prof.celEdge },
    uCelSoft: { value: prof.celSoft },
    uRimColor: { value: prof.rimColor.clone() },
    uRimStrength: { value: prof.rimStrength },
    uAmbientTint: { value: SHARED_AMBIENT_TINT },
  };

  celMat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        varying float vRestHeight;
        varying vec3 vCelWorldNormal;
        varying vec3 vCelWorldPos;`,
      )
      .replace(
        '#include <worldpos_vertex>',
        `#include <worldpos_vertex>
        vec4 celWp = vec4( transformed, 1.0 );
        #ifdef USE_INSTANCING
          celWp = instanceMatrix * celWp;
        #endif
        celWp = modelMatrix * celWp;
        vRestHeight = position.y;
        vCelWorldPos = celWp.xyz;
        vCelWorldNormal = normalize( mat3( modelMatrix ) * objectNormal );`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform float uMansion;
        uniform vec3 uKeyDir;
        uniform vec3 uShadowTint;
        uniform float uCelEdge;
        uniform float uCelSoft;
        uniform vec3 uRimColor;
        uniform float uRimStrength;
        uniform vec3 uAmbientTint;
        varying float vRestHeight;
        varying vec3 vCelWorldNormal;
        varying vec3 vCelWorldPos;`,
      )
      .replace(
        '#include <opaque_fragment>',
        `
        vec3 baseCol = diffuseColor.rgb;
        vec3 wn = normalize( vCelWorldNormal );
        float ndl = dot( wn, normalize( uKeyDir ) ) * 0.5 + 0.5;
        float celFac = smoothstep( uCelEdge - uCelSoft, uCelEdge + uCelSoft, ndl );
        vec3 litCol = mix( baseCol * uShadowTint, baseCol, celFac );

        vec3 viewDirW = normalize( cameraPosition - vCelWorldPos );
        float fresnel = pow( clamp( 1.0 - abs( dot( wn, viewDirW ) ), 0.0, 1.0 ), 3.2 );
        float rimFac = smoothstep( 0.48, 0.90, fresnel ) * uRimStrength;
        litCol = 1.0 - ( 1.0 - litCol ) * ( 1.0 - uRimColor * rimFac );

        // A restrained second lobe follows the head when the character turns.
        float hair = smoothstep(0.08, 0.20, baseCol.b - baseCol.r) * smoothstep(1.37, 1.425, vRestHeight);
        vec3 halfDir = normalize(viewDirW + uKeyDir);
        float gloss = smoothstep(0.70, 0.96, dot(wn, halfDir));
        float ring = 1.0 - smoothstep(0.004, 0.021, abs(vRestHeight - 1.451 - 0.009*wn.x));
        litCol += hair * gloss * ring * vec3(0.038, 0.058, 0.072);
        // Window on camera left, warmer shelves on camera right.
        float edge = pow(clamp(1.0 - abs(dot(wn,viewDirW)),0.0,1.0), 2.1);
        float windowLight = smoothstep(-0.12,0.78,dot(wn, normalize(vec3(-.85,.46,-.28))));
        float shelf = smoothstep(.1,.9,dot(wn, normalize(vec3(.91,.25,.22))));
        vec3 moon = vec3(.060,.115,.235) * windowLight * (.12 + .88*edge);
        vec3 warm = vec3(.052,.024,.009) * shelf * (.33 + .67*edge);
        outgoingLight = litCol * uAmbientTint + (moon + warm) * uMansion * (1.0 - litCol);
        #include <opaque_fragment>`,
      );
  };

  celMat.customProgramCacheKey = () => `tripo_anime_cel_${matName}`;
  return celMat;
}

export function createInvertedOutlineMesh(sourceMesh: THREE.Mesh | THREE.SkinnedMesh, matName: string): THREE.Object3D | null {
  const prof = CEL_PROFILES[matName];
  if (prof?.noOutline || matName !== 'Mat_TripoAnimeBody') return null;

  const outlineColor = prof?.outlineColor ?? OUTLINE_ANIME;
  const thick = prof?.outlineThick ?? 0.0011;

  const outMat = new THREE.MeshBasicMaterial({
    color: outlineColor,
    side: THREE.BackSide,
    depthWrite: true,
  });

  outMat.onBeforeCompile = (shader) => {
    shader.uniforms.uOutlineThick = { value: thick };
    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
        uniform float uOutlineThick;`,
      )
      .replace(
        '#include <begin_vertex>',
        `#include <begin_vertex>
        float range = length((modelViewMatrix * vec4(position, 1.0)).xyz);
        float face = smoothstep(1.25, 1.32, position.y) * (1.0 - smoothstep(1.39, 1.44, position.y))
                   * (1.0 - smoothstep(0.065, 0.095, abs(position.x))) * smoothstep(0.07, 0.10, position.z);
        transformed += normalize(normal) * uOutlineThick * clamp(range * 0.94, 0.46, 1.15) * (1.0 - 0.78 * face);`,
      )
      .replace('#include <project_vertex>', `#include <project_vertex>
        // Recess the hull slightly at grazing angles to avoid interior seam ink.
        gl_Position.z += 0.00012 * gl_Position.w;`);
  };
  outMat.customProgramCacheKey = () => `tripo_outline_${matName}_${thick.toFixed(4)}`;

  if ((sourceMesh as THREE.SkinnedMesh).isSkinnedMesh) {
    const sm = sourceMesh as THREE.SkinnedMesh;
    const outSkinned = new THREE.SkinnedMesh(sm.geometry, outMat);
    outSkinned.morphTargetInfluences = sm.morphTargetInfluences;
    outSkinned.name = `${sm.name}__Outline`;
    outSkinned.bind(sm.skeleton, sm.bindMatrix);
    outSkinned.frustumCulled = false;
    return outSkinned;
  }

  const outMesh = new THREE.Mesh(sourceMesh.geometry, outMat);
  outMesh.name = `${sourceMesh.name}__Outline`;
  outMesh.frustumCulled = false;
  return outMesh;
}
