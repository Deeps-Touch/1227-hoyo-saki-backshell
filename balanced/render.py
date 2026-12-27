"""Render the 16:9 cards, using each version's own shell geometry and datum."""
import sys
sys.path.insert(0, 'studio')
from studio import Studio, camera, save, ROOT, np, cv, json

def run(width=1920):
    base=ROOT/'balanced'
    for name,src,stem,hardware in [('light',base,'light',False),('assembly',ROOT/'v2','back',True)]:
        q=json.loads((src/'datum.json').read_text(encoding='utf-8-sig'))
        A=np.array(q['world_to_print_rotation_rows']); C=np.array(q['origin_mm'])
        eye,dist,margin=([.35,.19,1],1000,.86) if hardware else ([-.87,-.25,-1],1115,.83)
        cm=camera(C+A.T@[0,0,-55],A.T@eye,-A[1],dist=dist,margin=margin,ground=True)
        stage=Studio(src/'photo_frame'/(stem+'.stl'),hardware,100,cache=base/'aocache')
        print(name,len(stage.f),np.unique(stage.face_mats,return_counts=True),flush=True)
        arr=stage.frame(cm,width,round(width*9/16),'inside',2,True,True,0,900)
        save(base/'shared'/(name+'.png'),arr)
        save(base/'qc'/(name+'.png'),cv.resize(arr,(768,432),interpolation=cv.INTER_AREA))
        del stage
if __name__=='__main__':run()
