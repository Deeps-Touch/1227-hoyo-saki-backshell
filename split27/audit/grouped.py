"""Verify rigid subassembly insertions and key sweeps in the actual joint order."""
from verify import *
def schedule(count):
 # Each tuple is the fixed receiver followed by the incoming body/subassembly.
 return {7:[('A','B'),('F','G'),('D','E'),('DE','C'),('CDE','FG'),('CDEFG','AB')],
         5:[('C','D'),('CD','B'),('BCD','E'),('BCDE','A')],
         3:[('A','B'),('AB','C')],2:[('A','B')]}[count]
def run_grouped(tag,alternate=False):
 base=Path(tag)
 if not (base/'plan.json').exists():base=D.parent/'examples'/tag
 p=load(base/'plan.json')
 body={item['name']:Mesh(base/'assembly'/(item['name']+'.stl')) for item in p['parts']}
 names=list(body)
 pins={j['name']:Mesh(base/'assembly'/(j['name']+'.stl')) for j in p['joints']}
 meta={j['name']:j for j in p['joints']}
 ends={k:{names[j['from']],names[j['to']]} for k,j in meta.items()}
 singles={name:set() for name in body}
 allsteps=[];recipe=schedule(len(body))
 if alternate:recipe=[(y,x) for x,y in recipe]
 for fixed,moving in recipe:
  fp=singles.pop(fixed);mp=singles.pop(moving)
  active=[k for k,ab in ends.items() if ab.intersection(moving) and ab.intersection(fixed)]
  assert active and set(active).isdisjoint(fp|mp)
  j=meta[active[0]];seam=j['seam']
  C,B=frame(j);n=B[:,2];d=C@n;vec=sweep(j,B)
  assert all(meta[k]['seam']==seam and abs(np.array(meta[k]['point'])@n-d)<1e-4 and np.linalg.norm(sweep(meta[k],frame(meta[k])[1])-vec)<1e-5 for k in active)
  s=1 if body[moving[0]].v.mean(axis=0)@n>d else -1
  inc=-s*vec
  fm=[body[k] for k in fixed]+[pins[k] for k in sorted(fp)]
  mm=[body[k] for k in moving]+[pins[k] for k in sorted(mp)]
  fixed_margin={a.name:float(np.min(-s*(a.v@n-d))) for a in fm}
  moving_margin={a.name:float(np.min(s*(a.v@n-d))) for a in mm}
  keys=[]
  for k in active:
   pin=pins[k];depth=meta[k]['depth']
   t=dict(pin=k,fixed_receiver=next(iter(ends[k].intersection(fixed))),moving_receiver=next(iter(ends[k].intersection(moving))),interference=[])
   for sign,objs in [(-1,fm),(+1,mm)]:
    xyz=np.vstack((pin.v,pin.v+sign*(depth+.25)*inc))
    cap=ConvexHull(xyz)
    for obj in objs:
     if np.any(obj.v.max(0)<xyz.min(0)-.01) or np.any(obj.v.min(0)>xyz.max(0)+.01):continue
     count=cgal_tests(obj,xyz,cap.simplices)
     if count:t['interference'].append([obj.name,count])
   fm.append(pin);keys.append(t)
  floor=min([*fixed_margin.values(),*moving_margin.values()])
  valid=bool(floor>=-.0001 and not any(k['interference'] for k in keys))
  r=dict(fixed=fixed,moving=moving,seam=seam,offset_mm=d,keys=keys,movement_per_mm=inc.tolist(),stationary_margin_mm=fixed_margin,moving_margin_mm=moving_margin,minimum_mm=floor,ok=valid)
  print(tag,fixed,'<-',moving,seam,active,np.round(inc,4).tolist(),round(floor,8),valid,flush=True)
  allsteps.append(r)
  singles[''.join(sorted(set(moving+fixed)))]=fp|mp|set(active)
 assert len(singles)==1 and singles[''.join(sorted(names))]==set(pins)
 report=dict(plan_sha256=sha(base/'plan.json'),assembly_sha256={m.name:sha(m.path) for m in [*body.values(),*pins.values()]},steps=allsteps,ok=all(t['ok'] for t in allsteps),scope='Isolated subassemblies. Positive translation means motion along listed vector in assembly coordinates. First seat the new keys halfway into the fixed side, then slide the moving side along the same vector with all new keys engaged together. Opposed half-spaces protect all previously installed pins and shells during approach. A swept convex envelope and exact triangle contact test verify each pin against both subassemblies. Allows 0.0001 mm float plane tolerance. Does not simulate glue, warping, physical fit or retention.')
 save(D/(base.name+('_reverse' if alternate else '')+'_grouped.json'),report)
 return report['ok']
if __name__=='__main__':
 out=[run_grouped(t,q) for t in sys.argv[1:] for q in (False,True)]
 sys.exit(0 if all(out) else 2)
