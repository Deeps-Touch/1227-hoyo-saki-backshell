from combine import *
def atlas(cad,ids):
 cams=json.load(open('../pose/cameras.json'))
 images=[]
 for key,v in cams.items():
  if not (key.startswith('214/') or key.startswith('218/')):continue
  c=Camera(key,v)
  im=cv.imread(str(home.parent/'source'/(key+'.jpg')))
  boxes=[]
  for j in ids:
   uv=c.project(cad[j]['center'])[0]
   b=cv.getRectSubPix(im,(102,102),tuple(uv.astype(np.float32)))
   cv.drawMarker(b,(51,51),(255,255,0),cv.MARKER_CROSS,6,1,cv.LINE_AA)
   cv.putText(b,key[-2:] if key.startswith('214/') else 'b'+key[-2:],(3,15),0,.43,(255,200,0),1,cv.LINE_AA)
   boxes.append(b)
  images.append(np.vstack(boxes))
 for i in range(0,len(images),18):
  cv.imwrite('presence%02d.jpg'%i,np.hstack(images[i:i+18]))
if __name__=='__main__':
 cad={r['id']:r for r in json.load(open(home/'A_cad.json'))}
 data=calibrate(cad);add=multi_solve(data,cad)
 atlas(cad|add,[64,65,66,67,68,69,70,71])
