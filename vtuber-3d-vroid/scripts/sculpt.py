"""Reversible build from source. Deform absolute key coordinates, including lid seams."""
import numpy as np

def sculpt(points, material, key=''):
    x, y, z = (points.astype('d').T * 1000)
    a = abs(x)
    def ramp(t):
        t=np.clip(t,0,1)
        return t*t*(3-2*t)
    def bell(t):
        return np.exp(-t*t)
    # A common socket field across skin, eye whites, eyeliner and lashes keeps
    # the upper and lower lid on the same curve when they meet.
    eye = ramp((z-37)/25)*ramp((a-4)/17)*ramp((81-a)/21)*ramp((y-1374)/17)*ramp((1454-y)/28)
    dx = .085*(a-39)*eye
    dy = eye * (-.064*(y-1401)+.075*(a-38)-.72*bell((a-39)/14)*ramp((y-1404)/10))
    # The iris stays round, slightly tucked under the upper lid.
    iris = (material==5)|(material==6)
    dx = np.where(iris, -.005*(a-39),dx)
    dy = np.where(iris, -.49-.056*(y-1407),dy)
    dy = np.where(material==4, -7.15-1.28*bell((a-39)/14)+.07*(a-37),dy)
    dz = np.where(material==4, 1.65, 0.)
    cheek = bell((y-1361)/33)*ramp((a-25)/33)*ramp((z+6)/42)
    dx -= 5.35*cheek
    # Round the lower masseter into the chin on the underside of the jaw.
    dx -= 3.9*bell((y-1351)/24)*ramp((a-40)/25)*bell((z-25)/35)
    dy += 1.4*bell((y-1351)/16)*ramp((a-42)/25)*bell((z-23)/34)
    dx += .62*bell((y-1332)/13)*ramp(a/24)
    dy -= 1.1*bell((y-1343)/24)*ramp((a-18)/27)
    # Lift the cheek mass while keeping the jaw stationary in a smile.
    if key in ('Fcl_EYE_Joy','Fcl_EYE_Joy_L','Fcl_EYE_Joy_R'):
        side = 1 if key=='Fcl_EYE_Joy' else (x>0 if key.endswith('_L') else x<0)
        pad=side*bell((a-45)/18)*bell((y-1378)/13)*ramp((z-51)/28)
        dy+=1.65*pad
        dz+=1.05*pad
    dz -= 3.15*bell((y-1372)/9)*bell(a/8)*ramp((z-103)/9)
    dz += 1.75*bell((y-1332)/12)*bell(a/18)*ramp((z-72)/18)
    lips = bell((y-1353)/10)*bell(a/22)*ramp((z-82)/14)
    dx -= .13*a*lips
    dy -= .72*ramp(a/12)*lips
    if key in ('Fcl_MTH_Joy','Fcl_MTH_Fun'):
        dy += 2.35*bell((a-16)/7)*bell((y-1355)/8)*ramp((z-83)/12)
    if key=='Fcl_MTH_U':
        dy += .15*(y-1352)*lips
        # Retract the tongue itself inside the rounded lip aperture.
        tongue=(material==0)*ramp((101-z)/8)*bell((y-1353)/7)
        dy-=2.75*tongue
        dz-=1.9*tongue
    dz += (.6+{'Fcl_MTH_O':5.8,'Fcl_MTH_U':4.8,'Fcl_MTH_A':-1.2}.get(key,0))*lips
    return np.stack((x+np.sign(x)*dx,y+dy,z+dz),axis=1)/1000

def apply(face):
    kinds=np.zeros(len(face.data.vertices),dtype=int)
    for poly in face.data.polygons:
        kinds[list(poly.vertices)]=poly.material_index
    coords=np.empty((len(kinds),3),'f')
    for k in face.data.shape_keys.key_blocks:
        k.data.foreach_get('co',coords.ravel())
        xyz=coords[:,[0,2,1]]*[1,1,-1]
        warped=sculpt(xyz,kinds,k.name)
        coords[:]=warped[:,[0,2,1]]*[1,-1,1]
        k.data.foreach_set('co',coords.ravel())
    face.data.vertices.foreach_set('co',np.asarray([v.co[:] for v in face.data.shape_keys.key_blocks[0].data],'f').ravel())
    face.data.update()
