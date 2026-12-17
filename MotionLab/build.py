"""Blender entry point. Start with blender -b --factory-startup --python-exit-code 1 -P build.py -- example/project.json"""
from pathlib import Path
import sys, json, argparse, math, bpy, shutil, subprocess, time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from mathutils import Quaternion as Q,Vector as V
from vmd import Clip, sample_grid, mirror_actor
from solver import Rig, Pose, camera_pose, SCALE, X,Z
import art,stage,bake,titles,cast_config,characters,studio_set,blender_compat as compat

def audio_envelope(path):
    """Optional FFmpeg; no need to install packages in Blender."""
    if path is None or not shutil.which('ffmpeg'):return []
    r=subprocess.run(['ffmpeg','-loglevel','error','-i',str(path),'-vn','-ac','1','-ar','24000','-f','f32le','-'],
                    capture_output=True,check=True)
    mono=np.frombuffer(r.stdout,dtype='<f4')
    mono=np.pad(mono,(400,1600))
    parts=np.lib.stride_tricks.sliding_window_view(mono,1600)[::800]
    spec=np.abs(np.fft.rfft(parts*np.hanning(1600),axis=1))
    bands=[]
    edges=[3,8,14,23,38,65,112,198,338,604]
    for a,b in zip(edges,edges[1:]):
        env=np.sqrt(np.mean(spec[:,a:b]**2,axis=1))
        lo,hi=np.percentile(env,[10,99])
        env=np.clip((env-lo)/max(hi-lo,.001),0,1)**.59
        for i in range(1,len(env)):env[i]=max(env[i],env[i-1]*.76)
        bands.append(env)
    return np.array(bands).T.tolist()

def collection(scene,label):
    c=bpy.data.collections.new(label);scene.collection.children.link(c);return c

def recipe(file,args):
    cfg=json.loads(file.read_text(encoding="utf-8-sig"))
    def asset(key):
        k=cfg.get(key)
        return (file.parent/k).resolve() if k else None
    actors=cast_config.resolve(cfg,file.parent)
    m=cast_config.read_body(asset('motion'))
    c=Clip(asset('camera')) if asset('camera') else None
    if c and not c.camera:raise ValueError("Camera has no keys")
    if c and c.ortho:raise ValueError('Orthographic VMD camera is not supported. Omit camera for full-body mode.')
    wav=args.audio.resolve() if args.audio else asset('audio')
    if args.audio_from and not args.mute:
        src=args.audio_from.resolve()
        with bpy.data.libraries.load(str(src),link=False) as (old,new):
            new.sounds=list(old.sounds[:1])
        if not new.sounds or not new.sounds[0].packed_file:raise ValueError('No packed song in --audio-from')
        sound=new.sounds[0]
        wav=Path(args.scratch)/Path(sound.filepath).name
        wav.write_bytes(sound.packed_file.data)
        bpy.data.sounds.remove(sound)
    if wav and not wav.is_file():
        if args.audio:raise FileNotFoundError(wav)
        print("No audio file: building silently")
        wav=None
    frames,rate=sample_grid(cfg,m.last,args.range)
    if rate!=1. or args.mute:wav=None
    return cfg,m,c,wav,frames,rate,actors

def add_audio(scene,wav,f0,n):
    if not wav or f0>n:return False
    seq=scene.sequence_editor_create()
    strips=compat.sequence_strips(seq)
    sound=strips.new_sound('Song · '+wav.stem,str(wav),1,int(f0))
    if sound.frame_final_end<1:
        strips.remove(sound);return False
    sound.frame_final_start=max(sound.frame_final_start,1)
    sound.frame_final_end=min(sound.frame_final_end,n+1)
    sound.sound.pack()
    sound.sound.filepath='//audio/'+wav.name
    return True

def camera(scene,col,c,rig,frames,poses,opening,study):
    def make(label):
        data=bpy.data.cameras.new(label)
        data.sensor_fit='VERTICAL';data.sensor_height=24
        data.clip_start=.012; data.clip_end=160
        o=art.obj(label,data,col);o.rotation_mode='QUATERNION'
        return o
    front=make('02 | Study · front')
    front.data.type='ORTHO'
    front.data.ortho_scale=(26+rig.dz)*SCALE
    front.location=(0,-5.25,(10.9+rig.dz*.5)*SCALE)
    front.rotation_quaternion=Q(X,math.pi/2)
    side=make('03 | Study · side')
    side.data.type='ORTHO';side.data.ortho_scale=front.data.ortho_scale
    side.location=(5.25,0,front.location.z)
    side.rotation_quaternion=Q(Z,math.pi/2)@front.rotation_quaternion
    scene.camera=front
    if not c:return front
    cam=make('01 | Show · animated')
    scene.camera=front if study else cam
    eye=[];rot=[];lenses=[]
    for f in frames:
        p,q,angle=camera_pose(c,f,rig)
        eye.append(p*SCALE);rot.append(q)
        lenses.append(12/math.tan(math.radians(max(1,min(175,angle))*.5)))
    a=bake.action(cam,'Camera · orbit')
    bake.multichannel(a,'location',eye,'Position')
    bake.multichannel(a,'rotation_quaternion',rot,'Look')
    bake.curve(bake.action(cam.data,'Camera · lens'),'lens',0,lenses,'Focal length')
    if opening and frames[0]<119:
        titles.titlecam(col,cam,frames,lenses)
    return cam

def scene_setup(cfg,opt):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene; scene.name='WAVE | Stage'
    scene.render.engine=compat.eevee_engine(scene)
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.compression=15
    delivery=cfg.get('delivery',{})
    scene.eevee.taa_render_samples=delivery.get('samples',8)
    scene.render.resolution_x=int(delivery.get('width',1920))
    scene.render.resolution_y=int(delivery.get('height',1080))
    if scene.render.resolution_x*9!=scene.render.resolution_y*16:raise ValueError('Use 16:9 for this stage')
    scene.render.resolution_percentage=100
    scene.render.fps=30;scene.render.fps_base=1
    scene.view_settings.view_transform='Standard'
    scene.render.use_persistent_data=True
    scene.render.filepath='//frames/'
    scene.render.use_file_extension=True
    scene.render.dither_intensity=.5
    scene.sync_mode='AUDIO_SYNC'
    bpy.context.preferences.filepaths.save_version=0
    return scene

def main(args):
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    path=args.recipe.resolve()
    cfg,m,c,wav,frames,rate,actors=recipe(path,args)
    src0=int(frames[0]);n=len(frames)
    studio=cfg.get('stage','studio' if len(actors)>1 else 'island')=='studio'
    scene=scene_setup(cfg,args)
    scene.frame_start=1;scene.frame_end=n
    scene['source_start']=src0;scene['source_rate']=rate
    scene['reference']=cfg['title']
    if 'actors' in cfg or 'model' in cfg:scene.name=cfg['title']
    if cast_config.uses_example(path,cfg,actors):
        scene['motion_credit']='WAVEFILE / hino / sm13147122 — original choreography sm12016176 — non-commercial only'
    if cfg.get('credit'):
        scene['motion_credit']=(scene.get('motion_credit','')+' '+str(cfg['credit'])).strip()
    delay=int(cfg.get("audio_at",0))
    cameras=collection(scene,'02   CAMERAS • show and study')
    deck=collection(scene,'03   SET • '+('portrait studio' if studio else 'radio island'))
    has_audio=add_audio(scene,wav,delay+1-src0,n)
    cutframes=[0]
    if c:
        cutframes+=[k for prev,k in zip(c.camera.frames,c.camera.frames[1:]) if k-prev==1]
    sources={((path.parent/cfg['motion']).resolve(),False):m}
    groups=[]
    roster=[]
    for i,actor in enumerate(actors):
        key=actor['id']
        model=collection(scene,'01   '+key+' • rig and wardrobe')
        groups.append(model)
        source=(path.parent/actor['motion']).resolve()
        mirrored=actor['mirror']
        if (source,mirrored) not in sources:
            clip=cast_config.read_body(source)
            if mirrored:mirror_actor(clip)
            sources[source,mirrored]=clip
        clip=sources[source,mirrored]
        offset=actor['source_offset']
        grid=[f+offset for f in frames]
        if grid[0]<0:raise ValueError('Negative source frame for '+key)
        rig=Rig(actor['profile'])
        arm=characters.body(rig,model,actor,path.parent)
        t=time.time()
        print(f"Solving {key} / {n} frames",flush=True)
        poses=[Pose(rig,clip,f,actor['edit']) for f in grid]
        bake.animate(arm,poses,key+' | '+cfg['title']+' | retarget')
        parts=characters.attach(scene,arm,model,actor)
        sub='.' if not i else 'actors/%02d'%(i+1)
        record={**actor,'object':arm.name,'report':sub,'attachments':parts,
                'body_joints':len(rig.head),'joints':len(arm.data.bones)}
        roster.append(record)
        print(f"{key}: {len(arm.data.bones)} joints in {time.time()-t:.2f}s",flush=True)
        if not i:
            camera_rig=rig
            cam=camera(scene,cameras,c,rig,frames,poses,cfg.get('show_title',False),args.study)
            if (studio or len(actors)>1) and (not c or args.study):
                studio_set.portrait(scene,cameras,actors)
        if not args.no_analysis:
            import metrics
            folder=out/sub
            folder.mkdir(parents=True,exist_ok=True)
            metrics.report(folder,clip,c,rig,grid,poses,cam,has_audio,
                           [f+offset for f in cutframes],rate,scene,record,arm,camera_rig)
            metrics.dump(folder/'source_project.json',cfg)
        del poses
    if args.plain:
        scene.world=bpy.data.worlds.new('Plain');scene.world.color=(.25,.46,.58)
    elif studio:
        centres=[(r['x']/SCALE,r['y']/SCALE) for r in actors]
        studio_set.decorate(scene,groups,deck,centres)
    else:
        stage.make(scene,deck,groups[0],frames,audio_envelope(wav),delay,groups[1:])
    if not args.no_analysis:
        metrics.dump(out/'actors.json',{'version':1,'primary':roster[0]['id'],'frames':n,
            'space':'local metres, world = translate(x,y,0) @ rotate_z(yaw degrees) @ local',
            'actors':roster})
    for i,f in enumerate(cutframes):
        if frames[0]<=f<=frames[-1]:
            scene.timeline_markers.new('S%02d'%(i+1),frame=1+math.ceil((f-src0)/rate))
    if has_audio and src0<=delay:scene.timeline_markers.new('Music',frame=delay+1-src0)
    ref=bpy.data.texts.new('CREDITS.txt')
    notes=Path(__file__).parent/'credits.txt'
    if notes.exists() and (cfg.get('example_credit') or 'sm13147122' in scene.get('motion_credit','')):ref.write('MotionLab example credits / WAVEFILE\n'+notes.read_text(encoding='utf-8'))
    ref.write('\n'+cfg['title']+'\n'+json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.overlay.show_overlays=False
            space.shading.type='SOLID'
            space.shading.light='FLAT'
            space.shading.color_type='MATERIAL'
            space.shading.show_backface_culling=True
            space.shading.show_object_outline=False
            space.region_3d.view_perspective='CAMERA'
            space.region_3d.view_camera_zoom=7
            space.region_3d.view_distance=3.
    scene.frame_set(1)
    dest=out/(args.name+'.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
    print(f"Saved {dest}",flush=True)
    if args.stills:
        if not all(1<=k<=n for k in args.stills):raise ValueError('Still frame outside animation')
        scene.render.resolution_percentage=args.percent
        folder=out/'stills';folder.mkdir(exist_ok=True)
        for k in args.stills:
            scene.frame_set(k)
            scene.render.filepath=str(folder/('%04d.png'%k))
            bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('recipe',type=Path)
    p.add_argument('--out',type=Path,default=Path('build'))
    p.add_argument('--name',default='WAVEFILE')
    p.add_argument('--range',type=int,nargs=2)
    p.add_argument('--stills',nargs='+',type=int)
    p.add_argument('--percent',type=int,default=50)
    p.add_argument('--audio',type=Path)
    p.add_argument('--audio-from',type=Path,help='Read packed song from a supplied .blend, no add-on needed')
    for k in ('mute','study','plain','no-analysis'):p.add_argument('--'+k,action='store_true')
    import tempfile
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.out.mkdir(parents=True,exist_ok=True)
    if args.audio_from and args.audio:p.error('Use only one audio input')
    if Path(args.name).name!=args.name:p.error('Use --out for the directory')
    with tempfile.TemporaryDirectory(dir=args.out.resolve()) as scratch:
        args.scratch=scratch
        main(args)

