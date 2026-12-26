import bpy as b
from math import radians
def contact(f,root,ground,feet):
 for key in ['Core','L','R']:
  ob=b.data.objects['Penumbra '+key]
  if key=='Core':
   h=min(ground['L'][0],ground['R'][0])
   ob.location=(root.x*.01+.065,.07+root.y*.01,h*.00085);ob.scale=(.78,.44,.046)
  else:
   h,_,x,y,z,knee=ground[key];i=0 if key=='L' else 5
   a=radians(feet[i+3]);d=.046+.068*min(1,feet[i+4]/50)
   from math import sin,cos
   ob.location=(x*.01+d*sin(a),y*.01-d*cos(a),.002+h*.0036)
   ob.rotation_euler.z=a;ob.scale=(.13,.235,.042)
  for field in ['location','rotation_euler','scale']:ob.keyframe_insert(field,frame=f)
