import * as THREE from 'three';

// All controls are local rotations, in radians. The sign of a yaw impulse
// depends on the lock's position relative to the pivot of the head.
const styles = {
  Cascade: { frequency:16, damping:.82, yaw:.044, roll:.67, pitch:.49, travel:6.5, breeze:.004 },
  Temple:  { frequency:26, damping:.81, yaw:-.034,roll:.39, pitch:.24, travel:4.8, breeze:.002 },
  Sash:    { frequency:17, damping:.54, yaw:.128, roll:.62, pitch:.32, travel:11, breeze:.008 },
  Curl:    { frequency:21, damping:.56, yaw:.061, roll:.14, pitch:.11, travel:8.6, breeze:.009 },
};
type Style = keyof typeof styles;
type Link = {
  bone:THREE.Object3D;
  rest:THREE.Quaternion;
  style:Style;
  index:number;
  lateral:number;
  phase:number;
  x:number;
  z:number;
  vx:number;
  vz:number;
};
const clamp=THREE.MathUtils.clamp;

export class SpringBoneSystem {
  private links:Link[]=[];
  private prev?:THREE.Vector3;
  private velocity=new THREE.Vector3();
  private time=0;
  private readonly deltaEuler=new THREE.Euler();
  private readonly deltaQuat=new THREE.Quaternion();

  registerFromRoot(root:THREE.Object3D) {
    this.links=[];
    root.traverse(bone=>{
      const m=/^(Cascade|Temple|Sash|Curl)(?:_(\d|L|R))?_(\d)$/.exec(bone.name);
      if(!m)return;
      const style=m[1] as Style;
      const index=Number(m[3]);
      const lateral=!m[2]?0:m[2]==='L'?1:m[2]==='R'?-1:(Number(m[2])-2)*.5;
      this.links.push({
        bone,rest:bone.quaternion.clone(),style,index,lateral,
        phase:lateral*1.43+index*.66+Object.keys(styles).indexOf(style)*.76,
        x:0,z:0,vx:0,vz:0,
      });
    });
    this.reset();
  }

  reset() {
    this.prev=undefined;
    this.velocity.set(0,0,0);
    this.time=0;
    for(const c of this.links) {
      c.bone.quaternion.copy(c.rest);
      c.x=c.z=c.vx=c.vz=0;
    }
  }

  update(dt:number,yaw:number,pitch:number,roll:number) {
    if(dt>.19)this.reset();
    if(!this.prev)this.prev=new THREE.Vector3(yaw,pitch,roll);
    // Reframing and screenshots must not inject an impulse or rewind the hair.
    if(dt>0) {
      const seconds=Math.min(dt,.08);
      const blend=1-Math.exp(-seconds/.034);
      const follow=(current:number,delta:number)=>
        current+blend*(clamp(delta/Math.max(seconds,1/240),-3.75,3.75)-current);
      this.velocity.set(follow(this.velocity.x,yaw-this.prev.x),
                        follow(this.velocity.y,pitch-this.prev.y),
                        follow(this.velocity.z,roll-this.prev.z));
      this.time+=seconds;
    }
    this.prev.set(yaw,pitch,roll);
    const {x:dy,y:dp,z:dr}=this.velocity;
    const count=Math.ceil(clamp(dt,0,.08)*180);
    const h=count?Math.min(dt,.08)/count:0;
    for(const c of this.links) {
      const s=styles[c.style];
      const share=[.65,.39,.235,.146][c.index]??.11;
      const omega=s.frequency*(1-.105*c.index);
      const max=THREE.MathUtils.degToRad(s.travel)*(1-.082*c.index);
      const wind=s.breeze*(1+c.index*.21);
      const sign=c.style==='Curl'?-1:1;
      const x=clamp(share*(-pitch*s.pitch-.021*dp-(c.style==='Sash'?.052:.022)*dy*c.lateral*sign)
                    +wind*.63*Math.cos(this.time*1.31+c.phase),-max,max);
      const z=clamp(share*(-roll*s.roll+s.yaw*dy-.033*dr)
                    +wind*Math.sin(this.time*1.65+c.phase),-max,max);
      for(let i=0;i<count;i++) {
        c.vx+=h*(omega*omega*(x-c.x)-2*s.damping*omega*c.vx);
        c.vz+=h*(omega*omega*(z-c.z)-2*s.damping*omega*c.vz);
        c.x=clamp(c.x+h*c.vx,-max,max);
        c.z=clamp(c.z+h*c.vz,-max,max);
        if(Math.abs(c.x)===max)c.vx=0;
        if(Math.abs(c.z)===max)c.vz=0;
      }
      this.deltaEuler.set(c.x,0,c.z);
      c.bone.quaternion.copy(c.rest).multiply(this.deltaQuat.setFromEuler(this.deltaEuler));
    }
  }

  get chainCount() {return this.links.length;}
}

