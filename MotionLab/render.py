"""Encode from a project using Blender's FFmpeg, in a temporary in-memory scene."""
import bpy,sys,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import blender_compat as compat
p=argparse.ArgumentParser()
p.add_argument('dest',type=Path)
p.add_argument('--percent',type=int,choices=[25,50,75,100],default=100)
p.add_argument('--range',type=int,nargs=2)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
s=bpy.context.scene
if a.range:
    lo,hi=a.range
    if not s.frame_start<=lo<=hi<=s.frame_end:raise ValueError('Invalid frame range')
    s.frame_start,s.frame_end=lo,hi
out=a.dest.resolve()
if out.exists():raise FileExistsError(out)
if out.suffix.lower()!='.mp4':raise ValueError('Expected .mp4 output')
out.parent.mkdir(parents=True,exist_ok=True)
s.render.resolution_percentage=a.percent
s.render.filepath=str(out)
compat.set_video_output(s)
s.render.ffmpeg.format='MPEG4'
s.render.ffmpeg.codec='H264'
s.render.ffmpeg.constant_rate_factor='HIGH'
s.render.ffmpeg.ffmpeg_preset='GOOD'
if s.sequence_editor and any(strip.type=='SOUND' for strip in compat.sequence_strips(s.sequence_editor)):
    s.render.ffmpeg.audio_codec='AAC'
    s.render.ffmpeg.audio_bitrate=192
else:
    s.render.ffmpeg.audio_codec='NONE'
s.render.use_file_extension=True
bpy.ops.render.render(animation=True)
if not out.is_file() or out.stat().st_size<512:raise RuntimeError("Could not create the video")
