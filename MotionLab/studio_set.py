"""Arched rehearsal room with a front and a rear view."""
import bpy
import dancer, stage
from art import Geo, obj, V, Z, FWD

def decorate(scene,actors,col,centres):
    world=scene.world=bpy.data.worlds.new('Peppermint')
    world.color=(.13,.61,.71)
    # The backdrop carries two arches and staggered pinstripes.
    g=Geo()
    g.box((0,0,-.808),(200,210,1.012),'76d4cf')
    g.box((0,23,19),(120,.1,44),'3ab9cc')
    for i in range(-19,20):
        g.box((i*3,22.7,18),(.073,.08,44),'64ccda')
    for x,y in centres:
        for i,(m,r) in enumerate([('ddfff2',11.27),('1a94ae',11.16),('80e3dd',10.85),
                         ('eefff3',10.54),('a6ede2',10.32),('c2f4e6',9.77)]):
            z=13.6
            g.disk((x,21-i*.11,z),r,.09,FWD,m,n=104)
            g.box((x,21-i*.11,5.42),(r*2,.09,16.361),m)
        for k in range(4):
            x1=x+(-1 if k%2==0 else 1)*(6.63+k*.24)
            z1=10.5+k*2.79
            dancer.star(g,V((x1,19,z1)),.57+k*.041,.182,'ffffff',None,n=4)
        for k in range(6):
            g.ball((x+7.77*(-1)**(k//3),19.5,7.9+.6*(k%3)),.101,'f1ffff')
    g.box((0,18,.62),(80,.52,1.61),'34acc2')
    g.box((0,17.72,1.51),(80,.68,.18),'fff7cf')
    for k in range(-30,31):
        g.box((k*1.32,17.54,.46),(.873,.22,.813),'76dce0')
    g.build('Arched studio',col,smooth=False)
    for idx,(x,y) in enumerate(centres):
        g=Geo()
        pos=V((x,y+.64,0))
        g.disk(pos-Z*.205,11.393,.237,Z,'12778a',n=128)
        g.disk(pos-Z*.103,11.312,.201,Z,'effff5',n=128)
        g.disk(pos-Z*.062,10.898,.122,Z,'c8f1ed',n=128)
        g.ring(pos,10.031,.029,Z,'78cdc7',n=128)
        g.ring(pos,10.43,.041,Z,'f2ffff',n=128)
        g.build('Studio floor '+str(idx+1),col)
    stage.shadow(col,[o for grp in actors for o in grp.objects])

def portrait(scene,col,roster):
    xs=[item['x'] for item in roster]
    ys=[item['y'] for item in roster]
    cx=(min(xs)+max(xs))*.5
    cy=(min(ys)+max(ys))*.5
    size=max(4.02,max(xs)-min(xs)+2.06,4.02+.28*(max(ys)-min(ys)))
    data=bpy.data.cameras.new('Dual portrait')
    cam=obj('Front / motion review',data,col)
    data.type='ORTHO';data.ortho_scale=size;data.clip_start=.01
    cam.location=(cx,min(ys)-6.5,1.963);cam.rotation_euler=(V((cx,cy,.904))-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=cam
    # Secondary camera can be selected manually in Blender.
    other=obj('Rear / attachment review',data.copy(),col)
    other.data.ortho_scale=size+.21
    other.location=(cx,max(ys)+1.29,1.074)
    other.rotation_euler=(V((cx,cy,.83))-other.location).to_track_quat('-Z','Y').to_euler()
    other.data.clip_end=max(ys)-min(ys)+4
    return cam
