import bpy,json,pathlib
D=bpy.data
face=D.objects['Face']
assert len(face.data.shape_keys.key_blocks)==57 and len(face.data.polygons)==3158
keys=face.data.shape_keys.key_blocks
assert all(abs(k.value)<1e-6 for k in list(keys)[1:])
bones=next(o for o in D.objects if o.type=='ARMATURE').pose.bones
residual=max(abs(b.matrix_basis[i][j]-(i==j)) for b in bones for i in range(4) for j in range(4))
assert residual<1e-7, residual
preview={}
exec(D.texts['Expression previews.py'].as_string(),preview)
for name in ('happy','smile','happy_A','happy_E'):
 preview['show'](name)
 assert keys['Fcl_EYE_Joy'].value>.99 and keys['Fcl_BRW_Joy'].value>.5
 assert keys['Fcl_MTH_Joy'].value>.4 and keys['Fcl_MTH_Fun'].value>.2
 if '_' in name:assert keys['Fcl_MTH_'+name[-1]].value>.3
preview['show']('rest')
stats={}
for o in bpy.context.scene.objects:
 if o.type!='MESH':continue
 assert any(m.type=='ARMATURE' for m in o.modifiers)
 if o.name.startswith('Atelier_'):assert all(len(f.vertices)==4 for f in o.data.polygons)
 stats[o.name]=dict(vertices=len(o.data.vertices),faces=len(o.data.polygons),quads=sum(len(f.vertices)==4 for f in o.data.polygons))
tex=[a for a in D.images if a.type=='IMAGE' and a.source=='FILE']
assert all(a.packed_file for a in tex)
pathlib.Path('qa/blender.json').write_text(json.dumps(dict(blender=bpy.app.version_string,restPose=True,maxRestMatrixResidual=residual,smilePreviews=4,packedImages=len(tex),meshes=stats),indent=2))
print('Packed images',len(tex),'meshes',len(stats))
