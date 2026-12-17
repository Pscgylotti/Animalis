"""Pose features, shot boundaries and measurements. Run inside Blender (its bundled NumPy)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import math
from solver import V,Z,X,FWD,SCALE,SUPPORT,ID,SIDES,camera_pose
from vmd import FPS

NAMES=['pelvis','spine','neck','head','crown',
       'upper.L','lower.L','palm.L','tip.L','upper.R','lower.R','palm.R','tip.R',
       'thigh.L','shin.L','boot.L','toe.L','thigh.R','shin.R','boot.R','toe.R','nose']
PARENTS=[-1,0,1,2,3,2,5,6,7,2,9,10,11,0,13,14,15,0,17,18,19,3]
# Integer sample layout for studio.html and third-party clients.
TRACKS=['left_mm','right_mm','left_on','right_on','speed_cms','spread_mm','turn_deg_s','blink','mouth','yaw','left_high','right_high']
def dump(p,data,pretty=True):
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2 if pretty else None,allow_nan=False),encoding='utf8')

def runs(mask,nmin=1):
    edges=np.flatnonzero(np.diff(np.r_[0,np.asarray(mask,dtype=np.int8),0])).reshape(-1,2)
    return [(int(i),int(j)) for i,j in edges if j-i>=nmin]

def diff(a):
    return np.gradient(a,axis=0)*FPS if len(a)>1 else np.zeros_like(a)

def peaks(mask,val,least=2,spacing=10):
    result=[]
    for a,b in runs(mask,least):
        m=a+int(np.argmax(val[a:b]))
        if result and a-result[-1][1]<spacing:
            c,_,p=result[-1]
            result[-1]=(c,b,p if val[p]>val[m] else m)
        else:result.append((a,b,m))
    return result

def nodes(p):
    extra={'crown':p.p['head']+p.g['head']@Z*3.47,'nose':p.p['head']+p.g['head']@V((0,-1.32,1.09))}
    for _,s,_ in SIDES:
        extra['toe.'+s]=p.endpoint('boot.'+s)
        extra['tip.'+s]=p.endpoint('middle3.'+s)
    return [extra[n] if n in extra else p.p[n] for n in NAMES]

def quantiles(a):
    return dict(zip(('median','p95','max'),np.round(np.quantile(a,[.5,.95,1.]),4).tolist())) if len(a) else None

def finger_flex(p):
    """Five curl descriptors per hand, from palm-local reference to distal phalanx."""
    result=[]
    for side in ('L','R'):
        palm=p.g['palm.'+side]
        for digit in ['thumb','index','middle','ring','little']:
            n=digit+('2' if digit=='thumb' else '3')+'.'+side
            v=p.r.vec[n].normalized()
            dot=(p.g[n]@v).dot(palm@v)
            result.append(round(100*math.acos(max(-1.,min(1.,dot)))/math.pi))
    return result

def index_spans(f,cutframes,p,speed,air,spread,lift,turn,wink,smile,baseline):
    n=len(f)
    signals=[
        ('air','双脚离地',air>.047,air,3),
        ('clasp','双手靠拢',spread<.131,-spread,4),
        ('open','展开双臂',spread>.825,spread,4),
        ('reach','双手上举',np.min(lift,axis=1)>.08,np.min(lift,axis=1),3),
        ('one','单手上举',(np.max(lift,axis=1)>.16)&(np.min(lift,axis=1)<-.08),np.max(lift,axis=1),4),
        ('turn','快速转身',abs(turn)>185,abs(turn),3),
        ('wink','眨单眼',wink>.52,wink,1),
        ('closed','闭眼',smile>.8,smile,3),
        ('low','降低重心',np.mean(p[:,[13,17],2],axis=1)<baseline,-p[:,13,2],3)]
    events=[]
    for key,label,mask,score,min_f in signals:
        for a,b,peak in peaks(mask,score,min_f):
            events.append(dict(type=key,label=label,first=a+1,last=b,peak=peak+1,
                               source=round(float(f[peak]),4),time=round(peak/FPS,4)))
    events.sort(key=lambda e:e['peak'])
    first=[0]+[int(np.searchsorted(f,s)) for s in cutframes if f[0]<s<=f[-1]]
    first=sorted(set(first))
    shots=[]
    for i,(a,b) in enumerate(zip(first,first[1:]+[n]),1):
        if b<=a:continue
        picks=[e['peak']-1 for e in events if a<=e['peak']-1<b and e['type'] not in ('closed','low')]
        k=min(picks,key=lambda x:abs(x-(a+b)*.5)) if picks else (a+b-1)//2
        shots.append(dict(id=i,first=a+1,last=b,peak=k+1,source=round(float(f[k]),4),time=round(k/FPS,4),
                       mean_joint_speed_m_s=round(float(speed[a:b].mean()),4),
                       tags=list(dict.fromkeys(e['label'] for e in events if a<=e['peak']-1<b))))
    taglist={k:t for k,t,*_ in signals}
    return events,shots,taglist

def attachment_tracks(out,record,arm,scene):
    """Export probes at both ends of each joint, plus a local X offset for twist checks."""
    labels=[k for part in record['attachments'] for k in part['bones']]
    if not labels:return []
    bones=[arm.data.bones[k] for k in labels]
    rest=np.asarray([[b.head_local,b.tail_local,b.head_local+b.matrix_local.to_quaternion()@X*.05]
                     for b in bones],dtype='f')
    samples=[]
    for f in range(1,scene.frame_end+1):
        scene.frame_set(f)
        samples.append([[pb.head.copy(),pb.tail.copy(),pb.head+pb.matrix.to_quaternion()@X*.05]
                        for pb in (arm.pose.bones[k] for k in labels)])
    samples=np.asarray(samples,dtype='f')
    if not np.isfinite(samples).all():raise ValueError("Nonfinite attachment pose")
    np.savez_compressed(out/'attachments.npz',bones=labels,parents=[b.parent.name for b in bones],
                        rest_m=rest,probes_m=samples)
    parts=[]
    start=0
    for part in record['attachments']:
        count=len(part['bones'])
        points=samples[:,start:start+count,:2,:]
        parts.append(dict(id=part['id'],type=part['type'],bones=part['bones'],
                          endpoints_mm=np.rint(points*1000).astype(int).reshape(len(samples),-1).tolist()))
        start+=count
    scene.frame_set(1)
    return parts

def report(out,m,c,rig,frames,poses,cam,has_audio,cutframes,rate,scene,record,arm,camera_rig):
    n=len(poses)
    f=np.array(frames)
    # Metric space from the same FK transforms used to bake. A separate reopen
    # validator compares these positions to Blender's evaluated action.
    p=np.asarray([nodes(x) for x in poses],dtype='f')*SCALE
    heading=np.array([x.g['pelvis']@FWD for x in poses])
    yaw=np.unwrap(np.arctan2(heading[:,0],-heading[:,1]))
    turn=diff(yaw)*180/math.pi
    speed=np.mean(np.linalg.norm(diff(p[:,[3,6,7,10,11,14,15,18,19]]),axis=2),axis=1)
    # Lowest of 192 points per boot, before outline. A height threshold detects
    # contact candidates only. Horizontal travel is evaluated separately.
    data={}
    for s in ('L','R'):
        k='boot.'+s
        height=np.array([(a.p[k].z+min(map((a.g[k].inverted()@Z).dot,SUPPORT)))*SCALE for a in poses])
        data[s+'z']=height
        ankle=p[:,15 if s=='L' else 19,:]
        speed_xy=np.linalg.norm(diff(ankle[:,:2]),axis=1)
        data[s+'on']=height<.012
        data[s+'slide']=speed_xy
        data[s+'ground']=data[s+'on'] & (speed_xy<.14)
    wrists=(p[:,[7,11],:]+p[:,[8,12],:])*.5
    spread=np.linalg.norm(wrists[:,0]-wrists[:,1],axis=1)
    lift=wrists[:,:,2]-p[:,3:4,2]
    air=np.minimum(data['Lz'],data['Rz'])
    smile=np.asarray([x.debug['blink'] for x in poses])
    mouth=np.asarray([x.debug['voice'] for x in poses])
    wink=np.array([max(m.morph('ウィンク',i),m.morph('ウィンク右',i)) for i in f])
    events,shots,taglist=index_spans(f,cutframes,p,speed,air,spread,lift,turn,wink,smile,.78+rig.dz*SCALE)
    bones=list(rig.head)
    mapping=list(rig.maps.values())+['両目']
    mapping+=[jp+b for _,s,jp in SIDES for b in ('足IK','足IK親','つま先IK','腕捩','手捩')]
    unsupported=[b for b,t in m.bones.items() if b not in mapping and any(any(abs(v)>1e-5 for v in k[:6]) for k in t.vals)]
    # Curves are in Blender axes, meters. Local quats are deltas in the armature
    # object's axes BEFORE rest-space basis conversion (WXYZ).
    q=np.asarray([[x.q[b] for b in bones] for x in poses],dtype='f')
    t=np.asarray([[x.loc.get(b,(0,0,0)) for b in bones] for x in poses],dtype='f')*SCALE
    sc=np.asarray([[x.sc.get(b,(1,1,1)) for b in bones] for x in poses],dtype='f')
    np.savez_compressed(out/'curves.npz',vmd_frame=f,xyz_m=p,landmarks=NAMES,parents=PARENTS,bones=bones,
                    local_delta_wxyz=q,local_offset_m=t,local_scale=sc,yaw_rad=yaw,joint_speed=speed,
                    sole_height_m=np.column_stack((data['Lz'],data['Rz'])),contact=np.column_stack((data['Lon'],data['Ron'])))
    qa={'finite':bool(all(np.isfinite(arr).all() for arr in (p,q,t,sc))),
        'max_quaternion_norm_error':float(abs(np.linalg.norm(q,axis=2)-1).max()),
        'body_chains':len(bones),'active_source_tracks_outside_adapter':unsupported,
        'feet':{},'model_note':'Measurements are sampled FK and sole proxies, not whole-mesh collision tests.'}
    for s in ('L','R'):
        h=data[s+'z'];plant=data[s+'ground']
        vals=data[s+'slide']
        qa['feet'][s]=dict(min_sole_mm=round(float(h.min())*1000,3),
                 penetration_frames=int((h<-.001).sum()),
                 near_ground_frames=int(data[s+'on'].sum()),
                 ankle_speed_m_s_including_pivots=quantiles(vals[data[s+'on']]),
                 planted_intervals=[[a+1,b] for a,b in runs(plant,4)])
    if c and scene.camera==cam:
        uv=[]
        for i,pose in enumerate(poses):
            cen,rot,a=camera_pose(c,f[i]-record['source_offset'],camera_rig)
            eye=pose.p['head']+pose.g['head']@(Z*1.255)
            eye=(arm.matrix_world@(eye*SCALE))/SCALE
            v=rot.inverted()@(eye-cen)
            h=-2*v.z*math.tan(math.radians(.5*a))
            uv.append([.5+v.x/(h*16/9),.5-v.y/h])
        qa['face_center_outside_view']=[[a+1,b] for a,b in runs(np.any((np.array(uv)<0)|(np.array(uv)>1),axis=1))]
    stats=dict(title=scene['reference'],version=1,source_start=frames[0],source_end=frames[-1],
            frames=n,rate=rate,fps=FPS,seconds=round(n/FPS,4),sound_packed=bool(has_audio),
            input=m.summary(),camera=c.summary() if c else None,tag_names=taglist,
            shot_count=len(shots),event_count=len(events),events=events,shots=shots,qa=qa)
    stats['actor']=record
    dump(out/'motion.json',stats)
    dump(out/'skeleton.json',{'metres_per_unit':SCALE,'up':'+Z','forward':'-Y',
        'bones':[dict(name=b,parent=rig.parent[b],head_m=list(rig.head[b]*SCALE),tail_m=list(rig.tail[b]*SCALE),
                       source=rig.maps.get(b)) for b in bones]})
    # Compact integer array for an offline web page. Frame index = Blender frame minus one.
    tracks=np.stack((data['Lz']*1000,data['Rz']*1000,data['Lon'],data['Ron'],speed*100,spread*1000,
                     turn,smile*100,mouth*100,np.degrees(yaw),lift[:,0]*1000,lift[:,1]*1000),axis=1)
    dump(out/'study.json',dict(keys=NAMES,parents=PARENTS,tracks=TRACKS,
          attachments=attachment_tracks(out,record,arm,scene),
          signal=np.rint(tracks).astype(int).tolist(),finger_curl=[finger_flex(x) for x in poses],xyz_mm=np.rint(p*1000).astype(int).reshape(n,-1).tolist()),False)
    print('Analysis:',len(events),'event spans,',len(shots),'shots. Saved motion.json, study.json and curves.npz.',flush=True)

