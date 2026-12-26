"""Swept panels from a common part, a three-strand braid and folded ribbon knots."""
from math import cos, sin, pi, sqrt
from atelier_model import HEAD, sat, smooth, lock_weight


def cut(grid,tube,spline,hair):
    # A lock is a cambered sheet. Angle is measured around the head from
    # straight ahead, and width is a half-width in the local tangent plane.
    def lock(rows, side=1, material='Fringe', weights=HEAD, loft=.23, steps=34,
             across=10, accent=0, uRange=(0,1)):
        def point(u,v):
            x,d,z,r,a=spline(rows,v)
            r=max(.035,r)
            q=u*2-1
            h=(1-q*q)*r*loft*(1+.14*sin(pi*(q+v)))
            z+=q*accent*sin(pi*v)**.78
            x=side*(x+q*r*cos(a)+h*sin(a))
            d=d-q*r*sin(a)+h*cos(a)
            # Fair the roots onto the same ellipsoid as the crown. Each panel
            # grows out from the part instead of cutting across its neighbours.
            influence=smooth((z-1472)/38)*smooth((r-.4)/5.9)
            if influence:
                f=((z-1434)/126)**3
                cx,cd=5.2*f,-10+10*f
                radius=sqrt(((x-cx)/104)**2+((d-cd)/125)**2+((z-1434)/126)**2)
                outside=1+(1.62+2.71*(1-q*q)+1.06*sin(pi*v))/126
                ratio=1+influence*(outside/radius-1.)
                x=cx+(x-cx)*ratio
                d=cd+(d-cd)*ratio
                z=1434+(z-1434)*ratio
            return x,d,z
        grid(material,across,steps,point,weights,
             lambda u,v:(uRange[0]+u*(uRange[1]-uRange[0]),v),flip=side==1)

    # Scalp ends under the braid and the underlayer. A tiny common crown patch
    # closes the polar seam without a hole visible in top views.
    def cap(u,v):
        a=(u-.5)*2*pi
        theta=.002+v*(.934+.48*smooth((abs(a)-.45)/1.02)+.56*smooth((abs(a)-1.51)/1.04))
        return 98*sin(theta)*sin(a),-10+117*sin(theta)*cos(a),1434+121*cos(theta)
    grid('Crown',80,26,cap,HEAD,flip=True)
    grid('Crown',14,14,lambda u,v: (
        5+22*(u-.5),22*(v-.5),1559.7-2.3*((u-.5)**2+(v-.5)**2)),HEAD)

    def braid_z(t):
        return 1522-117*t-12*sin(t*pi)
    def plait_angle(t):
        return .59+1.578*t
    def part(a,theta,ridge=0):
        return ((104+ridge)*sin(theta)*sin(a)+5.2*cos(theta)**3,
                -10+(125+ridge)*sin(theta)*cos(a)+10*cos(theta)**3,
                1434+(126+ridge)*cos(theta))

    for s in (-1,1):
        side='L' if s==1 else 'R'
        temple=lock_weight('Temple_'+side,1410,1287)
        # Crown wedges sweep in the direction of the knot and vanish just
        # beneath the plait. Unequal spans break up the radial repetition.
        angles=[-.17,.165,.433,.694,.925,1.217,1.411,1.65,1.916,2.127,2.375]
        for i,(a,b) in enumerate(zip(angles,angles[1:])):
            def crown(u,v):
                n=i*1.78
                phi=a-.044+u*(b-a+.096)+.102*sin(pi*v)+.042*s*sin(v*pi*1.4)
                t=sat((phi-.59)/1.578)
                end=.853+t*.99+.094*sin(pi*t)+.048*cos(n)+.132*sin(u*pi)
                theta=.007+v*end
                ridge=(.22+1.34*sin(pi*u)**.72+.31*cos(n))*sin(pi*v)**.36
                return part(s*phi,theta,ridge)
            grid('Silk',9,33,crown,HEAD,lambda u,v:(u,v*.77),s==1)

        def rolled(u,v):
            t=-.044+1.089*v
            a=plait_angle(t)+(u-.5)*.12
            h=braid_z(t)+(u-.5)*22
            scale=sqrt(max(.1,1-((h-1434)/127)**2))
            return s*102.8*sin(a)*scale,-10+123.8*cos(a)*scale,h
        grid('Under',6,38,rolled,HEAD,flip=s<0)

        # Three actual intertwined strands. The radial phase determines which
        # strand passes above the other two; the cross section tapers at the ends.
        for strand in range(3):
            points=[]
            for k in range(67):
                t=k/66
                a=plait_angle(t)
                phi=2*pi*(3.68*t+strand/3)
                size=min(.13+5.4*t,1,.28+7.2*(1-t))
                q=sin(phi)*size
                ridge=sin(2*phi+.39)*3.36*size
                h=braid_z(t)+q*5.47
                scale=sqrt(max(.1,1-((h-1434)/129)**2))
                # A slight tangent component keeps all three woven sections
                # in a single arcing band rather than three parallel ropes.
                r=4.75+ridge
                x=(105+r)*sin(a)*scale-q*2.54*cos(a)
                d=-10+(126+r)*cos(a)*scale+q*2.54*sin(a)
                points.append((s*x,d,h,5.44*size))
            tube('Braid',points,HEAD,steps=102,cols=10)
        # A tucked hairline behind the ear and a couple of loose temple wisps.
        lock([(63,-67,1498,3,1.94),(88,-69,1455,24,1.9),(89,-62,1402,25,1.66),
              (84,-58,1368,20,1.64),(72,-56,1335,8,1.67),(69,-48,1317,.18,1.73)],
             s,'Under')
        lock([(71,42,1497,2,1.2),(93,31,1453,26,1.34),(93,25,1426,21,1.38),
              (88,22,1405,11,1.47),(79,25,1386,.12,1.24)],s,'Under')
        lock([(67,63,1496,2,1.15),(94,32,1457,18,1.25),(102,14,1431,16,1.52),
              (98,9,1410,11.8,1.56),(92,11,1397,6.2,1.52),(86,17,1384,.12,1.42)],
             s,'Silk',HEAD,.23,34,10,4.1)
        lock([(80,45,1471,1,1.23),(97,30,1436,8.2,1.5),(99,19,1413,7,1.55),
              (96,24,1387,4.1,1.41),(84,29,1370,.14,1.19)],s,weights=temple)
        for i in range(2):
            lock([(70,45,1491,1,1.26),(94,34+i*10,1450,16,1.37),
                  (94,28+i*9,1416,11.3,1.5),(91-i*3,23+i*10,1393-i*8,7.3,1.41),
                  (79-2*i,19+i*12,1377-i*12,.15,1.46)],s,weights=temple,accent=3)

        # The face-framing locks have different silhouettes, spacing and end
        # heights on each side. The short outer tip curls back below the ear.
        lock([(6,12,1560,2,.26),(30,74,1535,20,.45),(63,89,1495,21,.83),
              (82,71,1431,18,1.02),(79,55,1376,17,.94),(75,51,1335,13,.83),
              (65+s*5,53,1309,8,.51),(48+s*7,62,1283+s*6,.12,.24)],
             s,material='Starlight' if s==1 else 'Fringe',weights=temple,loft=.284,steps=46,accent=-4*s)
        lock([(5,11,1561,2,.24),(39,66,1533,19,.53),(79,71,1490,18,1.06),
              (91,49,1438,15,1.23),(86,37,1384,16,1.16),(87,27,1346,11,1.04),
              (81,23,1320-s*6,6.1,.78),(70+s*6,27,1308-s*7,.1,.57)],
             s,weights=temple,loft=.22,steps=41,accent=-5)
        lock([(12,86,1530,1.5,.28),(52,93,1501,14,.67),(69,81,1464,13.4,.8),
              (73,74,1422,11,.74),(68,68,1386,6.1,.79),(57,74,1371+4*s,.1,.24)],
             s,weights=temple,loft=.258,accent=-2)
        lock([(77,64,1447,.34,1.08),(81,62,1412,4.8,1.18),
              (68,58,1369,5.2,.84),(66,58,1335,3.5,.69),(54,60,1315+6*s,.1,.46)],
             s,weights=temple,accent=-2)
        tube('Silk',[(s*72,74,1465,.14),(s*92,62,1424,1.26),(s*92,43,1377,1.55),
                     (s*(90+s*3),36,1346,1.15),(s*(83+3*s),42,1322+s*5,.075)],temple,steps=33,cols=6)
        # Sweep from the part toward the temple in ever smaller nested locks.
        lock([(1,9,1561,2,.19),(24,78,1539,21,.29),(45,101,1496,20,.52),
              (56,97,1460,15,.58),(54+s*1.5,94,1439,8,.57),(62,86,1425-3*s,.08,.44)],
             s,loft=.246,accent=-4)
        lock([(1,24,1560,1,.08),(17,83,1537,19,.25),(25,111,1492,15,.275),
              (30+s*2,112,1462,11,.29),(30+s*3,108,1439,6.8,.41),
              (28+s*6,99,1421+5*s,.13,.37)],s,loft=.272,accent=-4)
        lock([(13,87,1533,1,.3),(31,108,1503,5.1,.34),(39,110,1473,3.7,.45),
              (36,108,1440,1.75,.44),(40+s*1.7,100,1421-4*s,.08,.44)],s,loft=.19)
        tube('Silk',[(s*29,95,1525,.14),(s*52,104,1484,1.78),(s*54,99,1450,.88),
                     (s*57,87,1421,.086)],steps=33,cols=6)
        # A fine curved transition where the swept side section meets the part.
        lock([(18,58,1548,.27,.26),(43,90,1521,7.21,.55),(66,90,1494,7.66,.84),
              (84,75,1467,4.85,1.102),(94,58,1442,3.19,1.25),(95,43,1415,.08,1.38)],
             s,loft=.34,steps=39,across=8,accent=2.5)
        lock([(80,-35,1521,.25,1.97),(95,-48,1491,14,1.955),(100,-54,1456,16.6,1.92),
              (99,-68,1425,8.93,1.97),(98,-74,1406,.12,2.12)],s,'Silk',loft=.167)
        lock([(58,-31,1535,.14,1.97),(86,-53,1503,10,1.91),(98,-66,1466,15,1.97),
              (103,-75,1438,11.68,2.07),(101,-76,1414,6.61,2.09),
              (99,-75,1402,.11,2.1)],s,'Silk',loft=.15)

    # The broad central bang reads first, with a single fine split on each edge.
    lock([(0,13,1561,1,.06),(7,79,1540,17,.12),(13,106,1514,18,.28),
          (15,117,1472,15,.19),(12,114,1445,8,.12),(21,104,1418,.13,.27)],accent=2.6)
    lock([(1,18,1561,1,0),(-13,75,1543,13,-.19),(-19,108,1508,16,-.24),
          (-20,114,1466,11,-.27),(-21,108,1433,5,-.15),(-15,102,1413,.11,-.06)],accent=-5.6)
    lock([(4,8,1562,2,.09),(-2,73,1546,10,-.01),(-6,112,1502,17,-.074),
          (-9,119,1464,15,-.053),(-5,116,1432,10,.03),(3,108,1415,4.65,.14),
          (11.5,102,1405,.065,.11)],loft=.27,steps=44,across=14,accent=-6.1)
    lock([(-11,108,1505,.34,-.2),(-18,119,1476,3.36,-.125),
          (-15,119,1449,2.35,-.06),(-10,111,1426,.11,-.06)])
    # Light flyaway at the crown, with the final tip turning into fine silk.
    tube('Fringe',[(0,54,1549,.45),(-9,51,1565,3.76),(-11,47,1584,3.47),
                   (0,43,1600,2.16),(18,37,1606,.082)],lock_weight('Curl',1556,1607),steps=46,cols=9)
    fall(grid,lock,tube,spline,hair)
    bows(grid,tube,spline)


def fall(grid,lock,tube,spline,hair):
    # The top and back of each panel are the same sheet, with the initial
    # arc sharing a part line. Upper roots no longer intersect the skull
    # halfway down the back. The second course is quieter and shorter.
    for layer in (0,1):
        count=13 if layer==0 else 10
        for j in range(count):
            q=2*j/(count-1)-1
            a=abs(q)
            wave=sin(j*4.843+1.13+layer*2.64)
            aft=cos(2.98*j-.3)
            lag=layer*18
            skew=1 if q>0 else -1
            phi=q*1.216
            length=933+72*a**1.82+22*wave+28*layer
            # Keep every guide descending. A short outer lock used to put
            # its penultimate bend above the previous one, folding the sheet.
            hem=1135+wave*17
            taper=length+.54*(hem-length)
            # height, transverse radius, depth radius, arc centre,
            # half width (radians), lateral wave, depth offset
            bands=[
                (1560,1.5,1.96,phi*.984,.136,5.2,10),
                (1552,39,47,phi*.96,.14,3,7),
                (1524,74,94,phi*.972,.143,2,2),
                (1473,98,127,phi,.148,1,-1),
                (1406,102-lag*.32,145-lag,phi,.137,3*wave,-2),
                (1324,108-lag*.4,152-lag,phi-.009,.155,4*wave,-7),
                (1226,133-lag*.32,159-lag,phi+.06,.144,6*wave,-12),
                (hem,154-lag*.35,171-lag,phi+.031,.142,13*wave,6*aft-11),
                (taper,145-lag*.59,177-lag,phi-.051,.133,16*wave,9*aft-8),
                (length+.52*(taper-length),135-lag*.51,162-lag,phi-.093,.109,22*wave-6*skew,13*aft+3),
                (length+.21*(taper-length),128-lag*.35,151-lag,phi-.086,.069,21*wave-16*skew,17*aft+8),
                (length,118-lag*.26,146-lag,phi-.014,.0009,27*wave-18*skew,17*aft+16)]
            def fall_point(u,v):
                z,rx,rd,p,r,dx,dd=spline(bands,v)
                t=p+(u*2-1)*max(r,.0006)
                loft=sin(pi*u)**.76*(3.6+2.3*v+1.42*wave)*smooth(v/.097)*smooth((1-v)/.147)
                z+=9*(u-.5)*wave*sin(v*pi)**2
                # Stagger the lower ends in depth as well as height. Keeping
                # neighbouring panels in a consistent order avoids a square
                # intersection half way down a lock.
                lower=smooth((1245-z)/174)
                flow=167.+13.*sin((z-1005.)*.013)-lag-8.5*aft-3.5*wave
                back=(1-lower)*(rd-dd)+lower*(flow-18*smooth((v-.87)/.13))
                return dx+(rx+loft)*sin(t),-10-(back+loft)*cos(t),z-layer*7
            grid('Under' if layer else 'Silk',9,60,fall_point,hair,
                 lambda u,v:(u,v+wave*.048*sin(pi*v)),flip=False)
    for s in (-1,1):
        # The taper of these sections is hidden under a single knot at the
        # end of the braid. At the top they start inside the root arc.
        for i in range(5):
            q=i/4
            stagger=sin(i*2.32+.5)
            rows=[(2+q*8,-35,1550,.21,pi),(10+36*q,-83+q*12,1536,5,pi-.39*q),
                  (22+52*q,-122+q*35-4*stagger,1498+12*q+stagger*9,9+stagger*2,pi-.65*q),
                  (43+45*q,-143+q*52,1453+13*q+stagger*4,16,2.87-.81*q),
                  (68+27*q,-130+q*50,1422+15*q,13,2.64-.68*q),
                  (89+11*q,-93+q*19,1408+5*q,7,2.41-.49*q),
                  (98,-75,1403,2.4,2.13)]
            lock(rows,s,'Silk',HEAD,.136,37,9,accent=4.1)
        for i in range(2):
            x=38+56*i
            lock([(x*.55,-123+26*i,1486,.35,pi-.21*i),
                  (x*.84,-160+63*i,1378,4.3,pi-.62*i),
                  (x,-177+58*i,1266,4.52,pi-.67*i),
                  (x+8+13*i,-194+55*i,1143,5.82,pi-.66*i),
                  (x-3+27*i,-184+49*i,1051,4.36,pi-.57*i),
                  (x-19+12*i,-153+49*i,972+53*i,.12,pi-.55*i)],
                 s,'Silk',hair,.24,52,7)
        # Side silhouette is drawn by a thick S, then a much smaller return.
        lock([(81,-53,1467,1,1.75),(96,-54,1402,13,1.64),
              (106,-58,1319,19,1.78),(135,-70,1221,23,2.15),
              (158,-87,1143,18,2.32),(158,-86,1086,13,2.26),
              (136,-69,1047+s*8,5.1,2.12),(119,-61,1026+s*8,.19,2.12)],s,'Silk',hair,.26,43)
        lock([(78,-69,1442,1,1.86),(94,-76,1391,14,1.85),
              (105,-84,1323,21,2.07),(133,-96,1228,23,2.34),
              (165,-107,1166,21,2.61),(171,-104,1104,14,2.54),
              (162,-99,1062,8,2.32),(145,-85,1039-s*7,.15,2.12)],s,'Silk',hair,.28,44)
        lock([(88,-46,1412,.28,1.7),(108,-43,1322,5,1.83),(145,-47,1247,7.3,2.5),
              (176,-68,1164,7.4,2.61),(178,-71,1107,4.4,2.52),
              (159,-53,1061-s*9,.09,2.25)],s,'Silk',hair,.24,41,7)
        tube('Silk',[(s*86,-72,1435,.36),(s*107,-76,1322,1.97),(s*159,-63,1233,1.76),
                     (s*(183+s*3),-58,1172,1.54),(s*173,-68,1127,.061)],hair,steps=47,cols=7)


def bows(grid,tube,spline):
    for s in (-1,1):
        sash=lock_weight('Sash_'+('L' if s==1 else 'R'),1395,1299)
        # A single ribbon goes out, around the fold, and back to the knot,
        # so the loop has a dark reverse and no duplicate flat bow.
        for sign in (-1,1):
            def loop(u,v):
                q=2*u-1
                a=v*2*pi
                t=.5-.5*cos(a)
                pleat=(1.85*cos(2*pi*q-.27)+.46*sin(5*q))*(.29+.71*t)
                if sign<0:
                    # Run the back loop around the skull. The folded edge
                    # stands clear of the gathered locks even in profile.
                    x=100-14*t+3.7*sin(pi*t)+q*t*2.1+6.5*sin(a)+pleat
                    d=-75-(50-4.8*q*q)*t-2.35*sin(a)-1.3*q*t
                    z=1402+q*(5+10.86*t+2.84*sin(pi*t))+t*(10.44+1.6*s)
                else:
                    x=100+(28.4-3.65*q*q)*t-2*sin(pi*t)+q*t*2.1+5.9*sin(a)+pleat
                    d=-75+(31.9-5*q*q)*t-4.4*sin(a)+1.3*q*t-pleat*.55
                    z=1402+q*(5+10.86*t+2.84*sin(pi*t))+t*(2+1.6*s)
                return s*x,d,z
            grid('Rib' if sign>0 else 'Bandeau',16,33,loop,HEAD,flip=sign*s>0)
            def train(u,v):
                q=u*2-1
                h=sign*8
                x,d,z,r=spline([(99,-76,1403,4),(105+sign*5,-77+h,1382,8.5),
                    (114+sign*8,-81+1.9*h,1352,12.4),
                    (118+sign*11,-89+2.2*h,1327+sign*7,12.1),
                    (127+sign*12,-92+2.7*h,1304+sign*13+s*4,10)],v)
                a=1.33-.77*v+.12*sin(v*pi)+sign*.15
                f=3.36*(1-q*q)+sin(2*pi*u+.74*v)*1.9
                return s*(x+q*r*cos(a)+f*sin(a)),d-q*r*sin(a)+f*cos(a),z+(10*(1-abs(q))+4*q*sign)*v**4
            grid('Bandeau' if sign>0 else 'Rib',14,28,train,sash,flip=s==1)
            grid('RibbonEdge',2,28,lambda u,v:tuple(a+b for a,b in
                 zip(train(.124+.04*u,v),(s*.38,.28,0))),sash,flip=s==1)
        # Wrap across the two ribbon loops along the actual axis of the bow.
        # A fine woven line matches the gold selvedge of the loose tails.
        def cinch(u,v,offset=0.):
            q=2*u-1
            a=2*pi*(v+.5)
            across=(11.8+.73*(1-q*q)+offset)*cos(a)
            along=q*(7.38-.83*cos(a))
            z=1403.5+(11.4+.83*(1-q*q)+offset)*sin(a)-q*1.25
            return s*(103+.9*across+.436*along),-74.6-.436*across+.9*along,z
        grid('Bandeau',10,26,cinch,HEAD,flip=s>0)
        grid('RibbonEdge',2,26,lambda u,v:cinch(.702+.069*u,v,.21),HEAD,flip=s>0)
