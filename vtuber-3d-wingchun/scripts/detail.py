import bpy as b,sys
from pathlib import Path
from mathutils import Vector as V
s=b.context.scene;p=b.data.objects['Armature'].pose.bones;c=s.camera
c.animation_data_clear();c.data.dof.use_dof=False;c.data.type='ORTHO';s.render.resolution_x=480;s.render.resolution_y=384;s.eevee.taa_render_samples=5
for i,(f,side,dx,dy,w) in enumerate([(81,'R',-1,-1,.26),(81,'R',1,-1,.26),(81,'R',1,0,.26),(15,'R',-1,-1,.35),(43,'R',-1,-1,.36),(53,'R',-1,-1,.6),(63,'R',-1,-1,.35),(164,'C',-.45,-1,.53),(165,'R',-1,-1,.32)]):
 s.frame_set(f);v=p['J_Bip_'+side+('_Head' if side=='C' else '_Hand')].head+V((0,-.048,.025))
 c.location=v+V((dx,dy,.32));c.rotation_euler=(v-c.location).to_track_quat('-Z','Y').to_euler();c.data.ortho_scale=w
 s.render.filepath=str(Path.cwd()/'work'/sys.argv[-1]/f'd{i}.png');b.ops.render.render(write_still=True)
