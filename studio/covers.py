"""Framed views of the printing solids for Splat Atlas."""
from studio import *
def run(folder,w=1680):
 dest=ROOT/folder;shared=dest/'shared';shared.mkdir(exist_ok=True)
 q=json.load(open(dest/'datum.json'))
 A=np.array(q['world_to_print_rotation_rows']);C=np.array(q['origin_mm'])
 poses={'strip':camera(C+A.T@[0,0,-75],A.T@[.27,-1,.84],A.T@[0,0,1],dist=990,margin=.842,ground=True),
 'back':camera(C+A.T@[0,0,-55],A.T@[.35,.19,1],-A[1],dist=1000,margin=.86,ground=True),
 'light':camera(C+A.T@[0,0,-55],A.T@[-.87,-.25,-1],-A[1],dist=1115,margin=.83,ground=True)}
 for name,cm in poses.items():
  stage=Studio(dest/'photo_frame'/(name+'.stl'),False,100)
  arr=stage.frame(cm,w,round(w*.5625),'inside',2,True,True,0,900)
  save(shared/(name+'.png'),arr)
if __name__=='__main__':run(sys.argv[1])
