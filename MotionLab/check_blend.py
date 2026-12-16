"""Verify the saved file with a fresh headless process. Does not execute embedded text."""
import bpy,sys,argparse,json
from pathlib import Path
import numpy as np
from mathutils import Vector as V

def run(a):
    scene=bpy.context.scene
    ref=np.load(a.report/'curves.npz',allow_pickle=False)
    meta=json.loads((a.report/'motion.json').read_text(encoding='utf8'))
    keys=list(ref['landmarks'])
    rig=bpy.data.objects['Sola | motion']
    n=len(ref['xyz_m'])
    if (scene.frame_start,scene.frame_end)!=(1,n) or scene.render.fps!=30:raise RuntimeError('Wrong frame range or fps')
    if meta['sound_packed']:
        strip=next(x for x in scene.sequence_editor.strips if x.type=='SOUND')
        if not strip.sound.packed_file or strip.sound.packed_file.size<1:raise RuntimeError('Unpacked sound')
    targets=[k for k in keys if k in rig.pose.bones]
    indices=[keys.index(k) for k in targets]
    frames=sorted(set(range(1,n+1,a.every))|{n})
    errors=[]; distances=[];low=[1e5,1e5]
    shoes=[next(o for o in scene.objects if 'High tops '+s in o.name) for s in ('L','R')]
    rest=[np.array([(*v.co,1) for v in o.data.vertices],dtype='f') for o in shoes]
    bm=['boot.L','boot.R']
    inv=[rig.data.bones[b].matrix_local.inverted() for b in bm]
    for f in frames:
        scene.frame_set(f)
        p=rig.pose.bones
        actual=np.asarray([p[k].head for k in targets])
        err=np.linalg.norm(actual-ref['xyz_m'][f-1,indices],axis=1).max()
        errors.append(float(err))
        for side in range(2):
            row=np.array((p[bm[side]].matrix@inv[side])[2],dtype='f')
            low[side]=min(low[side],float((rest[side]@row).min()))
        distances.append(scene.camera.location.copy())
        if f%500==0:print('Evaluated',f,flush=True)
    var=np.linalg.norm(np.ptp(np.asarray(distances),axis=0))
    res={'file':Path(bpy.data.filepath).name,'blender':bpy.app.version_string,'evaluated':len(frames),
         'bones':len(rig.data.bones),'checked_joints':len(indices),'joint_max_error_mm':max(errors)*1000,
         'joint_worst_frame':frames[int(np.argmax(errors))],'minimum_shoe_mesh_z_mm':[round(x*1000,4)for x in low],
         'camera_bounds_diagonal_m':float(var),'audio_bytes':strip.sound.packed_file.size if meta['sound_packed'] else 0,
         'markers':len(scene.timeline_markers)}
    # Nonzero minimum is expected: an outer ink shell surrounds the shoe.
    res['ok']=bool(np.isfinite(errors).all() and max(errors)<.0001 and min(low)>-.001 and meta['qa']['finite'])
    print(json.dumps(res,indent=2))
    (a.report/'reopen.json').write_text(json.dumps(res,indent=2),encoding='utf8')
    if not res['ok']:raise RuntimeError('Stale bake or joint/ground check failed')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('report',type=Path)
    p.add_argument('--every',type=int,default=1)
    run(p.parse_args(sys.argv[sys.argv.index('--')+1:]))

