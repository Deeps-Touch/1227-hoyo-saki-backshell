"""Rebuild panel variants and the incised shell, retaining material at the four lock slots."""
from pathlib import Path
import sys,os,time,json,subprocess,importlib.util,hashlib
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ.update(PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',TEMP=str(OUT),TMP=str(OUT),
    OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
sys.path[:0]=['code','micro','libs','validation/libs']
targets={
 'v1-light':('v1','light'),
 'v2-light':('v2','light'),
 'v2-balance':('balanced','light'),
 'v3-back':('micro/build/v3final','back'),
}
def get(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def make(key):
    from fabricate import construct,cutsolve,fasteners,world_to_local,local_pose
    import numpy as np
    spec=importlib.util.spec_from_file_location('meshpack',ROOT/'atlas/meshpack.py')
    pkg=importlib.util.module_from_spec(spec);spec.loader.exec_module(pkg)
    name,base=targets[key];ref=Path(name)
    config=get(ref/'settings.json')
    dst=OUT/key;dst.mkdir(exist_ok=True,parents=True)
    source=get('atlas/site/print/models/parts.json')[key]
    assert digest(ref/(base+'.stl'))==source['stl']
    if (dst/'settings.json').exists():assert config==get(dst/'settings.json')
    write(dst/'settings.json',config);write(dst/'datum.json',get(ref/'datum.json'))
    if not (dst/'solid_audit.json').exists():
        if key=='v3-back':
            from incise import build,read
            assert config['incised']==read('micro/style.json')
            obj=build(read('micro/style.json'),dst,Path('micro/glyph'),config)
        else:
            g,th,obj=construct(config['surface_dir'],config['radial_samples'],config['max_step_mm'],config['panel_reduction_mm'],config=config)
        assert obj.genus()==69 and len(get(config['hole_table']))==69
        # Verify the untouched CAD and the exact difference made by four pin slots.
        body=obj.transform(world_to_local(obj))
        locks=fasteners(**config['fasteners'])
        original=(obj-locks).transform(world_to_local(obj))
        assert original.genus()==73
        prev=get(ref/(base+'_audit.json'))
        expected=prev['volume_cm3']*1000-prev['exact']['volume_change_mm3']
        removed=body.volume()-original.volume()
        comparison=dict(key=key,source=ref.as_posix(),source_part=base,source_stl_sha256=source['stl'],
            pre_stl_blank_mm3=body.volume(),pre_stl_slotted_mm3=original.volume(),expected_from_original_mm3=expected,
            difference_mm3=original.volume()-expected,slot_volume_mm3=removed,
            areas_mm2=[body.surface_area(),original.surface_area()],local_bounds=body.bounding_box(),
            fasteners=config['fasteners'],poses={k:local_pose(k).tolist() for k in 'AB'})
        write(dst/'consistency.json',comparison)
        print('reproduced CAD mm3',comparison['difference_mm3'],'slots',removed,flush=True)
        cutsolve(dst,'solid',obj,config,69,do3mf=False)
    info=get(dst/'solid_audit.json')
    assert info['exact']['handles']==69 and info['check']['cgal_pairs']==0 and info['check']['single_closed_oriented_shell_check']
    assert float(np.max(np.abs(np.array(info['extents'])-source['size'])))<.01
    models=OUT/'models';models.mkdir(exist_ok=True)
    entry=pkg.one(dst,'solid',key+'-blank',models)
    write(dst/'packed.json',entry)
    print('packed',key,entry,flush=True)

def main():
    if len(sys.argv)>1:
        make(sys.argv[1]);return
    running={}
    start=time.time()
    for key in targets:
        log=(OUT/(key+'.log')).open('wb')
        process=subprocess.Popen([sys.executable,'-B',str(OUT/'generate.py'),key],env=os.environ,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
        running[key]=process,log
    for key,(p,log) in running.items():
        result=p.wait();log.close();print(key,result,round(time.time()-start,2),flush=True)
    if any(p.returncode for p,_ in running.values()):raise SystemExit(1)
    packed={key+'-blank':get(OUT/key/'packed.json') for key in targets}
    write(OUT/'models'/'parts.json',packed)
if __name__=='__main__':main()
