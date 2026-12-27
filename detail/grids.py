from outside import *
for s,L,target in [('A',A,330),('B',B,150)]:
    grid=[]
    for g in range(214,218):
        row=[]
        for da in [-36,0,36]:
            n=closest(C,str(g),target+da)
            a,uv,_=get(n,L)
            for i in range(0,520,20):
             for j in range(0,270,20):
                c=(190,175,90) if i%100 else (0,240,240)
                cv.circle(a,(i,j),1,c,-1,cv.LINE_AA)
            a=cv.resize(a[60:260,160:360],None,fx=2.,fy=2.)
            cv.putText(a,n+'  '+str(round(az(C[n]))),(3,14),0,.44,(0,195,255),1,cv.LINE_AA)
            row.append(a)
        grid.append(np.hstack(row))
    cv.imwrite(str(D/(s+'2.jpg')),np.vstack(grid),[1,98])
