import sys
sys.path.insert(0,'../code')
from geo import *
D=Path('local');D.mkdir(exist_ok=True)
C=camdata('../pose/cameras.json')
R=json.load(open('../vents/A_tracks.json'))['rings']
rings=np.array([r['center'] for r in R])
A=np.array([[93.437,-44.753,239.424],[83.675,-63.103,239.588]])
B=np.array([[-84.075,67.763,233.089],[-96.603,51.826,233.159]])
def get(N,L):
    a=cv.imread('../source/'+N+'.jpg')
    pts=project(L,C[N])
    center=np.round(np.mean(pts,axis=0)).astype(int)
    return a[center[1]-135:center[1]+135,center[0]-260:center[0]+260],pts-center+[260,135],center
if __name__=='__main__':
 for s,L,target in [('A',A,330),('B',B,150)]:
    print(s)
    for x in L:
        nearest=np.argmin(np.linalg.norm(rings-x,axis=1))
        print(nearest, str(R[nearest])[:510])
    grid=[]
    for g in range(214,219):
        row=[]
        for da in [-36,0,36]:
            n=closest(C,str(g),target+da)
            a,uv,_=get(n,L)
            for p in uv:cv.circle(a,tuple(p.round().astype(int)),6,(50,220,230),1,cv.LINE_AA)
            cv.putText(a,n+'  '+str(round(az(C[n]))),(4,20),0,.6,(0,195,255),1,cv.LINE_AA)
            row.append(a)
        grid.append(np.hstack(row))
    cv.imwrite(str(D/(s+'.jpg')),np.vstack(grid),[1,97])
