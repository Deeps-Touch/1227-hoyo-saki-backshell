from triangulate import *
def project_overlay(cams,key,X,idx,name):
 cam=Camera(key,cams[key]);uv=cam.project(X)
 im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
 x,y,w,h=json.loads((home/'obs'/(key+'.json')).read_text())['bounds']
 c=cam.center
 for j,(u,v) in enumerate(uv):
  pt=tuple(np.rint([u,v]).astype(int))
  color=(10,10,230) if ((X[j]-np.array([0,0,200]))@(c-X[j]))>0 else (255,220,20)
  cv.drawMarker(im,pt,color,cv.MARKER_CROSS,11,2,cv.LINE_AA)
  cv.putText(im,str(idx[j]),(pt[0]+5,pt[1]-5),0,.5,color,1,cv.LINE_AA)
 view=im[y:y+h,x:x+w]
 cv.imwrite(str(home/(name+'_'+key.replace('/','_')+'_id.jpg')),view,[1,91])
if __name__=='__main__':
 cams=json.loads((home.parent/'pose'/'cameras.json').read_text());name=sys.argv[1]
 t=json.loads((home/(name+'_tracks.json')).read_text())['vents']
 idx=[*range(57),58,59,61,63]
 X=np.array([t[i]['center'] for i in idx])
 for key in sys.argv[2:]:project_overlay(cams,key,X,idx,name)
