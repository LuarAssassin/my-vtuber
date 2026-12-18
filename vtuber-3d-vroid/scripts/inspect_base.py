import bpy,json,struct,pathlib
p=pathlib.Path.cwd()
d=(p/'base/AvatarSample_A.vrm').read_bytes()
n=struct.unpack_from('<I',d,12)[0]; g=json.loads(d[20:20+n]); b=d[28+n:]
(p/'work/base.glb').write_bytes(d);(p/'work/base.json').write_text(json.dumps(g,indent=2))
print(g['extensions']['VRM']['meta'])
for i,a in enumerate(g['images']):
 v=g['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)
 (p/f"work/{i}.png").write_bytes(b[o:o+v['byteLength']])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(p/'work/base.glb'))
for a in bpy.context.scene.objects:
 if a.type=='MESH':
  print(a.name,len(a.data.vertices),len(a.data.polygons),sum(len(f.vertices)==4 for f in a.data.polygons),[m.name for m in a.data.materials],list(a.data.uv_layers.keys()))
  if a.data.shape_keys: print(list(a.data.shape_keys.key_blocks.keys()))
 if a.type=='ARMATURE':
  print('rig',len(a.data.bones))
  for k in a.data.bones:
   if k.name.startswith('J_Bip') and 'Finger' not in k.name: print(k.name,k.parent and k.parent.name,tuple(round(x,4) for x in k.head_local))

