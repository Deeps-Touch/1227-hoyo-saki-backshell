from interior import *
catalog={
'logo':([70,115,212],[(g,t) for g in [214,215,216] for t in [218,231,245,258]],(432,248),True),
'square':([-71,-112,176],[(g,t) for g in [214,215,218] for t in [33,48,62,77]],(278,238),False),
'top':([-71,-110,235],[(g,t) for g in [214,215,218] for t in [33,48,62,77]],(350,240),False),
'sideA':([111,27,249],[(g,t) for g in [214,215,218] for t in [152,167,181,204]],(304,278),False),
'sideB':([-27,115,246],[(g,t) for g in [214,215,216] for t in [275,290,303,318]],(304,278),False),
'mid':([-45,-73,129],[(g,t) for g in [214,218] for t in [30,47,62,81]],(460,300),False),
'low':([-15,-21,118],[(g,t) for g in [214,218] for t in [30,47,62,81]],(460,300),False),
}
def run(label):
    X,frames,sz,flip=catalog[label]
    arr=[];meta=[]
    for g,t in frames:
        n=closest(C,str(g),t)
        a=cv.imread('../source/'+n+'.jpg')
        xy=np.round(project([X],C[n])[0]).astype(int)
        x,y=xy
        w,h=sz
        b=a[y-h//2:y+h//2,x-w//2:x+w//2]
        if flip:b=cv.rotate(b,cv.ROTATE_180)
        meta.append([n,xy.tolist()])
        cv.putText(b,n+' %d'%az(C[n]),(4,16),0,.48,(25,160,255),1,cv.LINE_AA)
        cv.rectangle(b,(0,0),(w-1,h-1),(180,140,120),1)
        arr.append(b)
    cv.imwrite(str(D/(label+'.jpg')),np.vstack([np.hstack(arr[i:i+4]) for i in range(0,len(arr),4)]),[1,98])
    (D/(label+'.json')).write_text(json.dumps(dict(sz=sz,flip=flip,meta=meta)))
if __name__=='__main__':
    for label in catalog:run(label)
