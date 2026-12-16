"""Compare two MotionLab study clips. Standard library only.

Translation, facing direction and segment lengths are deliberately removed.
Dynamic time warping (DTW) finds a monotone alignment, with a small cost for
duplicating a sample. This compares transferred motion, not image similarity.
"""
import json
import math
from pathlib import Path

# Segment endpoints in the 22-landmark schema, grouped for useful diagnostics.
GROUPS={
    'trunk':[(0,2),(3,4),(3,21)],
    'arms':[(5,6),(6,7),(7,8),(9,10),(10,11),(11,12)],
    'legs':[(13,14),(14,15),(15,16),(17,18),(18,19),(19,20)]
}
LINKS=sum(GROUPS.values(),[])
SWAP=[0,1,2,3,4,9,10,11,12,5,6,7,8,17,18,19,20,13,14,15,16,21]

def describe(d,i,flip):
    p=d['xyz_mm'][i];sig=d['signal'][i]
    rad=math.radians(sig[9]);c,s=math.cos(rad),math.sin(rad)
    out=[]
    for a,b in LINKS:
        if flip:a,b=SWAP[a],SWAP[b]
        x,y,z=(p[3*b+k]-p[3*a+k] for k in range(3))
        r=math.sqrt(x*x+y*y+z*z)
        if r<1:raise ValueError('Invalid landmark pair in comparison')
        out.extend([(-1 if flip else 1)*(c*x+s*y)/r,(c*y-s*x)/r,z/r])
    return out,tuple(sig[2:4][::-1] if flip else sig[2:4])

def sampled(path,span,flip,limit):
    data=json.loads((Path(path)/'study.json').read_text(encoding='utf8'))
    n=len(data['xyz_mm'])
    if len(data['keys'])!=22 or data['keys'][7]!='palm.L' or data['keys'][21]!='nose':
        raise ValueError('Expected MotionLab landmark schema')
    a,b=span if span else (1,n)
    if not 1<=a<=b<=n:raise ValueError('Interval outside study clip')
    length=b-a+1
    if length==1:frames=[a]
    elif length<=limit:frames=list(range(a,b+1))
    else:frames=[a+round((length-1)*i/(limit-1)) for i in range(limit)]
    desc=[describe(data,i-1,flip) for i in frames]
    return frames,desc

def align(a,b,window):
    la,lb=len(a),len(b)
    cost={(0,0):0.};prev={}
    for i,(u,feet_a) in enumerate(a,1):
        for j,(v,feet_b) in enumerate(b,1):
            if min(la,lb)>1 and abs((i-1)/(la-1)-(j-1)/(lb-1))>window+1/min(la,lb):
                continue
            best,p,q=min((cost.get((i-x,j-y),math.inf)+penalty,i-x,j-y)
                         for x,y,penalty in ((1,1,0),(1,0,.01),(0,1,.01)))
            if math.isfinite(best):
                # RMS Euclidean chord length for unit vectors plus foot-state cost
                cost[i,j]=best+math.dist(u,v)/math.sqrt(len(LINKS))+.03*sum(x!=y for x,y in zip(feet_a,feet_b))
                prev[i,j]=(p,q)
    path=[];pair=la,lb
    while pair!=(0,0):
        i,j=pair;path.append((i-1,j-1))
        pair=prev[pair]
    return path[::-1]

def summary(values):
    arr=sorted(values);n=len(arr)
    return dict(mean=round(sum(arr)/n,3),median=round((arr[n//2]+arr[(n-1)//2])/2,3),
            p95=round(arr[max(0,math.ceil(.95*n)-1)],3),max=round(arr[-1],3))

def compare(ref,test,span_a=None,span_b=None,mirror=False,limit=360,window=.2,full=False):
    if not 2<=limit<=720 or not 0<=window<=1:raise ValueError('Expected 2..720 samples, window 0..1')
    a,v=sampled(ref,span_a,False,limit)
    b,w=sampled(test,span_b,mirror,limit)
    path=align(v,w,window)
    overall=[];groups={k:[] for k in GROUPS};rows=[];contacts=0
    for i,j in path:
        u,feet_a=v[i];t,feet_b=w[j]
        angles=[]
        for idx in range(0,len(u),3):
            # Exact angular error of the two unit vectors, in degrees.
            chord=math.dist(u[idx:idx+3],t[idx:idx+3])
            angles.append(math.degrees(2*math.asin(min(1,chord/2))))
        contacts+=sum(x==y for x,y in zip(feet_a,feet_b))
        pos=0
        for k,links in GROUPS.items():
            groups[k].extend(angles[pos:pos+len(links)])
            pos+=len(links)
        overall.extend(angles)
        rows.append([a[i],b[j],round(sum(angles)/len(angles),3)])
    return {
      'method':'DTW on 15 hip-aligned segment directions, translation and bone lengths removed',
      'units':'degrees, per aligned segment sample. Lower is closer. Frame indices are Blender 1-based.',
      'reference':[a[0],a[-1]],'candidate':[b[0],b[-1]],'mirror_candidate':bool(mirror),
      'samples':[len(a),len(b)],'matched_pairs':len(rows),'band_fraction':window,
      'direction_error_deg':summary(overall),
      'groups_deg':{k:summary(x) for k,x in groups.items()},
      'foot_contact_agreement':round(contacts/(2*len(rows)),5),
      'mapping_columns':['reference_frame','candidate_frame','mean_error_deg'],
      'worst_pair':max(rows,key=lambda x:x[2]),
      'alignment':rows if full or len(rows)<=12 else [rows[round((len(rows)-1)*k/10)] for k in range(11)]
    }
