"""Command line for agents and humans. Python 3.10+ standard library."""
from __future__ import annotations
import sys,argparse,json,subprocess,os,shutil,math,hashlib,base64
from pathlib import Path
import cast_config as cast
from vmd import Clip, sample_grid, mirror_actor, write_dance
ROOT=Path(__file__).resolve().parent
PROJECT=ROOT/'example'/'project.json'
REPORT=ROOT/'example'/'analysis'

def read(p):
    return Path(p).read_text(encoding="utf-8-sig")
def data(p):return json.loads(read(p))
def output(value):
    print(json.dumps(value,ensure_ascii=False,indent=2))
def blender():
    options=[os.getenv('BLENDER'),shutil.which('blender')]
    if sys.platform=='win32':
        for base in (Path(r'C:\ProgramPlatform\Designers'),Path(r'C:\Program Files\Blender Foundation')):
            if base.is_dir():
                for candidate in sorted(base.glob('Blender */blender.exe'),reverse=True):
                    options.append(str(candidate))
        options+=[r'C:\ProgramPlatform\Designers\Blender 4.4\blender.exe',
                  r'C:\Program Files\Blender Foundation\Blender 4.4\blender.exe']
    if sys.platform=='darwin':options.append('/Applications/Blender.app/Contents/MacOS/Blender')
    for x in options:
        if x and Path(x).is_file():return str(x)
    raise FileNotFoundError('Set BLENDER to the full Blender executable path (tested on 4.4.3 and 5.2 LTS).')

def run_blender(script,params,scene=None,quiet=False):
    args=[blender(),'-b','--factory-startup','--disable-autoexec']
    if scene:args.append(str(Path(scene).resolve()))
    args+=['--python-exit-code','1','-P',str(ROOT/script),'--',*map(str,params)]
    if quiet:
        result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if result.returncode:raise ValueError(result.stdout.decode('utf8','replace')[-1900:])
    else:subprocess.run(args,check=True)

def inspect(a):
    clip=Clip(a.file)
    res=clip.summary()
    res['sha256']=hashlib.sha256(a.file.read_bytes()).hexdigest()
    if a.tracks:
        res['tracks']={name:len(t.frames) for name,t in clip.bones.items() if len(t.frames)>1}
        res['expression_tracks']={name:len(t.frames) for name,t in clip.morphs.items() if len(t.frames)>1}
    if a.frame is not None:
        f=a.frame
        res['frame']=f
        res['bones_sample']={b:[round(x,6) for x in tr(f)] for b,tr in clip.bones.items() if len(tr.frames)>1}
        res['morphs_sample']={b:round(tr(f),5) for b,tr in clip.morphs.items() if abs(tr(f))>.0001}
        if clip.camera:res['camera_sample']=list(clip.camera(f))
    output(res)

def init(a):
    """Create a portable starter project with paths relative to its JSON."""
    if a.output.suffix.lower()!='.json':raise ValueError('Expected .json output')
    if a.output.exists():raise FileExistsError(a.output)
    def path(p):
        if not p.is_file():raise FileNotFoundError(p)
        try:return Path(os.path.relpath(p.resolve(),a.output.resolve().parent)).as_posix()
        except ValueError:return str(p.resolve())
    clip=Clip(a.file)
    if not any(b in clip.bones for b in ['左腕','右腕','センター','上半身']):
        raise ValueError('No standard Japanese body tracks')
    cfg={'title':a.title or a.file.stem,'motion':path(a.file),'in':0,'out':clip.last,'rate':1,
         'profile':{'arm':1,'leg':1,'headset':True},'edit':{'bounce':1,'follow':1,'rotation_deg':{}},
         'show_title':False,'delivery':{'width':1920,'height':1080,'samples':8}}
    if a.camera:
        c=Clip(a.camera)
        if not c.camera or c.ortho:raise ValueError('Provide a perspective camera clip or omit --camera')
        cfg['camera']=path(a.camera)
    if a.audio:
        cfg['audio']=path(a.audio);cfg['audio_at']=a.audio_at
    if a.credit:cfg['credit']=a.credit
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf8') as stream:json.dump(cfg,stream,ensure_ascii=False,indent=2)
    output({'file':str(a.output),'recipe':cfg})

def find(a):
    d=data(cast.report_path(a.report,a.actor)/'motion.json')
    hits=[e for e in d['events'] if (a.query.casefold() in (e['type']+' '+e['label']).casefold())
          and e['last']-e['first']+1>=a.min_frames]
    output({'hits':len(hits),'frames':'Blender, 1-based, inclusive','matches':hits[:a.limit]})

def like(a):
    """Pose distance in the horizontal pelvis basis. One match per separated time window."""
    if a.limit<1 or a.gap<1:raise ValueError('Use a positive --gap and --limit')
    report=cast.report_path(a.report,a.actor)
    d=data(report/'study.json')
    m=data(report/'motion.json')
    src=d['xyz_mm'];signal=d['signal'];n=len(src)
    if not 1<=a.frame<=n:raise ValueError('Frame outside clip')
    bones=[3,4,6,7,8,10,11,12,14,15,16,18,19,20]
    def feature(i):
        x=src[i];t=math.radians(signal[i][9]);c=math.cos(t);s=math.sin(t)
        center=[(x[3*13+k]+x[3*17+k])*.5 for k in range(3)]
        pose=[]
        for j in bones:
            dx=x[3*j]-center[0];dy=x[3*j+1]-center[1]
            pose.extend([c*dx+s*dy,c*dy-s*dx,x[3*j+2]-center[2]])
        pose.extend([signal[i][2]*80,signal[i][3]*80])
        if 'finger_curl' in d:pose.extend(2.5*v for v in d['finger_curl'][i])
        return pose
    v=[feature(i) for i in range(n)]
    def dist(i,j):return sum((u-t)**2 for u,t in zip(v[i],v[j]))/len(bones)
    def window(i):return max(0,min(n-1,i))
    q=a.frame-1
    scores=[]
    for i in range(n):
        if abs(i-q)<a.gap:continue
        d2=sum(w*dist(window(i+k),window(q+k)) for k,w in ((-4,.18),(0,.64),(4,.18)))
        scores.append((math.sqrt(d2),i))
    result=[]
    for d2,i in sorted(scores):
        if any(abs(i+1-j['frame'])<a.gap for j in result):continue
        result.append(dict(frame=i+1,source=round(m['source_start']+m['rate']*i,4),time=round(i/m['fps'],4),
                 distance=round(d2,2),tags=[e['label'] for e in m['events'] if e['first']<=i+1<=e['last']]))
        if len(result)>=a.limit:break
    penalty='contact and finger penalties' if 'finger_curl' in d else 'contact penalty'
    output(dict(query_frame=a.frame,lower_is_closer=True,method='3 poses, hip-relative joint RMS in mm plus '+penalty,matches=result))

def scan(a):
    import tempfile
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent.resolve()) as tmp:
        response=Path(tmp)/'info.json'
        params=[a.file,response,'--out',a.out,'--map',a.map]
        if a.list:params.append('--list')
        if a.armature:params+=['--armature',a.armature]
        if a.action:params+=['--action',a.action]
        if a.range:params+=['--range',*a.range]
        run_blender('scan_glb.py',params,quiet=True)
        answer=data(response)
    if not a.list:make_review(a.out,a.out/'review.html',None,announce=False)
    output(answer)

def compare(a):
    from compare import compare as align_clips
    output(align_clips(cast.report_path(a.reference,a.reference_actor),cast.report_path(a.candidate,a.actor),a.ref_range,a.range,a.mirror,a.samples,a.window,a.full))

def cut(a):
    """Build another project description, preserving references relative to the new location."""
    if a.output.suffix.lower()!='.json':raise ValueError('Expected .json output')
    if a.output.exists():raise FileExistsError(a.output)
    d=data(a.recipe)
    actors=cast.resolve(d)
    for item in [d,*d.get('actors',[])]:
        for k in ('motion','camera','audio','asset'):
            if item.get(k):
                asset=(a.recipe.resolve().parent/item[k]).resolve()
                try:item[k]=Path(os.path.relpath(asset,a.output.resolve().parent)).as_posix()
                except ValueError:item[k]=str(asset)
    if a.output.resolve()==a.recipe.resolve():raise ValueError('Please choose a new file')
    d.update({'in':a.first,'out':a.last,'rate':a.rate,'show_title':False})
    sample_grid(d,a.last)
    if a.front:d.pop('camera',None)
    tuning=a.mirror or any(k is not None for k in (a.arm,a.leg,a.follow,a.bounce))
    if len(actors)>1 and tuning and not a.actor:
        raise ValueError("Use --actor ID to edit one performer in a multi-actor cut")
    idx=actors.index(cast.select(actors,a.actor))
    item=d['actors'][idx] if 'actors' in d else d
    if a.mirror:item['mirror']=True
    for k in ('arm','leg','follow','bounce'):
        if getattr(a,k) is not None:
            item.setdefault('profile' if k in ('arm','leg') else 'edit',{})[k]=getattr(a,k)
    cast.resolve(d,a.output.resolve().parent)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf8') as stream:json.dump(d,stream,ensure_ascii=False,indent=2)
    output(dict(file=str(a.output),recipe=d))

def extract(a):
    d=data(a.recipe)
    actors=cast.resolve(d)
    if len(actors)>1 and not a.actor:
        raise ValueError('Use --actor ID for a multi-actor project')
    subject=cast.select(actors,a.actor)
    parent=a.recipe.resolve().parent
    c=cast.read_body(parent/subject['motion'])
    mirror=subject['mirror'] or a.mirror
    if mirror:mirror_actor(c)
    last=c.last if d['motion']==subject['motion'] else cast.read_body(parent/d['motion']).last
    frames,rate=sample_grid(d,last)
    frames=[f+subject['source_offset'] for f in frames]
    res=write_dance(c,frames,a.output)
    res.update(actor=subject['id'],mirror=mirror,rate=rate,space='character VMD before Blender rig corrections',fps=30)
    output(res)

def build(a):
    cast.resolve(data(a.recipe),a.recipe.resolve().parent)
    if a.audio and a.audio_from:raise ValueError('Use either --audio or --audio-from')
    if a.stills and not 1<=a.percent<=100:raise ValueError('Use --percent 1..100 for stills')
    params=[a.recipe,'--out',a.out,'--name',a.name]
    for k in ['study','mute','plain','no_analysis']:
        if getattr(a,k):params.append('--'+k.replace('_','-'))
    if a.audio:params+=['--audio',a.audio]
    if a.audio_from:params+=['--audio-from',a.audio_from]
    if a.stills:params+=['--stills',*a.stills,'--percent',a.percent]
    run_blender('build.py',params)
    if not a.no_analysis:
        make_review(a.out,a.out/'review.html',a.name+'.mp4')

def verify(a):
    if a.every<1:raise ValueError('Use a positive sample stride')
    ext=a.file.suffix.lower()
    if ext=='.glb':run_blender('check_glb.py',[a.file,a.report,'--every',a.every])
    elif ext=='.blend':run_blender('check_blend.py',[a.report,'--every',a.every],a.file)
    else:raise ValueError('Expected .blend or .glb')

def check_review(a):
    if a.every<1:raise ValueError('Use a positive sample stride')
    if not 1<=a.percent<=100:raise ValueError('Use --percent 1..100 for findingFrames')
    if a.file is not None:
        if a.file.suffix.lower()!='.blend':raise ValueError('Expected a .blend scene for live camera & findingFrames review')
        params=[a.report,'--every',a.every,'--percent',a.percent,'--max-frames',a.max_frames]
        if a.out:params+=['--out',a.out]
        if a.no_frames:params.append('--no-frames')
        if a.strict:params.append('--strict')
        run_blender('check_review.py',params,a.file)
        return
    import review_core
    result=review_core.analyze_report(a.report,every=a.every)
    out_dir=(a.out or a.report).resolve()
    out_dir.mkdir(parents=True,exist_ok=True)
    dest=out_dir/'check-review.json'
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    output(result)
    if a.strict and not result['ok']:
        raise ValueError(f"check-review failed with {result['counts']['error']} error(s)")

def viewer(a):
    import viewer as player
    output(player.make(a.file,a.output,a.report,a.frame))

def glb(a):
    params=[a.output]
    if a.actor:params+=['--actor',a.actor]
    if a.rest:params.append('--rest')
    run_blender('export_glb.py',params,a.file)

def make_review(report,dest,video,embed=False,announce=True,actor=None):
    recipe=report/'source_project.json'
    if embed:
        path=Path(video)
        if path.suffix.lower()!='.mp4':raise ValueError('Embedding requires an .mp4 file')
        video='data:video/mp4;base64,'+base64.b64encode(path.read_bytes()).decode('ascii')
    rows=cast.reports(report)
    first=cast.select(rows,actor)
    def study(row):
        folder=report/row['report']
        return {'summary':data(folder/'motion.json'),'curve':data(folder/'study.json')}
    context={**study(first),'video':video,'recipe':data(recipe if recipe.is_file() else PROJECT),
             'others':[study(row) for row in rows if row!=first]}
    string=json.dumps(context,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    page=read(ROOT/'studio.html').replace('__STUDY__',string)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(page,encoding='utf8')
    if announce:output({'review':str(dest)})

def parser():
    p=argparse.ArgumentParser(description='MotionLab • local VMD study tools')
    sub=p.add_subparsers(dest='command',required=True)
    def cmd(name,fn,help):
        a=sub.add_parser(name,help=help)
        a.set_defaults(run=fn)
        if name in ('find','like','compare','extract','glb','cut','review'):
            a.add_argument('--actor',help='Actor id for this operation. For compare, select the candidate actor.')
        return a
    cmd('catalog',lambda x:output(cast.catalog()),'List available models, mount points and attachment parameters.')
    a=cmd('validate',lambda x:output(cast.validate(x.recipe)),'Preflight a JSON project, motion tracks and camera without launching Blender.')
    a.add_argument('recipe',type=Path)
    a=cmd('inspect',inspect,'Read VMD v2 or camera JSON. --frame uses VMD numbering.')
    a.add_argument('file',type=Path,nargs='?',default=PROJECT.parent/'dance.vmd')
    a.add_argument('--frame',type=float)
    a.add_argument('--tracks',action='store_true')
    a=cmd('init',init,'Create a project from your own standard MMD dance VMD.')
    a.add_argument('file',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--camera',type=Path);a.add_argument('--title');a.add_argument('--credit')
    a.add_argument('--audio',type=Path);a.add_argument('--audio-at',type=int,default=0)
    a=cmd('find',find,'Search action spans by type or Chinese label.')
    a.add_argument('query')
    a.add_argument('--min-frames',type=int,default=1)
    a.add_argument('--report',type=Path,default=REPORT)
    a.add_argument('--limit',type=int,default=10)
    a=cmd('like',like,'Find similar postures by Blender frame index.')
    a.add_argument('frame',type=int)
    a.add_argument('--report',type=Path,default=REPORT)
    a.add_argument('--limit',type=int,default=5)
    a.add_argument('--gap',type=int,default=30)
    a=cmd('scan',scan,'Study a skinned GLB action using Blender, with no VMD input.')
    a.add_argument('file',type=Path);a.add_argument('--out',type=Path,default=Path('study'))
    a.add_argument('--map',type=Path,default=PROJECT.parent/'sola-map.json')
    a.add_argument('--armature');a.add_argument('--action')
    a.add_argument('--list',action='store_true')
    a.add_argument('--range',type=int,nargs=2,help='Frame numbers of the imported action at 30 fps')
    a=cmd('compare',compare,'Align two analysis directories and compare body directions. All ranges in Blender frame indices.')
    a.add_argument('candidate',type=Path)
    a.add_argument('--reference',type=Path,default=REPORT)
    a.add_argument('--reference-actor')
    a.add_argument('--ref-range',type=int,nargs=2)
    a.add_argument('--range',type=int,nargs=2)
    a.add_argument('--mirror',action='store_true',help='Unmirror the candidate before comparison')
    a.add_argument('--samples',type=int,default=360)
    a.add_argument('--window',type=float,default=.2)
    a.add_argument('--full',action='store_true')
    a=cmd('cut',cut,'Make a new recipe. Range in original VMD frames (zero-based, inclusive).')
    a.add_argument('first',type=int);a.add_argument('last',type=int)
    a.add_argument('output',type=Path);a.add_argument('--recipe',type=Path,default=PROJECT)
    a.add_argument('--rate',type=float,default=1.)
    a.add_argument('--front',action='store_true')
    a.add_argument('--mirror',action='store_true')
    for k in ('leg','arm','bounce','follow'):a.add_argument('--'+k,type=float)
    a=cmd('extract',extract,'Write a standalone, sampled VMD v2 dancer clip (no camera or sound).')
    a.add_argument('recipe',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--mirror',action='store_true')
    a=cmd('build',build,'Bake new Blender scene and write analysis files.')
    a.add_argument('recipe',nargs='?',type=Path,default=PROJECT)
    a.add_argument('--name',default='WAVEFILE')
    a.add_argument('--out',type=Path,default=Path('build'))
    a.add_argument('--stills',type=int,nargs='+')
    a.add_argument('--percent',type=int,default=50)
    a.add_argument('--audio',type=Path)
    a.add_argument('--audio-from',type=Path)
    for k in ['study','mute','plain','no-analysis']:a.add_argument('--'+k,action='store_true')
    a=cmd('verify',verify,'Reopen a MotionLab .blend or .glb to check its saved action.')
    a.add_argument('file',type=Path)
    a.add_argument('--report',type=Path,default=REPORT)
    a.add_argument('--every',type=int,default=1)
    a=cmd('check-review',check_review,'Run automated motion/staging diagnostics, attach inspector telemetry, and optionally save one plain findingFrame per finding time.')
    a.add_argument('file',type=Path,nargs='?',help='Optional .blend scene for live camera framing checks and findingFrames PNG export.')
    a.add_argument('--report',type=Path,default=REPORT)
    a.add_argument('--out',type=Path,help='Directory for check-review.json and finding_frames/ (defaults to --report).')
    a.add_argument('--every',type=int,default=1)
    a.add_argument('--percent',type=int,default=50)
    a.add_argument('--max-frames',type=int,default=12)
    a.add_argument('--no-frames',action='store_true',help='Skip rendering findingFrames PNGs even when a .blend scene is provided.')
    a.add_argument('--strict',action='store_true',help='Exit non-zero if any error-severity finding is detected.')
    a=cmd('review',lambda x:make_review(x.report,x.output,x.movie,x.embed,actor=x.actor),'Create a local interactive study.')
    a.add_argument('output',type=Path);a.add_argument('--movie',default='WAVEFILE.mp4')
    a.add_argument('--embed',action='store_true',help='Embed --movie MP4 in the page instead of using an HTML-relative URL')
    a.add_argument('--report',type=Path,default=REPORT)
    a=cmd('glb',glb,'Export all actors or one centred --actor, with simplified materials.')
    a.add_argument('file',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--rest',action='store_true',help='Export one centred 64-joint rest model without its action or attachments')
    a=cmd('viewer',viewer,'Pack a MotionLab GLB with actor switches and an offline 3D player.')
    a.add_argument('file',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--report',type=Path,required=True);a.add_argument('--frame',type=int,default=1)
    a=cmd('render',lambda x:run_blender('render.py',[x.output,'--percent',x.percent]+(['--range',*x.range] if x.range else []),x.file),'Render H.264 with Blender. --range uses Blender frame indices.')
    a.add_argument('file',type=Path);a.add_argument('output',type=Path)
    a.add_argument('--percent',type=int,choices=[25,50,75,100],default=100)
    a.add_argument('--range',type=int,nargs=2)
    return p

def main(argv=None):
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf8')
    a=parser().parse_args(argv)
    try:a.run(a)
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
        print(json.dumps({'error':str(e)},ensure_ascii=False),file=sys.stderr)
        sys.exit(1)

if __name__=='__main__':
    main()

