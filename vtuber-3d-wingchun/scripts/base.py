"""Bake the authored score onto the native Winter Navy skeleton. Run from project root."""
import sys,os,math,json,shutil
from pathlib import Path
import bpy as b,numpy as np
from mathutils import Vector as V, Matrix, Quaternion as Q
from math import sin,cos,radians as rad,sqrt
ROOT=Path(__file__).resolve().parents[1]; W=ROOT/'work'; OUT=ROOT/'out'
sys.path.insert(0,str(ROOT/'scripts'))
from score import BODY,FEET,ARMS,POSES

from stage import stage, contact
import skirt,measure
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['1']
ver=int(args[0]);tag=f'v{ver:02}';folder=W/tag;folder.mkdir(exist_ok=True)
final='final' in args
b.ops.wm.read_factory_settings(use_empty=True)
b.context.preferences.filepaths.save_version=0
b.ops.import_scene.gltf(filepath=str(ROOT.parent/'vtuber-3d-vroid/blender/azure_magus_vroid_navy.glb'))
s=b.context.scene; rig=b.data.objects['Armature']; body=b.data.objects['Body']
character=[o for o in s.objects if o.name!='Icosphere']
face=b.data.objects['Face'].data.shape_keys
# Align the native sleeve centre with the VRoid wrist. Preserve UVs, materials and textures.
for part in ['Ivory','Cuff','Midnight','Silver']:
 for vertex in b.data.objects['Atelier_'+part].data.vertices:
  u=min(1,max(0,(abs(vertex.co.x)-.318)/.19))
  vertex.co.y-=.029*u*u*(3-2*u)
skirt.bind(rig)
cam=stage(s,ver)
P=rig.pose.bones
H='J_Bip_C_Hips'
rest={p.name:p.head_local.copy()*100 for p in rig.data.bones}
axis={p.name:p.matrix_local.to_quaternion() for p in rig.data.bones}
X=lambda v:Q((1,0,0),rad(v))
Y=lambda v:Q((0,1,0),rad(v))
Z=lambda v:Q((0,0,1),rad(v))
def interp(rows,t):
 # Monotone piecewise cubic. Plateaus have a zero slope at both ends.
 if t<=rows[0][0]:return rows[0][1:]
 if t>=rows[-1][0]:return rows[-1][1:]
 i=next(i for i in range(len(rows)-1) if t<=rows[i+1][0])
 a,d=rows[i:i+2];h=d[0]-a[0];u=(t-a[0])/h
 def tangent(k,j):
  if k==0 or k==len(rows)-1:return 0
  l,c,r=rows[k-1:k+2];m=(c[j]-l[j])/(c[0]-l[0]);n=(r[j]-c[j])/(r[0]-c[0])
  return 2*m*n/(m+n) if m*n>0 else 0
 return [a[j]+(d[j]-a[j])*u*u*(3-2*u)+h*u*(1-u)*((1-u)*tangent(i,j)-u*tangent(i+1,j)) for j in range(1,len(a))]
def basis(v,w):
 e=v.normalized();g=e.cross(w).normalized()
 return Matrix([e,g.cross(e),g]).transposed().to_quaternion()
def chain(a,bn,c,start,end,pole,arm=False):
 u=rest[bn]-rest[a];v=rest[c]-rest[bn];l=u.length;m=v.length
 r=end-start;d=min(max(r.length,abs(l-m)+.02),l+m-.015);n=r.normalized()
 p=(pole-n*n.dot(pole)).normalized();k=(l*l+d*d-m*m)/(2*d)
 mid=start+n*k+p*sqrt(max(0,l*l-k*k));target=start+n*d
 # Orient both segments in the same bend plane, explicitly preserving axial twist.
 ref=V((0,0,-1)) if arm else V((0,-1,0))
 def align(src,dst):
  # The normal is shared across both links, even when the knee bends beyond 90 degrees.
  e=dst.normalized();g=n.cross(p).normalized()
  return Matrix([e,g.cross(e),g]).transposed().to_quaternion()@basis(src,ref).inverted()
 return align(u,mid-start),align(v,target-mid),mid,target
def name(side,part):return 'J_Bip_'+side+'_'+part
soles={}
for side,sign in [('L',1),('R',-1)]:
 foot=name(side,'Foot');shin=name(side,'LowerLeg')
 vv=[v for v in body.data.vertices if v.co.z<.16 and v.co.x*sign>0]
 soles[side]=(np.array([tuple(v.co*100-rest[foot]) for v in vv]),np.array([sum(g.weight for g in v.groups if body.vertex_groups[g.group].name==shin) for v in vv]))
def bottom(side,foot,shin):
 coords,w=soles[side];fz=coords@np.array(foot.to_matrix()[2]);lz=coords@np.array(shin.to_matrix()[2])
 return float((fz+(lz-fz)*w).min())
prev={};diagnostics=[];arm_samples=[]
def pulse(t,center,width):
 return max(0,1-abs(t-center)/width)**2
