"""One attachment for both MotionLab biped models. Blender 4.4.
The attachment receives a host armature with an existing Action.
It reads the animated parent; it never edits the host movement channels.
"""
from math import sin,cos,atan2,pi,tanh
from mounts import add_bones, host_transforms
import numpy as np
from mathutils import Vector as V, Quaternion as Q
from art import Geo,blend,PAL
from solver import SCALE,X,Z
from bake import multichannel

def install(scene,arm,col,cfg):
    name=cfg.get('id','Tail')
    parent=cfg.get('parent','pelvis')
    n=int(cfg.get('segments',8))
    length=float(cfg.get('length_m',.84))
    width=float(cfg.get('radius_m',.13))
    side=1 if cfg.get('side',1)>=0 else -1
    gain=float(cfg.get('follow',1.))
    offset=V(cfg.get('offset_m',[0,.06,.04]))
    style=cfg.get('pattern','fox')
    if not 4<=n<=16 or not .12<=length<=1.4 or not .008<=width<=.28:raise ValueError('Invalid tail dimensions')
    if style not in ('fox','rings'):raise ValueError(style)
    labels=['ATT.'+name+'.%02d'%(j+1) for j in range(n)]
    anchor=arm.data.bones[parent].tail_local.copy()+offset
    history=[]
    for xform in host_transforms(scene,arm,parent):
        heading=xform.to_quaternion() @ V((0,-1,0))
        history.append((atan2(heading.x,-heading.y),(xform @ anchor).z))
    add_bones(arm,name,[
        (key,labels[j-1] if j else parent,anchor+V((0,length*j/n,0)),
         anchor+V((0,length*(j+1)/n,0)),j>0)
        for j,key in enumerate(labels)])
    PAL.update({
      'fluff':('ff7750','dd3458'),'warm':('ffad55','ee5641'),'cuff':('aa3250','67254d'),
      'vanilla':('fff6d6','ffcf94'),'russet':('b94c35','692543'),'spice':('fa8c46','bf4140'),
      'coco':('53283c','2f1b36'),'apricot':('ffbc64','ed6837')})
    count=n*9
    sections=[]
    for i in range(count+1):
        u=i/count
        if style=='fox':r=.20*(1-u)+.93*sin(pi*u**1.43)**.70
        else:r=.29*(1-u)+.87*sin(pi*u**1.24)**.52
        sections.append((*((anchor+V((0,length*u,0)))/SCALE),max(.004,r*width/SCALE)))
    def weights(i,j):
        t=max(0,min(n-1,i/count*n-.5));k=min(n-2,int(t))
        return blend(labels[k],labels[k+1],t-k)
    def stripe(i,j):
        t=(i+.5)/count
        if style=='fox':
            if t<.12:return 'cuff'
            if t<.27:return 'fluff'
            if t>.732+.044*cos(j*pi*.5):return 'vanilla'
            return 'warm' if t>.61 else 'fluff'
        if t<.11 or t>.84:return 'coco'
        return 'spice' if int((t-.11)/.105)%2==0 else 'russet'
    g=Geo()
    g.tube(sections,stripe,weights,n=32,axis=(1,0,0))
    mesh=g.build(arm.name.split(' |')[0]+' • '+name+' / '+style,col,arm,.023)
    mesh['attachment']=name;mesh['parent_bone']=parent;mesh['segments']=n
    mesh['anchor_m']=list(anchor);mesh['length_m']=length;mesh['radius_m']=width
    # A damped angular response driven by the hip's yaw and vertical speed.
    # All segments have fixed length. Curvature and lag grow towards the tip.
    fps=scene.render.fps/scene.render.fps_base
    yaw=np.unwrap(np.array([r[0] for r in history]))
    up=np.array([r[1] for r in history])
    turn=np.gradient(yaw)*fps if len(yaw)>1 else np.zeros(1)
    lift=np.gradient(up)*fps if len(up)>1 else np.zeros(1)
    curves={k:[] for k in labels}
    rest=[arm.data.bones[k].matrix_local.to_quaternion() for k in labels]
    angles=np.zeros((n,2));vel=np.zeros_like(angles)
    for i in range(-30,len(history)):
        sample=max(i,0)
        t=i/fps
        last=Q()
        for j,key in enumerate(labels):
            u=(j+.5)/n
            omega=24-12*u
            # A gentle outward bias keeps the tail readable from the front.
            swing=.74+.29*u+.34*sin(4.5*t-1.6*u+.6*side)
            twist=turn[sample]*(.078+.12*u)*gain
            target_yaw=1.32*tanh((side*swing-twist)/1.32)
            target_pitch=-.59+1.66*u**1.54+.20*sin(5.7*t-2.5*u)-.23*gain*tanh(lift[sample]*2.1)
            target=np.array([target_yaw,target_pitch])
            if i==-30:angles[j]=target
            for sub in range(4):
                a=(target-angles[j])*omega**2-1.52*omega*vel[j]
                vel[j]+=a/(4*fps);angles[j]+=vel[j]/(4*fps)
            now=Q(Z,float(angles[j,0])) @ Q(X,float(angles[j,1]))
            if i>=0:
                local=rest[j].inverted() @ (last.inverted() @ now) @ rest[j]
                curves[key].append(local.normalized())
            last=now
    action=arm.animation_data.action
    for key in labels:
        pb=arm.pose.bones[key];pb.rotation_mode='QUATERNION'
        multichannel(action,pb.path_from_id('rotation_quaternion'),curves[key],key)
    scene.frame_set(scene.frame_start)
    return mesh
