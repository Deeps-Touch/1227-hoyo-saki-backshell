"""Print-friendly photo charts for compare.py. Charts do not alter the coordinates used for measurement."""
import os
from pathlib import Path
from functools import lru_cache
import cv2 as cv,numpy as np
from PIL import Image,ImageFont,ImageDraw
from compare import view_samples,image,stats
INK='#152f3f';MUTED='#496472';TEAL='#036967';RUST='#a53317';HAIR='#b7cbcf';PAPER='#f5f7f7'
CYAN='#00e3ff';ORANGE='#ffb21b';RED='#f7284c';GRAPHITE='#143945'
@lru_cache(None)
def font(size,bold=False):
    f=os.environ.get('QC_FONT_BOLD' if bold else 'QC_FONT','C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc')
    return ImageFont.truetype(f,size)
def txt(d,x,y,t,size=24,color=INK,bold=False,anchor='la'):
    d.text((x,y),t,font=font(size,bold),fill=color,anchor=anchor)
def line(d,x0,y,x1,col=HAIR,w=2):d.line((x0,y,x1,y),fill=col,width=w)
def centre(d,x,y,r,c,fill=None,w=2):
    d.ellipse((x-r,y-r,x+r,y+r),outline=c,fill=fill,width=w)
def fmt(v):return f'{v:.2f}'
def head(w,h,title,desc,num,data):
    page=Image.new('RGB',(w,h),PAPER);d=ImageDraw.Draw(page)
    txt(d,56,32,'河妖后壳     /     影像复核     /     '+num,23,TEAL,True)
    txt(d,w-56,32,data['version']+'     ∙     '+data['camera_set']+'     ∙     STL '+data['model_sha256'][:10],22,MUTED,True,'ra')
    txt(d,56,78,title,43,INK,True)
    txt(d,56,147,desc,24,MUTED)
    line(d,56,197,w-56,INK,3)
    return page,d
def finish(page,name,first,second):
    d=ImageDraw.Draw(page);w,h=page.size
    line(d,56,h-116,w-56,TEAL,2)
    txt(d,56,h-100,first,23,INK,True)
    txt(d,56,h-59,second,21,MUTED)
    page.save(name,optimize=True)
def screen(img,origin,dim,scale):
    x0,y0=origin;w,h=dim
    z=cv.warpAffine(img,np.array([[scale,0,-x0*scale],[0,scale,-y0*scale]],np.float32),(w,h),flags=cv.INTER_CUBIC if scale>=1 else cv.INTER_LINEAR)
    return Image.fromarray(cv.cvtColor(z,cv.COLOR_BGR2RGB))
def crop(im,ctr,w,h,scale):
    x0,y0=ctr-[w/(2*scale),h/(2*scale)]
    return screen(im,(x0,y0),(w,h),scale),lambda p: (np.asarray(p)-[x0,y0])*scale
def overlay(thumb,loc,row,kind):
    mag=2
    layer=Image.new('RGBA',(thumb.width*mag,thumb.height*mag),(0,0,0,0))
    d=ImageDraw.Draw(layer)
    pts=loc(row['projection'])*mag
    if kind=='arc':
        path=loc(row['paths'][0])*mag
        d.line(list(map(tuple,path)),fill=GRAPHITE,width=8)
        d.line(list(map(tuple,path)),fill=CYAN,width=4)
    if kind=='badge':
        for path in row['paths']:
            p=loc(path)*mag
            d.line(list(map(tuple,np.vstack([p,p[0]]))),fill=(0,85,98,200),width=2)
    if kind in ('A','B'):
        d.line(list(map(tuple,pts)),fill='#042632',width=6)
        d.line(list(map(tuple,pts)),fill=CYAN,width=3)
    for q,p in zip(loc(row['obs'])*mag,pts):
        r=(10 if kind in ('A','B') else 7)*mag
        x,y=p
        if kind!='arc':
            for k,c in ((8,GRAPHITE),(4,CYAN)):
                d.line((x-r,y,x+r,y),fill=c,width=k);d.line((x,y-r,x,y+r),fill=c,width=k)
        x,y=q
        centre(d,x,y,r+1,GRAPHITE,None,7)
        centre(d,x,y,r,ORANGE,None,4)
    return Image.alpha_composite(thumb.convert('RGBA'),layer.resize(thumb.size,Image.Resampling.LANCZOS)).convert('RGB')
def outline(data,edges,args):
    stat=data['metrics']['all']
    page,d=head(1980,1798,'整壳外轮廓  /  五组实拍视角',
                f"共 {stat['frames']} 张照片，{stat['N']:,} 个有效轮廓点。绝对偏差中位数 {stat['median_px']:.2f} px，第 95 百分位 {stat['p95_px']:.2f} px。", '01',data)
    # Include a systematically selected harder view instead of an ideal-only reel.
    bad=max([k for k in edges if k not in view_samples] or list(edges),key=lambda k:stats(edges[k])[6])
    for i,n in enumerate(view_samples+[bad]):
        j=i%3;k=i//3
        x=56+j*632;y=221+k*685;w=602;h=580
        r=edges[n];raw=image(args.source,n)
        a=stats(r)
        txt(d,x,y,n,25,TEAL,True)
        txt(d,x+w,y+2,('高偏差抽查' if i==5 else f'有效率 {a[2]:.1f}%'),22,RUST if i==5 else MUTED,True,'ra')
        sc=min((w-45)/r['span'][0],(h-38)/r['span'][1])
        z,loc=crop(raw,r['lo']+r['span']*.5,w,h,sc)
        draw=ImageDraw.Draw(z)
        q=loc(r['contour'])
        draw.line(list(map(tuple,np.vstack([q,q[0]]))),fill=GRAPHITE,width=3)
        draw.line(list(map(tuple,np.vstack([q,q[0]]))),fill=CYAN,width=1)
        for m,(pt,e,kf) in enumerate(zip(loc(r['obs']),r['signed'],r['flag'])):
            if kf!='keep' or (m%4 and abs(e)<4):continue
            centre(draw,*pt,2.25,RED if abs(e)>4 else ORANGE,RED if abs(e)>4 else ORANGE,1)
        page.paste(z,(x,y+43))
        txt(d,x,y+631,f'中位数 {a[4]:.2f} px',22,INK,True)
        txt(d,x+w,y+631,f'P95  {a[6]:.2f} px',22,INK,True,'ra')
    txt(d,56,1600,'青线为模型投影，橙点为照片边缘抽样，红点标出绝对偏差大于 4 px 的匹配。无点区包含剔除段和未展示的采样点。',23,INK)
    finish(page,args.out/'01_outline.png',f"区域覆盖率 {stat['coverage_pct']:.1f}%    ·    中位数按投影深度折算约 {stat['median_equiv_mm']:.2f} mm    ·    P95 折算约 {stat['p95_equiv_mm']:.2f} mm",
           '检查的是照片像面上外轮廓法向位置。排除底座、扣件邻域、弱对比和多解段。相邻孔缘、色差、反光可能导致误识别。')
def features(data,rows,args,lock=True):
    if lock:
        title='两侧锁扣  /  可见螺杆端面的轴线核对'
        desc='从壳体 STL 提取实际槽口中心，沿安装法向外推至金属端面。每侧使用 8 张照片，共 32 个端面中心。'
        samples=[('A','214/0010'),('A','217/0042'),('B','215/0030'),('B','216/0038')]
    else:
        title='舌片上缘与内侧浮字框  /  局部重合度'
        desc='舌片在相同横坐标比较上下偏移，浮字框比较四角。照片保持相机原方向，右栏线条由成品 STL 表面采样。'
        samples=[('arc','214/0048'),('arc','217/0026'),('badge','214/0046'),('badge','215/0044')]
    page,d=head(1960,1752,title,desc,'02' if lock else '03',data)
    txt(d,56,221,'实拍原图裁切',24,TEAL,True)
    txt(d,742,221,'实拍叠加模型投影',24,TEAL,True)
    txt(d,1436,221,'像面绝对偏差',24,TEAL,True)
    for ix,(kind,n) in enumerate(samples):
        y=273+ix*323
        r=rows[kind][n];im=image(args.source,n)
        q=r['obs'];w=665;h=298
        ctr=(q.min(0)+q.max(0))*.5
        if lock:ctr[1]+=16
        elif kind=='arc':ctr[1]+=24
        scale=min((w-(228 if lock else 90))/np.ptp(q[:,0]),(h-49)/max(np.ptp(q[:,1]),50),3.85 if lock else 3.15)
        if lock:scale=min(scale,1.95)
        z,loc=crop(im,ctr,w,h,scale)
        page.paste(z,(56,y));page.paste(overlay(z,loc,r,kind),(742,y))
        x=1436
        label=kind+' 侧' if lock else ('舌片' if kind=='arc' else '浮字框')
        txt(d,x,y+10,label+'     /     '+n,26,INK,True)
        txt(d,x,y+67,f"本图中位数  {np.median(r['px']):.2f} px",23,INK)
        txt(d,x,y+109,f"本图最大值  {np.max(r['px']):.2f} px",23,INK)
        line(d,x,y+163,1904)
        stat=data['metrics'][kind]
        txt(d,x,y+185,f"该项共 {stat['frames']} 张   ·   {stat['N']} 点",21,MUTED)
        txt(d,x,y+225,f"整体中位数 {stat['median_px']:.2f}   /   P95 {stat['p95_px']:.2f} px",22,TEAL,True)
    txt(d,56,1573,'橙圈中心为照片点读，青十字或青线为模型预测。圆圈只为标记，不表示公差。' if lock else '橙圈中心为照片点读，青线或青十字为投影位置。浮字笔画仅供目视对照，误差统计只用外框四角。',23,MUTED)
    if lock:
        a,b=[data['screws'][k] for k in 'AB']
        finish(page,args.out/'02_latches.png',f"槽中心距与端面三角化参考值     A 侧 {a['slot_spacing_mm']:.2f} / {a['visible_tip_spacing_mm']:.2f} mm     ∙     B 侧 {b['slot_spacing_mm']:.2f} / {b['visible_tip_spacing_mm']:.2f} mm",
          f"端面位置假定高于安装基面 {data['z_tip_assumption_mm']:.2f} mm。反光、杆体倾斜及拍摄姿态都会影响定位。安装前须用实物锁扣复核并试装。")
    else:
        finish(page,args.out/'03_details.png','同一批相机的补充点读，使用各部位原始点击表中未列出的视角。','照片分辨率、光照与边缘圆角限制了点读精度。舌片上缘不约束背面厚度。浮字框重合不代表笔画深浅与实物一致。')
# Fixed photo-space windows. These same coordinates are retained for later models.
detail_samples=[('217/0004',(1003,1160)),('217/0001',(1872,1185)),('214/0048',(1717,1376)),('216/0023',(1756,1517))]
def ear_chart(data,edges,args):
    page,d=head(1960,1698,'开口两侧高点  /  局部轮廓偏差',
                '在首轮候选的高偏差区域固定取景窗，便于逐版比较。左侧为照片，右侧为同一区域的 STL 投影与实拍边缘。','04',data)
    txt(d,56,221,'原图裁切',24,TEAL,True)
    txt(d,666,221,'模型与实拍对照',24,TEAL,True)
    txt(d,1280,221,'该窗口内的有符号法向偏差',24,TEAL,True)
    stats_out=[]
    for j,(n,ctr) in enumerate(detail_samples):
        r=edges[n]
        y=271+j*310;w=580;h=288
        img=image(args.source,n)
        a,loc=crop(img,np.asarray(ctr),w,h,1.80)
        b=a.copy();draw=ImageDraw.Draw(b)
        poly=loc(r['contour'])
        draw.line(list(map(tuple,np.vstack([poly,poly[0]]))),fill=GRAPHITE,width=4)
        draw.line(list(map(tuple,np.vstack([poly,poly[0]]))),fill=CYAN,width=2)
        p,q=loc(r['uv']),loc(r['obs'])
        ok=(r['flag']=='keep')&(p[:,0]>=0)&(p[:,0]<w)&(p[:,1]>=0)&(p[:,1]<h)
        for z in q[ok]:
            centre(draw,*z,3.6,GRAPHITE,ORANGE,1)
        page.paste(a,(56,y));page.paste(b,(666,y))
        e=r['signed'][ok]
        low,md,high=np.percentile(e,[10,50,90])
        txt(d,1280,y+14,n,27,INK,True)
        txt(d,1900,y+18,f'{len(e)} 点',20,MUTED,True,'ra')
        txt(d,1280,y+75,f'P10  {low:+.2f}       P50  {md:+.2f}       P90  {high:+.2f} px',23,INK)
        x0=1588;wpx=27;v=y+171
        line(d,1318,v,1858,HAIR,3)
        for value in (-10,-5,0,5,10):
            x1=x0+value*wpx
            d.line((x1,v-10,x1,v+10),fill=MUTED,width=2)
            txt(d,x1,v+22,str(value),20,MUTED,False,'ma')
        line(d,x0+low*wpx,v,x0+high*wpx,TEAL,9)
        centre(d,x0+md*wpx,v,9,INK,ORANGE,3)
        stats_out.append((n,len(e),low,md,high))
    finish(page,args.out/'04_rim.png','青线为模型轮廓，橙点为实拍边缘。正值表示照片边缘偏向模型外侧，负值表示偏向内侧。','横线为本窗口第 10 至第 90 百分位，圆点为中位数。相对两侧方向相反时，正负偏差可能抵消，需结合左侧照片复核。')
    return stats_out
