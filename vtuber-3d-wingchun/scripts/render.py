from pathlib import Path
import bpy as b,sys
s=b.context.scene
for mode in ['Hero','Profile']:
 s.camera=b.data.objects[mode]
 if mode=='Profile':
  s.render.resolution_x=960;s.camera.data.lens=128
 s.render.filepath=str(Path.cwd()/'work'/mode/'###')
 s.render.use_overwrite=True
 b.ops.render.render(animation=True)
