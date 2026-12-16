"""Small mesh and color tools for the bundled original character and stage."""
import bpy, math
import numpy as np
from math import sin,cos,pi,tau,sqrt
from mathutils import Vector as V,Quaternion as Q,Matrix
from solver import SCALE,X,Z,FWD,clamp

def color(h):
    return tuple(((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4))+(1.,)

# Base and shadow colors. Names with a single value are unlit ink.
PAL={
 'ivory':('fff8e9','b1bad9'),'snow':('ffffff','ccdee8'),'ink':('251739',),'eyeink':('361939',),
 'night':('2e2859','181538'),'ocean':('203c67','20204a'),'marine':('006ca1','103e74'),
 'iris':('1bbdbe','19528a'),'lima':('8dfff1',),'cyan':('57eeeb','1a9cbb'),
 'blue':('1d9ccf','295190'),'sapphire':('2162ab','292d76'),
 'teal':('1ecbc2','147993'),'deep':('133652','181733'),
 'peach':('ffe2c4','ef9988'),'face':('ffe5ca','ffbea9'),'cherry':('ff4b62','a12454'),
 'blush':('ffab9e',),'rouge':('ea766e',),'lip':('912a4a',),'tongue':('ff7f82',),
 'rose':('dd3561','742151'),'rubine':('962154','441843'),'soda':('ff7353','db3155'),
 'red':('fc4148','b5224d'),'guava':('f95773','a42661'),
 'honey':('ffbe29','ea661f'),'lemon':('ffe372','ffa430'),'sun':('fff2ae',),
 'plum':('4a244e','241436'),'aub':('742452','361638'),
 'candy':('ec3956','8d1845'),'flame':('ff654f','cd244b'),'chili':('ff8562','d23448'),
 'sherbet':('ffa871',),'line':('221a37',),'cheek':('ffb5a4',),
 'white':('fffffc',),'coal':('393358','211f3d')
}
MATS={}
def material(key):
    if key in MATS:return MATS[key]
    p=PAL.get(key,(key,))
    mat=bpy.data.materials.new(key.capitalize())
    mat.diffuse_color=color(p[0])
    mat.use_nodes=True
    nodes=mat.node_tree.nodes
    nodes.clear()
    def node(ty,x,y):
        n=nodes.new('ShaderNode'+ty);n.location=(x,y);return n
    def link(a,b):mat.node_tree.links.new(a,b)
    out=node('OutputMaterial',960,225)
    emit=node("Emission",730,225)
    link(emit.outputs[0],out.inputs[0])
    emit.inputs[0].default_value=color(p[0])
    if len(p)>1:
        geo=node("NewGeometry",-700,230)
        dot=node("VectorMath",-490,340)
        dot.operation='DOT_PRODUCT'
        link(geo.outputs['Normal'],dot.inputs[0])
        dot.inputs[1].default_value=(-.43,-.49,.76)
        ramp=node("ValToRGB",-190,410)
        cr=ramp.color_ramp
        cr.interpolation='EASE'
        cr.elements[0].position=.025
        cr.elements[0].color=color(p[1])
        cr.elements[1].position=.125
        cr.elements[1].color=color(p[0])
        shade=cr.elements.new(.82)
        shade.color=color(p[0])
        bright=cr.elements.new(.96)
        bright.color=tuple(min(v*1.12+.014,1) for v in color(p[0]))
        link(dot.outputs[1],ramp.inputs[0])
        fres=node('LayerWeight',-230,-110)
        fres.inputs['Blend'].default_value=.5
        step=node('Math',15,-95)
        step.operation='GREATER_THAN';step.inputs[1].default_value=.755
        link(fres.outputs['Facing'],step.inputs[0])
        gain=node('Math',210,-95);gain.operation='MULTIPLY'
        gain.inputs[1].default_value=.14 if key not in ('peach','face') else .06
        link(step.outputs[0],gain.inputs[0])
        mix=node('MixRGB',480,250)
        mix.blend_type='MIX'
        link(gain.outputs[0],mix.inputs[0]);link(ramp.outputs[0],mix.inputs[1])
        mix.inputs[2].default_value=(1.,.88,.66,1)
        link(mix.outputs[0],emit.inputs[0])
    if key=='line':
        mat.use_backface_culling=True
        mat.use_backface_culling_shadow=True
    MATS[key]=mat
    return mat

def obj(name,data,col):
    o=bpy.data.objects.new(name,data)
    col.objects.link(o)
    return o

def blend(a,b,v):
    v=clamp(v)
    return {a:1.-v,b:v}

def path(controls,div=4):
    """Catmull-Rom samples of (x,y,z,rx,ry) sections."""
    c=np.array(controls,float)
    out=[]
    for i in range(len(c)-1):
        a=c[max(i-1,0)];b=c[i];d=c[min(i+2,len(c)-1)];t=c[i+1]
        for j in range(div):
            u=j/div
            out.append(.5*(2*b+(-a+t)*u+(2*a-5*b+4*t-d)*u*u+(-a+3*b-3*t+d)*u**3))
    out.append(c[-1])
    return out

class Geo:
    def __init__(self,offset=(0,0,0)):
        self.offset=V(offset)
        self.verts=[];self.faces=[];self.weights=[];self.ids=[];self.mats=[]
    def pt(self,v,bone):
        self.verts.append(tuple((V(v)+self.offset)*SCALE))
        self.weights.append(bone)
        return len(self.verts)-1
    def face(self,vs,m):
        if m not in self.mats:self.mats.append(m)
        self.faces.append(vs)
        self.ids.append(self.mats.index(m))
    def connect(self,rows,mat,caps=True,flip=False):
        n=len(rows[0])
        def f(ids,key): self.face(ids[::-1] if flip else ids,key)
        for i,(a,b) in enumerate(zip(rows,rows[1:])):
            for j in range(n):
                k=(j+1)%n
                f([a[j],a[k],b[k],b[j]],mat(i,j) if callable(mat) else mat)
        if caps:
            f(rows[0][::-1],mat(0,0) if callable(mat) else mat)
            f(rows[-1][:],mat(len(rows)-2,0) if callable(mat) else mat)
    def loft(self,sections,mat,bone=None,n=32,exp=1.,caps=True):
        # z, radius x, radius y, center y, center x
        rows=[]
        for i,sec in enumerate(sections):
            z,rx,ry,cy,cx=(list(sec)+[0,0])[:5]
            def powr(x):return math.copysign(abs(x)**exp,x)
            row=[]
            for j in range(n):
                t=tau*j/n
                row.append(self.pt((cx+rx*powr(cos(t)),cy+ry*powr(sin(t)),z),bone(i,j) if callable(bone) else bone))
            rows.append(row)
        self.connect(rows,mat,caps)
    def tube(self,points,mat,bone=None,n=12,axis=(0,1,0),div=1,caps=True):
        # Each cross section is (x,y,z,ru[,rv]); axis chooses ring U.
        pts=path(points,div) if div>1 else points
        rows=[];u=V(axis)
        for i,row in enumerate(pts):
            p=V(row[:3]);rx=max(.001,row[3])
            ry=max(.001,row[4]) if len(row)>4 else rx
            w=(V(pts[min(i+1,len(pts)-1)][:3])-V(pts[max(i-1,0)][:3])).normalized()
            if w.length<.1:w=Z
            u=u-w*u.dot(w)
            if u.length<.0001:u=w.orthogonal()
            u.normalize();v=w.cross(u).normalized()
            rows.append([self.pt(p+u*(rx*cos(tau*j/n))+v*(ry*sin(tau*j/n)),bone(i,j) if callable(bone) else bone) for j in range(n)])
        self.connect(rows,mat,caps)
    def ball(self,p,s,mat,bone=None,n=20,h=12,rot=None):
        if isinstance(s,(float,int)):s=(s,s,s)
        center=V(p)
        rows=[]
        for i in range(h+1):
            v=pi*((i+.002)/(h+.004)-.5)
            rr=cos(v)
            ring=[]
            for j in range(n):
                a=tau*j/n
                w=V((s[0]*rr*cos(a),s[1]*rr*sin(a),s[2]*sin(v)))
                ring.append(self.pt(center+(rot@w if rot else w),bone))
            rows.append(ring)
        self.connect(rows,mat)
    def disk(self,p,r,h,axis,mat,bone=None,n=32,bevel=.0):
        p=V(p);a=V(axis).normalized()
        sec=[(-h*.5,r),(h*.5,r)]
        if bevel:
            b=min(bevel,h*.48,r*.65)
            sec=[(-h*.5,r-b),(-h*.5+b*.32,r-.28*b),(-h*.5+b,r),(h*.5-b,r),(h*.5-b*.32,r-.28*b),(h*.5,r-b)]
        self.tube([(*(p+a*z),rad) for z,rad in sec],mat,bone,n,axis=a.orthogonal())
    def ring(self,p,r,w,axis,mat,bone=None,n=40,h=8):
        a=V(axis).normalized()
        u=a.orthogonal().normalized();v=a.cross(u)
        p=V(p)
        rows=[]
        for i in range(n):
            d=u*cos(tau*i/n)+v*sin(tau*i/n)
            rows.append([self.pt(p+d*(r+w*cos(tau*j/h))-a*(w*sin(tau*j/h)),bone) for j in range(h)])
        self.connect(rows+[rows[0]],mat,False)
    def poly(self,vs,mat,bone=None):
        self.face([self.pt(p,bone) for p in vs],mat)
    def box(self,p,size,mat,bone=None,rot=None):
        x,y,z=[q*.5 for q in size]
        vs=[]
        for a in (-1,1):
            for b in (-1,1):
                for c in (-1,1):
                    q=V((x*c,y*b,z*a))
                    vs.append(self.pt(V(p)+(rot@q if rot else q),bone))
        for f in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]:
            self.face([vs[i] for i in f],mat)
    def build(self,tag,col,arm=None,line=0.,smooth=True):
        mesh=bpy.data.meshes.new(tag)
        mesh.from_pydata(self.verts,[],self.faces)
        for k in self.mats:mesh.materials.append(material(k))
        mesh.polygons.foreach_set('material_index',np.array(self.ids,dtype='i'))
        mesh.polygons.foreach_set('use_smooth',np.full(len(self.faces),smooth,dtype=bool))
        mesh.update()
        o=obj(tag,mesh,col)
        if arm:
            groups={}
            for i,w in enumerate(self.weights):
                if isinstance(w,str):w={w:1.}
                if not w: raise ValueError(f'{tag}: unweighted vertex {i}')
                for g,t in w.items():
                    if t>1e-6:groups.setdefault((g,round(t,5)),[]).append(i)
            for (g,val),indices in groups.items():
                if not arm.data.bones.get(g):raise KeyError(g)
                v=o.vertex_groups.get(g) or o.vertex_groups.new(name=g)
                v.add(indices,val,'REPLACE')
            o.parent=arm
            m=o.modifiers.new('Deform','ARMATURE');m.object=arm
            m.use_deform_preserve_volume=True
        if line:
            mesh.materials.append(material('line'))
            mod=o.modifiers.new('Ink · back faces','SOLIDIFY')
            mod.thickness=line*SCALE
            mod.offset=1
            mod.use_flip_normals=True
            mod.use_rim=False
            mod.material_offset=len(self.mats)
        return o

