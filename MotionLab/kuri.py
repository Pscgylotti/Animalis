"""Kuri, an original red panda character for the MotionLab biped.
Uses the same dance costume pattern with a shorter skeleton, a separate head
mesh and a new palette. Dimensions below follow MotionLab's art units.
"""
import math
from math import sin,cos,pi
from art import Geo, V, Q, Z
import dancer

def make(r,arm,col,with_ears=True):
    dancer.body(r,arm,col)
    dancer.feet(r,arm,col)
    g=Geo(Z*r.dz)
    # Rounded ears, cream trim, deep inner pads.
    for s in ((-1,1) if with_ears else ()):
        axis=Q((0,1,0),s*.46)
        g.ball((s*1.49,.03,19.40),(.834,.49,.99),'kuriFawn','head',32,17,axis)
        g.ball((s*1.49,-.185,19.44),(.685,.402,.846),'kuriRust','head',32,17,axis)
        g.ball((s*1.48,-.343,19.48),(.531,.307,.658),'kuriEar','head',32,17,axis)
        g.ball((s*1.48,-.524,19.43),(.341,.137,.392),'rouge','head',24,12,axis)
    # Full cheeks, broad forehead.
    sections=[(16.61,.41,.465),(16.70,1.089,.941),(16.88,1.54,1.23),
      (17.20,1.872,1.414),(17.44,2.012,1.50),(17.61,2.03,1.50),
      (17.96,1.994,1.50),(18.28,1.945,1.50),(18.62,1.872,1.472),
      (18.95,1.748,1.401),(19.31,1.513,1.29),(19.56,1.18,1.05),
      (19.77,.716,.736),(19.89,.278,.378),(19.91,.047,.057)]
    g.loft(sections,'kuriFur','head',64,.86)
    for s in (-1,1):
        for i in range(2):
            x=1.58
            z=17.4+i*.36
            g.tube([(s*x,-.18,z+.06,.441),(s*1.88,-.28,z,.334),
              (s*2.11,-.31,z+.037,.19),(s*(2.36+.05*i),-.30,z+.18,.011)],
              'kuriFawn' if i==0 else 'kuriFur','head',16,div=3)
    g.build('Kuri • ears and fur',col,arm,.022)
    g=Geo(Z*r.dz)
    # Ellipses draped over a curved face.
    def skin(x,z):
        ix=max(0,min(len(sections)-2,sum(y[0]<=z for y in sections)-1))
        a,b=sections[ix:ix+2];t=max(0.,min(1.,(z-a[0])/(b[0]-a[0])))
        rx=a[1]*(1-t)+b[1]*t;ry=a[2]*(1-t)+b[2]*t
        return -ry*max(.001,1-abs(x/rx)**(2/.86))**(.86/2)
    def patch(x,z,w,h,d,mat,bone='head',slant=0):
        rows=[]
        for j in range(41):
            t=pi*(j/40-.5);xx=x+sin(t)*w;zz=z+slant*(xx-x)
            rows.append([g.pt((xx,skin(xx,zz+sign*h*cos(t))-d,zz+sign*h*cos(t)),bone) for sign in (-1,1)])
        for a,b in zip(rows,rows[1:]):g.face([a[0],b[0],b[1],a[1]],mat)
    def stroke(pts,d,mat,bone='head'):
        g.tube([(x,skin(x,z)-d,z,w) for x,z,w in pts],mat,bone,9,div=3)
    for s,side in ((-1,'R'),(1,'L')):
        eye='eye.'+side;lid='lid.'+side
        patch(s*.907,17.856,.755,.54,.034,'kuriRust',slant=-.25*s)
        patch(s*1.268,17.457,.61,.238,.047,'kuriFawn',slant=.36*s)
        patch(s*.957,17.353,.382,.225,.05,'kuriFawn',slant=.25*s)
        patch(s*1.225,17.568,.232,.067,.065,'cheek',slant=.25*s)
        patch(s*.845,18.548,.328,.159,.052,'kuriFawn',slant=.19*s)
        patch(s*.78,17.987,.295,.368,.059,'kuriNose',eye)
        patch(s*.78,17.871,.225,.213,.068,'833749',eye)
        patch(s*.78,17.843,.195,.131,.074,'e4834a',eye)
        patch(s*.78,18.045,.165,.228,.081,'kuriNose',eye)
        patch(s*.78-.084,18.135,.093,.085,.093,'white',eye)
        patch(s*.78+.1,17.819,.036,.032,.094,'lemon',eye)
        stroke([(s*.505,17.95,.026),(s*.657,18.04,.047),(s*.838,18.059,.05),
                (s*.972,18.015,.05),(s*1.055,17.937,.018)],.108,'eyeink',lid)
        for k in range(2):
            patch(s*(.371+k*.108),17.479+.051*k,.031,.027,.098,'aub')
    # Cream muzzle with rounded nose.
    patch(0,17.405,.80,.473,.074,'kuriFawn')
    patch(0,17.59,.526,.36,.078,'kuriFawn')
    patch(0,17.392,.204,.151,.105,'lip','voice')
    patch(0,17.309,.149,.069,.121,'tongue','voice')
    g.ball((0,-1.616,17.716),(.197,.122,.129),'kuriNose','head',26,14)
    g.ball((-.044,-1.728,17.748),(.056,.012,.026),'white','head',12,6)
    for s in (-1,1):
        stroke([(0,17.611,.029),(s*.087,17.542,.035),(s*.19,17.538,.031),(s*.269,17.592,.016)],.124,'kuriNose')
    g.build('Kuri • face markings',col,arm)
    # Two tufts at the crown.
    g=Geo(Z*r.dz)
    for k in range(2):
        g.tube([(-.24+.34*k,.04,19.55,.323),(-.26+.36*k,-.012,19.842,.278),
                (-.117+.38*k,-.113,20.08+.123*k,.143),(.154+.365*k,-.161,20.209+.125*k,.006)],
                'kuriFur' if k else 'sorbet','head',14,div=4)
    g.build('Kuri • crown',col,arm,.018)
