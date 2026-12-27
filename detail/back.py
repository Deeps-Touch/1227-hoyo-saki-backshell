from outside import *
def sets(s):
    target=150 if s=='A' else 330
    return [closest(C,str(g),target+(da if s=='A' else -da)) for g in range(214,218) for da in [-20,0,20,40,56]]
def tile(s,n,OM):
    O,M=OM
    loc=np.array([[0,0,0],[15.8,-1.,0],[42.5,-6.,-3.5]])
    uv=project(O+loc@M.T,C[n])
    cc=uv[2].round().astype(int)
    a=cv.imread('../source/'+n+'.jpg')
    return a[cc[1]-55:cc[1]+55,cc[0]-68:cc[0]+68],cc
def load(s):
    d=json.loads((D/'pose.json').read_text())[s]
    return np.array(d['origin']),np.array(d['xyz_columns'])
if __name__=='__main__':
 for s in 'AB':
    O,M=load(s)
    ls=[];cs={}
    for n in sets(s):
        a,cc=tile(s,n,(O,M))
        cs[n]=cc.tolist()
        b=cv.resize(a,(272,220),interpolation=cv.INTER_CUBIC)
        cv.putText(b,n+'  '+str(round(az(C[n]))),(4,15),0,.45,(0,227,253),1,cv.LINE_AA)
        for i in [136,216]:
            for j in [30,110,190]:cv.circle(b,(i,j),1,(255,180,0),-1)
        ls.append(b)
    cv.imwrite(str(D/(s+'back.jpg')),np.vstack([np.hstack(ls[i:i+5]) for i in range(0,20,5)]),[1,98])
    (D/(s+'back.json')).write_text(json.dumps(cs,indent=2))

