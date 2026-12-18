"""Extra quarter-frame collision samples in the spin and leg-switch window."""
import bpy as b,json,sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'scripts'))
from measure import mesh,tris,tree
def sample(start):
 s=b.context.scene;obj=b.data.objects;body=obj['Body']
 lower=tris(body,['Rose','Stocking','Penny'])
 skirt=[(obj[n],tris(obj[n],maxz=.95)) for n in ('Atelier_Hem','Atelier_Serge')]
 hits=[]
 for f in range(125,165):
  for phase in (.25,.5,.75):
   s.frame_set(f+start-1,subframe=phase)
   leg=tree(mesh(body),lower)
   pairs=sum(len(leg.overlap(tree(mesh(o),t))) for o,t in skirt)
   if pairs:hits.append([f+phase,pairs])
 return dict(samples=120,intersections=hits)
audit={'blend':sample(1)}
b.ops.wm.read_factory_settings(use_empty=True);b.context.scene.render.fps=24
b.ops.import_scene.gltf(filepath=str(Path.cwd()/'out/azure_magus_action.glb'))
audit['glb']=sample(0)
print(audit);Path('work/interpolation.json').write_text(json.dumps(audit,indent=2))