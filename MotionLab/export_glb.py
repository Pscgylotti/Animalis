"""Export an optional portable dance asset. Blender-specific ink, stage, camera and music stay in the .blend."""
from pathlib import Path
import sys,bpy,json,struct
import argparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_compat as compat
parser=argparse.ArgumentParser()
parser.add_argument('output',type=Path)
parser.add_argument('--actor')
parser.add_argument('--rest',action='store_true')
options=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
out=options.output.resolve()
if out.exists():raise FileExistsError(out)
if out.suffix.lower()!='.glb':raise ValueError('Expected .glb')
out.parent.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
arms=[o for o in s.objects if o.type=='ARMATURE' and ('actor_id' in o or o.name=='Sola | motion')]
for arm in arms:
    if 'actor_id' not in arm:arm['actor_id']='Sola'
    if 'model' not in arm:arm['model']='sola'
if options.actor:
    arms=[o for o in arms if o['actor_id'].casefold()==options.actor.casefold()]
if options.rest and len(arms)!=1:raise ValueError('Use --actor ID to export a single model')
if options.actor or options.rest:
    for arm in arms:
        arm.location=(0,0,0)
        arm.rotation_euler=(0,0,0)
if not arms:raise ValueError("No matching MotionLab actor")
s['motionlab_actors']=[a['actor_id'] for a in arms]
s['motionlab_solo']=bool(options.actor)
s.frame_set(s.frame_start)
# Changes are in memory only. Remove the set to avoid evaluating it 2,862 times.
for o in list(s.objects):
    if o not in arms and o.parent not in arms:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.object.select_all(action='DESELECT')
for arm in arms:arm.select_set(True)
bpy.context.view_layer.objects.active=arms[0]
if options.rest:
    arm=arms[0]
    arm.animation_data_clear()
    arm.data.pose_position='REST'
    for mesh in list(arm.children):
        if 'attachment' in mesh:bpy.data.objects.remove(mesh,do_unlink=True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for bone in list(arm.data.edit_bones):
            if bone.name.startswith('ATT.'):arm.data.edit_bones.remove(bone)
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    for key in ('source_start','source_rate','reference','motion_credit'):
        if key in s:del s[key]
    s.name=arm['actor_id']+' | rest'
    s.frame_set(1)
mats=set()
for o in [child for arm in arms for child in arm.children]:
    if o.type!='MESH':continue
    o.select_set(True)
    for mod in list(o.modifiers):
        if mod.type!='ARMATURE':o.modifiers.remove(mod)
        else:mod.use_deform_preserve_volume=False
    mats.update(o.data.materials)
for m in mats:
    if not m:continue
    n=compat.ensure_nodes(m).nodes
    n.clear()
    outnode=n.new('ShaderNodeOutputMaterial')
    shader=n.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Base Color'].default_value=m.diffuse_color
    shader.inputs['Roughness'].default_value=.78
    m.node_tree.links.new(shader.outputs[0],outnode.inputs[0])
    m.use_backface_culling=False
fallback='WAVEFILE / hino / sm13147122 — original choreography sm12016176 — non-commercial only' if 'WAVEFILE' in s.get('reference','') else ''
s['credits']=s.get('motion_credit',fallback)
for arm in arms:
    arm['motion_credit']=s['credits']
    arm['character']=arm['actor_id'] if arm['model']=='glb' else arm['model'].capitalize()+', original model'
    arm['solo_export']=bool(options.actor)
props=bpy.ops.export_scene.gltf.get_rna_type().properties
modes=props['export_animation_mode'].enum_items.keys()
args=dict(filepath=str(out),export_format='GLB',use_selection=True,export_yup=True,export_cameras=False,
          export_lights=False,export_apply=False,export_skins=True,export_extras=True,
          export_animations=not options.rest,export_rest_position_armature=True,export_optimize_animation_size=True,export_frame_range=True,
          export_frame_step=1,export_force_sampling=True,
          export_animation_mode='ACTIVE_ACTIONS' if 'ACTIVE_ACTIONS' in modes else 'ACTIONS')
status=bpy.ops.export_scene.gltf(**{k:v for k,v in args.items() if k in props})
if not out.exists() or 'FINISHED' not in status:raise RuntimeError(status)
with out.open('rb') as file:
    magic,version,total,k,typ=struct.unpack('<4sIIII',file.read(20))
    doc=json.loads(file.read(k))
assert magic==b'glTF' and bool(doc.get('animations'))!=options.rest and doc.get('skins') and total==out.stat().st_size
print(json.dumps({'meshes':len(doc['meshes']),'joints':[len(skin['joints']) for skin in doc['skins']],
                  'actions':len(doc.get('animations',[])),'channels':sum(len(a['channels']) for a in doc.get('animations',[])),'size':total}))

# glTF skins follow the joints' world matrices. Promote the mesh nodes to scene
# roots while keeping each armature's placement on its skeleton.
raw=out.read_bytes()
bin_part=bytearray(raw[20+k:])
for scn in doc['scenes']:
    for root_idx in list(scn['nodes']):
        root=doc['nodes'][root_idx]
        for idx in list(root.get('children',[])):
            if 'skin' in doc['nodes'][idx] and 'mesh' in doc['nodes'][idx]:
                scn['nodes'].append(idx)
                root['children'].remove(idx)
# Blender frame 1 is source t=0. Shift every shared time accessor once.
done=set()
for idx,an in enumerate(doc.get('animations',[])):
    an['name']=s.get('reference','Sola')+(' '+str(idx) if idx else '')
    for sampler in an['samplers']:
        i=sampler['input']
        if i in done:continue
        done.add(i)
        t=doc['accessors'][i];view=doc['bufferViews'][t['bufferView']]
        assert t['type']=='SCALAR' and t['componentType']==5126
        ofs=view.get('byteOffset',0)+t.get('byteOffset',0)+8
        if abs(t['min'][0]-1/30)<1e-5:
            times=[]
            for j in range(t['count']):
                addr=ofs+j*view.get('byteStride',4)
                val=max(0.,round(30*struct.unpack_from('<f',bin_part,addr)[0]-1)/30.)
                struct.pack_into('<f',bin_part,addr,val)
                times.append(struct.unpack_from('<f',bin_part,addr)[0])
            t['min']=[min(times)];t['max']=[max(times)]
js=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode('utf8')
js+=b' '*((-len(js))%4)
out.write_bytes(struct.pack('<4sIIII',magic,version,20+len(js)+len(bin_part),len(js),typ)+js+bin_part)

