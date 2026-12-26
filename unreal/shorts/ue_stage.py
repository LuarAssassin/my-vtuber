"""UE editor operations for the local Robot 3 motion review. See ue_neon.py."""
import math
import unreal as u

ROOT = '/Game/NeonGuard'
LEVEL = ROOT + '/NeonGuard'
S = u.EditorAssetLibrary
E = u.get_editor_subsystem(u.EditorActorSubsystem)
U = u.get_editor_subsystem(u.UnrealEditorSubsystem)
M = u.MaterialEditingLibrary
YAW = -55
R = math.radians(YAW)
V = u.Vector
C = u.LinearColor


def xyz(side, depth, z):
    return V(depth*math.cos(R) - side*math.sin(R), 31 + depth*math.sin(R) + side*math.cos(R), z)


def rot(yaw=YAW, pitch=0, roll=0):
    return u.Rotator(roll=roll, pitch=pitch, yaw=yaw)


def check():
    assert U.get_editor_world().get_path_name() == LEVEL + '.NeonGuard'


def save():
    check()
    # Keep all changes within the new level and its own supplemental assets.
    dirty = [p for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()
             if p.get_path_name().startswith(ROOT + '/')]
    if dirty:
        assert u.EditorLoadingAndSavingUtils.save_packages(dirty, True)
    assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()


def named(name):
    return next((a for a in E.get_all_level_actors() if a.get_actor_label()==name), None)


def label(a, name, folder):
    a.set_actor_label(name)
    a.set_folder_path(folder)
    return a


def material(name, rgb, metallic, roughness, emission=(0,0,0)):
    folder = ROOT + '/Stage'
    tools = u.AssetToolsHelpers.get_asset_tools()
    master_name = 'M_NeonStage'
    if not S.does_asset_exist(folder + '/' + master_name):
        mat = tools.create_asset(master_name, folder, u.Material, u.MaterialFactoryNew())
        for i, (param, prop, scalar) in enumerate([
                ('Albedo',u.MaterialProperty.MP_BASE_COLOR,False),
                ('Metallic',u.MaterialProperty.MP_METALLIC,True),
                ('Roughness',u.MaterialProperty.MP_ROUGHNESS,True),
                ('Glow',u.MaterialProperty.MP_EMISSIVE_COLOR,False)]):
            node = u.MaterialExpressionScalarParameter if scalar else u.MaterialExpressionVectorParameter
            e = M.create_material_expression(mat,node,-400,180*i-220)
            e.set_editor_property('parameter_name',param)
            assert M.connect_material_property(e,'',prop)
        errors = M.recompile_material(mat)
        assert not errors, str(errors)
        S.save_loaded_asset(mat)
    mat = u.load_asset(folder + '/' + master_name)
    asset = 'MI_' + name
    if S.does_asset_exist(folder + '/' + asset):
        mi = u.load_asset(folder + '/' + asset)
    else:
        mi = tools.create_asset(asset, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        M.set_material_instance_parent(mi, mat)
    for k, v in [('Albedo',rgb),('Glow',emission)]:
        assert M.set_material_instance_vector_parameter_value(mi,k,C(*v,1))
    for k,v in [('Metallic',metallic), ('Roughness',roughness)]:
        assert M.set_material_instance_scalar_parameter_value(mi,k,v)
    M.update_material_instance(mi)
    return mi

def shape(name, kind, loc, scale, mat, angle=None):
    a = named(name)
    if not a:
        a = label(E.spawn_actor_from_object(u.load_asset('/Engine/BasicShapes/'+kind),loc,
                                            angle or rot()), name, 'Set')
    else:
        a.modify()
        a.set_actor_location_and_rotation(loc,angle or rot(),False,False)
    a.set_actor_scale3d(V(*(v/100 for v in scale)))
    a.set_actor_enable_collision(False)
    sm = a.get_component_by_class(u.StaticMeshComponent)
    sm.set_material(0,mat)
    return a


def design():
    steel = material('Graphite',(.026,.046,.070),.54,.29)
    dark = material('Basalt',(.008,.012,.024),.2,.48)
    floor = material('Alloy',(.039,.067,.101),.59,.255)
    bright = material('Silver',(.222,.273,.38),.73,.19)
    cyan = material('Cyan',(.009,.38,.57),.08,.24,(.1,22,44))
    red = material('Coral',(.5,.04,.024),.08,.24,(48,1.72,.85))
    haze = material('Shadow',(.022,.053,.078),.12,.54,(.025,.075,.142))

    # Raised performance deck. Separate surfaces keep the cut light strips flush.
    shape('Floor','Cube',xyz(0,0,-43),(2000,2000,40),dark)
    for name,radius,h,top,mat in (
        ('Base',209,20,-3.5,steel),('Chamfer',208,1.1,-2.4,bright),
        ('Deck',207,1,-1.4,steel),('Rim',203,0.5,-.9,cyan),
        ('Grate',202,.4,-.5,dark),('Inlay',174,.2,-.3,bright),
        ('Inset',171,.16,-.14,steel),('Pad',167,.13,-.01,floor)):
        shape(name,'Cylinder',xyz(0,0,top-h/2),(radius*2,radius*2,h),mat)
    # Framed blast door with a dark center so no strip competes with the silhouette.
    shape('Backdrop','Cube',xyz(0,505,160),(28,1700,780),dark)
    shape('Gate','Cube',xyz(0,481,200),(16,318,510),haze)
    shape('Ceiling','Cube',xyz(0,0,451),(1400,1200,18),steel)
    for sign, key, lit in [(-1,'Left',cyan),(1,'Right',red)]:
        for label_,x,y,z,dx,dy,dz,mat in [
            ('Channel',146,468,146,23,28,386,steel),
            ('Light',135,454,152,4.1,4,337,lit),
            ('Bar',157,460,152,2,7,343,bright),
            ('Vent',244,442,189,142,46,475,steel),
            ('Stripe',230,414,189,2,4,399,lit)]:
            shape(key+label_,'Cube',xyz(sign*x,y,z),(dy,dx,dz),mat)
        for j in range(5):
            x = sign*(174+36*j)
            shape(key+'Rib'+str(j),'Cube',xyz(x,402,173),(30,19,438),dark)
        for j in range(3):
            x,dep = 191+23*j, 301-123*j
            slope = rot(roll=sign*17)
            shape(key+'Support'+str(j),'Cube',xyz(sign*x,dep,148),(46,35,386),steel,slope)
            shape(key+'Rake'+str(j),'Cube',xyz(sign*x,dep-24,148),(3.2,5,326),lit,slope)
        for j in range(7):
            shape(key+'VentBar'+str(j),'Cube',xyz(sign*100,459,18+5*j),
                  (2,36-j*2,1.1),bright)


def light(name, rgb, intensity, source, target, width, height, shadow):
    point, focus = xyz(*source),xyz(*target)
    aim = u.MathLibrary.find_look_at_rotation(point,focus)
    a = named(name)
    if not a:
        a = label(E.spawn_actor_from_class(u.RectLight,point,aim),name,'Lights')
    lc = a.get_component_by_class(u.RectLightComponent)
    a.modify()
    lc.modify()
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    a.set_actor_location_and_rotation(point,aim,False,False)
    lc.set_source_width(width)
    lc.set_source_height(height)
    lc.set_attenuation_radius(800)
    lc.set_intensity_units(u.LightUnits.LUMENS)
    lc.set_light_color(C(*rgb,1),False)
    lc.set_intensity(intensity)
    lc.set_cast_shadows(shadow)


def view():
    loc = xyz(0,-450,101)
    return dict(location=dict(x=loc.x,y=loc.y,z=loc.z),rotation=dict(pitch=-2.5,yaw=YAW,roll=0),fOV=46.0)


def setup():
    light('Softbox',(1,.91,.82),3230,(-150,-205,275),(0,0,105),164,128,True)
    light('Fill',(.50,.72,1),1040,(156,-222,130),(0,0,84),118,209,False)
    light('EdgeCyan',(.024,.64,1),4200,(-164,122,159),(0,0,90),46,214,True)
    light('EdgeRed',(1,.046,.024),3510,(153,107,188),(0,0,110),46,224,True)
    light('Crown',(.65,.84,1),1100,(0,31,266),(0,0,85),88,105,True)
    light('LeftBay',(.008,.59,1),625,(-140,335,115),(-193,461,77),53,255,False)
    light('RightBay',(1,.068,.040),480,(151,335,115),(190,461,77),53,255,False)
    settings = view()
    pos,aim = V(**settings['location']),rot(**settings['rotation'])
    camera = named('Review Camera')
    if not camera:
        camera = label(E.spawn_actor_from_class(u.CameraActor,pos,aim),'Review Camera','Rig')
    camera.modify()
    camera.set_actor_location_and_rotation(pos,aim,False,False)
    camera.set_editor_property('auto_activate_for_player',u.AutoReceiveInput.PLAYER0)
    cc = camera.get_component_by_class(u.CameraComponent)
    cc.modify()
    cc.set_field_of_view(settings['fOV'])
    cc.set_constraint_aspect_ratio(True)
    pp = cc.get_editor_property('post_process_settings')
    for prop,val in [('auto_exposure_min_brightness',6.65),('auto_exposure_max_brightness',6.65),
                     ('auto_exposure_bias',0),('motion_blur_amount',.10),
                     ('vignette_intensity',.39), ('bloom_intensity',.25)]:
        pp.set_editor_property('override_'+prop,True)
        pp.set_editor_property(prop,val)
    cc.set_editor_property('post_process_settings',pp)
    grade = named('Fixed Exposure')
    if not grade:
        grade = label(E.spawn_actor_from_class(u.PostProcessVolume,xyz(0,0,-400)),'Fixed Exposure','Rig')
    grade.modify()
    grade.set_editor_property('unbound',True)
    grade.set_editor_property('settings',pp)
    if not named('Observer'):
        label(E.spawn_actor_from_class(u.PlayerStart,xyz(-30,-628,134),aim),'Observer','Rig')
    U.set_level_viewport_camera_info(xyz(0,-203,92),aim)
    E.set_selected_level_actors([])


def stage():
    check()
    design()
    setup()
    save()
    return inspect()


MESH = ROOT + '/Robot/robot/SkeletalMeshes/NeonGuard'
MOTION = ROOT + '/Motion/robot/SkeletalMeshes/NeonGuardV2_Anim'


def animation():
    return u.load_asset(MOTION if S.does_asset_exist(MOTION) else MESH + '_Anim')


def inspect():
    check()
    mesh, anim = u.load_asset(MESH),animation()
    actor=named('Neon Guard')
    sm=actor.get_component_by_class(u.SkeletalMeshComponent) if actor else None
    return dict(count=len(E.get_all_level_actors()),bounds=mesh.get_bounds() if mesh else None,
                sockets={k:sm.get_socket_location(k) for k in ('head','pelvis','hand_r','foot_r')} if sm else {},
                scale=actor.get_actor_scale3d() if actor else None,
                seconds=anim.get_play_length() if anim else None,
                materials=[x.material_interface.get_name() for x in mesh.materials] if mesh else [])


def place():
    check()
    mesh, anim = u.load_asset(MESH),animation()
    assert mesh and anim and anim.get_editor_property('skeleton')==mesh.get_editor_property('skeleton')
    actor = named('Neon Guard')
    if not actor:
        actor = label(E.spawn_actor_from_object(mesh,V(0,0,0)),'Neon Guard','Rig')
    sm = actor.get_component_by_class(u.SkeletalMeshComponent)
    actor.modify()
    sm.modify()
    # The GLB has a scaled armature root. Keep shadows in view for the extended punch and kick.
    if mesh.get_bounds().sphere_radius < 5:
        mesh.modify()
        mesh.set_editor_property('negative_bounds_extension',V(100,55,8))
        mesh.set_editor_property('positive_bounds_extension',V(100,190,182))
    actor.set_actor_rotation(rot(0),False)
    sm.override_animation_data(anim,True,True,0.0,1.0)
    sm.set_position(3.0,False)
    E.set_selected_level_actors([])
    save()
    return inspect()


def adjust():
    check()
    design()
    setup()
    return place()


def playback():
    w=U.get_game_world()
    assert w and 'NeonGuard' in w.get_path_name()
    pc=u.GameplayStatics.get_player_controller(w,0)
    actors=u.GameplayStatics.get_all_actors_of_class(w,u.SkeletalMeshActor)
    assert len(actors)==1
    comp=actors[0].get_component_by_class(u.SkeletalMeshComponent)
    return dict(camera=pc.get_view_target().get_name(),level=w.get_path_name(),
                clip=comp.get_editor_property('animation_data').anim_to_play.get_path_name(),
                time=comp.get_position(),playing=comp.is_playing(),
                pelvis=comp.get_socket_location('pelvis'),
                fist=comp.get_socket_location('hand_r'))
