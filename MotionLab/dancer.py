"""Sola • a new character built from lofts, curved strips and painted face geometry.
No external model or texture files. The rest coordinates assume the included A-pose adapter.
"""
from art import *
from solver import SIDES,SOLE


def feet(r,arm,col):
    g=Geo()
    for s,side,_ in SIDES:
        a,b,c=['%s.%s'%(stem,side) for stem in ['thigh','shin','boot']]
        hip,knee,ankle=[r.head[n] for n in [a,b,c]]
        pts=[]
        for t,ru,rv in [(-.11,.52,.6),(-.035,.762,.87),(.06,.755,.832),(.16,.731,.794),
             (.36,.671,.708),(.54,.591,.646),(.721,.504,.535),(.88,.429,.483),(.96,.417,.436),(1.,.424,.453)]:
            pts.append((*(hip.lerp(knee,t)),rv,ru))
        for t,rx,ry,cy in [(.07,.417,.463,0),(.18,.468,.522,.079),(.31,.496,.563,.124),(.38,.485,.556,.14),
            (.49,.457,.492,.125),(.62,.355,.424,.104),(.81,.311,.342,.084),(1,.334,.359,.04)]:
            pts.append((*(knee.lerp(ankle,t)+V((0,cy,0))),ry,rx))
        def weight(i,j):
            if i<4:return blend('pelvis',a,(.08,.49,.84,1.)[i])
            return blend(a,b,clamp((i-7)/4))
        g.tube(pts,lambda i,j: 'coal' if i>6 else 'night',weight,24,axis=(0,1,0))
        # Oversized running shorts.
        g.tube([(*hip.lerp(knee,t),ry,rx) for t,rx,ry in [
             (-.14,.63,.81),(.01,.897,1.029),(.18,.949,1.048),(.27,.951,1.062),(.307,.966,1.07),
             (.35,.945,1.076),(.37,.926,1.062),(.38,.73,.809)]],
             lambda i,j: ('night','ocean','ocean','marine','teal','lemon','night')[i] if (j not in 
             ((14,15) if s==1 else (4,5))) else 'ivory',
             lambda i,j:blend('pelvis',a,(.1,.57,.86,1,1,1,1,1)[i]),22)
        g.tube([(*knee.lerp(ankle,t),ry,rx) for t,rx,ry in [
             (.384,.532,.72),(.439,.561,.675),(.481,.518,.63),(.51,.506,.6),(.589,.467,.544),
             (.64,.448,.504),(.721,.407,.483),(.865,.403,.417)]],
             lambda i,j:('night','ivory','teal','ivory','honey','ivory','ivory')[i],b,22)
    g.build('11 · Track shorts & leggings',col,arm,.021)
    for s,side,_ in SIDES:
        g=Geo((s*.875,0,0))
        boot='boot.'+side
        # Sole with beveled toe and heel. Horizontal sections are superellipses.
        g.loft(SOLE,lambda i,j:('night','night','teal','ivory','lemon')[i],boot,32,.71)
        g.loft([(.502,.532,1.417,-.847),(.715,.567,1.423,-.839),(.843,.553,1.255,-.698),
                (1.025,.527,.966,-.415),(1.266,.517,.726,-.171),(1.44,.511,.596,-.058),
                (1.68,.57,.631,-.014),(1.764,.592,.66,-.014),(1.962,.555,.596,.023),(2.0,.50,.545,.02)],
                lambda i,j:('soda','soda','cherry','red','soda','honey','night','night','teal')[i],boot,32,.88)
        g.ball((0,-1.793,.699),(.524,.486,.218),'ivory',boot,24,10)
        g.disk((.521*s,-.282,1.10),.332,.097,(s,0,0),'deep',boot,28,.021)
        star(g,(.579*s,-.282,1.1),.244,.118,'lemon',boot,(s,0,0))
        for j in range(3):
            pos=V((0,-1.452+j*.227,.994+.136*j))
            g.tube([(*(pos+V((x*.4,-.144*abs(x),-.106*abs(x)))),.052) for x in (-1,-.7,0,.7,1)],
                   'ivory',boot,8,div=2)
        g.tube([(-.16,.51,1.354,.104),(-.11,.66,1.67,.092),(0,.65,2.235,.115),(.11,.476,1.75,.082)],
               'honey',boot,8,div=2)
        g.build('12 · High tops '+side,col,arm,.017)
def make(r,arm,col,headset=True,crest=True):
    face(r,arm,col)
    hair(r,arm,col,crest)
    if headset:accessory(r,arm,col)
    body(r,arm,col)
    feet(r,arm,col)


def accessory(r,arm,col):
    g=Geo(Z*r.dz)
    b='head'
    # Satin headset with articulated brass hinge and turquoise enamel accents
    for i,(radius,w,d,mat) in enumerate([(1.935,.22,.10,'night'),(2.022,.175,.057,'honey'),(2.065,.04,.019,'sun')]):
        g.tube([(radius*cos(t*pi/40),.04,18.44+radius*sin(t*pi/40),w,d) for t in range(41)],
               mat,b,n=12,axis=(0,1,0))
    for s,side,jp in SIDES:
        axis=V((s,-.15,0)).normalized()
        p=V((s*1.77,-.13,17.99))
        for dx,rad,h,m in [(-.097,.63,.45,'night'),(.16,.63,.27,'honey'),(.301,.54,.12,'lemon'),(.367,.437,.04,'deep')]:
            g.disk(p+axis*dx,rad,h,axis,m,b,n=40,bevel=.09)
        g.ring(p+axis*.394,.36,.027,axis,'cyan',b)
        star(g,p+axis*.402,.304,.151,'sun',b,axis)
        g.ball((s*1.903,-.04,18.726),(.189,.28,.24),'honey',b)
        g.ball((s*1.893,-.312,18.738),.074,'ivory',b)
    g.build("05 · Solar headset",col,arm,.016)
    g=Geo(Z*r.dz)
    # Two enamel pins and an asymmetric star slide.
    for i in range(2):
        p=V((1.22+.016*i,-1.357,19.23-i*.196))
        vec=V((.17,.165,.07))
        g.tube([(*(p-vec*1.12),.025),(*(p-vec),.065),(*(p+vec),.065),(*(p+vec*1.12),.025)],'ivory' if i else 'lemon',b)
    p=V((-1.22,-1.562,18.962));n=V((-.568,-.82,0)).normalized()
    star(g,p,.324,.17,'aub',b,n,angle=-.2)
    star(g,p+n*.014,.285,.141,'lemon',b,n,angle=-.2)
    g.ball(p+n*.038,.065,'white',b)
    g.build('06 · Shooting star',col,arm)

def body(r,arm,col):
    o=Z*r.dz
    g=Geo(o)
    # Turtleneck, waist and concert jacket.
    g.loft([(15.72,.51,.5),(16.12,.41,.4),(16.49,.384,.38),(16.99,.41,.43),(17.2,.48,.45)],
           'peach',lambda i,j:blend('chest','neck',i/2),28)
    g.loft([(10.126,1.35,.851),(10.41,1.52,.965),(10.93,1.56,.999),(11.41,1.45,.932),(11.83,1.19,.834),
             (12.75,1.055,.728,-.11),(13.3,1.124,.78,-.16),(14.05,1.29,.916,-.2),(14.9,1.51,.903,-.15),
             (15.44,1.5,.853,-.09),(15.838,1.22,.67),(16.1,.544,.51)],
           'night',lambda i,j:blend('pelvis','spine',clamp((i-5)*.51)) if i<8 else 'chest',40)
    g.loft([(15.78,.54,.53),(16.16,.527,.52),(16.27,.511,.51),(16.32,.478,.46)],
           lambda i,j:('night','cyan','night')[i],'chest',36)
    g.loft([(11.50,1.33,.906,-.015),(11.58,1.34,.921,-.015),(11.81,1.26,.902,-.017),(11.87,1.245,.88,-.022)],
            lambda i,j:('lemon','honey','ivory')[i],'pelvis')
    g.disk((0,-.922,11.68),.233,.089,FWD,'night','pelvis',24,.028)
    g.disk((0,-.98,11.68),.132,.081,FWD,'cyan','pelvis',24,.019)
    g.build("07 · Midnight suit",col,arm,.023)
    g=Geo(o)
    profile=[(12.28,1.255,.941,-.105),(12.37,1.29,.96,-.105),(12.59,1.29,.96,-.105),
        (12.686,1.325,1.,-.105),(12.87,1.49,1.093,-.075),(13.21,1.42,1.042,-.112),
        (13.51,1.383,.998,-.146),(14.049,1.46,1.116,-.185),(14.61,1.572,1.22,-.18),(14.96,1.633,1.183,-.15),
        (15.41,1.592,1.03,-.077),(15.79,1.44,.864,-.022),(15.98,1.18,.795),(16.155,.72,.618),(16.20,.54,.56)]
    def jacket(i,j):
        if i<4:return ['night','teal','ivory','marine'][i]
        if j in (31,32):return 'night'
        if j in (30,33):return 'cyan'
        if i>=11:return 'teal'
        if j<20:return 'teal'
        return 'ivory'
    # Front = indices 31/32 on a 42-faced ring.
    g.loft(profile,jacket,lambda i,j:blend("pelvis","spine",(.4,.45,.49,.6,.73,.88,1)[i]) if i<7 else blend("spine","chest",(i-6)*.42),n=42)
    for s,side,_ in SIDES:
        g.tube([(.36*s,-.38,16.234,.09),(.91*s,-.628,16.03,.155),(.67*s,-1.04,15.67,.174),
                (.334*s,-1.298,15.13,.066),(.03*s,-1.345,14.925,.024)],'honey','chest',10,X,4)
        g.tube([(.86*s,-.634,16.01,.034),(1.015*s,-.814,15.83,.024),(.624*s,-1.168,15.38,.022)],
               'sun','chest',8,X,3)
    g.disk((0,-1.42,14.91),.224,.095,FWD,'honey','chest',24,.025)
    g.disk((0,-1.48,14.91),.145,.05,FWD,'night','chest',24)
    g.disk((.906,-1.138,14.631),.37,.1,(.37,-.94,0),'ocean','chest',32)
    star(g,V((.927,-1.211,14.63)),.288,.139,'lemon','chest',(.37,-.94,0))
    # On the reverse, a crest via stepped medallions.
    g.disk((0,1.039,14.735),.849,.158,(0,1,0),'deep','chest',40,.04)
    g.ring((0,1.123,14.735),.734,.048,(0,1,0),'ivory','chest')
    star(g,V((0,1.135,14.735)),.61,.28,'honey','chest',(0,1,0))
    g.build('08 · Broadcast jacket',col,arm,.018)
    g=Geo()
    for s,side,_ in SIDES:
        def bone(t):return t+'.'+side
        a,b,c=bone('upper'),bone('lower'),bone('palm')
        sh,el,wr=[r.head[n] for n in (a,b,c)]
        sleeve=[]
        for pos,w in [(-.16,.235),(-.08,.476),(.03,.658),(.153,.726),(.235,.707),(.262,.72),
                 (.34,.71),(.397,.643),(.43,.642),(.55,.586),(.694,.554),(.80,.62),(.86,.533),(.935,.515),(1.,.529)]:
            sleeve.append((*sh.lerp(el,pos),w))
        for pos,w in [(.075,.55),(.195,.64),(.37,.668),(.51,.631),(.676,.648),(.744,.558),(.774,.408),
                 (.80,.413),(.853,.402),(.895,.398),(.973,.386),(.983,.305)]:
            sleeve.append((*el.lerp(wr,pos),w))
        def colorm(i,j):
            if i<4:return 'teal'
            if i in (4,7):return 'night'
            if i==5:return 'lemon'
            if i>=20:return ['marine','night','teal','ivory','teal','night'][min(5,i-20)]
            if i>7 and j in (2,3):return 'cyan'
            return 'ivory'
        def sleeve_weight(i,j):
            if i<4:return blend(bone('clavicle'),a,(.12,.46,.78,.95)[i])
            return blend(a,b,(i-12)/4)
        g.tube(sleeve,colorm,sleeve_weight,20)
        g.ball(el,(.463,.464,.444),'ivory',blend(a,b,.5))
        palm_axis=(wr-el).normalized()
        g.tube([(*(wr+palm_axis*t),z,x) for t,x,z in
                [(-.216,.16,.21),(.03,.173,.244),(.5,.178,.374),(.88,.151,.424),(1.134,.126,.384),(1.217,.044,.299)]],
                'peach',c,18)
        thumb=r.head[bone('thumb1')]
        # Thenar pad. The thumb root remains embedded when the hand is spread.
        g.tube([(*(wr+palm_axis*.44+V((0,-.17,-.07))),.171),(*(thumb+V((0,.09,.027))),.149),(*thumb,.116)],
               'peach',c,n=14)
        # Fingerless glove with open fingertips.
        g.tube([(*(wr+palm_axis*t),z,x) for t,x,z in
                [(-.215,.214,.275),(.06,.225,.276),(.169,.203,.295),(.56,.21,.418),(.715,.201,.465),(.78,.18,.433)]],
                lambda i,j: ('night','honey','night','ocean','teal')[i],c,20)
    g.build("09 · Sleeves & gloves",col,arm,.023)
    g=Geo()
    for s,side,_ in SIDES:
        for i,n in enumerate(['thumb','index','middle','ring','little']):
            seq=[n+str(j)+'.'+side for j in range(1,3 if i==0 else 4)]
            last='palm.'+side
            for j,b in enumerate(seq):
                v=r.vec[b];p=r.head[b]
                w=[.124,.099,.103,.098,.088][i]*(1-.075*j)
                g.ball(p,w,'peach',b,10,6)
                g.tube([(*(p+v*u),w*rad) for u,rad in [(-.096,.96),(.07,1.01),(.78,.94),(1.,.85)]],
                       'peach',b,n=10)
                if j==len(seq)-1:g.ball(p+v,w*.85,'peach',b,10,6)
                last=b
    g.build("10 · Hands",col,arm,.008)

def star(g,pos,R,r,mat,bone,normal=FWD,up=Z,n=5,angle=0):
    pos=V(pos);u=V(up).normalized();v=u.cross(V(normal)).normalized()
    pts=[]
    for i in range(n*2):
        a=i*pi/n+angle
        pts.append(pos+(u*cos(a)+v*sin(a))*(R if i%2==0 else r))
    g.poly(pts,mat,bone)

def face(r,arm,col):
    offset=Z*r.dz
    skull=Geo(offset)
    sections=[
      (16.775,.10,.19,-.54),(16.84,.38,.5,-.54),(17.0,.73,.88,-.30),
      (17.22,1.10,1.14,-.125),(17.49,1.40,1.29,-.015),
      (17.54,1.48,1.31),(17.76,1.48,1.31),(18.17,1.48,1.31),
      (18.50,1.48,1.31),(18.75,1.48,1.31),(19.1,1.39,1.31,.025),
      (19.4,1.15,1.15,.04),(19.7,.71,.95,.05),(19.85,.24,.41)]
    skull.loft(sections,'face','head',64,exp=.83)
    for s,side,jp in SIDES:
        skull.ball((1.39*s,-.05,17.75),(.27,.19,.36),'peach','head')
    skull.build('01 · Face',col,arm,.022)
    def plane(x):
        return -1.31*max(.001,1-abs(x/1.48)**(2/.83))**(.83/2)
    g=Geo(offset)
    # Patch on the curved face. d is separation from the skin in design units.
    def oval(x,z,w,h,d,m,b,tilt=0,arch=0,N=32):
        strips=[]
        for i in range(N+1):
            a=pi*(i/N-.5);dx=w*sin(a);dy=h*cos(a)
            xc=x+dx;zc=z+tilt*dx+arch*cos(a)**2
            strips.append([g.pt((xc,plane(xc)-d,zc+sign*dy),b) for sign in (-1,1)])
        for a,c in zip(strips,strips[1:]):
            g.face([a[0],c[0],c[1],a[1]],m)
    def stroke(s,pts,d,m,b):
        g.tube([(s*x,plane(x)-d,z,w) for x,z,w in pts],m,b,n=8,div=4)
    oval(0,17.38,.358,.152,.067,'lip','voice',arch=-.048)
    oval(0,17.32,.246,.084,.076,'tongue','voice',arch=-.039)
    oval(0,17.45,.242,.034,.083,'white','voice',arch=-.035)
    for s,side,jp in SIDES:
        eye='eye.'+side
        pup='pupil.'+side
        # Blush, cheek hatching and a single freckle
        oval(s*.888,17.592,.28,.073,.021,'cheek','head',s*.07)
        for i in range(3):
            x=.77+.102*i
            stroke(s,[(x-.018,17.566,.011),(x+.032,17.628,.011)],.034,'rouge','head')
        oval(s*1.13,17.665,.021,.023,.037,'lip','head')
        oval(s*.606,17.972,.437,.366,.034,'white',eye,s*.083,.016)
        oval(s*.592,18.004,.286,.359,.063,'eyeink',pup)
        oval(s*.592,17.983,.247,.320,.070,'183254',pup)
        oval(s*.592,17.90,.225,.233,.077,'007899',pup)
        oval(s*.592,17.83,.201,.161,.084,'22bdc9',pup)
        oval(s*.592,17.792,.127,.087,.089,'78f8e8',pup)
        oval(s*.592,18.05,.15,.244,.094,'232044',pup)
        oval(s*.592-.089,18.161,.094,.093,.103,'white',pup)
        oval(s*.592+.124,17.94,.036,.036,.105,'white',pup)
        oval(s*.592+.105,17.795,.06,.023,.104,'lima',pup,-.42*s)
        stroke(s,[(.148,18.05,.007),(.235,18.234,.034),(.455,18.364,.052),(.743,18.379,.065),
                  (.937,18.30,.083),(1.045,18.16,.069),(1.056,17.98,.028),(1.003,17.83,.004)],.106,'eyeink',eye)
        stroke(s,[(.926,18.245,.046),(1.066,18.32,.053),(1.17,18.454,.002)],.124,'eyeink',eye)
        stroke(s,[(1.029,18.168,.048),(1.133,18.21,.022),(1.19,18.265,.003)],.117,'eyeink',eye)
        stroke(s,[(.676,17.62,.004),(.873,17.687,.019),(.99,17.78,.012)],.058,'aub',eye)
        # This line stays when the eye shrinks during a blink.
        stroke(s,[(.20,18.56,.012),(.49,18.675,.036),(.753,18.69,.041),(1.,18.607,.003)],.067,'aub','brow.'+side)
        stroke(s,[(.194,17.951,.01),(.41,18.035,.036),(.665,18.066,.057),(.91,17.995,.05),(1.075,17.905,.007)],.08,'eyeink','lid.'+side)
        stroke(s,[(.851,18.008,.04),(1.018,18.03,.023),(1.084,18.109,.003)],.084,'eyeink','lid.'+side)
    stroke(1,[(-.242,17.414,.009),(-.12,17.361,.016),(.016,17.343,.021),(.146,17.352,.016),(.26,17.40,.009)],.099,'lip','smile')
    # Nose and smile corners
    g.ball((.003,-1.303,17.644),(.041,.035,.039),'peach','head',12,7)
    oval(.025,17.628,.024,.012,.051,'rouge','head')
    g.build('02 · Eyes, brows & vowels',col,arm,smooth=True)

def hair(r,arm,col,crest=True):
    o=Z*r.dz
    g=Geo(o)
    # Shaped bob with a cutout at the face.
    rows=[]
    profile=[(16.92,1.52,1.41,.40),(17.16,1.72,1.46,.39),(18.03,1.76,1.62,.28),
          (18.60,1.79,1.71,.18),(19.14,1.73,1.66,.14),(19.62,1.55,1.51,.14),
          (19.97,1.13,1.19,.14),(20.19,.65,.67,.14),(20.25,.015,.015,.14)]
    for i,(z,w,d,cy) in enumerate(profile):
        row=[]
        for j in range(72):
            ang=tau*j/72
            p=clamp((-sin(ang)-.20)*2.45)
            high=max(z,18.92+(1-abs(cos(ang)))*.26)
            p=p*p*(3-2*p)
            row.append(g.pt((w*cos(ang),cy+d*sin(ang),z+p*(high-z)+(.045*sin(ang*10) if i<2 else 0.)),'head'))
        rows.append(row)
    g.connect(rows,'rubine',caps=False)
    g.ball((0,.49,18.60),(1.63,1.46,1.63),'rose','head',40,20)
    # Broad locks framing the back of the head.
    for i in range(11):
        t=(i-5)*.3
        vv=V((sin(t),cos(t),0))
        u=Z.cross(vv)
        def sec(radius,z,w,d,sweep=0):
            return (*(vv*radius+u*sweep+V((0,.24,z))),w,d)
        g.tube([sec(.14,20.17,.1,.06),sec(1.04,19.88,.35,.19),sec(1.56,19.12,.39,.19),
                sec(1.67,18,.44,.213),sec(1.60,17.18+.16*cos(i*4),.37,.22,.05),
                sec(1.75,16.65+.18*cos(i*4),.05,.036,.24)],'candy' if i%3!=2 else 'rose',
                'head',12,u,div=4)
    # Long swept fringe with tapered tips.
    fringe=[
       ([(-.75,-.66,20,.27,.14),(-1.21,-1.04,19.48,.4,.20),(-1.47,-.95,18.56,.26,.14),(-1.5,-.73,17.83,.014,.014)],'candy'),
       ([(.18,-.54,20.177,.16,.07),(-.6,-1.21,19.72,.49,.16),(-.94,-1.46,19.14,.48,.18),(-1.12,-1.28,18.7,.27,.13),(-1.23,-1.15,18.25,.01,.01)],'flame'),
       ([(.31,-.33,20.22,.12,.10),(.21,-1.14,19.85,.47,.22),(-.12,-1.58,19.26,.56,.19),(-.48,-1.62,18.91,.35,.12),(-.94,-1.51,18.72,.01,.01)],'flame'),
       ([(.39,-.58,20.136,.14,.09),(.64,-1.25,19.67,.39,.176),(.82,-1.46,19.04,.43,.20),(1.11,-1.31,18.64,.19,.11),(1.43,-.99,18.5,.012,.015)],'candy'),
       ([(1.0,-.5,19.86,.17,.15),(1.31,-.98,19.44,.32,.18),(1.56,-.89,18.78,.25,.14),(1.71,-.75,18.32,.01,.01)],'rose'),
       ([(.43,-1.05,19.89,.10,.07),(.29,-1.61,19.21,.22,.135),(.24,-1.60,18.85,.12,.075),(.13,-1.51,18.53,.01,.01)],'flame')]
    fringe.insert(1, ([(.95,-.66,19.73,.21,.16),(1.145,-1.126,19.193,.32,.193),(1.288,-1.014,18.64,.225,.181),(1.336,-.89,18.26,.05,.02)],'rose'))
    for pts,m in fringe:
        g.tube(pts,m,'head',14,X,div=5)
    for s,side,_ in SIDES:
        g.tube([(1.32*s,-.74,19.21,.23,.19),(1.43*s,-.92,18.17,.22,.21),
                (1.48*s,-.81,17.4,.27,.17),(1.51*s,-.59,16.89,.21,.13),(1.71*s,-.47,16.57,.012,.012)],
                'candy','lock.'+side,14,X,div=5)
    if crest:
        g.tube([(-.4,0,20,.14,.15),(-.53,-.04,20.78,.14,.12),(-.99,-.07,21.06,.125,.074),
          (-1.37,-.08,20.957,.062,.047),(-1.51,-.06,20.78,.005,.005)],'flame','crest',12,(0,1,0),5)
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(g.verts,g.faces,all_triangles=False)
    g.build('03 · Tangerine bob',col,arm,.021)
    g=Geo(o)
    for x,y,z,w in [(-1.11,-1.639,19.25,.22),(-.91,-1.659,19.36,.089),(-.20,-1.78,19.37,.34),
                     (.18,-1.786,19.40,.081),(.82,-1.661,19.257,.216),(1.135,-1.51,19.11,.1)]:
        rows=[]
        for j in range(17):
            a=(j/16-.5)*pi
            xx=x+w*sin(a);zz=z-.12*x*w*sin(a)
            ids=[]
            for s in (-1,1):
                v=V((xx,-4,zz+s*.04*cos(a)))+o
                hit,normal,_,_=tree.ray_cast(v*SCALE,-FWD)
                if hit is not None:
                    ids.append(g.pt(hit/SCALE-o+.017*FWD,'head'))
            if len(ids)==2: rows.append(ids)
        for a,b in zip(rows,rows[1:]):g.face([a[0],b[0],b[1],a[1]],'sherbet')
    g.build("04 · Gleam",col,arm)

