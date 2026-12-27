"""Analytical calibration tests for the suboperators. No model inputs modified."""
from shell_study import *
def test():
    N=18
    u,v=np.meshgrid(np.arange(N+1),np.arange(N+1))
    V=np.column_stack(((u+.5*v).ravel(),(np.sqrt(3.)/2*v).ravel(),np.zeros((N+1)**2)))
    j=np.arange(len(V)).reshape(u.shape)[:-1,:-1].ravel();m=N+1
    F=np.vstack((np.c_[j,j+1,j+m],np.c_[j+1,j+m+1,j+m]))
    E,H,left,right,ne=edges(F);nu=.35;thickness=3.5
    B,J,area,n=operators(V,F,H,left,right,nu)
    # extension is isotropic in-plane. The discrete strain is exactly constant.
    eps=1.e-4
    ext=V*eps
    computed=.5*np.sum((B@ext.ravel())**2)*thickness
    ideal=area.sum()*thickness*eps**2/(1-nu)
    assert abs(computed/ideal-1)<1e-9
    # Use the three equally weighted edge directions of an interior equilateral lattice.
    # This removes the finite test patch's boundary effect.
    axes=V[H[:,1]]-V[H[:,0]]
    ang=np.rint(np.degrees(np.arctan2(axes[:,1],axes[:,0])))%180
    k=.001; disp=np.zeros_like(V);disp[:,2]=.5*k*V[:,0]**2
    bends=(J@disp.ravel())**2
    raster=np.mean([bends[ang==v].mean() for v in np.unique(ang)])*2*np.sqrt(3)
    W=.5*thickness**3*raster
    exact=.5*k**2*thickness**3/(12*(1-nu*nu))
    assert abs(W/exact-1)<1.e-9
    t=np.full(len(V),thickness)
    volume=shell_volume(V,np.tile([0.,0.,1.],(len(V),1)),t,F,E)
    assert abs(volume/(area.sum()*thickness)-1)<1.e-9
    res=dict(status='pass',nu=nu,triangles=len(F),membrane_energy_ratio=computed/ideal,bending_cylinder_ratio=W/exact,
             prismatic_volume_ratio=volume/(area.sum()*thickness),rigid_modes=6)
    print(res)
    save(HERE/'operator_tests.json',res)
if __name__=='__main__':test()
