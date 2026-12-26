"""Two configurations for the robot. glTF standard slots and a coated cinema finish."""
from pathlib import Path
import bpy as b
WORK=Path(__file__).resolve().parents[1]/'work'/'short'
def alloy(export=False):
    m=b.data.materials.new('NG_PorcelainTitanium')
    m.use_nodes=True
    nt=m.node_tree
    link=nt.links.new
    sh=nt.nodes.get('Principled BSDF')
    def tex(name,srgb=False):
        n=nt.nodes.new('ShaderNodeTexImage')
        n.image=im=b.data.images.load(str(WORK/'maps'/(name+'.png')))
        im.colorspace_settings.name='sRGB' if srgb else 'Non-Color'
        if export: im.scale(2048,2048)
        return n.outputs[0]
    def mul(s1,s2):
        mx=nt.nodes.new('ShaderNodeMixRGB')
        mx.blend_type='MULTIPLY'; mx.inputs[0].default_value=1
        link(s1,mx.inputs[1])
        if isinstance(s2,tuple): mx.inputs[2].default_value=(*s2,1)
        else: link(s2,mx.inputs[2])
        return mx.outputs[0]
    link(tex('Metallic'),sh.inputs['Metallic'])
    base=tex('Base_color',True)
    if not export: base=mul(base,tex('Mixed_AO'))
    link(base,sh.inputs['Base Color'])
    rough=tex('Roughness')
    if not export:
        ma=nt.nodes.new('ShaderNodeMath');ma.operation='ADD'
        link(rough,ma.inputs[0]);ma.inputs[1].default_value=.095
        rough=ma.outputs[0]
        sh.inputs['Coat Weight'].default_value=.17
        sh.inputs['Coat Roughness'].default_value=.16
    link(rough,sh.inputs['Roughness'])
    nm=nt.nodes.new('ShaderNodeNormalMap')
    link(tex('Normal_Unity'),nm.inputs['Color']); link(nm.outputs[0],sh.inputs['Normal'])
    glow=tex('Emissive',True)
    link(glow if export else mul(glow,(.06,.74,1)),sh.inputs['Emission Color'])
    sh.inputs['Emission Strength'].default_value=2 if export else 6
    meshes=[o for o in b.context.scene.objects if o.get('robot3') and o.type=='MESH']
    assert meshes
    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(m)
    return meshes

if __name__=='__main__':
    s=b.context.scene
    s.frame_start=1;s.frame_end=204;s.render.fps=24;s.frame_set(1)
    pieces=alloy(True)
    arm=next(o for o in s.objects if o.type=='ARMATURE' and o.get('robot3'))
    b.ops.object.select_all(action='DESELECT')
    for o in pieces:
        o.hide_set(False);o.select_set(True)
    b.context.view_layer.objects.active=pieces[0]
    b.ops.object.join()
    model=b.context.object
    model.name='SK_NeonGuard'
    arm.select_set(True)
    arm.name='NG_Rig'
    print('export',model.name,len(model.data.vertices),[(o.name,o.type) for o in b.context.selected_objects])
    b.ops.export_scene.gltf(filepath=str(WORK/'robot.glb'),export_format='GLB',use_selection=True,
        export_animations=True,export_frame_range=True,export_animation_mode='SCENE',
        export_anim_scene_split_object=False,export_force_sampling=True,export_yup=True,export_tangents=True,
        export_cameras=False,export_lights=False,export_image_format='AUTO')
