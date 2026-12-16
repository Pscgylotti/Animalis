"""Import MotionLab GLB into a blank scene, then check the source landmarks."""
import sys
import json
import argparse
from pathlib import Path
import bpy
import numpy as np

def check(path,report,every):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=30;scene.render.fps_base=1.0
    status=bpy.ops.import_scene.gltf(filepath=str(path.resolve()),bone_heuristic='BLENDER')
    if 'FINISHED' not in status:raise RuntimeError('glTF import failed')
    arm=next(o for o in scene.objects if o.type=='ARMATURE')
    data=np.load(report/'curves.npz',allow_pickle=False)
    target=data['xyz_m'];n=len(target)
    names=[(i,str(k)) for i,k in enumerate(data['landmarks']) if k in arm.pose.bones]
    if len(names)!=16:raise ValueError('Landmark set mismatch')
    frames=sorted(set(range(0,n,every))|{n-1})
    errors=[]
    for f in frames:
        scene.frame_set(f)
        positions=np.array([arm.matrix_world@arm.pose.bones[name].head for i,name in names])
        errors.append(np.linalg.norm(positions-target[f,[i for i,name in names]],axis=1)*1000)
    errors=np.array(errors)
    fi,ji=np.unravel_index(np.argmax(errors),errors.shape)
    bounds=list(arm.animation_data.action.frame_range)
    passed=bool(np.isfinite(errors).all() and float(errors.max())<.1 and len(arm.data.bones)==len(data['bones'])
                and abs(bounds[0])<.01 and abs(bounds[1]-(n-1))<.01)
    obj=dict(file=path.name,blender=bpy.app.version_string,evaluated=len(frames),start_end_zero_based=bounds,
             checked_joints=len(names),joint_checks=int(errors.size),bones=len(arm.data.bones),
             joint_max_error_mm=float(errors.max()),joint_median_error_mm=float(np.median(errors)),
             worst_blender_source_frame=frames[fi]+1,worst_bone=names[ji][1],ok=passed)
    text=json.dumps(obj,indent=2,ensure_ascii=False)
    print(text)
    (report/'glb-reimport.json').write_text(text,encoding='utf-8')
    if not passed:raise RuntimeError('glTF pose alignment or time bounds mismatch')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('path',type=Path);p.add_argument('report',type=Path)
    p.add_argument('--every',type=int,default=1)
    d=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    check(d.path,d.report,d.every)
