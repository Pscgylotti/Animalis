"""Sola's floating radio stage. The world, lights, contact projection and set are self-contained."""
import bpy,random,math
import numpy as np
from art import *
from dancer import star
from bake import action,curve,multichannel
import blender_compat as compat


def signals(col,srcframes,bands,delay,rng):
    # Bars are individual editable actions. The audio envelope is sampled every 3 source frames.
    nt=len(srcframes)
    keys=list(range(0,nt,3))
    if keys[-1]!=nt-1:keys.append(nt-1)
    for i in range(80):
        a=i*tau/80
        d=V((sin(a),cos(a),0))
        g=Geo()
        for h in range(7):
            g.box((0,0,h+.44),(1.39,1.13,.82),('27bbd1','27bbd1','25cee1','25cee1','fff9c7','ffce48','ff7866')[h])
        o=g.build('Signal %02d'%i,col,smooth=False)
        o.location=(d*(66.5+20*max(0,-d.y))-Z*3.46)*SCALE
        o.scale=(1.85,1.66,1)
        o.rotation_euler.z=-a
        act=action(o,'EQ %02d'%i)
        values=[]
        for j in keys:
            f=srcframes[j]
            level=0.
            if bands and 0<=f-delay<len(bands):
                level=bands[int(f-delay)][(i+3*(i//9))%len(bands[0])]
            values.append(.98+.143*sin(i*1.31+f*.075)+.147*sin(i*.419-f*.026)+level*(.89+.229*cos(i*1.992)))
        curve(act,'scale',2,values,'Pulse',np.array(keys)+1)
    for i in range(20):
        a=(i+.27)*tau/20
        d=V((sin(a),cos(a),0))
        t=Z.cross(d)
        p=d*rng.uniform(92,115)+Z*rng.uniform(11,42)
        g=Geo()
        rad=rng.uniform(2.0,4.35)
        if i%3:
            g.ring((0,0,0),rad,.092*rad,FWD,rng.choice(['honey','white','ivory','cyan']),n=44)
            if i%3==1:
                star(g,(0,0,0),rad*.709,rad*.32,'fff6ab',None,FWD,Z,4)
        else:
            g.ball((0,0,0),rad*.689,'lemon' if i%2 else 'soda')
            g.ring((0,0,0),rad,.11,Q(X,.45)@Z,'white',n=40)
        o=g.build('Satellite %02d'%i,col)
        o.rotation_euler=(.19*cos(i),sin(i)*.26,-a+.26)
        o.location=p*SCALE
        act=action(o,'Tide %02d'%i)
        curve(act,'location',2,[(p.z+1.31*sin(i*2+srcframes[j]*.043))*SCALE for j in keys],'Orbit',np.array(keys)+1)
    for s in [-1,1]:
        speaker(col,(s*20.1,16.5,-.265),-s*.54,.957)
        speaker(col,(s*23.13,6.,-.305),-s*.566,.622)
        
    # Softly varied back line of tiny towers, behind the spectrum lights.
    g=Geo()
    for i in range(138):
        a=tau*i/138
        height=rng.uniform(2.7,12)
        p=V((sin(a),cos(a),0))*rng.uniform(76,95)
        g.box(p+Z*(height/2-8),(rng.uniform(2,4),6,height),rng.choice(['80dfea','7bd6e8','b2f4ec']),rot=Q(Z,-a))
    g.build('Seaside',col,smooth=False)

def make(scene,col,model_col,srcframes,bands,delay,others=()):
    rng=random.Random(21)
    sky(scene,col,rng)
    deck(col)
    shadow(col,[o for group in (model_col,*others) for o in group.objects])
    signals(col,srcframes,bands,delay,rng)

def shadow(col,meshes):
    # Flatten evaluated meshes onto the deck, preserving their animated silhouettes.
    ng=bpy.data.node_groups.new('Afternoon · planar projection','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def node(t,x,y):
        a=ng.nodes.new(t);a.location=(x,y);return a
    wire=ng.links.new
    join=node('GeometryNodeJoinGeometry',-80,520)
    for i,o in enumerate(meshes):
        if o.type!='MESH':continue
        info=node('GeometryNodeObjectInfo',-370,550-204*i)
        info.inputs['Object'].default_value=o
        info.transform_space='RELATIVE'
        wire(info.outputs['Geometry'],join.inputs[0])
    pos=node('GeometryNodeInputPosition',-190,170)
    z=node('ShaderNodeSeparateXYZ',40,170);wire(pos.outputs[0],z.inputs[0])
    d=node('ShaderNodeVectorMath',260,180);d.operation='SCALE'
    d.inputs[0].default_value=(.29,.49,-1)
    wire(z.outputs[2],d.inputs['Scale'])
    add=node('ShaderNodeVectorMath',463,180)
    add.operation='ADD';add.inputs[1].default_value=(0,0,.00065)
    wire(d.outputs[0],add.inputs[0])
    setp=node('GeometryNodeSetPosition',670,520)
    wire(join.outputs[0],setp.inputs['Geometry'])
    wire(add.outputs[0],setp.inputs['Offset'])
    m=node('GeometryNodeSetMaterial',890,520);wire(setp.outputs[0],m.inputs[0])
    m.inputs['Material'].default_value=material('79bccd')
    out=node('NodeGroupOutput',1120,530);wire(m.outputs[0],out.inputs[0])
    o=obj('Dance shadow',bpy.data.meshes.new('Projection'),col)
    mod=o.modifiers.new('Silhouette','NODES');mod.node_group=ng
    o.hide_select=True
    o.hide_set(True)

def sky(scene,col,rng):
    world=scene.world=bpy.data.worlds.new('Sea breeze')
    world.color=(.11,.61,.94)
    t=compat.ensure_nodes(world);link=t.links.new
    bg=t.nodes.get('Background')
    sky=t.nodes.new('ShaderNodeTexCoord');sky.location=(-1100,0)
    sep=t.nodes.new('ShaderNodeSeparateXYZ');sep.location=(-900,0)
    link(sky.outputs['Generated'],sep.inputs[0])
    add=t.nodes.new('ShaderNodeMath');add.operation='MULTIPLY_ADD';add.location=(-670,0)
    add.inputs[1].default_value=1.42;add.inputs[2].default_value=.21
    link(sep.outputs[2],add.inputs[0])
    cr=t.nodes.new('ShaderNodeValToRGB');cr.location=(-465,0)
    cr.color_ramp.elements[0].color=color('e5fff0')
    cr.color_ramp.elements[1].color=color('2881da')
    for key,c in [(.21,'a0f0eb'),(.49,'43d7eb'),(.77,'32b3eb')]:
        cr.color_ramp.elements.new(key).color=color(c)
    link(add.outputs[0],cr.inputs[0]);link(cr.outputs[0],bg.inputs[0])
    # Distant, graphic clouds: white caps, a single tinted shade and a long bottom.
    g=Geo()
    for i in range(27):
        t=(i+.25)*tau/27;d=V((sin(t),cos(t),0));u=Z.cross(d)
        p=d*rng.uniform(165,215)+Z*rng.uniform(-11,34)
        size=rng.uniform(.57,1.25)
        for x,z,w,h in [(-13,0,10,3.7),(-6,2,7,7),(1,3.9,8.6,8.91),(10,1.4,7.6,6.4),(16,-.4,9,3.05)]:
            g.ball(p+(u*x+Z*z)*size,(w*size,4.91*size,h*size),'f9fff5',n=16,h=9,rot=Q(Z,-t))
        g.ball(p-Z*2.14*size,(20*size,4*size,2.06*size),'d3f8fd',n=20,h=8,rot=Q(Z,-t))
        g.ball(p+u*22*size-Z*5*size,(8.1*size,3*size,.70*size),'fffff6',n=12,h=6,rot=Q(Z,-t))
    # Tiny crossed sun glints scattered across the dome
    for i in range(225):
        a=rng.uniform(0,tau);d=V((sin(a),cos(a),0))
        p=d*115+Z*rng.uniform(-13,79)
        radius=rng.uniform(.21,1.05)
        star(g,p,radius,radius*.28,rng.choice(['white','fffbd5','f6fff8']),None,-d,Z,4)
    # Floating sun, outlined by two thin rings.
    n=V((-.41,1,0)).normalized();p=n*140+Z*40
    g.disk(p,19,1.2,n,'ffde65',n=80)
    g.ring(p,20.7,.44,n,'fff8d6',n=80,h=5)
    g.ring(p,24,.16,n,'fff8d6',n=80,h=5)
    for i in range(20):
        d=n.cross(Z)*cos(tau*i/20)+Z*sin(tau*i/20)
        g.tube([(*(p+d*27),.46),(*(p+d*(34 if i%2 else 31)),.46)],'fff8d6',n=5)
    g.build('Cumulus · upper deck',col,smooth=True)
    # Water and quiet horizontal highlights
    g=Geo()
    g.disk((0,0,-8.2),250,.45,Z,'5ce0e3',n=128)
    for i in range(460):
        t=rng.random()*tau;d=V((sin(t),cos(t),0))
        p=d*rng.uniform(26,158)-Z*7.89
        g.box(p,(rng.uniform(.5,6),rng.uniform(.1,.44),.02),rng.choice(['dafff6','79eff0','4ecfdc','f1fff5']),rot=Q(Z,-t))
    g.build('Ocean',col,smooth=False)

def deck(col):
    g=Geo()
    def disc(radius,z,key,thick=.08):
        g.disk((0,0,z-thick/2),radius,thick,Z,key,n=128)
    disc(31.2,-2.09,'deep',1.5)
    disc(30.92,-1.76,'honey',.6)
    disc(30.81,-1.335,'ocean',.5)
    disc(30.54,-.67,'teal',.68)
    disc(30.42,-.48,'white',.20)
    disc(30.42,-.37,'208cc0',.18)
    disc(27.02,-.29,'ffd04b',.23)
    disc(26.2,-.24,'fffad5')
    disc(25.4,-.18,'189db4')
    disc(24.75,-.076,'fbffef',.13)
    disc(23.15,-.045,'98e5de')
    disc(22.84,-.02,'d5f9ed')
    disc(17.7,-.009,'9de2e3')
    disc(17.42,0,'e5fbef')
    for i in range(96):
        a=i*tau/96
        radial=Q(Z,a)
        g.box(radial@V((0,28.55,-.305)),(.26 if i%4 else .61,1.8 if i%4==0 else .96,.08),
              'fff9d9' if i%4==0 else '62dfe9',rot=radial)
        if i%4==0:
            star(g,radial@V((0,20.44,.00)),1.3,.59,'a7e8de',None,Z,radial@X)
    g.build('Poolside · inlaid turntable',col,smooth=False)

def speaker(col,p,angle,scale):
    g=Geo()
    # Bicolor speaker cabinets with beveled profiles
    def box(z0,z1,w,d,cy,m):
        g.loft([(z0,w-.4,d-.4,cy),(z0+.18,w-.10,d-.10,cy),(z0+.5,w,d,cy),
                (z1-.5,w,d,cy),(z1-.18,w-.10,d-.10,cy),(z1,w-.4,d-.4,cy)],m,n=32,exp=.27)
    box(-.5,15.55,4.64,2.63,0,'red')
    box(-.28,15.48,4.58,2.45,-.44,'honey')
    box(.13,15.18,4.38,.83,-2.41,'ivory')
    box(.58,14.78,4.1,.74,-2.76,'ocean')
    for z,rad in [(5.04,3.55),(11.65,2.393)]:
        center=V((0,-3.48,z))
        for y,f,h,m in [(.0,.99,.3,'night'),(-.14,.875,.34,'marine'),(-.34,.626,.25,'deep'),(-.47,.321,.31,'teal')]:
            g.disk(center+V((0,y,0)),f*rad,h,FWD,m,n=36,bevel=.085)
        for y,f,w,m in [(-.15,.94,.115,'cyan'),(-.43,.691,.111,'blue'),(-.575,.352,.134,'lemon')]:
            g.ring(center+V((0,y,0)),f*rad,w,FWD,m,n=44)
        g.ball(center+V((0,-.62,0)),(rad*.295,.255,rad*.295),'cyan')
    for x in [-3.39,3.39]:
        for z in [1.21,14.09]:
            g.disk((x,-3.53,z),.143,.11,FWD,'ivory',n=10)
    for x in [-1.49,1.49]:
        g.disk((x,.0,15.965),.222,1.25,Z,'deep',n=12)
    g.tube([(-1.54,0,16.55,.266),(1.54,0,16.55,.266)],'deep',n=10)
    g.disk((0,2.65,9.05),2.37,.12,(0,1,0),'deep',n=36)
    g.ring((0,2.77,9.05),1.83,.122,(0,1,0),'teal',n=32)
    star(g,(0,2.79,9.05),1.41,.71,'lemon',None,(0,1,0))
    for i in range(4):g.box((0,2.642,2.59+.51*i),(4.05,.145,.158),'aub')
    a=g.build('Hi-Fi · cabinet',col,line=.042)
    a.location=V(p)*SCALE
    a.rotation_euler[2]=angle
    a.scale=(scale,)*3
    return a

