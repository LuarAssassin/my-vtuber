"""Shared binding in the imported (Z-up) rest frame and glTF package."""
import numpy as np
COUNT=12
NAMES=['Skirt_'+i for i in ('F','FL1','FL2','L','BL2','BL1','B','BR1','BR2','R','FR2','FR1')]
ANGLES=np.arange(COUNT)*2*np.pi/COUNT
RADIAL=np.column_stack((np.sin(ANGLES),-np.cos(ANGLES),np.zeros(COUNT)))
PIVOTS=RADIAL*(.084+.026*np.sin(ANGLES)**2)[:,None]+[0,0,.936]
def binding(v):
 # A compact, normalized three-column cosine kernel. Four skin influences including Hips.
 x,y,z=v.T
 theta=np.arctan2(x,-y)
 a=np.cos(theta[:,None]-ANGLES)
 delta=np.arccos(np.clip(a,-1,1))
 w=np.where(delta<np.pi/4,1+np.cos(delta*4),0)
 w/=w.sum(axis=1)[:,None]
 u=np.clip((.935-z)/.052,0,1)
 u=u*u*(3-2*u)
 return np.column_stack((1-u,w*u[:,None]))