"""Fast STL-only inspection of all four nameplate rails. Do not use a print-frame STL."""
from compare import Shell,read,mm,np,cv,sha,Path,ROOT,HERE,json,argparse
def check(model,datum,output):
    M,O=mm(datum['axes_as_columns']),mm(datum['mean_of_corners_mm'])
    x=np.arange(-29.,29.01,.05);y=np.arange(-14.5,14.51,.05)
    z=model.scan(O,M,x,y,-12.)
    if not np.isfinite(z).all():raise ValueError('Nameplate not in scan region')
    output.mkdir(parents=True,exist_ok=True)
    base=cv.morphologyEx(z.astype('f'),cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(41,41)))
    def save(p,m):cv.imencode('.png',m)[1].tofile(output/p)
    save('relief_mask.png',np.uint8(255*(base-z>.20)))
    segments={}
    # Approximate each exterior rail by the physical centreline of the emboss.
    # Read 0.50 mm on either side to estimate local substrate; use the midpoint of
    # those readings as a slope-corrected base. Avoid corners and cross-bar junctions.
    for name,pos,grid,T,along in [('top',-12.1,y,z,x),('bottom',12.1,y,z,x),('left',-26.7,x,z.T,y),('right',26.7,x,z.T,y)]:
        i=int(np.argmin(abs(grid-pos)))
        sel=(abs(along)<25.75) if name in ('top','bottom') else ((abs(along)<11.2)&(abs(along)>.9))
        h=.5*(T[i-10]+T[i+10])-T[i]
        missing=sel&(h<.2)
        spans=[];a=np.flatnonzero(missing)
        if len(a):
            groups=np.split(a,np.flatnonzero(np.diff(a)>1)+1)
            spans=[[round(float(along[g[0]]),2),round(float(along[g[-1]]),2)] for g in groups]
        segments[name]={'n':int(sel.sum()),'min_mm':round(float(h[sel].min()),3),
                        'median_mm':round(float(np.median(h[sel])),3),'weak_pct':round(100*float(missing.sum())/sel.sum(),3),
                        'weak_intervals_mm':spans}
    return segments
def run(path,local,out):
    r=check(Shell(path),read(local/'interior.json')['nameplate'],out)
    result={'stl_sha256':sha(path),'axis_step_mm':.05,'threshold_mm':.20,'method':'Local height vs average of +/- 0.50 mm flanks. Excludes corners and cross-bar junctions.',
            'rails':r,'no_weak_samples':all(x['weak_pct']==0 for x in r.values())}
    (out/'relief.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stl',type=Path,required=True)
    p.add_argument('--local',type=Path,default=ROOT/'detail'/'local')
    p.add_argument('--out',type=Path,default=HERE/'relief_check')
    p.add_argument('--strict',action='store_true',help='Exit 2 if any rail samples are below 0.20 mm')
    a=p.parse_args();m=run(a.stl,a.local,a.out)
    if a.strict and not m['no_weak_samples']:raise SystemExit(2)
