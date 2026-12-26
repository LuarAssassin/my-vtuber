"""Re-open the packed project and GLB in separate, clean Blender scenes.

       blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
               --python scripts/atelier_blend_check.py -- --stills

The optional stills show the real rest mesh. No web shaders, poses, devices or animation.
"""
import bpy
import bmesh
import json
import math
import sys
import time
from mathutils import Vector
from pathlib import Path

ROOT=Path.cwd()
QA=ROOT/'qa/atelier'
QA.mkdir(parents=True,exist_ok=True)
PROJECT=ROOT/'blender/atelier/azure_magus_vroid.blend'
MODEL=ROOT/'studio/public/model/atelier/azure_magus_vroid.glb'
JEWELS={'Compass_Clasp':22,'Compass_Brooch':20}
bpy.ops.wm.open_mainfile(filepath=str(PROJECT),load_ui=False,use_scripts=False)


def inspect_project(native):
    scene=bpy.context.scene
    arm,=[o for o in scene.objects if o.type=='ARMATURE']
    residual=max(abs(b.matrix_basis[i][j]-(i==j)) for b in arm.pose.bones
                 for i in range(4) for j in range(4))
    assert residual<1e-6 and not bpy.data.actions,(residual,list(bpy.data.actions))
    assert all(arm.data.bones.get(label) for label in ('J_Bip_C_Hips','J_Bip_C_Head',
               'J_Adj_L_FaceEye','J_Adj_R_FaceEye','Temple_L_2','Sash_R_2','Curl_2','Cascade_4_3'))
    keys=scene.objects['Face'].data.shape_keys.key_blocks
    assert len(keys)==57 and all(abs(k.value)<1e-6 for k in list(keys)[1:])
    if native:
        # Include the supplied shape combinations without running embedded Python.
        joy=json.loads((ROOT/'studio/src/engine/joy.json').read_text())
        variants=[joy,dict(joy,MTH_Joy=.452,MTH_Fun=.284,MTH_A=.32016),
                  dict(joy,MTH_Joy=.4424,MTH_Fun=.2738,MTH_E=.367908)]
        for pose in variants:
            for k,v in pose.items():
                keys['Fcl_'+k].value=v
            bpy.context.view_layer.update()
            eval_face=scene.objects['Face'].evaluated_get(bpy.context.evaluated_depsgraph_get())
            assert all(math.isfinite(v.co.length) for v in eval_face.data.vertices)
            for k in pose:
                keys['Fcl_'+k].value=0.
        bpy.context.view_layer.update()
    meshes={}
    for obj in scene.objects:
        if obj.type!='MESH':
            continue
        assert any(m.type=='ARMATURE' and m.object==arm for m in obj.modifiers),obj.name
        mesh=obj.data
        assert all(math.isfinite(v.co.length) for v in mesh.vertices)
        groups={g.index for g in obj.vertex_groups if g.name in arm.data.bones}
        empty=sum(1 for v in mesh.vertices if not any(w.group in groups and w.weight>0 for w in v.groups))
        assert not empty,(obj.name,empty)
        influences=max(sum(w.group in groups and w.weight>0 for w in v.groups) for v in mesh.vertices)
        assert influences<=4,(obj.name,influences)
        stats=meshes[obj.name]=dict(vertices=len(mesh.vertices),polygons=len(mesh.polygons),
             triangles=sum(len(f.vertices)-2 for f in mesh.polygons),contact=bool(mesh.color_attributes),
             maxInfluences=influences,zeroArea=sum(f.area<1e-15 for f in mesh.polygons))
        assert stats['zeroArea']==0,(obj.name,stats)
        if native and obj.name in JEWELS:
            bm=bmesh.new()
            bm.from_mesh(mesh)
            assert all(e.is_manifold and e.is_contiguous for e in bm.edges)
            left=set(bm.verts)
            pieces=0
            while left:
                todo=[left.pop()]
                while todo:
                    point=todo.pop()
                    for edge in point.link_edges:
                        q=edge.other_vert(point)
                        if q in left:
                            todo.append(q)
                            left.remove(q)
                pieces+=1
            assert pieces==JEWELS[obj.name],(obj.name,pieces)
            stats.update(solids=pieces,boundary=0,nonmanifold=0)
            bm.free()
    assert JEWELS.keys()<=meshes.keys()
    images=[im for im in bpy.data.images if im.type=='IMAGE' and im.source=='FILE']
    if native:
        assert len(images)>=16 and all(im.packed_file for im in images)
        assert all(bpy.data.materials.get(n) for n in ['Ivory','Winter','Tie','TieWinter','Starlight'])
    print('Reopened', 'blend' if native else 'glb',len(arm.pose.bones),'bones',len(meshes),'meshes',
          len(images),'textures, zero-area faces',[(k,v['zeroArea']) for k,v in meshes.items() if v['zeroArea']])
    return dict(restResidual=residual,bones=len(arm.pose.bones),shapes=[k.name for k in list(keys)[1:]],
                meshes=meshes,images=len(images),allPacked=all(im.packed_file for im in images),
                triangles=sum(m['triangles'] for m in meshes.values()))


def stills(trial=False):
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=2 if trial else 4
    scene.cycles.max_bounces=2
    scene.cycles.use_denoising=True
    scene.render.threads_mode='FIXED'
    scene.render.threads=6
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.use_persistent_data=True
    scene.view_settings.view_transform='AgX'
    scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('Inspection')
    scene.world.color=(.44,.5,.61)
    def create(kind,location,data,target):
        obj=bpy.data.objects.new(kind,data)
        scene.collection.objects.link(obj)
        obj.location=location
        obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
        return obj
    for label,location,energy,size,color in [
            ('Softbox',(-1.14,-2.1,2.46),104,2.5,(1,.87,.79)),
            ('Bounce',(1.42,-1.,1.4),45,2,(.8,.87,1)),
            ('Rim',(.64,.94,2.4),80,1.6,(.69,.81,1))]:
        data=bpy.data.lights.new(label,'AREA')
        data.energy=energy
        data.shape='DISK'
        data.size=size
        data.color=color
        create(label,location,data,(0,0,1.1))
    views=[('hero',(.36,-1.6,1.47),(0,-.01,1.325),.66),
           ('front',(0,-3,.8),(0,0,.8),1.761),('back',(0,3,.8),(0,0,.8),1.761),
           ('left',(-3,0,.8),(0,0,.8),1.761),('right',(3,0,.8),(0,0,.8),1.761),
           ('top',(0,0,3),(0,0,.8),1.54)]
    target=ROOT/'work'/('blend_trial' if trial else 'blend_views')
    target.mkdir(exist_ok=True,parents=True)
    times={}
    for name,eye,center,span in views[:1] if trial else views:
        scene.render.resolution_x=scene.render.resolution_y=(324 if trial else 560)
        data=bpy.data.cameras.new(name)
        scene.camera=create(name,eye,data,center)
        data.type='ORTHO'
        data.ortho_scale=span
        if name=='top':
            scene.camera.rotation_euler=(0,0,0)
        scene.render.filepath=str(target/(name+'.png'))
        t0=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        times[name]=round(time.perf_counter()-t0,3)
        print('Inspected',name,times[name],flush=True)
    return times


native=inspect_project(True)
report={'blender':bpy.app.version_string,'project':native}
if '--trial' in sys.argv or '--stills' in sys.argv:
    report['orthographicSeconds']=stills('--trial' in sys.argv)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(MODEL),import_pack_images=True,disable_bone_shape=True)
glb=inspect_project(False)
assert set(glb['shapes'])==set(native['shapes'])
assert glb['triangles']==native['triangles'],(glb['triangles'],native['triangles'])
report['glb']=glb
target=QA if '--trial' not in sys.argv else ROOT/'work/blend_trial'
(target/'reopen.json').write_text(json.dumps(report,indent=2))
print('Verified',native['triangles'],'triangles and',len(native['shapes']),'expressions after re-import.')
