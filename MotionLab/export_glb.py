"""Export an optional portable dance asset. Blender-specific ink, stage, camera and music stay in the .blend."""
from pathlib import Path
import sys,bpy,json,struct
out=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if out.exists():raise FileExistsError(out)
if out.suffix.lower()!='.glb':raise ValueError('Expected .glb')
out.parent.mkdir(parents=True,exist_ok=True)
s=bpy.context.scene
arm=bpy.data.objects['Sola | motion']
s.frame_set(s.frame_start)
# Changes are in memory only. Remove the set to avoid evaluating it 2,862 times.
for o in list(s.objects):
    if o!=arm and o.parent!=arm:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True)
bpy.context.view_layer.objects.active=arm
mats=set()
for o in arm.children:
    if o.type!='MESH':continue
    o.select_set(True)
    for mod in list(o.modifiers):
        if mod.type!='ARMATURE':o.modifiers.remove(mod)
        else:mod.use_deform_preserve_volume=False
    mats.update(o.data.materials)
for m in mats:
    if not m:continue
    n=m.node_tree.nodes
    n.clear()
    outnode=n.new('ShaderNodeOutputMaterial')
    shader=n.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Base Color'].default_value=m.diffuse_color
    shader.inputs['Roughness'].default_value=.78
    m.node_tree.links.new(shader.outputs[0],outnode.inputs[0])
    m.use_backface_culling=False
fallback='WAVEFILE / hino / sm13147122 — original choreography sm12016176 — non-commercial only' if 'WAVEFILE' in s.get('reference','') else ''
s['credits']=s.get('motion_credit',fallback)
arm['motion_credit']=s['credits']
arm['character']='Sola, original model'
props=bpy.ops.export_scene.gltf.get_rna_type().properties
modes=props['export_animation_mode'].enum_items.keys()
args=dict(filepath=str(out),export_format='GLB',use_selection=True,export_yup=True,export_cameras=False,
          export_lights=False,export_apply=False,export_skins=True,export_extras=True,
          export_animations=True,export_optimize_animation_size=True,export_frame_range=True,
          export_frame_step=1,export_force_sampling=True,
          export_animation_mode='ACTIVE_ACTIONS' if 'ACTIVE_ACTIONS' in modes else 'ACTIONS')
status=bpy.ops.export_scene.gltf(**{k:v for k,v in args.items() if k in props})
if not out.exists() or 'FINISHED' not in status:raise RuntimeError(status)
with out.open('rb') as file:
    magic,version,total,k,typ=struct.unpack('<4sIIII',file.read(20))
    doc=json.loads(file.read(k))
assert magic==b'glTF' and doc.get('animations') and doc.get('skins') and total==out.stat().st_size
print(json.dumps({'meshes':len(doc['meshes']),'joints':len(doc['skins'][0]['joints']),
                  'actions':len(doc['animations']),'channels':len(doc['animations'][0]['channels']),'size':total}))

# Blender 4.4 exports skinned meshes as children of the identity armature. Flatten
# this one identity transform for clients that expect root-level skinned nodes.
raw=out.read_bytes()
bin_part=bytearray(raw[20+k:])
for scn in doc['scenes']:
    for root_idx in list(scn['nodes']):
        root=doc['nodes'][root_idx]
        if any(what in root for what in ('matrix','translation','rotation','scale')):continue
        for idx in list(root.get('children',[])):
            if 'skin' in doc['nodes'][idx] and 'mesh' in doc['nodes'][idx]:
                scn['nodes'].append(idx)
                root['children'].remove(idx)
# Blender frame 1 is source t=0. Shift every shared time accessor once.
done=set()
for idx,an in enumerate(doc['animations']):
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

