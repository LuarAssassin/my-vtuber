"""UV-space surface definitions, top-left glTF image convention."""
from PIL import Image,ImageDraw,ImageFilter
import numpy as np, shutil
from pathlib import Path
def src(i):return Image.open('work/%d.png'%i).convert('RGBA')
def save(n,a):
 if isinstance(a,np.ndarray):a=Image.fromarray(np.uint8(np.clip(a,0,255)))
 a.save('tex/'+n+'.png',compress_level=3)
def coords(w,h):
 y,x=np.ogrid[:h,:w];return x.astype('f')/w,y.astype('f')/h
def mix(a,b,t):return a+(np.array(b,'f')-a)*np.asarray(t)[...,None]
def sat(a):return np.clip(a,0,1)
def rgb(a):return np.array(a,'f')[...,:3]
def smooth(a):return sat(a)**2*(3-2*sat(a))
def uv(i,w=2048,h=512):return src(i).resize((w,h),Image.Resampling.LANCZOS)
def layer(n,c,a):save(n,np.dstack([c+np.zeros(a.shape+(1,),'f'),a]))
x,y=coords(2048,1024);u=((x*2)%1-.5)*4.75;v=(y-.506)*3.62;r=np.hypot(u,v)
phi=np.arctan2(v,u)
l=sat(.20+1.02*v)*smooth((1-r)*6)
iris=mix(np.array([16,16,20]),[116,120,123],l)
iris+=(np.exp(-((r-.71)*10)**2)*sat(v*1.65)*(11+4*np.cos(53*phi)+4*np.sin(87*phi)))[...,None]
iris=mix(iris,[8,10,16],smooth((.384-np.hypot(u*1.26,v+.035))*22))
iris=mix(iris,[7,9,15],smooth((r-.716)*7.6))
iris+=np.exp(-((u/.49)**2+((v-.49)/.205)**2))[...,None]*[35,35,32]
iris+=np.exp(-((u+.22)**2*3+(v+.48)**2*32))[...,None]*[10,11,15]
layer('Obsidian',iris,255*smooth((.987-r)*51))
a=255*smooth((1-np.hypot((u+.58+v*.08)/.147,(v-.16)/.095))*6)+155*smooth((1-np.hypot((u-.54)/.07,(v-.31)/.066))*5)
layer('Catchlight',np.array([255,254,251]),a)
# UV coordinates follow the native curved eyelid strip. Taper at the
# tear duct, broaden toward the temple, then lift the outer ink point.
x,y=coords(2048,512)
p=abs(x-.5)*2048;h=y*512
def stroke(start,end,line,half):
 return 255*smooth((half-abs(h-line)+1.8)/3.6)*smooth((p-start)/12)*smooth((end-p)/12)
base=stroke(15,832,209-11*np.sin(p/820*np.pi)-42*sat((p-687)/145)**1.4,
            (14+22*np.sin(p/832*np.pi)**2+13*sat((p-360)/260))*sat((833-p)/100))
wing=stroke(540,807,197-78*sat((p-540)/267)**1.6,23*sat((808-p)/148))
crease=stroke(155,714,124-14*np.sin(p/700*np.pi),5.7)*.86
lower=stroke(280,609,279+5*np.sin(p/680*np.pi),9.25*sat((660-p)/180))
ink=mix(np.array([46,30,32]),[161,111,100],smooth((155-h)/17)*smooth((705-p)/110)*.88+smooth((h-249)/34)*.69)
layer('Liner',ink,np.maximum.reduce([base,wing,crease,lower]))
layer('Lashes',np.array([34,24,34]),stroke(569,777,203-97*sat((p-569)/208)**1.28,13*sat((777-p)/184)))
brow=stroke(151,855,294-25*np.sin((p-150)/740*np.pi)+15*sat((p-606)/283),(15*sat((856-p)/483)**.66+1.5)*(.36+.64*sat((p-151)/106)))
layer('Brows',np.array([62,64,79]),brow)
x,y=coords(2048,2048)
a=rgb(uv(11,2048,2048));shade=sat((243-a[:,:,1])/146)
face=mix(np.array([254,239,228]),[222,145,137],shade)
face=mix(face,[202,153,148],smooth((143-a[:,:,0])/76))
def bell(cx,cy,rx,ry):return np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)
for s in [-1,1]:
 face=mix(face,[253,236,224],bell(.5+s*.145,.647,.093,.066)*.82)
 face=mix(face,[243,156,148],bell(.5+s*.151,.642,.083,.044)*.13)
 face=mix(face,[205,166,170],bell(.5+s*.234,.677,.061,.144)*.24)
face=mix(face,[177,93,87],bell(.499,.661,.00185,.010)*.59)
face=mix(face,[83,40,44],sat((231-a[:,:,1])/66)*bell(.5,.756,.054,.009))
face=mix(face,[237,177,158],.22*bell(.5,.475,.285,.055))
face=mix(face,[255,247,237],.55*bell(.5,.765,.035,.009))
shade=np.exp(-((y-.469)/.071)**2)*np.exp(-((x-.5)/.276)**4)
face=mix(face,[215,141,138],shade*.24)
for sign in (-1,1):
 face=mix(face,[180,113,108],.19*bell(.5+sign*.189,.565,.041,.075))
 face=mix(face,[208,140,128],.17*bell(.5+sign*.109,.529,.075,.027))
 face=mix(face,[255,242,228],.36*bell(.5+sign*.063,.768,.021,.021))
face=mix(face,[253,234,221],.55*bell(.5,.756,.075,.012))
face=mix(face,[88,51,53],.73*bell(.5,.756,.032,.0024))
face=mix(face,[255,239,226],.54*bell(.5,.756,.008,.004))
face=mix(face,[213,153,135],.24*bell(.5,.774,.017,.0033))
save('Porcelain',face)
neck=mix(np.array([255,232,220]),[228,172,160],sat(.45-.4*y+.10*np.cos(x*6.28)))
neck=mix(neck,[248,220,211],smooth((.29-y)*5))
save('Neck',neck)
a=rgb(src(15))
skin=mix(np.array([254,237,226]),[236,194,181],sat((248-a[:,:,1])/158))
# The source neck island contains the painted shadow of its original haircut.
neckShade=mix(np.array([252,226,214]),[216,155,146],.58*smooth((.126-y)/.064))
save('Skin',skin)
save('Nape',mix(skin,neckShade,smooth((.181-y)/.026)))
a=rgb(src(19));layer('Penny',np.array([15,16,26])+a[:,:,:1]*[.48,.5,.56],np.array(src(19))[:,:,3])
for i,n in [(4,'White'),(14,'Extra')]:save(n,src(i))
c=rgb(uv(0,2048,2048))
tongue=smooth((c[:,:,1]-121)/68)*smooth((x-.626)/.107)
c=mix(np.array([104,35,52]),[226,123,127],tongue)
c=mix(c,[210,163,157],((x<.5)&(y<.5)).astype('f'))
c=mix(c,[114,42,54],.54*smooth((.81-y)*8)*(x>.5)*(y>.5))
save('Mouth',c)
for n,col in [('Ivory',[245,238,226]),('Winter',[54,61,86]),('Serge',[48,54,77]),('Tie',[47,62,100]),('TieWinter',[52,70,113]),('Collar',[44,52,79]),('Cuff',[39,46,69])]:
 k=1+.035*np.sin(x*19)+.016*np.sin(55*x+3*y)+.012*np.cos(104*x-2*y)
 if n in ['Ivory','Winter']:
  # Separate UV islands for torso and sleeve. The darts curve inward
  # below the bust and the elbow folds converge into the inner seam.
  side=abs(x-.5)
  dart=side-(.106-.013*np.cos(5.9*y+.2))
  front=np.exp(-((x-.5)/.218)**6)
  k=1+.015*np.sin(41*x+y*3)+.024*np.sin(16*x-2*y)
  k-=.13*front*smooth((y-.452-.045*np.cos(28*x))/.096)*smooth((.78-y)/.17)
  k+=.038*front*np.exp(-((y-.43)/.084)**2)
  for off in ([0,.011,.022] if n=='Ivory' else [0]):
   t=dart-off
   k+=(-.25*np.exp(-(t/.00118)**2)+.053*np.exp(-((t-.003)/.003)**2))*smooth((y-.26)/.17)
  k-=.10*np.exp(-((dart-.032)/.023)**2)*smooth((y-.48)/.2)
  k-=.14*np.exp(-((side-.16+.115*(y-.34))/.0021)**2)*np.exp(-((y-.43)/.09)**4)
  if n=='Ivory':k-=.14*np.exp(-(side/.0015)**2)
  for f in range(4):
   t=y-(.734+f*.058)-(.27+f*.31)*abs(side-.114)
   k-=.085*smooth((.015-abs(t))/.011)*np.exp(-((dart-.013*f)/.057)**2)
  sleeve=x/.23
  sk=1+.03*np.cos(sleeve*13+y*4)-.06*np.sin(sleeve*13+y*5)**8
  for cy,tilt,wid in [(.22,.084,.025),(.49,-.06,.025),(.55,.047,.022),(.60,-.042,.016),(.85,.067,.031),(.94,-.055,.03)]:
   q=y-cy-tilt*np.cos(6.283*sleeve+.6)
   taper=sat(.15+.86*np.cos(12.566*sleeve+cy*11))
   sk+=(-.132*smooth((wid*taper-abs(q))/.009)+.029*np.exp(-((q+.026)/.016)**2))*taper
  k=np.where(x<.24,sk,k)
 if n.startswith('Tie'):
  fold=x+.054*np.sin(5*y+x*3)+.02*np.sin(y*8)
  k=1+.17*np.cos(fold*13.7+y*2)-.28*np.sin(fold*7+y*2)**8-.26*np.exp(-(y*5)**2)-.17*(x<.067)+.13*sat(1-abs(x-.31-y*.07)*12)
 if n=='Serge':k=1-.22*((x*24)%1)**3-.075*y+.041*np.sin(x*151)+.03*np.cos(31*x+2*y)
 if n=='Collar':k=k-.15*np.exp(-(x/.047)**2)-.23*np.exp(-((x-.99)/.081)**2)+.055*np.sin(4*x+3*y)
 c=k[...,None]*col+np.zeros((2048,1,1),'f')
 if n in ['Collar','Cuff','TieWinter']:
  t=y if n=='Cuff' else x+.037*np.sin(y*5) if n=='TieWinter' else x
  for a,b in ([(.112,.161),(.211,.258)] if n=='Collar' else [(.375,.455),(.54,.62)] if n=='Cuff' else [(.13,.227)]): c=mix(c,[211,209,211] if n!='TieWinter' else [169,173,193],smooth((t-a)*670)*smooth((b-t)*670))
 save(n,c)
 if n in ['Ivory','Winter','Tie','TieWinter']:shutil.copy('tex/'+n+'.png','studio/public/textures/')
x,y=coords(1024,2048)
for n,base in [('Silk',[107,137,171]),('Under',[68,91,126]),('Fringe',[112,141,175]),('Braid',[101,132,166])]:
 strand=.01*np.sin(x*81+y*3)+.007*np.sin(x*271-y*6)+.025*np.sin(x*37+y)
 k=.76+.25*np.sin(np.pi*x)**.54+strand+.075*np.sin(6*x+.4)-.11*y
 k-=.19*np.exp(-((x-.03)/.03)**2)+.18*np.exp(-((x-.978)/.024)**2)
 k+=.055*np.exp(-((x-.23)/.07)**2)
 c=k[...,None]*base
 t=.62 if n=='Fringe' else .56
 line=y-t-.036*np.sin(x*4.1)-.014*np.sin(x*19+.7)
 ridge=np.exp(-(line/.024)**2)*(.26+.74*sat(np.cos(x*17+.9)+.25)**2)
 ring=.34*np.exp(-(line/.079)**2)+ridge*1.18+.15*np.exp(-((line+.033)/.007)**2)
 if n=='Braid':ring*=.21
 if n=='Fringe':
  c*=1-.18*np.exp(-((x-.036)/.014)**2)[...,None]-.10*np.exp(-((x-.966)/.014)**2)[...,None]
 c+=ring[...,None]*[43,47,49]
 edge=np.minimum(x,1-x)
 a=255*smooth((edge-.006-.018*y**6*(1+np.sin(29*y+19*x)))*85)*smooth((1-y-.067*np.sin(26*x+2*y)**10)*56)
 layer(n,c,a)


# Silk ribbon loops and tails follow the weave across their own UVs.
for n,base in [('Rib',[47,57,93]),('Bandeau',[51,64,103])]:
 k=.84+.16*np.sin(np.pi*x)+.12*np.sin(8*x+2*y)-.13*np.cos(13*x-1.3*y)
 k+=.16*np.exp(-((x-.35-.18*y)/.105)**2)-.22*np.exp(-((x-.73+.13*y)/.075)**2)
 k-=.2*np.exp(-(y/.17)**2)+.23*np.exp(-((1-x)/.044)**2)
 save(n,k[...,None]*base)
