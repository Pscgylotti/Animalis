"""Standard A-pose adapter. All geometry calculations use Blender axes (front = -Y).
One design unit here equals 0.08 m in the Blender scene. No user preferences/add-ons.
"""
from mathutils import Quaternion as Q, Vector as V, Euler
from math import sqrt, atan2, cos, sin, pi, radians
from vmd import name, REST

SCALE=.08
Z=V((0,0,1))
X=V((1,0,0))
FWD=V((0,-1,0))
SIDES=((1,'L','左'),(-1,'R','右'))
ID=Q()
# The same curved sole used by the mesh. Include its .017 ink shell in the test.
SOLE=[(.018,.484,1.128,-.85),(.071,.55,1.357,-.85),(.175,.585,1.466,-.86),
      (.274,.60,1.51,-.86),(.49,.594,1.491,-.855),(.561,.57,1.438,-.838)]
def expo(t):return (1 if t>=0 else -1)*abs(t)**.71
SUPPORT=[V((rx*expo(cos(j*pi/16)),cy+ry*expo(sin(j*pi/16)),z-1.34))
         for z,rx,ry,cy in SOLE for j in range(32)]
def xyz(k):
    return V((k[0],k[2],k[1]))
def rot(k):
    return Q((k[6],-k[3],-k[5],-k[4])).normalized()
def clamp(x,a=0.,b=1.):
    return min(b,max(a,x))

class Rig:
    """Rest landmarks rounded for the demo dancer; chains can have different lengths."""
    def __init__(self,profile=None):
        self.head={}; self.tail={};self.parent={};self.maps={}
        profile=profile or {}
        l=self.leg=float(profile.get('leg',1.0))
        a=self.arm=float(profile.get('arm',1.0))
        if not .75<=l<=1.25 or not .8<=a<=1.2:
            raise ValueError("Rig profile leg .75-1.25, arm .8-1.2")
        self.dz=9.41*(l-1.)
        def add(n,par,h,t,b=''):
            self.head[n]=V(h)
            self.tail[n]=V(t)
            self.parent[n]=par
            if b:self.maps[n]=name(b)
        add("root",None,(0,0,0),(0,0,2),'全ての親')
        def high(p): return V(p)+Z*self.dz
        add("center","root",high((0,0,8)),high((0,0,10)),'センター')
        add("groove","center",high((0,0,10)),high((0,0,11)),'グルーブ')
        add("pelvis","groove",high((0,-.25,13.24)),high((0,-.07,10.75)),'下半身')
        add("spine","groove",high((0,-.25,13.30)),high((0,-.1,14.57)),'上半身')
        add("chest","spine",high((0,-.1,14.57)),high((0,0,16.42)),'上半身2')
        add("neck","chest",high((0,0,16.42)),high((0,0,16.8)),'首')
        add("head","neck",high((0,0,16.8)),high((0,0,19.5)),'頭')
        add("voice","head",high((0,-1.34,17.38)),high((0,-1.34,17.67)))
        add("smile","head",high((0,-1.34,17.38)),high((0,-1.34,17.65)))
        add("crest","head",high((-.5,.22,19.50)),high((-.75,.29,20.68)))
        add("pendant","chest",high((0,-.84,15.75)),high((0,-1.06,14.9)))
        for s,side,jp in SIDES:
            def limb(n,par,p,t,b=''):
                add(n+'.'+side,par+'.'+side if par not in ('chest','hip','head','pelvis') else par,p,t,jp+b if b else '')
            arm=high((s*.9,.31,15.69))
            elbow=arm+V((s*2.70,-.035,-1.54))*a
            hand=elbow+V((s*1.68,-.01,-1.42))*a
            limb("clavicle","chest",high((s*.14,.26,16.13)),arm,'肩')
            limb("upper","clavicle",arm,elbow,'腕')
            limb("lower","upper",elbow,hand,'ひじ')
            limb("palm","lower",hand,hand+V((s*.84,-.01,-.73)),'手首')
            fingers=[
                ('thumb','親指',[(.33,-.46,-.55),(.57,-.61,-.84),(.82,-.75,-1.07)]),
                ('index','人指',[(.86,-.23,-.75),(1.14,-.23,-.95),(1.36,-.23,-1.12),(1.64,-.23,-1.30)]),
                ('middle','中指',[(.88,-.04,-.76),(1.22,-.04,-.96),(1.47,-.04,-1.15),(1.75,-.04,-1.34)]),
                ('ring','薬指',[(.88,.14,-.78),(1.13,.14,-.99),(1.35,.14,-1.13),(1.62,.14,-1.30)]),
                ('little','小指',[(.75,.32,-.80),(.98,.32,-.95),(1.13,.32,-1.07),(1.37,.32,-1.22)])]
            for n,b,points in fingers:
                points=[hand+V((s*x,y,z)) for x,y,z in points]
                for i,(p0,p1) in enumerate(zip(points,points[1:]),1):
                    limb(n+str(i),n+str(i-1) if i>1 else "palm",p0,p1,b+str(i))
            hip=high((s*.80,-.07,10.75)); knee=V((s*.68,-.07,1.34+4.59*l))
            ankle=V((s*.875,0,1.34));toe=V((s*.93,-2.465,0))
            limb("thigh","pelvis",hip,knee,'足')
            limb("shin","thigh",knee,ankle,'ひざ')
            limb("boot","shin",ankle,toe,'足首')
            for n,z,y in [('eye',17.97,-1.2),('lid',17.97,-1.2),('pupil',17.97,-1.25),('brow',18.52,-1.2)]:
                limb(n,'eye' if n=='pupil' else 'head',high((s*.60,y,z)),high((s*.60,y,z+.36)))
            limb('lock','head',high((s*1.36,.1,18.48)),high((s*1.58,.18,16.45)))
        self.inc={n:self.head[n]-self.head[p] if p else self.head[n] for n,p in self.parent.items()}
        self.vec={n:self.tail[n]-self.head[n] for n in self.head}

class Pose:
    def __init__(self,rig,clip,f,edit=None):
        r=rig;self.r=r;self.f=f
        self.g={};self.p={};self.q={};self.loc={};self.sc={};self.debug={}
        edit=edit or {}
        def put(n,q=ID,v=None):
            self.q[n]=q
            par=r.parent[n]
            g=self.g.get(par,ID)
            a=r.inc[n]
            if v is not None:
                self.loc[n]=v
                a=a+v
            self.p[n]=self.p.get(par,V())+g@a
            self.g[n]=g@q
        for n in ('root','center','groove'):
            k=clip.bone(r.maps[n],f)
            v=xyz(k)*r.leg
            if n=='center':v.z*=edit.get('bounce',1.)
            put(n,rot(k),v)
        for n in r.parent:
            if n in ('root','center','groove'):continue
            b=r.maps.get(n)
            if not b:continue
            k=clip.bone(b,f)
            q=rot(k)
            if n.startswith('upper.') or n.startswith('lower.'):
                jp=b[0]
                extra=clip.bone(jp+('腕捩' if n.startswith('upper.') else '手捩'),f)
                q=q@rot(extra)
            if n in edit.get('rotation_deg',{}):
                q=q@Euler(tuple(map(radians,edit['rotation_deg'][n]))).to_quaternion()
            put(n,q)
        self.raw={n:self.p[n].copy() for n in self.p if n.startswith(('boot.','shin.'))}
        self.targets={}
        for s,side,jp in SIDES:
            if jp+'足IK' not in clip.bones or not clip.enabled(jp+'足IK',f):continue
            ik=clip.bone(jp+'足IK',f)
            parent=clip.bone(jp+'足IK親',f)
            qp=rot(parent)
            b='boot.'+side
            pivot=r.head[b]-Z*r.head[b].z
            pos=pivot+xyz(parent)*r.leg+qp@(r.head[b]-pivot+xyz(ik)*r.leg)
            goal=self.p["root"]+self.g["root"]@pos
            foot=self.g['root']@qp@rot(ik)
            if jp+'つま先IK' in clip.bones and clip.enabled(jp+'つま先IK',f):
                # Horizontal orientation from toe target. Restrict shoe pitch according to
                # clearance so a rigid sole can roll from heel to toe without sinking.
                off=r.vec[b]+xyz(clip.bone(jp+'つま先IK',f))
                d=foot@off
                v0=foot@r.vec[b]
                if d.length>.02:
                    foot=v0.rotation_difference(d)@foot
            # Exact beveled sole support points in ankle space.
            normal=foot.inverted()@Z
            sole=min(normal.dot(s) for s in SUPPORT)-.0181
            self.debug['lift.'+side]=max(0.,-sole-goal.z)
            goal.z=max(goal.z,-sole)
            self.targets[side]=(goal,foot)
        # A small reach allowance keeps contacts stable. Larger deficits are jumps: in MMD an unreachable ankle leaves the ground.
        drop=0.
        for side,(goal,foot) in self.targets.items():
            a='thigh.'+side; b='shin.'+side
            v=self.p[a]-goal
            span=r.vec[a].length+r.vec[b].length-.002
            if v.z>0 and v.length>span:
                drop=max(drop,min(.055,v.z-sqrt(max(.0,span*span-v.x*v.x-v.y*v.y))))
        if drop>0.:
            self.loc['center']-=self.g['root'].inverted()@(Z*drop)
            for n in self.p:
                if n!='root':self.p[n]-=Z*drop
        self.debug['drop']=drop
        for side,(goal,foot) in self.targets.items():
            a='thigh.'+side;b='shin.'+side;c='boot.'+side
            u=goal-self.p[a];d=u.length
            pole=self.g[a]@FWD
            u.normalize()
            tangent=pole-u*pole.dot(u)
            if tangent.length<.001:tangent=u.orthogonal()
            tangent.normalize()
            m,n=r.vec[a].length,r.vec[b].length
            reach=clamp(d,abs(m-n)+.001,m+n-.001)
            x=(reach*reach+m*m-n*n)/(2*reach)
            knee=self.p[a]+u*x+tangent*sqrt(max(.0,m*m-x*x))
            def aim(bone,base,target):
                return (base@r.vec[bone]).rotation_difference(target)@base
            qa=aim(a,self.g[a],knee-self.p[a])
            put(a,self.g['pelvis'].inverted()@qa)
            put(b,qa.inverted()@aim(b,qa,self.p[a]+u*reach-knee))
            put(c,self.g[b].inverted()@foot)
            self.debug['reach.'+side]=(goal-self.p[c]).length

        # Expression controls: local bone Y is up on facial controls.
        mo=lambda key:clip.morph(key,f)
        smile,blink=mo("笑い"),mo("まばたき")
        mouth=clamp(2.5*mo("あ")+1.5*mo("お")+mo("う")+.38*mo("い") + mo("え"))
        wide=clamp(.74+.35*mo("い")+.2*mo("にやり")-.65*(mo("う")+mo("お")),.38,1.1)
        put("voice",ID,V((0,.17 if mouth<.08 else 0,0)))
        put('smile',ID,V((0,0 if mouth<.08 else .165,0)))
        self.sc['voice']=(wide,.055+mouth,1.)
        self.debug['voice']=mouth
        self.debug['blink']=max(smile,blink)
        eyes=rot(clip.bone("両目",f))@FWD
        # Secondary motion from a lagged estimate, so seeking is independent of order.
        lag=rot(clip.bone("頭",max(0.,f-3.0)))
        err=(self.q['head'].inverted()@lag).to_euler()
        swing=edit.get('follow',1.)
        put('crest',Euler((.4*err.x*swing,.62*err.y*swing,.5*err.z*swing)).to_quaternion())
        put('pendant',Euler((0,.22*err.y*swing,0)).to_quaternion())
        for s,side,jp in SIDES:
            def k(n):return n+'.'+side
            h=clamp(1-max(smile,blink,mo('ウィンク' if side=='L' else 'ウィンク右')),.035,1.)
            put(k('eye'),ID,V((0,.24 if h<.35 else 0,0)))
            put(k('lid'),ID,V((0,0 if h<.35 else .25,0)))
            self.sc[k('eye')]=(1.,h,1.)
            put(k('pupil'),ID,V((eyes.x*.28,eyes.x*.088*s,eyes.z*.21)))
            put(k('brow'),Q((0,1,0),s*(.14*mo('真面目')-.05*smile)),Z*(mo('上')*.085-.04*(1-h)))
            put(k('lock'),Euler((clamp(-.13+swing*err.x*.5,-.46,.08),
                                     s*.05+clamp(err.y*swing*.3,-.12,.12),.18*err.z*swing)).to_quaternion())
    def endpoint(self,n):
        return self.p[n]+self.g[n]@self.r.vec[n]

def camera_pose(cam,f,rig):
    x,y,z,rx,ry,rz,d,angle=cam.camera(f)
    q=Euler((rx,rz,ry),'YXZ').to_quaternion()
    target=V((x*rig.leg,z*rig.leg,y+rig.dz*clamp(y/12)))
    return target+q@V((0,d,0)),q@Q(X,pi/2),angle

