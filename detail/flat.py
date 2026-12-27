from lockfit import *
q,j=fit()
def flat(z,start=-20,end=27,top=-22,bottom=12):
    f=2930.
    res=14.
    pts=np.float32([[start,top],[end,top],[start,bottom],[end,bottom]])
    output=(pts-[start,top])*res
    pose=q[len(init):].reshape(-1,6)
    R=Rotation.from_rotvec(pose[:,:3]).as_matrix()
    v=np.c_[pts,np.ones(4)*z]@R.transpose(0,2,1)+pose[:,None,3:]
    uv=v[:,:,:2]/v[:,:,2:]*f+[488.,532.]
    all_a=[]
    for i,pixels in enumerate(uv):
        a=cv.imread(f'proof/latch{i+13}.jpg')
        b=cv.warpPerspective(a,cv.getPerspectiveTransform(pixels.astype('float32'),output.astype('float32')),(int((end-start)*res),int((bottom-top)*res)),flags=cv.INTER_CUBIC)
        all_a.append(b)
    median=np.median(all_a,axis=0).astype('uint8')
    for y in range(top,bottom):
        yy=(y-top)*int(res)
        cv.line(median,(0,yy),(35 if y%5==0 else 13,yy),(0,200,255),1)
        if y%5==0:cv.putText(median,str(y),(35,yy+5),0,.44,(0,200,255),1,cv.LINE_AA)
    for x in range(start,end):
        xx=(x-start)*int(res)
        cv.line(median,(xx,0),(xx,35 if x%5==0 else 13),(0,200,255),1)
        if x%5==0:cv.putText(median,str(x),(xx,53),0,.44,(0,200,255),1,cv.LINE_AA)
    cv.imwrite(f'fit/flat{z}.jpg',median,[1,96])
flat(0)
flat(2.23)
