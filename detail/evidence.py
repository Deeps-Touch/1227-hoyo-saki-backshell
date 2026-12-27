"""Prepare 226 evidence from unmodified Z8P JPG files already stored in orig/ and med/."""
import cv2 as c, numpy as np, csv, math, json
from pathlib import Path
from PIL import Image
Path('proof').mkdir(exist_ok=True)
def write_csv(name,fields,rows):
    with open(name,'w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out);writer.writerow(fields);writer.writerows(rows)
def jpg(name,data,q=97):c.imwrite(str(Path('proof')/name),data,[1,q])
rows=[]
for i in range(1,49):
    file=Path('orig')/f'Z8P_{i:04}.JPG'
    with Image.open(file) as im:
        w,h=im.size
        ex=im.getexif()
        f=ex.get_ifd(0x8769)
        mm=float(f[0x920a]);fnum=float(f[0x829d]);iso=int(f[0x8827])
    a=c.imread(f'med/{i:02}.jpg')
    cue=f'proof/sheet{(i-1)//12}.jpg'
    if i<13:
        role='外壁三角通风孔'
        use='孔顶圆弧、孔壁与排布。局部细节图，无绝对尺寸。'
    elif i<25:
        role='锁扣外部'
        use='同侧多角度拟合。观察紧固件、金属包络与口缘折点。'
        cue=f'proof/latch{i}.jpg';jpg(f'latch{i}.jpg',a[500:1430,200:1180])
    elif i<29:
        role='紧固件内侧'
        use='十字槽螺钉、垫片与槽端。螺帽遮挡，隐藏段不作量测。'
        cue=f'proof/latch{i}.jpg';jpg(f'latch{i}.jpg',a[440:1320,140:1240])
    elif i<37:
        role='内壁铭牌'
        use='上行コウヨウ工房河妖，下行CUSTOMIZE。0031用于摊平参照。'
        cue=f'proof/tag{i}.jpg';jpg(f'tag{i}.jpg',a[500:1650])
        if i<32:jpg(f'label{i}.jpg',a[700:1500,120:1220])
    elif i==37:
        role='内壁全貌'
        use='左右锁扣、三处黑色贴片、加强带、下缘铭牌。'
        cue='proof/inside37.jpg';jpg('inside37.jpg',a)
    elif i<41:
        role='舌片内侧与邻近加强区'
        use='内层剖面起伏、黑色贴片、方形纸标记。'
        cue=f'proof/crown{i}.jpg';jpg(f'crown{i}.jpg',a[400:1520,:])
    elif i<43:
        role='舌片外侧'
        use='端部轮廓、边口和伸出量参照。'
        cue=f'proof/crown{i}.jpg';jpg(f'crown{i}.jpg',a[400:1520,:])
    else:
        role='卷尺与双锁扣' if i<45 else '卷尺单边近照'
        use='同一截面两端读差' if i<45 else '复核单边刻线及壁厚投影，避免跨幅作差'
        cue=f'proof/ruler{i}.jpg';jpg(f'ruler{i}.jpg',c.rotate(a[round(.34*a.shape[0]):round(.68*a.shape[0])],c.ROTATE_180),98)
    rows.append([file.name,file.stat().st_size,w,h,ex[274],mm,fnum,iso,role,use,cue])
write_csv('frame_index.csv',['图号','JPG字节','原始宽px','原始高px','EXIF方向','焦距mm','光圈F','ISO','对象','用途及限制','证据文件'],rows)

# Coordinates in side43_0, side43_1, side44_0, side44_1. Uses local ticks on the TOP tape margin.
# Per endpoint: clicked x at reference tick, top y, reference reading in mm, second tick x 10 mm right,
# visible outer edge, visible inner edge, endpoints for exposed screws if both visible.
observations=[
(43,0,337,586,100,533,400,470,(304,174),(272,557)),
(43,1,280,851,320,479,302,238,(445,352),(445,739)),
(44,0,321,682,100,528,346,421,None,None),
(44,1,376,829,320,588,360,282,(463,306),(513,730))]
rows=[]
lookup={}
for i,j,x0,y,m0,x1,outer,inner,p0,p1 in observations:
    a=c.rotate(c.imread(f'orig/Z8P_{i:04}.JPG')[round(.34*2064)*4:round(.68*2064)*4],c.ROTATE_180)
    x,y0,w,h=([(80,245,226,501),(1180,255,1330,530)] if i==43 else [(30,350,176,660),(1170,323,1320,635)])[j]
    b=((a[y0*4:h*4,x*4:w*4]/255.)**.55*255).astype('uint8')
    name=f'side{i}_{j}.jpg'
    jpg(name,b)
    scale=(x1-x0)/10
    out=m0+(outer-x0)/scale
    inn=m0+(inner-x0)/scale
    gap=math.dist(p0,p1)/scale if p0 else None
    lookup[(i,j)]=(out,inn)
    values=[i,'左' if j==0 else '右',name,m0,x0,x1,y,scale,outer,inner,round(out,2),round(inn,2),round(abs(out-inn),2),str(p0 or ''),str(p1 or ''),round(gap,2) if gap else '遮挡']
    rows.append(values)
    if p0:
        c.line(b,p0,p1,(40,200,240),3,c.LINE_AA)
        for p in [p0,p1]:
            c.circle(b,p,12,(255,255,255),2,c.LINE_AA)
    for px,color in [(outer,(0,220,255)),(inner,(25,220,70))]:
        c.arrowedLine(b,(px,y-105),(px,y-5),color,4,c.LINE_AA,tipLength=.15)
    for px in [x0,x1]:
        c.line(b,(px,y+2),(px,y+44),(227,95,70),3,c.LINE_AA)
    b=c.copyMakeBorder(b,130,0,0,0,c.BORDER_CONSTANT,value=(32,31,28))
    for z,(s,color) in enumerate([(f'Z8P_{i:04} / {"L" if j==0 else "R"}  |  mm',(240,240,240)),(f'OUT {out:.1f}',(0,220,255)),(f'IN {inn:.1f}',(25,220,70))]):
        c.putText(b,s,(16,z*36+36),0,.91,color,2,c.LINE_AA)
    jpg('read_'+name,b)
write_csv('tape_points.csv',['图号','翻转后画面端','原像素局部图','基准刻度mm','基准x','基准+10mm的x','尺上沿y','px/mm','塑料外沿x','塑料内沿x','外读数mm','内读数mm','表观厚度mm','第一螺杆中心px','第二螺杆中心px','孔距投影mm'],rows)
for i in [43,44]:print(i,np.array(lookup[(i,1)])-np.array(lookup[(i,0)]))
print(rows)
