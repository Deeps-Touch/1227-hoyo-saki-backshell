from geo import *
import csv,datetime,shutil
from PIL import Image,ImageDraw,ImageFont
def angle_report(pose,folder):
 p=Path(pose);out=Path(folder);out.mkdir(parents=True,exist_ok=True)
 inv=json.load(open('log/inventory.json'))
 groups=json.load(open(p/'fit.json'))['groups']
 cams=camdata(p/'cameras.json')
 raw=json.load(open(p/'cameras.json'))
 rows=[];detail=[]
 for g in groups:
  key=g['group'];photos=[n for n in cams if n.startswith(key+'/')]
  vals=[json.load(open('source/'+n+'.json')) for n in photos]
  y=[(raw[n]['angle'],az(cams[n])) for n in photos];ang,az0=np.array(y).T
  gaps=np.diff(np.r_[ang,360])
  for n,r,a,z,d in zip(photos,vals,ang,az0,gaps):
   c=raw[n];detail.append([key,r['src'],r['time'],r['lens'],r['iso'],r['aperture'],r['speed'],len(r['tags']),round(a,4),round(z,4),round(d,4),'首尾间隔' if n==photos[-1] else '相邻步长',round(c['err'],3) if c['err'] is not None else '',c.get('method','tags'),c.get('rings',''),round(c['ring_px'],4) if c.get('ring_px') is not None else '',r['mean'],r['sharp'],c.get('vents',''),round(c['vent_px'],4) if c.get('vent_px') is not None else ''])
  rows.append((key,len(photos),g['dip'],g['z_mm'],g['step_mean'],g['step_min'],g['step_max'],g['span'],g['remainder'],g['median_px'],g['p95_px'],min(r['n'] for k,r in raw.items() if k.startswith(key+'/'))))
 for name,head,rr in [('01_逐张角度和拍摄参数','组号 文件名 相机时间 焦距mm ISO 光圈 快门秒 有效标数 组起点后转角deg 相机方位deg 下一间隔deg 间隔类型 标角中位残差px 定位方式 匹配环标 环标中位残差px 中心亮度 中心拉普拉斯标准差 匹配孔数 孔心中位残差px',detail),('02_各高度统计','组号 张数 光轴俯角deg 相机距盘面mm 平均步长deg 最小步长deg 最大步长deg 首至尾deg 尾至首deg 角点中位误差px 角点P95误差px 最少Tag数',rows)]:
  with open(out/(name+'.csv'),'w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(head.split());w.writerows([[round(v,4) if isinstance(v,float) else v for v in y] for y in rr])
 W=1650;H=245+len(rows)*108
 img=Image.new('RGB',(W,H),(246,248,248));d=ImageDraw.Draw(img)
 def draw(x,y,text,size=24,color='#1A3345',bold=False):
  font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',size)
  d.text((x,y),text,font=font,fill=color)
 draw(54,28,'河妖后壳   /   逐张实测的转台角度',39,bold=True)
 draw(55,94,'竖线为照片位置，横坐标以每圈第一张为零点。橙色段为首尾之间没有拍到的区间。',23,'#446074')
 for a in range(0,361,45):
  x=283+3.12*a
  draw(x-12,150,str(a)+'°',21)
  d.line((x,189,x,H-45),fill='#d1dcdf',width=1)
 for j,(g,n,tilt,z,s,mn,mx,span,end,e,p95,nt) in enumerate(rows):
  y=203+j*108
  draw(53,y,f'{g}   /   {n} 张',27,bold=True);draw(55,y+42,f'俯角 {tilt:.1f}°',21,'#56727e')
  d.line((283,y+33,283+span*3.12,y+33),fill='#90C6C9',width=4)
  d.line((283+span*3.12,y+33,283+360*3.12,y+33),fill='#ee9b55',width=6)
  for r in detail:
   if r[0]==g:
    x=283+3.12*r[8];d.line((x,y+9,x,y+57),fill='#006B78',width=4)
  draw(1440,y+1,f'均值 {s:.2f}°',22)
  draw(1440,y+36,f'间隔 {end:.2f}°',22,'#af571f')
 img.save(out/'03_角度分布.png')
 g=inv['groups']
 info=f"""# 河妖后壳 · 采集与转台定位

文件快照时间 {inv['timestamp']}。已忽略 {inv['ignored']} 个带括号编号的文件。只读处理，不重命名、不删除相机文件。

| 组 | JPG | NEF | 完整配对 | 缺一侧或序号空缺 |
|---|---:|---:|---:|---|
"""
 for k,r in g.items():info+=f"| {k} | {r['jpg']} | {r['nef']} | {r['pairs']} | {', '.join(r['missing']+r['unseen']) or '—'} |\n"
 info+="""
## 坐标、尺度与误差

以转台轴线和盘面建立右手坐标，Z 向上，单位毫米。相机在拍摄时静止，求解中把转盘和同它一起转动的壳体视作固定，将相机反向绕轴运动。相机方位从 X 正方向向 Y 正方向为正。每圈的第一张分别归零，跨圈对齐要用实际外参。226 是手持近照，不套整圈模型。

黑边按实测 38.20 mm 约束，已应用 40 × 0.955。尺照和壳体尺寸不再二次缩放。相机光轴俯角与镜头至盘面高度均由多标签角点拟合。各圈允许独立焦距，联合估计径向畸变、主点和每张转角，允许贴纸平面略有偏差。

定位方式 tags 表示用 AprilTag 取姿态，joint 表示同时使用盘面标签和壳体圆贴，rings 标出完整标签被遮挡而依靠壳体圆贴的照片。tag+object 同时用盘面和壳上特征，object 表示用孔口与可见的壳上圆标补算。覆角按实测转角计算。翻面后表内方位保留各自相对于转盘的原始坐标，统一壳体坐标另见配准工程。

角点重投影误差按方向校正后的 2752 × 4128 工作照片统计。它评价转台上的标签能否被相机模型解释，不能直接当成壳体的毫米公差。中心亮度与拉普拉斯标准差只供同类视角找离群，通风孔、支架、景深和反光都会影响它们。

首尾间隔为 360° 减去已覆盖角度，仍在传输的圈会暂时偏大。照片最后一张未必与第一张重合。各组视角和支架遮挡须分别核对，翻面后必须另解刚体变换。

## 后续实测重点

- 以两侧螺杆中点间距、壳体切边到两孔中心距离、每侧真实孔距为第一优先级。孔距与孔径不能混用。
- 拆下锁扣量圆孔、长圆孔长短轴及长轴方向、底板贴合面与前壳扣合行程。通过低成本跨双锁试条验证，再决定正式打印。
- 用卡尺测通风孔附近、加强筋、口沿三个位置的壁厚，并核对开口长宽和壳深。3.5 与 5.5 mm 为用户提供的参考值。
"""
 (out/'00_说明.md').write_text(info,encoding='utf8')
 for f in ['cameras.json','tag_xyz.json','fit.json']:shutil.copyfile(p/f,out/f)
 shutil.copyfile('log/source.csv',out/'04_去重后源文件快照.csv')
 if Path('qc/rings.jpg').exists():shutil.copyfile('qc/rings.jpg',out/'05_跨高度同向对比.jpg')
if __name__=='__main__':angle_report(sys.argv[1],sys.argv[2])

