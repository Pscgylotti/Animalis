"""MMD motion data, independent of Blender. Units, axes and frame numbers here are native VMD.
sample() returns (X,Y,Z,qx,qy,qz,qw) for bones, (X,Y,Z,rx,ry,rz,distance,FOV) for cameras.
"""
from __future__ import annotations
import bisect, collections, functools, json, math, struct, unicodedata
from pathlib import Path

FPS=30
REST=(0.,0.,0.,0.,0.,0.,1.)
LINE=(20,20,107,107)

def name(s):
    if isinstance(s,bytes):
        s=s.split(b'\0',1)[0].decode('cp932','replace')
    return unicodedata.normalize("NFKC",s).strip()

@functools.lru_cache(maxsize=32768)
def bezier(points,t):
    """Find horizontal time on a cubic by bisection, then evaluate its vertical coordinate."""
    if t<=0 or t>=1 or (points[0]==points[1] and points[2]==points[3]):
        return t
    a,b,c,d=(max(0,min(x,127))/127 for x in points)
    lo,hi=0.,1.
    for _ in range(18):
        u=(lo+hi)*.5
        v=1.-u
        if u*(3*v*(a*v+c*u)+u*u)<t: lo=u
        else: hi=u
    return u*(3*v*(b*v+d*u)+u*u)

def norm(q):
    s=math.sqrt(sum(x*x for x in q))
    return tuple(x/s for x in q) if s>1e-9 else REST[3:]

def slerp(q,r,t):
    dot=sum(a*b for a,b in zip(q,r))
    if dot<0:
        r=tuple(-v for v in r)
        dot=-dot
    if dot>.9995: return norm(tuple(a+(b-a)*t for a,b in zip(q,r)))
    w=math.acos(min(1.,dot))
    c=math.sin((1-t)*w)/math.sin(w)
    d=math.sin(t*w)/math.sin(w)
    return tuple(c*a+d*b for a,b in zip(q,r))

class Track:
    def __init__(self,keys,kind='bone'):
        # For duplicate frame indices the last record wins.
        by_frame={f:(val,cp) for f,val,cp in keys}
        self.frames=sorted(by_frame)
        self.vals,self.cp=zip(*(by_frame[f] for f in self.frames))
        self.kind=kind

    def __call__(self,f):
        i=bisect.bisect_right(self.frames,f)
        if not i or i==len(self.frames) or f==self.frames[i-1]:
            return self.vals[max(0,i-1)]
        a,b=self.vals[i-1],self.vals[i]
        t=(f-self.frames[i-1])/(self.frames[i]-self.frames[i-1])
        if self.kind=='morph': return a+(b-a)*t
        k=self.cp[i]
        if self.kind=='camera':
            if self.frames[i]==self.frames[i-1]+1:return a
            return tuple(a[j]+(b[j]-a[j])*bezier(k[h],t) for j,h in enumerate((0,1,2,3,3,3,4,5)))
        pos=tuple(a[j]+(b[j]-a[j])*bezier(k[j],t) for j in range(3))
        return pos+slerp(a[3:],b[3:],bezier(k[3],t))

class Clip:
    def __init__(self,path):
        self.path=Path(path)
        self.bones={}
        self.morphs={}
        self.camera=None
        self.ik={}
        self.ortho=[]
        # Retain exact CP932 spelling (full-width digits and ＩＫ matter in MMD).
        self.raw={k:{} for k in ('bones','morphs','ik')}
        if self.path.suffix.lower()=='.json':
            doc=json.loads(self.path.read_text(encoding='utf8'))
            if doc.get("type")!="camera/1":raise ValueError("Expected camera/1")
            self.source=doc['title']
            self.camera=Track([(int(i), tuple(data), tuple(tuple(k) for k in cp)) for i,data,cp in doc['keys']],'camera')
        else:
            self._read()
        self.last=max((t.frames[-1] for t in self.tracks()),default=0)

    def tracks(self):
        yield from self.bones.values()
        yield from self.morphs.values()
        if self.camera: yield self.camera

    def _read(self):
        buf=self.path.read_bytes()
        if not buf.startswith(b'Vocaloid Motion Data 0002'):
            raise ValueError(f"{self.path.name}: expected VMD v2")
        self.source=name(buf[30:50])
        pos=50
        def unpack(fmt):
            nonlocal pos
            st=struct.Struct('<'+fmt)
            if pos+st.size>len(buf): raise ValueError(f"VMD truncated at {pos}")
            rec=st.unpack_from(buf,pos)
            pos+=st.size
            if not all(math.isfinite(x) for x in rec if isinstance(x,float)):
                raise ValueError('Non-finite VMD data')
            return rec
        def count():
            n=unpack("I")[0]
            if n>5_000_000: raise ValueError('Unreasonable VMD record count')
            return range(n)
        bones=collections.defaultdict(list)
        for _ in count():
            b,f,x,y,z,qx,qy,qz,w,p=unpack('15sI7f64s')
            self.raw['bones'][name(b)]=b.split(b'\0',1)[0]
            curves=tuple(tuple(p[i:16:4]) for i in range(4))
            bones[name(b)].append((f,(x,y,z)+norm((qx,qy,qz,w)),curves))
        self.bones={k:Track(v) for k,v in bones.items()}
        morphs=collections.defaultdict(list)
        if pos==len(buf):return
        for _ in count():
            b,f,a=unpack('15sIf')
            self.raw['morphs'][name(b)]=b.split(b'\0',1)[0]
            morphs[name(b)].append((f,a,None))
        self.morphs={k:Track(v,'morph') for k,v in morphs.items()}
        if pos==len(buf):return
        cams=[]
        for _ in count():
            f,d,x,y,z,rx,ry,rz,p,angle,ortho=unpack('I7f24sIB')
            cp=tuple((p[i],p[i+2],p[i+1],p[i+3]) for i in range(0,24,4))
            cams.append((f,(x,y,z,rx,ry,rz,d,float(angle)),cp))
            if ortho:self.ortho.append(f)
        if cams:self.camera=Track(cams,'camera')
        for fmt in ['I6f','IBf']:
            if pos==len(buf):return
            for _ in count():unpack(fmt)
        if pos==len(buf):return
        for _ in count():
            f,visible=unpack('IB')
            for _ in count():
                b,on=unpack('20sB')
                self.raw['ik'][name(b)]=b.split(b'\0',1)[0]
                self.ik.setdefault(name(b),[]).append((f,bool(on)))
        for arr in self.ik.values():arr.sort()

    def bone(self,b,f):
        tr=self.bones.get(name(b))
        return tr(f) if tr else REST

    def morph(self,b,f):
        tr=self.morphs.get(name(b))
        return tr(f) if tr else 0.

    def enabled(self,b,f):
        arr=self.ik.get(name(b),[])
        j=bisect.bisect_right(arr,(f,True))
        return arr[j-1][1] if j else True

    def summary(self):
        return dict(source=self.source,last_frame=self.last,fps=FPS,
                    bones=len(self.bones),bone_keys=sum(len(t.frames) for t in self.bones.values()),
                    morphs=len(self.morphs),morph_keys=sum(len(t.frames) for t in self.morphs.values()),
                    camera_keys=len(self.camera.frames) if self.camera else 0,
                    ortho_frames=self.ortho,ik_switches=sum(map(len,self.ik.values())))


def sample_grid(cfg,last,interval=None):
    """Inclusive VMD frame interval. Only whole output frames are emitted."""
    start,end=interval or (cfg.get('in',0),cfg.get('out',last))
    rate=float(cfg.get('rate',1))
    if (type(start) is not int or type(end) is not int or not 0<=start<=end<=1_000_000
        or not .15<=rate<=4):raise ValueError('Invalid source frame interval or rate')
    if (end-start)/rate>36000:raise ValueError('Please split long clips at 36k frames per build')
    return [start+i*rate for i in range(1+int((end-start)/rate+1e-8))],rate

def other_side(key):
    """Standard Japanese left/right prefixes + common asymmetric face shapes."""
    if key.startswith('左'):return '右'+key[1:]
    if key.startswith('右'):return '左'+key[1:]
    for wink in ('ウィンク','ウィンク2'):
        if key==wink:return key+'右'
        if key==wink+'右':return wink
    return key

def reflect(v):
    # Reflection M=diag(-1,1,1): X negates, and R' = M R M.
    x,y,z,a,b,c,w=v
    return (-x,y,z,a,-b,-c,w)

def mirror_actor(clip):
    """Reflect the actor across the YZ plane in place. Keep the original camera."""
    for kind in ('bones','morphs','ik'):
        before=getattr(clip,kind)
        if kind=='bones':
            for track in before.values():track.vals=tuple(reflect(k) for k in track.vals)
        setattr(clip,kind,{other_side(k):track for k,track in before.items()})
        raw=clip.raw[kind];after={}
        for key,buf in raw.items():
            dest=other_side(key)
            if dest in raw:after[dest]=raw[dest]
            elif key.startswith(('左','右')):after[dest]=dest[0].encode('cp932')+buf[2:]
            elif key!=dest:after[dest]=dest.replace('2','２').encode('cp932')
            else:after[dest]=buf
        clip.raw[kind]=after
    return clip

def write_dance(clip,frames,dest):
    """Bake character tracks to a standalone VMD v2 on a 30 Hz grid, with linear inter-frame curves.
    Excludes camera, lights, model visibility and self-shadow. Preserve IK enable/disable events.
    The rig's profile, corrective constraints and procedural details belong to the Blender pass.
    """
    if not clip.bones or not frames:raise ValueError('Empty actor')
    dest=Path(dest)
    if dest.suffix.lower()!='.vmd':raise ValueError('Expected a .vmd output')
    if dest.exists():raise FileExistsError(dest)
    if (len(clip.bones)+len(clip.morphs))*len(frames)>12000000:raise ValueError('Split the dance into shorter clips')
    lin=bytes([20]*8+[107]*8)
    curve=b''.join(lin[i:]+bytes(i) for i in range(4))
    def label(kind,key):
        raw=clip.raw[kind][key]
        limit=20 if kind=='ik' else 15
        if len(raw)>limit:raise ValueError('Track name too long for VMD: '+key)
        return raw
    def count(io,n):io.write(struct.pack('<I',n))
    def records(io,tracks,kind):
        at=io.tell();count(io,0);total=0
        is_bone=kind=='bones'
        fmt=struct.Struct('<15sI7f64s' if is_bone else '<15sIf')
        for name,track in tracks.items():
            key=label(kind,name)
            prev=None
            for j,f in enumerate(frames):
                val=track(f)
                # Keep both endpoints of every hold, including the initial/final frames.
                if prev==val and j+1<len(frames) and track(frames[j+1])==val:continue
                if is_bone: io.write(fmt.pack(key,j,*val,curve))
                else:io.write(fmt.pack(key,j,val))
                total+=1;prev=val
        end=io.tell();io.seek(at);count(io,total);io.seek(end)
        return total
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as io:
        io.write(struct.pack('<30s20s',b'Vocaloid Motion Data 0002',b'MotionLab'))
        bones=records(io,clip.bones,'bones')
        morphs=records(io,clip.morphs,'morphs')
        for _ in range(3):count(io,0)
        switches=[];last={}
        for j,f in enumerate(frames):
            curr={key:clip.enabled(key,f) for key in clip.ik}
            if curr!=last:switches.append((j,curr))
            last=curr
        count(io,len(switches))
        for frame,switch in switches:
            io.write(struct.pack('<IBI',frame,1,len(switch)))
            for k,on in switch.items():io.write(struct.pack('<20sB',label('ik',k),int(on)))
    return dict(bone_keys=bones,morph_keys=morphs,ik_frames=len(switches),frames=len(frames),
                source_first=frames[0],source_last=frames[-1],output=str(dest))
