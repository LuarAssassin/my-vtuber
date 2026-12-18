import bpy as b
from pathlib import Path
b.ops.wm.read_factory_settings(use_empty=True)
b.ops.import_scene.gltf(filepath=str(Path.cwd().parent/'vtuber-3d-vroid/blender/azure_magus_vroid_navy.glb'))
for o in b.context.scene.objects:
 if o.type=='MESH':
  print(o.name,len(o.data.vertices),[m.name for m in o.data.materials],o.matrix_world)
  if o.data.shape_keys:print(list(o.data.shape_keys.key_blocks.keys()))
 if o.type=='ARMATURE':
  print(o.name,o.matrix_world)
  for p in o.data.bones:print(p.name,p.parent.name if p.parent else '-', *[tuple(round(z,3) for z in v) for v in (o.matrix_world@p.head_local,o.matrix_world@p.tail_local)])
for m in b.data.materials:print(m.name,[n.type for n in m.node_tree.nodes])

for o in b.context.scene.objects:
 if o.type=='MESH':
  print('WEIGHTS',o.name,round(min(v.co.z for v in o.data.vertices),3),round(max(v.co.z for v in o.data.vertices),3),sorted({o.vertex_groups[g.group].name for v in o.data.vertices for g in v.groups if g.weight>.01 and v.co.z<.94}))
for p in b.data.objects['Armature'].data.bones:
 if p.name in ['J_Bip_L_UpperArm','J_Bip_R_UpperLeg','J_Bip_C_Hips']:print(p.matrix_local)
print('PENNY',sorted(set((round(v.co.z,2),tuple(o.vertex_groups[g.group].name for g in v.groups if g.weight>.001)) for o in [b.data.objects['Body']] for v in o.data.vertices if v.co.z<.06 and v.co.x>0))[:30])
