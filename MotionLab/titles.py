"""A lightweight animated wordmark in camera space, visible during the silent lead-in."""
from art import *
from bake import action,multichannel
from dancer import star

def titlecam(col,cam,frames,lenses):
    root=obj('Opening · WAVEFILE',None,col)
    root.parent=cam
    root.empty_display_size=.02
    root.location=(0,0,-.38)
    title=obj('Title | artwork',None,col);title.parent=root;title.empty_display_size=.02
    title.rotation_euler[2]=.09
    g=Geo()
    def poly(coords,m,z=0):
        g.poly([(x,y,z) for x,y in coords],m)
    # Hand-lettered glyphs. Units are converted to normalized screen height.
    glyphs={
     'W':[[(0,1),(.27,1),(.34,.431),(.46,1),(.72,1),(.8,.431),(.918,1),(1.175,1),(.942,0),(.656,0),(.582,.51),(.461,0),(.154,0)]],
     'A':[[(0,0),(.318,1),(.625,1),(.93,0),(.64,0),(.47,.705),(.286,0)],[(.238,.183),(.26,.387),(.72,.387),(.767,.183)]],
     'V':[[(0,1),(.299,1),(.447,.331),(.626,1),(.91,1),(.606,0),(.276,0)]],
     'E':[[(0,1),(.725,1),(.725,.774),(.27,.774),(.27,.615),(.62,.615),(.62,.393),(.27,.393),(.27,.218),(.725,.218),(.725,0),(0,0)]],
     'F':[[(0,1),(.716,1),(.716,.773),(.27,.773),(.27,.6),(.614,.6),(.614,.366),(.27,.366),(.27,0),(0,0)]],
     'I':[[(0,1),(.279,1),(.279,0),(0,0)]],
     'L':[[(0,1),(.27,1),(.27,.242),(.658,.242),(.658,0),(0,0)]]}
    def banner(p,m,z):
        poly([((x+.13*y)*1.37,y*1.37,z)[:2] for x,y in p],m,z)
    for w,dy,m,z in [(0.,-.111,'203056',-.032),(0.,-.069,'ff525d',-.016),(0.,0.,'203056',0.)]:
        banner([(-3.47,-.688+dy),(3.46,-.688+dy),(3.49,.694+dy),(-3.47,.694+dy)],m,z)
    pos=-3.308
    for i,c in enumerate('WAVEFILE'):
        gl=glyphs[c]
        for path in gl:
            banner([(pos+x,y-.482) for x,y in path],'fffef4' if i<4 else 'ffdc50',.018)
        pos+=max(q[0] for q in gl[0])+.068
    banner([(-3.14,-.819),(.752,-.819),(.62,-1.207),(-3.25,-1.207)],'e84155',.025)
    for j in range(3):
        x=-3.84-j*.17
        banner([(x,.46),(x+.108,.46),(x+.108,-.399),(x,-.399)],'203056',-.04)
    for v,w,m in [(.88,.495,'203056'),(.861,.381,'ffdb4c'),(.861,.15,'fffef4')]:
        star(g,(4.59,1.17,.087+(.5-w)*.093),v*w*2,w*.878,m,None,Z,V((.14,1,0)),5)
    star(g,(5.35,.39,.0),.31,.102,'white',None,Z,V((0,1,0)),4)
    star(g,(5.24,1.86,.0),.205,.064,'white',None,Z,V((0,1,0)),4)
    plate=g.build('Title | lettering',col,smooth=False);plate.parent=title
    font=bpy.data.curves.new('Opening credits','FONT')
    font.body="MUSIC   LAMAZEP     /     MOTION   HINO"
    font.align_x='LEFT';font.align_y='CENTER'
    font.size=.0201
    font.shear=.11
    font.materials.append(material('fffdf3'))
    label=obj('Title | credits',font,col);label.parent=title
    label.location=(-.35,-.111,.007)
    def smoothstep(t):
        t=min(max(t,0.),1.)
        return t*t*(3-2*t)
    # Scale by frame height to cancel the moving focal length.
    act=action(root,'Opening · track')
    sc=[];xy=[]
    for f,lens in zip(frames,lenses):
        u=.38*24/lens
        gain=.922*(.90+.115*smoothstep(f/14)-.015*smoothstep((f-15)/10))*(1-smoothstep((f-99)/20))
        sc.append((gain*u,gain*u,gain*u))
        xy.append((u*(-.401-.042*(1-smoothstep(f/14))-.119*smoothstep((f-96)/23)),u*(.015+.023*sin(f*.032)),-.38))
    multichannel(act,'scale',sc,'Logo')
    multichannel(act,'location',xy,'Logo')

