from triangulate import *
def plot(points,labels,path,score=None):
 img=np.full((1280,1800,3),245,np.uint8)
 for n,(xx,yy) in enumerate([(0,1),(0,2),(1,2)]):
  scale=2.7 if not n else 2.55
  center=np.array([[450,590],[1330,560],[1330,1200]])[n]
  xbase,ybase=center
  x0,y0=(xbase-420,ybase-420) if n==0 else (xbase-410,ybase-535)
  cv.putText(img,['XY','XZ','YZ'][n],(x0,y0-10),0,.77,(45,45,45),1,cv.LINE_AA)
  for a in range(-150,151,50):
   x=int(round(xbase+scale*a))
   cv.line(img,(x,y0),(x,ybase+(420 if not n else 0)),(205,205,205),1)
   y=round(ybase-scale*(a if not n else a+100))
   if y0<=y:cv.line(img,(x0,y),(xbase+410,y),(205,205,205),1)
  for i,p in enumerate(points):
   q=(int(xbase+scale*p[xx]),int(ybase-scale*(p[yy] if not n else p[yy]-60)))
   if score is None:c=(190,80,60)
   elif score[i]>=30:c=(135,80,25)
   elif score[i]>=11:c=(50,120,60)
   else:c=(60,85,205)
   cv.circle(img,q,6,c,-1,cv.LINE_AA)
   cv.putText(img,str(labels[i]),(q[0]+6,q[1]-5),0,.5,c,1,cv.LINE_AA)
 cv.imwrite(str(path),img)
if __name__=='__main__':
 name=sys.argv[1] if len(sys.argv)>1 else 'A'
 t=json.loads(Path(name+'_tracks.json').read_text())['vents']
 idx=[i for i,s in enumerate(t) if s['high']>=7]
 plot([t[i]['center'] for i in idx],idx,name+'_plot.jpg',[t[i]['high'] for i in idx])
