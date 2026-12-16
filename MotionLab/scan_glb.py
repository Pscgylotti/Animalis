"""Read an existing rigged .glb as a reference. No dependency on an original VMD.

Each point is the head of a named bone, or [name, dx, dy, dz] with an offset
in the armature's rest axes. Do not use an offset twice for a bone with a
real tip node. GLTF Y-up has already been converted to Blender Z-up here.
"""
import bpy
import argparse
import json
import sys
import math
import numpy as np
from pathlib import Path
from mathutils import Vector as V
sys.path.insert(0,str(Path(__file__).resolve().parent))
from metrics import NAMES,PARENTS,TRACKS,diff,index_spans,dump,FPS
from solver import SCALE,SUPPORT

def imported(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.fps=FPS;scene.render.fps_base=1
    if path.suffix.lower()!='.glb':raise ValueError('Expected a GLB with a skinned armature')
    status=bpy.ops.import_scene.gltf(filepath=str(path.resolve()),bone_heuristic='BLENDER')
    if 'FINISHED' not in status:raise RuntimeError('GLB import failed')
    return scene

def roster(scene):
    return {'fps':FPS,'armatures':[
            {'object':arm.name,'bones':[b.name for b in arm.data.bones],
             'active':arm.animation_data.action.name if arm.animation_data and arm.animation_data.action else None}
             for arm in scene.objects if arm.type=='ARMATURE'],
            'actions':[{'name':a.name,'range':list(a.frame_range)} for a in bpy.data.actions]}

def sample(scene,arm,cfg,frames,sola):
    mapping=cfg['joints']
    def read(item):
        if isinstance(item,str):return (item,None)
        if not isinstance(item,list) or len(item)!=4:raise ValueError('Expected bone name or [name,x,y,z]')
        return (item[0],V(item[1:]))
    links=[read(mapping[k]) for k in NAMES]
    missing=sorted({k for k,_ in links if k not in arm.pose.bones})
    if missing:raise ValueError('Missing bones: '+', '.join(missing)+'; inspect the rig with scan --list and supply --map')
    inv={k:arm.data.bones[k].matrix_local.to_3x3().inverted() for k,_ in links}
    scale=float(cfg.get('scale',1))
    if not .0001<=scale<=10000:raise ValueError('Invalid scale')
    heading=V(cfg['facing']) if cfg.get('facing') else None
    p=np.empty((len(frames),len(links),3),dtype=float)
    yaw=np.empty(len(frames))
    soles=np.empty((len(frames),2))
    support=np.array(SUPPORT)*SCALE if sola else None
    for i,t in enumerate(frames):
        scene.frame_set(int(t))
        mat=arm.matrix_world
        bones=arm.pose.bones
        def transform(k):
            return mat.to_3x3() @ bones[k].matrix.to_3x3() @ inv[k]
        for j,(k,offset) in enumerate(links):
            v=mat@bones[k].head
            if offset is not None:v+=transform(k)@offset
            p[i,j]=v*scale
        if heading is not None:
            forward=transform(links[0][0])@heading
            yaw[i]=math.atan2(forward.x,-forward.y)
        else:
            hips=p[i,13]-p[i,17]
            yaw[i]=math.atan2(hips[1],hips[0])
        if sola:
            for j,b in enumerate((15,19)):
                row=np.array(transform(links[b][0])[2])
                soles[i,j]=p[i,b,2]+(support@row).min()
    if not np.isfinite(p).all():raise ValueError('GLB contains non-finite positions')
    if not sola:
        # Generic estimate only. The floor and boot shape are unknown.
        feet=p[:,[15,16,19,20],2].reshape(-1,2,2)
        h=feet-np.percentile(feet,1,axis=0)
        soles=np.maximum(0,h.min(axis=2))
        p[:,:,2]-=np.percentile(p[:,[16,20],2],1)
    return p,np.unwrap(yaw),soles

def report(out,p,yaw,soles,frames,cfg,sola,path,action):
    n=len(frames);zeros=np.zeros(n)
    turn=np.degrees(diff(yaw))
    speed=np.mean(np.linalg.norm(diff(p[:,[3,6,7,10,11,14,15,18,19]]),axis=2),axis=1)
    wrists=.5*(p[:,[7,11]]+p[:,[8,12]])
    spread=np.linalg.norm(wrists[:,0]-wrists[:,1],axis=1)
    lift=wrists[:,:,2]-p[:,3:4,2]
    air=np.minimum(soles[:,0],soles[:,1])
    base=np.percentile(p[:,[13,17],2].mean(axis=1),70)-.065
    events,shots,tags=index_spans(frames,[],p,speed,air,spread,lift,turn,zeros,zeros,base)
    summary={'version':1,'title':cfg.get('label') or path.stem,'study_only':True,
             'frames':n,'fps':FPS,'source_start':int(frames[0]),'source_end':int(frames[-1]),'rate':1,
             'seconds':round(n/FPS,4),'sound_packed':False,'input':{'source':path.name,'action':action},
             'camera':None,'shot_count':1,'event_count':len(events),'tag_names':tags,'events':events,'shots':shots,
             'qa':{'finite':True,'foot_height':'Sola sole mesh proxy' if sola else 'relative to estimated floor, not a contact measurement',
                'limitations':'Landmark analysis only. No face curves, finger-curl tracks, imported camera cuts or audio.'}}
    tracks=np.stack([soles[:,0]*1000,soles[:,1]*1000,soles[:,0]<.012,soles[:,1]<.012,
           speed*100,spread*1000,turn,zeros,zeros,np.degrees(yaw),lift[:,0]*1000,lift[:,1]*1000],axis=1)
    dump(out/'motion.json',summary)
    dump(out/'study.json',dict(keys=NAMES,parents=PARENTS,tracks=TRACKS,signal=np.rint(tracks).astype(int).tolist(),
         xyz_mm=np.rint(p*1000).astype(int).reshape(n,-1).tolist()),False)
    np.savez_compressed(out/'landmarks.npz',frame=frames,xyz_m=p,landmarks=NAMES,parents=PARENTS,
                 yaw_rad=yaw,joint_speed=speed,sole_height_m=soles,contact=soles<.012)
    return {'mode':'GLB landmark study','file':path.name,'action':action,'frames':n,'events':len(events),'report':str(out)}

def main(a):
    scene=imported(a.file)
    if a.list:return roster(scene)
    cfg=json.loads(a.map.read_text(encoding='utf-8-sig'))
    arms=[o for o in scene.objects if o.type=='ARMATURE' and (not a.armature or a.armature==o.name)]
    if len(arms)!=1:raise ValueError('Choose one imported rig with --armature; see scan --list')
    arm=arms[0];ad=arm.animation_data_create()
    if a.action:
        act=bpy.data.actions.get(a.action)
        if not act:raise ValueError('Unknown action. First use scan --list')
        ad.use_nla=False;ad.action=act
        if hasattr(act,'slots') and len(act.slots)==1:ad.action_slot=act.slots[0]
    if not ad.action:raise ValueError('No active animated action. See scan --list')
    lo,hi=a.range or [round(f) for f in ad.action.frame_range]
    if not 0<=hi-lo<=36000:raise ValueError('Invalid or excessive frame interval')
    frames=np.arange(lo,hi+1)
    sola=a.map.resolve()==(Path(__file__).parent/'example'/'sola-map.json').resolve()
    p,yaw,soles=sample(scene,arm,cfg,frames,sola)
    a.out.mkdir(parents=True,exist_ok=True)
    return report(a.out,p,yaw,soles,frames,cfg,sola,a.file,ad.action.name)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('file',type=Path);parser.add_argument('result',type=Path)
    parser.add_argument('--map',type=Path)
    parser.add_argument('--list',action='store_true')
    parser.add_argument('--out',type=Path);parser.add_argument('--armature');parser.add_argument('--action')
    parser.add_argument('--range',type=int,nargs=2)
    a=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    dump(a.result,main(a))
