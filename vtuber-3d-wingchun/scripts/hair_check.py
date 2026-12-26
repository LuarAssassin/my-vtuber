"""All Cascade-weighted long hair triangles vs collar and chest, in the reopened scene."""
from pathlib import Path
import bpy as b,numpy as np,json,sys
sys.path.insert(0,str(Path.cwd()/'scripts'))
from measure import mesh,tris,tree
obj=b.data.objects;hair=obj['Atelier_Silk']
movable={v.index for v in hair.data.vertices if any(hair.vertex_groups[g.group].name.startswith('Cascade_') and g.weight>.0001 for g in v.groups)}
strand=[p for p in tris(hair) if any(i in movable for i in p)]
surfaces={}
for n in ['Atelier_Collar','Atelier_Midnight','Atelier_Ivory','Atelier_Tie']:
 shirt=obj[n]
 # Midnight also contains a head-mounted hair ornament, outside the torso.
 surfaces[n]=[p for p in tris(shirt) if all(abs(shirt.data.vertices[i].co.x)<.185 and shirt.data.vertices[i].co.z<1.34 for i in p)]
report={'strand_triangles':len(strand),'surfaces':{n:len(t) for n,t in surfaces.items()},'intersections':[]}
for f in range(1,205):
 b.context.scene.frame_set(f)
 a=mesh(hair);h=tree(a,strand)
 for n,t in surfaces.items():
  hits=h.overlap(tree(mesh(obj[n]),t))
  if hits:
   locations=np.array([hair.data.vertices[strand[i][0]].co for i,j in hits])
   report['intersections'].append((f,n,len(hits),locations.mean(0).round(3).tolist()))
print(report)
(Path('work')/sys.argv[-1]/'hair.json').write_text(json.dumps(report,indent=1))
assert not report['intersections'], 'Hair to chest/collar intersection'
