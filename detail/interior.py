from positions import *
from scipy.optimize import least_squares
def tri(obs):
    def fun(X):
        return np.stack([project(X,C[n])-uv for n,uv in obs.items()])
    npts=len(next(iter(obs.values())))
    X0=np.tile([0.,0.,208.],(npts,1))
    a=least_squares(lambda v:fun(v.reshape(-1,3)).ravel(),X0.ravel(),loss='soft_l1',f_scale=1.25)
    X=a.x.reshape(-1,3)
    return X,np.linalg.norm(fun(X),axis=-1)
def two(i,j,pts1,pts2,m=430):
    uv={f'214/{k:04}':(np.array(ps)+[653-m,976-m])*2 for k,ps in [(i,pts1),(j,pts2)]}
    X,errs=tri(uv)
    print(X.round(1),'mean',X.mean(0).round(1),'err',errs[0].round(2))
    return X
if __name__=='__main__':
 X=two(45,50,[[380,226],[261,253],[255,201],[374,174]],np.array([[608,287],[486,272],[488,218],[610,233]])-45)
 Y=two(20,25,[[309,241],[388,234],[393,312],[315,321]],np.array([[548,283],[632,300],[616,378],[537,360]])-45)
 Z=two(20,25,[[303,147],[414,135],[405,188],[295,201]],np.array([[533,182],[644,209],[641,260],[537,234]])-45)
 W=two(45,50,[[506,139],[524,126],[581,203],[562,213]],np.array([[701,230],[706,227],[733,326],[728,327]])-45)
 V=two(5,50,[[454,178],[524,126],[553,149],[482,198]],np.array([[294,260],[345,179],[361,192],[310,271]])-45)
 P=two(20,25,[[397,413],[401,457]],np.array([[498,447],[486,488]])-45)
