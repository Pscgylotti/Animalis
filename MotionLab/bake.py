"""Create ordinary, editable Blender Actions. No frame handlers or scripted drivers."""
import sys,bpy, numpy as np
from mathutils import Quaternion as Q,Vector as V
from solver import SCALE,Z,X,SIDES,Pose,ID
from art import obj
import blender_compat as compat

def armature(r,col,key='Sola'):
    sk=bpy.data.armatures.new(key+' · A pose')
    arm=obj(key+' | motion',sk,col)
    bpy.context.view_layer.objects.active=arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for n,par in r.parent.items():
        b=sk.edit_bones.new(n);b.head=r.head[n]*SCALE;b.tail=r.tail[n]*SCALE
        if par:b.parent=sk.edit_bones[par]
        # No connected flag: several useful pivots do not coincide with the tip.
    bpy.ops.object.mode_set(mode='OBJECT')
    sk.display_type='OCTAHEDRAL'
    arm.show_in_front=False
    groups={k:sk.collections.new(k) for k in ['Torso','Arms','Hands','Legs','Face','Details']}
    for b in sk.bones:
        if hasattr(b,'select'):b.select=False
        t=b.name.split('.')[0]
        section='Torso'
        if t in ('thigh','shin','boot'):section='Legs'
        elif t in ('clavicle','upper','lower','palm'):section='Arms'
        elif t in ('eye','pupil','brow','voice'):section='Face'
        elif t in ('lock','crest','pendant'):section='Details'
        elif t[-1].isdigit():section='Hands'
        groups[section].assign(b)
    arm.select_set(False)
    return arm

class Channels:
    def __init__(self,arm):
        self.base={b.name:b.matrix_local.to_quaternion() for b in arm.data.bones}
        self.inv={n:q.inverted() for n,q in self.base.items()}
    def get(self,pose):
        q={n:self.inv[n]@v@self.base[n] for n,v in pose.q.items()}
        t={n:self.inv[n]@v*SCALE for n,v in pose.loc.items()}
        return q,t,pose.sc

def still(arm,pose):
    conv=Channels(arm)
    q,t,s=conv.get(pose)
    for n,x in q.items():
        b=arm.pose.bones[n]
        b.rotation_quaternion=x
        if n in t:b.location=t[n]
        if n in s:b.scale=s[n]

def action(target,label):
    a=bpy.data.actions.new(label)
    target.animation_data_create()
    if hasattr(a,'slots'):
        slot=a.slots.new(id_type=target.id_type,name=target.name)
    target.animation_data.action=a
    if hasattr(a,'slots'):
        target.animation_data.action_slot=slot
    return a

def curve(a,path,index,values,group,frames=None,constant=False):
    vs=np.asarray(values,dtype=np.float32)
    if frames is None:frames=np.arange(1,len(vs)+1,dtype=np.float32)
    if len(vs)>2:
        keep=np.ones(len(vs),bool)
        keep[1:-1]=(vs[:-2]!=vs[1:-1])|(vs[1:-1]!=vs[2:])
        vs=vs[keep]; frames=np.asarray(frames)[keep]
    c=compat.new_fcurve(a,path,index,group)
    c.keyframe_points.add(len(vs))
    c.keyframe_points.foreach_set("co",np.column_stack((frames,vs)).astype('f').ravel())
    typ=bpy.types.Keyframe.bl_rna.properties["interpolation"].enum_items['CONSTANT' if constant else 'LINEAR'].value
    c.keyframe_points.foreach_set("interpolation",np.full(len(vs),typ,dtype='i'))
    c.update()
    return c
def multichannel(a,key,values,group,frames=None):
    data=np.array(values,dtype='f')
    if key.endswith('rotation_quaternion'):
        # q and -q are identical rotations. Make signs continuous before LINEAR keying.
        dot=np.sum(data[1:]*data[:-1],axis=1)
        data[1:]*=np.cumprod(np.where(dot<0,-1.,1.)).reshape(-1,1)
    for i,x in enumerate(data.T):
        curve(a,key,i,x,group,frames)

def animate(arm,poses,title):
    conv=Channels(arm)
    data=[conv.get(p) for p in poses]
    a=action(arm,title)
    for j,key in enumerate(('rotation_quaternion','location','scale')):
        for n in data[0][j]:
            multichannel(a,arm.pose.bones[n].path_from_id(key),[row[j][n] for row in data],n)
    return a

