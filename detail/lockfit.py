"""Local lock fit for Z8P_0013..24. Pixel data refer to detail/proof/latchNN.jpg.
x towards two tiny marks, y towards the rim, z inwards from flat metal plate.
Scale is based on 20 mm screw spacing inferred from 43,44. It is not traceable industrial metrology."""
import numpy as np, cv2 as cv, json
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from pathlib import Path

# tip x2, base-plate near corners x2, proud square corners nearest x2 + opposite x2, brass center,
# top slot corners x2, small marks near notch x2, and two clicked points along plastic outer cut edge.
# xy=(0,0) denotes an occluded point omitted from the solve.
clicks={
13:[(526,593),(646,422),(528,691),(678,475),(620,603),(687,506),(496,472),(565,379),(604,493),(424,435),(491,358),(820,285),(812,235),(450,815),(710,442)],
14:[(264,527),(520,379),(277,647),(603,455),(366,556),(523,471),(249,396),(407,309),(391,434),(232,373),(361,299),(943,290),(957,235),(241,705),(650,470)],
15:[(350,745),(587,607),(366,856),(673,675),(415,770),(550,688),(350,619),(484,542),(454,658),(0,0),(0,0),(0,0),(0,0),(318,917),(831,618)],
16:[(385,678),(551,554),(396,729),(609,573),(457,708),(558,634),(364,587),(465,514),(467,621),(348,545),(433,479),(847,409),(858,362),(301,804),(699,519)],
17:[(220,633),(421,499),(227,732),(480,558),(316,659),(429,581),(206,515),(327,439),(329,554),(166,483),(271,414),(732,402),(739,353),(137,820),(587,510)],
18:[(280,537),(475,455),(292,649),(536,533),(386,558),(500,508),(259,426),(377,380),(390,469),(211,429),(302,386),(768,450),(767,415),(125,768),(624,528)],
19:[(326,755),(515,704),(338,861),(580,785),(433,774),(544,744),(295,656),(0,0),(433,696),(252,674),(340,641),(809,739),(806,711),(304,918),(644,803)],
20:[(330,428),(521,292),(334,532),(578,353),(428,458),(543,378),(308,310),(428,228),(434,349),(265,280),(366,213),(815,206),(819,158),(260,613),(630,343)],
21:[(431,614),(588,490),(436,670),(633,508),(498,642),(594,564),(417,536),(518,456),(514,555),(389,484),(470,420),(844,344),(853,299),(314,778),(705,459)],
22:[(439,637),(599,591),(439,681),(643,624),(477,682),(579,653),(446,569),(544,541),(513,617),(443,515),(525,492),(877,565),(900,531),(345,716),(725,609)],
23:[(388,633),(506,485),(395,700),(544,517),(465,640),(533,554),(367,538),(435,457),(459,550),(315,502),(377,436),(694,338),(691,294),(326,807),(590,467)],
24:[(537,582),(667,439),(560,690),(721,503),(643,596),(715,508),(491,461),(572,381),(619,489),(428,454),(501,386),(874,344),(865,301),(445,847),(786,460)]
}
names='base_width base_front screw_out boss_width boss_front boss_rear boss_out brass_y brass_out window_width window_rear dot1_x dot1_y dot1_z dot2_x dot2_y dot2_z edge_setback plate_thickness'.split()
init=np.array([26,5.7,4.5,12,5.8,-8,6,0.,7.5,10,-10,35,0,2,37,-3,2,7.4,2.])
def pts(g):
    w,b,z,t,tf,tr,tz,j,jz,u,r,x1,y1,z1,x2,y2,z2,ey,ez=g
    def two(w,y,z):return [[-w/2,y,z],[w/2,y,z]]
    return np.array(two(20,0,-z)+two(w,b,0)+two(t,tf,-tz)+two(t,tr,-tz)+[[0,j,-jz]]+two(u,r,0)+[[x1,y1,z1],[x2,y2,z2]]+two(26,ey,ez))
def project(q,f):
    g=q[:len(init)]
    pose=q[len(init):].reshape(-1,6)
    R=Rotation.from_rotvec(pose[:,:3]).as_matrix()
    v=pts(g)@R.transpose(0,2,1)+pose[:,None,3:]
    return v[:,:,:2]/v[:,:,2:]*f+[488.,532.]
def fit(f=2930.,frames=None,start=None,out=False):
    frames=list(clicks) if frames is None else frames
    obs=np.array([clicks[i] for i in frames],float)
    e=obs[:,-1]-obs[:,-2]
    en=np.column_stack((-e[:,1],e[:,0]))/np.linalg.norm(e,axis=-1)[:,None]
    sigma=np.array([1.55,1.55,2.8,2.8,3.0,3.0,4,4,2.25,2.8,2.8,2.4,2.4])
    use=obs[:,:13,0]>0
    def residual(q):
        pred=project(q,f)
        r=pred-obs
        d=np.sum(r[:,-2:]*en[:,None,:],axis=2)
        return np.r_[((r[:,:13]/sigma[None,:,None])[use]).ravel(),(d/3.4).ravel(),(q[18]-2)/.55]
    K=np.array([[f,0.,488.],[0.,f,532.],[0.,0.,1.]])
    if start is None:
        pose=[]
        for i in range(len(frames)):
            valid=use[i,:11]
            ok,R,t=cv.solvePnP(pts(init)[:11][valid],obs[i,:11][valid],K,None,flags=cv.SOLVEPNP_SQPNP)
            ok,R,t=cv.solvePnP(pts(init)[:11][valid],obs[i,:11][valid],K,None,R,t,True)
            pose.extend([*R.ravel(),*t.ravel()])
        start=np.r_[init,pose]
    sol=least_squares(residual,start,loss='soft_l1',ftol=1e-8,max_nfev=80)
    q=sol.x
    pred=project(q,f)
    delta=pred-obs
    d=np.sum(delta[:,-2:]*en[:,None,:],axis=2)
    err=np.linalg.norm(delta[:,:13],axis=2)
    rms=np.sqrt((err[use]**2).mean())
    if out:
        summaries=[]
        for k,i in enumerate(frames):
            a=cv.imread(f'proof/latch{i}.jpg')
            for m,(x,y) in enumerate(pred[k].round().astype(int)):
                if m<13 and not use[k,m]:continue
                cv.circle(a,(x,y),6,(60,230,15),1,cv.LINE_AA)
                if m<13:cv.circle(a,tuple(obs[k,m].astype(int)),2,(80,30,255),-1,cv.LINE_AA)
            cv.line(a,tuple(pred[k,-2].round().astype(int)),tuple(pred[k,-1].round().astype(int)),(65,240,255),1,cv.LINE_AA)
            cv.imwrite(f'fit/check{i}.jpg',a,[1,95])
            summaries.append({'Z8P':i,'median_error_px':round(float(np.median(err[k,use[k]])),3),'line_error_px':d[k].round(2).tolist()})
        print('median / rms:',np.median(err[use]),rms,'line error',np.median(abs(d)),sep=' ')
        print(summaries)
        return q,dict(focal_px=f,pitch_mm=20.0,mean_square_root_px=rms,median_px=float(np.median(err[use])),used_points=int(use.sum()),details=summaries,fit_mm=dict(zip(names,q[:len(init)].round(3))))
    return q,dict(focal_px=f,rms_px=rms,fit_mm=dict(zip(names,q[:len(init)].round(3))))
if __name__=='__main__':
    Path('fit').mkdir(exist_ok=True)
    q,base=fit(out=True)
    print(base['fit_mm'])
    tests=[]
    for f,frames in [(2400,None),(3450,None),(2930,[14,15,16,17,18,20,21,22]),(2930,[13,14,15,16,18,19,23,24])]:
        q2,test=fit(f,frames=frames)
        test['frames']=frames if frames else list(clicks)
        print(f,frames,test['rms_px'],test['fit_mm'])
        tests.append(test)
    Path('fit/lock_fit.json').write_text(json.dumps(dict(base=base,checks=tests),indent=2),encoding='utf-8')

