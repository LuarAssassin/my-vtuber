import * as THREE from 'three';

const smooth=THREE.MathUtils.smoothstep;
const pulse=(t:number,mid:number,width:number)=>Math.exp(-(((t-mid)/width)**2));

/** Animation beats shared by the hand, the light cast on the skin and the glints. */
export function starTiming(t:number) {
  const depart=smooth(t,.443,1.18);
  const send=smooth(t,1.803,2.498);
  const form=smooth(t,.441,.817);
  const fade=smooth(t,2.473,2.803);
  const show=form*(1-fade);
  return {
    depart,send,show,form,fade,
    charge:pulse(t,.457,.201)*smooth(t,0,.2),
    answer:pulse(t,2.847,.153)*(1-smooth(t,2.95,3.16)),
    light:show*(.65+.35*pulse(t,2.26,.22)),
  };
}

const vertex=`
varying vec2 p;
void main(){
  p=uv*2.-1.;
  gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
}`;

const fragment=`
uniform float strength, phase, dial;
varying vec2 p;
float spike(vec2 xy) {
  vec2 d=abs(xy);
  return exp(-d.x*96./max(.05,1.-d.y)-d.y*3.9);
}
void main(){
  float r=length(p), a=atan(p.y,p.x);
  float aa=max(.0025,fwidth(r));
  float rays=spike(p)+spike(p.yx);
  vec3 amber=vec3(1.,.79,.43);
  vec3 azure=vec3(.31,.76,1.);
  float cloud=exp(-r*r*7.5);
  vec3 color=mix(azure,vec3(1.,.97,.87),cloud);
  float opacity=cloud*.42+exp(-r*r*85.)+.92*rays;
  if(dial>0.){
    // Two fine, counter-rotating arcs. The central area stays clear so
    // that the bevelled metal and gemstone can be read at stream size.
    float arc=1.-smoothstep(.003,.008+aa,abs(r-.527));
    float gate=smoothstep(-.51,-.27,cos(4.*a+phase*2.21));
    float rim=(1.-smoothstep(.004,.009+aa,abs(r-.592)))*smoothstep(.18,.64,cos(2.*a-phase));
    float ticks=pow(max(0.,cos(24.*a+phase*1.24)),24.)*smoothstep(.48,.503,r)*(1.-smoothstep(.557,.569,r));
    float stars=0.;
    for(int i=0;i<4;i++){
       float b=float(i)*1.5707963+.21-phase*.37;
       vec2 d=p-vec2(cos(b),sin(b))*.608;
       stars+=1.-smoothstep(.021,.034+aa,abs(d.x)*1.49+abs(d.y));
    }
    float signs=arc*gate+.82*rim+ticks+stars;
    float light=exp(-abs(r-.51)*11.);
    color=mix(azure,amber,clamp(rim+ticks+stars+.18,0.,1.));
    opacity=cloud*.56+.18*light+signs+.23*rays;
  }
  gl_FragColor=vec4(color,min(1.,opacity)*strength*(1.-smoothstep(.84,1.,r)));
  #include <colorspace_fragment>
}`;

function glow(diameter:number,dial=0) {
  const mat=new THREE.ShaderMaterial({
    vertexShader:vertex,fragmentShader:fragment,
    uniforms:{phase:{value:0},strength:{value:0},dial:{value:dial}},
    transparent:true,depthWrite:false,depthTest:true,side:THREE.DoubleSide,
  });
  const plane=new THREE.Mesh(new THREE.PlaneGeometry(diameter,diameter),mat);
  plane.frustumCulled=false;
  return plane;
}

function takeReplica(avatar:THREE.Object3D) {
  // Reuse the actual clasp meshes from the GLB, without the skin transform.
  const clasp=avatar.getObjectByName('Compass_Clasp');
  if(!clasp)throw Error('Missing star clasp');
  const gem=new THREE.Group();
  const unbind=new THREE.Quaternion().setFromEuler(new THREE.Euler(.078,.73,-.18,'YXZ')).invert();
  clasp.traverse(o=>{
    if(!(o instanceof THREE.Mesh))return;
    const name=o.material.name;
    const palette:Record<string,[number,number,number,number]>={
      Platinum:[0xffeed0,.24,.26,0x7d5422],
      Champagne:[0xffb949,.34,.28,0x622b0c],
      Enamel:[0x103271,.15,.24,0x061738],
      Sapphire:[0x0ba9ff,.05,.12,0x0672c4],
    };
    const [color,metalness,roughness,emissive]=palette[name]??palette.Platinum;
    const shape=o.geometry.clone();
    shape.translate(-.076,-1.464,-.0897);
    shape.applyQuaternion(unbind);
    gem.add(new THREE.Mesh(shape,new THREE.MeshStandardMaterial({
      color,metalness,roughness,emissive,emissiveIntensity:.76,transparent:true,
    })));
  });
  return gem;
}

export class StarGift {
  readonly root=new THREE.Group();
  private readonly replica:THREE.Group;
  private readonly dial=glow(.222,1);
  private readonly origin=glow(.137);
  private readonly reply=glow(.085);
  private readonly glint=glow(.087);
  private readonly collar:THREE.Object3D;
  private readonly head:THREE.Object3D;
  private readonly hand:THREE.Object3D;
  private readonly chestPoint=new THREE.Vector3(0,1.127,.156);
  private readonly hairPoint=new THREE.Vector3(.079,1.464,.094);
  private readonly palm=new THREE.Vector3();
  private readonly viewer=new THREE.Vector3();
  private readonly up=new THREE.Vector3();
  private readonly right=new THREE.Vector3();
  private readonly light:THREE.Vector4;
  constructor(avatar:THREE.Object3D,light:THREE.Vector4) {
    this.light=light;
    this.collar=avatar.getObjectByName('J_Bip_C_Chest')!;
    this.head=avatar.getObjectByName('J_Bip_C_Head')!;
    this.hand=avatar.getObjectByName('J_Bip_R_Hand')!;
    this.collar.worldToLocal(this.chestPoint);
    this.head.worldToLocal(this.hairPoint);
    this.replica=takeReplica(avatar);
    this.root.name='Star gift';
    this.root.add(this.replica,this.dial,this.origin,this.glint,this.reply);
    this.root.visible=false;
  }

  update(time:number,camera:THREE.Camera) {
    this.root.visible=time>0 && time<3.16;
    if(!this.root.visible) {
      this.light.w=0;
      return;
    }
    const t=time;
    const {depart,send,show,form,fade,charge,answer,light}=starTiming(t);
    const origin=this.collar.localToWorld(this.origin.position.copy(this.chestPoint));
    this.head.localToWorld(this.reply.position.copy(this.hairPoint));
    this.hand.localToWorld(this.palm.set(-.061,-.058,.007));
    camera.getWorldPosition(this.viewer);
    this.up.set(0,1,0).applyQuaternion(camera.quaternion);
    this.right.set(1,0,0).applyQuaternion(camera.quaternion);
    const point=this.replica.position;
    point.lerpVectors(origin,this.palm,depart);
    const path=Math.sin(Math.PI*depart);
    point.y+=.086*path+.004*depart*Math.sin(5.76*t);
    // Arc out towards the viewer before crossing the thumb in projection.
    point.z+=.166*path;
    // Approach along the line from the palm to the active lens, retaining
    // screen space for the performer's face even in the vertical preset.
    point.lerp(this.viewer,.516*send+.067*fade);
    point.addScaledVector(this.up,.027*send+.007*fade).addScaledVector(this.right,.015*send);
    this.light.set(point.x,point.y,point.z,light);
    this.replica.scale.setScalar(.0001+form*(1.87+.61*depart+.15*Math.sin(t*5)+.15*fade));
    for(const child of this.replica.children){
      const mat=(child as THREE.Mesh<THREE.BufferGeometry,THREE.MeshStandardMaterial>).material;
      mat.emissiveIntensity=.76+2.14*pulse(t,2.571,.123);
      mat.opacity=1-fade;
    }
    this.replica.quaternion.copy(camera.quaternion);
    this.replica.rotateY(.46*Math.cos(t*4.68)+.22*Math.sin(t*6.6));
    this.replica.rotateX(.16*Math.sin(t*4.41));
    this.replica.rotateZ(-.27+.51*depart+.76*send+.11*Math.sin(t*3.76));
    this.replica.visible=show>.002;
    this.dial.position.copy(point);
    // The dial folds into the sapphire as it leaves the palm. The jewel
    // can advance without sending an arc across the eyes or off a 9:16 lens.
    this.dial.scale.setScalar((.48+.50*depart)*(1-.365*send-.12*fade));
    this.glint.position.set(-.0022,.0026,.0053);
    this.replica.localToWorld(this.glint.position);
    const specs:[typeof this.dial,number][]=[
      [this.origin,charge],[this.dial,show],[this.reply,answer],
      [this.glint,show*(.18+.69*pulse(t,1.35,.147)+.87*pulse(t,2.538,.136))],
    ];
    for(const [sprite,value] of specs) {
      sprite.visible=value>.002;
      sprite.quaternion.copy(camera.quaternion);
      sprite.rotateZ(.112+.076*t);
      sprite.material.uniforms.phase.value=t;
      sprite.material.uniforms.strength.value=value;
    }
  }
}
