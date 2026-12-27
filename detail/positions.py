from outside import *
def centerview(n,r=430):
    a=cv.imread('../source/'+n+'.jpg',cv.IMREAD_REDUCED_COLOR_2)
    center=np.rint(project([[0,0,195]],C[n])[0]/2).astype(int)
    x,y=center
    return a[y-r:y+r,x-r:x+r],center
if __name__=='__main__':
 names=[]
 for i,az0 in enumerate([40,115,220,298]):
    n=closest(C,'214',az0); names.append(n)
    b,cc=centerview(n)
    cv.imwrite(str(D/f'con{i}.jpg'),b,[1,98])
 print(names)
