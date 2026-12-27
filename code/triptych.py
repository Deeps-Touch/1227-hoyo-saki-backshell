"""Contact sheets in identical camera rays. No calibration based on the rendered plates."""
from pathlib import Path
import sys,os,json,csv
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path[:0]=[str(Path(i).resolve()) for i in ('studio','detail','validation/libs')]
import studio as st
import numpy as np
from PIL import Image,ImageDraw,ImageFont
def main(folder,run,n,lim):
 d=Path(folder);p=Path('gs/runs')/run;out=d/'comparison';out.mkdir(exist_ok=True)
 views=json.load(open(Path('gs')/run/'views.json'));W=views['width']
 table={v['key']:v for v in views['views']}
 rows=list(csv.DictReader(open(p/'scores.csv',encoding='utf-8-sig')))
 stage=st.Studio(d/'photo_frame/back.stl',True,72)
 nrows=3;gap=20;pitch=n+gap
 def text(x,y,t,sz,bold=False,col='#234048'):
  path=os.environ.get('CJK_BOLD' if bold else 'CJK_FONT','C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc')
  dr.text((x,y),t,font=ImageFont.truetype(path,sz),fill=col)
 for i,m in enumerate(rows[:lim]):
  r=i%nrows
  if not r:
   img=Image.new('RGB',(3*pitch+gap,170+3*(n+59)),(244,243,238));dr=ImageDraw.Draw(img)
   text(gap,20,'河妖    /    同一机位实拍与重建对照',35,True);text(3*pitch-135,22,f'{i//3+1:02}    /    {(len(rows)+2)//3:02}',24)
   for j,s in enumerate(['01    实拍裁切  ·  留出帧','02    3DGS  ·  同视角渲染','03    实体  ·  模拟装扣']):
    text(gap+j*pitch,80,s,23,True)
  key=m['key'];v=table[key];C=np.array(v['center_mm']);R=np.array(v['R']);K=np.array(v['Kcv']);D=1000.
  H=R.T@np.diag([1,-1,-1])
  cam=dict(center=C-H[:,2]*D,axes=H,dist=D,wide=W*D/K[0,0],shift=np.array([.5-(K[0,2]+.5)/W,(K[1,2]+.5)/W-.5]),ground=False)
  cad=stage.frame(cam,n,n,'inside',aa=2,opaque=False,ground=False)
  a=np.clip(cad[:,:,3:4].astype(float)/255,0,1)
  cad=Image.fromarray(np.rint(cad[:,:,:3]*a).astype('uint8'))
  y=122+r*(n+59)
  for j,q in enumerate(['gt','render','mesh']):
   tile=Image.open(p/('eval-%s-%05d.png'%(q,int(m['index'])))).convert('RGB') if j<2 else cad
   img.paste(tile.resize((n,n),Image.Resampling.LANCZOS),(gap+j*pitch,y))
  text(gap,y+n+10,key.replace('/','    /    Z8P_'),21,True)
  text(gap+pitch,y+n+10,'主体    %.2f dB    ·    SSIM %.3f'%(float(m['masked_psnr']),float(m['masked_ssim'])),20)
  text(gap+2*pitch,y+n+10,'忽略定位贴和粘贴物，仅比对形状',19)
  if r==nrows-1 or i==len(rows)-1:
   if r<2:img=img.crop((0,0,img.width,170+(r+1)*(n+59)));dr=ImageDraw.Draw(img)
   text(gap,125+(r+1)*(n+59),'留出帧未用于高斯颜色训练。机位和几何先验共用，图像指标不代表尺寸公差。',19,col='#557174')
   img.save(out/(key[:3]+'_compare.jpg'),quality=95,subsampling=0)
if __name__=='__main__':main(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 584,int(sys.argv[4]) if len(sys.argv)>4 else 999)


