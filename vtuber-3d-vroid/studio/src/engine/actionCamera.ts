import type { ActionName } from './actionLibrary';
import { MathUtils } from 'three';

// Spans in metres at the portrait focus plane. Keep headroom nearly constant
// when making room for the hand nearest to the lens on a vertical canvas.
const STAGING = {
  wave:  { height: .779, width: .724, x: -.077, top: 1.666 },
  think: { height: .833, width: .643, x: -.033, top: 1.661 },
  cheer: { height: .772, width: .747, x: -.021, top: 1.675 },
  cast:  { height: .785, width: .778, x: -.106, top: 1.663 },
  bow:   { height: 1.095,width: .591, x: -.029, top: 1.659 },
};

export type CameraFrame = { scale: number; x: number; y: number };
export const fixedFrame = (): CameraFrame => ({scale:1, x:0, y:0});

// Keep the orientation bounded. Stopping after several full turns should
// settle along the short arc with a controlled angular speed.
export function turntableYaw(angle:number, running:boolean, dt:number) {
  const step=MathUtils.clamp(dt,0,1/15);
  if (!angle && !running) return 0;
  const yaw=angle+(running ? .55*step : 0);
  const wrapped=Math.atan2(Math.sin(yaw),Math.cos(yaw));
  if (running) return wrapped;
  const speed=Math.min(2.95*step,Math.abs(wrapped)*(1-Math.exp(-7*step)));
  const next=wrapped-Math.sign(wrapped)*speed;
  return Math.abs(next)<.0001 ? 0 : next;
}

export function gestureFrame(camera: string, aspect: number, action: ActionName,
                             t: number, duration: number): CameraFrame {
  if ((camera !== 'portrait' && camera !== 'bust') || action==='idle' || t<=0 || t>=duration) return fixedFrame();
  const front=camera==='bust';
  const {width,x,top}=STAGING[action];
  const height=STAGING[action].height+(front && action==='bow' ? .072 : 0);
  const base=front ? .777 : .599;
  const lift=1-MathUtils.smoothstep(t,.26,.84);
  const margin=({wave:.041,think:.036,cheer:.085,cast:.035,bow:.06})[action]*lift;
  const posed=MathUtils.smoothstep(t,.4,.96)*MathUtils.smoothstep(duration-t,.377,.961);
  const easeIn=({wave:.093,think:.046,cheer:.1,cast:.094,bow:0})[action]*posed;
  const verticalGift=action==='cast' && aspect<.923;
  const stageWidth=verticalGift ? .735 : width+margin-easeIn;
  const span=Math.max(base,height,stageWidth/Math.max(.4,aspect));
  // Reach the wide shot just ahead of the hand. The slower exit follows
  // the wrist back down. Ease across abrupt interruptions in blendFrame().
  const w=MathUtils.smoothstep(t,0,verticalGift ? .295 : .256)
    *MathUtils.smoothstep(duration-t,0,verticalGift ? .316 : .277);
  const center=top-span*.5+.16*(span-height);
  let lateral=front?({wave:-.05,cast:-.039,think:-.014,cheer:-.01,bow:0})[action]:
     x+({wave:0,think:-.007,cheer:-.038,cast:.047,bow:0})[action]*lift;
  if(verticalGift){
    const reach=MathUtils.smoothstep(t,.3,.69)*MathUtils.smoothstep(duration-t,.26,.687);
    lateral=(front ? -.012 : -.043)*(1-reach)+lateral*reach;
  }
  return {
    scale:1+w*(span/base-1),
    x:w*lateral/base,
    y:w*((front?1.292:1.335)-center)/base,
  };
}

export function blendFrame(from:CameraFrame,to:CameraFrame,dt:number) {
  const k=1-Math.exp(-dt/.046);
  for(const field of ['x','y','scale'] as const) {
    from[field]+=k*(to[field]-from[field]);
    if(Math.abs(from[field]-to[field])<1e-5)from[field]=to[field];
  }
}
