"""Analytic UV pigments. No painted source or external texture pack is needed."""
from pathlib import Path
import shutil
import sys
from PIL import Image
import numpy as np

OUT=Path('work/atelier_maps')
PUBLIC=Path('studio/public/textures/atelier')
OUT.mkdir(parents=True, exist_ok=True)
PUBLIC.mkdir(parents=True, exist_ok=True)
pi=np.pi
sin,cos=np.sin,np.cos


def sat(t):
    return np.clip(t,0,1)


def smooth(t):
    x=sat(t)
    return x*x*(3-2*x)


def gauss(t):
    return np.exp(-t*t)


def mix(a,b,t):
    a=np.asarray(a,'f')
    return a+(np.asarray(b,'f')-a)*np.asarray(t,'f')[...,None]


def uv(w,h):
    return (np.arange(w,dtype='f')[None,:]+.5)/w,(np.arange(h,dtype='f')[:,None]+.5)/h


def write(name, rgb, opacity=None):
    if opacity is not None:
        rgb=np.dstack([np.broadcast_to(np.asarray(rgb,'f'),(*opacity.shape,3)),opacity*255])
    pixels=np.uint8(np.clip(rgb+.5,0,255))
    path=OUT/(name+'.png')
    Image.fromarray(pixels).save(path,compress_level=3)
    if name in ('Ivory','Winter','Tie','TieWinter'):
        shutil.copyfile(path,PUBLIC/path.name)


def eyes():
    # Deep upper iris and a broken, softer reflected pool below the pupil.
    x,y=uv(2048,1024)
    u=((x*2)%1-.5)*4.75
    v=(y-.506)*3.62
    r=np.hypot(u,v)
    phi=np.arctan2(v,u)
    pupil=np.hypot(u*1.22,v+.056)
    rays=(.59*sin(31*phi+r*7)+.38*sin(56*phi-r*6)+.27*cos(83*phi+r*13))
    pool=smooth((v+.18)/.93)*(.83+.17*gauss((u+.26)/.34))
    iris=mix([36,50,91],[84,188,222],pool)
    iris+=(smooth((r-.31)/.15)*smooth((.84-r)/.25)*(.5+.5*pool)*rays)[...,None]*[10,15,16]
    iris+=gauss((pupil-.49)*14)[...,None]*[16,24,30]
    iris=mix([14,18,44],iris,smooth((1-r)/.29))
    iris=mix(iris,[16,22,46],smooth((.449-pupil)/.074))
    iris=mix(iris,[20,21,50],smooth((-.05-v)/.46)*.79)
    iris+=gauss((v-.588+.19*u**2)/.16)[...,None]*gauss((u+.17)/.57)[...,None]*[17,31,30]
    iris+=gauss((v+.35+u*.105)/.081)[...,None]*gauss((u+.22)/.32)[...,None]*[25,32,46]
    write('Obsidian',iris,smooth((1-r)/.045))
    # Separate corneal decal. The WebGL stage adds view-dependent refraction.
    def oval(cx,cy,sx,sy):
        return smooth((1-np.hypot((u-cx)/sx,(v-cy)/sy))/.25)
    a=oval(-.377,-.255,.193,.169)+oval(-.13,-.396,.069,.052)+oval(.411,.205,.089,.075)
    write('Catchlight',mix([255,250,235],[180,235,255],smooth((v+.02)/.21)),sat(a))
    x,y=uv(512,512)
    corner=abs((2*x)%1-.5)
    c=mix([255,252,250],[170,159,187],.57*smooth((.59-y)/.39)+.156*gauss((corner-.47)/.11))
    write('White',c)
    x,y=uv(2048,512)
    p=abs(x-.5)*2048
    h=y*512
    def pen(a,b,curve,weight):
        return (smooth((weight-abs(h-curve)+1.6)/3.2)*smooth((p-a)/18)*smooth((b-p)/20))
    upper=pen(7,831,207-9*sin(p/820*pi)-44*sat((p-678)/147)**1.35,
              (13+18*sin(p/832*pi)**2+14*sat((p-348)/255))*sat((832-p)/103))
    wing=pen(484,809,198-78*sat((p-512)/294)**1.56,23*sat((810-p)/163))
    fold=pen(222,585,132-15*sin(p/714*pi),4.8*sat((p-219)/130)*sat((596-p)/168))
    lower=pen(301,625,279+5*sin(p/685*pi),8.2*sat((663-p)/183))
    ink=mix([44,29,47],[88,44,57],.65*smooth((485-p)/360)+.23*smooth((h-223)/56))
    ink=mix(ink,[214,158,150],smooth((160-h)/19)*smooth((669-p)/135))
    ink=mix(ink,[144,85,86],smooth((h-247)/32)*.9)
    write('Liner',ink,np.maximum.reduce([upper,wing,fold,lower]))
    short=pen(566,756,209-79*sat((p-562)/193)**1.53,12*sat((768-p)/100))
    long=pen(519,708,193-88*sat((p-529)/187)**1.31,11*sat((708-p)/138))
    write('Lashes',[43,27,45],np.maximum(short,long))
    brow=pen(174,832,292-27*sin((p-152)/719*pi)+16*sat((p-597)/263),
             (16*sat((833-p)/430)**.64+1)*(.39+.61*sat((p-174)/136)))
    write('Brows',[62,57,84],brow)


def skin():
    x,y=uv(2048,2048)
    u=abs(x-.5)
    def spot(cx,cy,rx,ry):
        return gauss((u-cx)/rx)*gauss((y-cy)/ry)
    # Soft warm planes. Lash shadow and the nose tip are separate from lip ink.
    c=mix([255,240,227],[218,147,150],.43*spot(.25,.636,.08,.18))
    c=mix(c,[239,149,143],.29*spot(.151,.628,.084,.041)+.092*spot(.146,.65,.103,.079))
    c=mix(c,[224,137,136],.31*spot(.145,.546,.102,.047)+.12*spot(.17,.464,.145,.061))
    c=mix(c,[255,246,231],.35*spot(.083,.675,.062,.06))
    c=mix(c,[211,128,127],.22*spot(.093,.441,.225,.066))
    c=mix(c,[231,132,117],.168*spot(.002,.68,.021,.022))
    c=mix(c,[177,92,84],.39*gauss((x-.5016+1.1*(y-.682))/.0027)*gauss((y-.682)/.0047))
    c=mix(c,[255,251,239],.29*gauss((x-.497)/.0025)*gauss((y-.666)/.004))
    c=mix(c,[205,124,114],.16*spot(.168,.78,.068,.064))
    c=mix(c,[229,134,132],.57*spot(.348,.071,.036,.042))
    c=mix(c,[255,229,205],.57*spot(.336,.08,.017,.027))
    # Lip margin follows the UV seam. Keep the centre of the lower lip clean.
    c=mix(c,[231,122,124],.15*spot(0,.755,.051,.01))
    c=mix(c,[217,111,115],.115*spot(.018,.748,.028,.004))
    seam=.7558+.00134*smooth(u/.048)
    line=gauss((y-seam)/.00243)*smooth((.049-u)/.013)*(.79-.19*gauss(u/.013))
    c=mix(c,[104,39,47],line)
    c=mix(c,[166,61,63],.35*spot(.041,.756,.005,.0021))
    c=mix(c,[255,247,232],.85*spot(.008,.764,.016,.0043))
    c=mix(c,[213,123,111],.103*spot(.005,.776,.014,.0031))
    write('Porcelain',c)
    x,y=uv(512,512)
    neck=mix([251,222,210],[255,232,219],smooth(y/.8)+x*0)
    write('Neck',neck)
    write('Nape',mix([251,222,210],[221,163,155],smooth((.116-y)/.062)+x*0))
    x,y=uv(1024,1024)
    # The walls use mirrored UVs with the opening at v≈.988. Teeth and
    # tongue occupy the upper-left and upper-right quadrants, respectively.
    a=np.minimum(x,1-x)
    inside=mix([79,26,51],[151,55,68],smooth((y-.59)/.43)*(.44+.48*gauss(a/.193)))
    inside=mix(inside,[199,80,88],smooth((y-.801)/.19)*gauss(a/.088)*.59)
    tongue=mix([105,34,56],[222,108,116],smooth((x-.63)/.151)*(.68+.3*gauss((y-.33)/.121)))
    tongue=mix(tongue,[255,164,148],.38*gauss((x-.763)/.041)*gauss((y-.341)/.088))
    # Only the front upper teeth catch the key. Darken the rear molars
    # within the oral cavity, especially when seen from a three-quarter view.
    pearl=mix([255,226,213],[164,79,87],smooth((x-.042)/.2)*.84+smooth((y-.128)/.072)*.15)
    lower=mix([91,27,48],[196,86,94],smooth((.23-x)/.204)*smooth((y-.31)/.078))
    teeth=mix(pearl,lower,smooth((y-.165)/.094))
    write('Mouth',np.where((y>.5)[...,None],inside,np.where((x>.5)[...,None],tongue,teeth)))


def hair():
    x,y=uv(768,1536)
    for name,base,ends in [('Fringe',[80,113,168],[86,124,173]),('Silk',[78,107,158],[85,124,171]),
                           ('Under',[50,66,116],[69,96,140]),('Braid',[84,116,171],[79,118,158])]:
        # A broad tonal mass, irregular fine strokes, and one oblique ribbon of light.
        short=name=='Fringe'
        warp=x+.019*sin(y*6.4+1.8)+.007*sin(16*y-4*x)
        texture=.012*sin(warp*113+y*4)+.009*sin(warp*51-y*4.42)+.018*cos(warp*24+y*1.3)
        value=.875+.133*gauss((x-.4)/.292)+.049*cos(x*7+y*1.8)+texture
        value-=.12*gauss((x-.01)/.045)+.194*gauss((x-.996)/.06)
        value-=.24*gauss((y-(.04 if short else .018))/.18)+.086*gauss((y-.74)/.2)
        value+=.065*gauss((warp-.164)/.012)+.031*gauss((warp-.692)/.019)
        if name=='Braid':
            value=.89+.097*cos(2*pi*x+2.44)+.037*sin(4*pi*x)+texture
        c=mix(base,ends,smooth((y-.64)/.35)+x*0)*value[...,None]
        if name not in ('Braid','Under'):
            line=y-(.49 if short else .28)+.025*sin(x*5.9-1.9)+.012*sin(x*20)
            sparkle=.65*gauss(line/.101)+.38*gauss(line/.025)*sat(.46+.54*cos(x*17.3+.41))
            c+=sparkle[...,None]*[18,27,39]
        # Ends are cut by the real profile. Opaque islands prevent glints of
        # background through the root, including in alpha-tested VRM hosts.
        write(name,c,np.ones_like(value))
        if name=='Fringe':
            # One cool, tapered moonlit lock beneath the temple clasp. Two
            # filaments share the curvature of this skinned piece of hair.
            q=x-.406-.096*sin(8.3*(y-.406))+.061*smooth((y-.606)/.26)
            taper=smooth((y-.365)/.151)*smooth((.982-y)/.194)
            mask=smooth((.112*taper-abs(q))/.036)*smooth(taper/.34)
            thread=smooth((.013*taper-abs(q-.149+.025*cos(8*y)))/.009)*taper
            moon=mix([110,163,219],[203,235,252],smooth((q+.114)/.179)*.78+.22*taper)
            write('Starlight',mix(c,moon,mask*.938+thread*.68))
    for name,base in [('Rib',[43,56,106]),('Bandeau',[52,73,130])]:
        fold=.86+.126*sin(pi*x)+.14*sin(7*x+3*y)-.14*cos(12*x-y)
        fold+=.12*gauss((x-.282-.152*y)/.116)-.215*gauss((x-.687+.11*y)/.075)
        fold-=.174*gauss(y/.183)+.112*gauss((1-x)/.031)
        write(name,fold[...,None]*base)


def fabrics():
    x,y=uv(1024,1024)
    a=abs(x-.5)
    for name,base in [('Winter',[68,79,113]),('Ivory',[250,242,226])]:
        k=1+.016*sin(39*x-3*y)+.012*cos(x*75+6*y)
        dart=a-(.106-.014*cos(5.92*y+.2))
        k-=.12*gauss((x-.5)/.22)*smooth((y-.44)/.1)*smooth((.76-y)/.19)
        k+=(-.25*gauss(dart/.00158)+.079*gauss((dart-.0046)/.0031))*smooth((y-.24)/.18)
        k-=.13*gauss((dart-.054)/.03)*smooth((y-.44)/.23)
        k-=.22*gauss((a-.056)/.042)*gauss((y-.33)/.13)+.17*gauss(a/.027)*gauss((y-.458)/.11)
        if name=='Ivory':
            k-=.17*gauss(a/.0022)
        for j in range(3):
            t=y-(.778+j*.062)-(.35+j*.3)*abs(a-.129)
            k-=.092*gauss(t/.013)*gauss((dart-.007*j)/.068)
        sleeve=x/.23
        sk=.99+.045*cos(sleeve*12.57+y*4)-.052*sin(sleeve*12.57+y*5)**8
        for cy,tilt,wid in [(.41,-.034,.034),(.54,.038,.021),(.86,.051,.031),(.927,-.061,.024)]:
            q=y-cy-tilt*cos(6.283*sleeve+.56)
            taper=sat(.25+.87*cos(12.566*sleeve+cy*14))
            sk+=(-.098*gauss(q/wid)+.034*gauss((q+.025)/.016))*taper
        write(name,np.where(x<.24,sk,k)[...,None]*base)
    for name,base in [('Tie',[49,75,139]),('TieWinter',[61,92,160])]:
        fold=x+.043*sin(4.2*y+1.1)+.011*sin(8*y)
        k=.942+.105*cos(fold*10.25+y*2.1)-.16*sin(fold*6.28+y*1.6)**8
        k+=.134*smooth((x-.296-y*.115)/.022)-.128*smooth((x-.64+y*.061)/.041)
        k-=.38*gauss(y/.137)+.123*gauss(x/.039)+.15*gauss((1-x)/.061)
        k+=.115*gauss((fold-.332-.075*y)/.049)+.057*gauss((fold-.72+.1*y)/.042)
        c=k[...,None]*base
        c=mix(c,[188,208,229],.84*smooth((x-.071)*550)*smooth((.113-x)*550))
        c=mix(c,[211,174,112],.92*smooth((x-.143)*550)*smooth((.162-x)*550))
        write(name,c)
    k=.98+.051*sin(9.7*x+3.24*y)+.023*sin(51*x+y*3)
    k-=.17*gauss(x/.046)+.24*gauss((x-1)/.086)+.12*gauss(y/.105)
    c=k[...,None]*[38,48,83]
    for a,b,col in [(.091,.145,[230,228,225]),(.192,.22,[179,204,231]),(.253,.266,[216,184,126])]:
        c=mix(c,col,smooth((x-a)*410)*smooth((b-x)*410))
    write('Collar',c)


if __name__ == '__main__':
    for fn in (eyes,skin,hair,fabrics):
        if len(sys.argv)==1 or fn.__name__ in sys.argv:
            fn()
            print('Generated',fn.__name__)
