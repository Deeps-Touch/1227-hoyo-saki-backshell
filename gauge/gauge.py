"""A4 lock comparison sheet. Only Python standard library is required.
Use python gauge.py --help. Dimensions in millimetres; never an installation jig."""
from pathlib import Path
import xml.etree.ElementTree as ET
import html, argparse, json, math

BASE=Path(__file__).resolve().parent
INK='#173544';TEAL='#006a67';GREY='#47606a';HAIR='#a9bdc0';RED='#973519'
fmt=lambda v:('%0.5f'%v).rstrip('0').rstrip('.')
def make(span=218.87,pitches=(20.14,20.46),length=5.4,width=2.6,edge=8):
    if not 175<=span<=232 or not all(16<=v<=21 for v in pitches): raise ValueError('Dimensions outside the sheet layout')
    if not .8<width<=length<=6.0 or not 6.7<=edge<=10: raise ValueError('Slot or edge outside the sheet layout')
    corners=((297-span)/2,(297+span)/2)
    lines=['<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210" role="img" aria-labelledby="title desc">',
           '<title id="title">河妖后壳锁扣尺寸核对纸</title>',
           '<desc id="desc">A4 横向原大打印，先复核一百毫米刻度和二十毫米方格，再比较两只锁扣。不得按纸钻孔。</desc>',
           '<style>text{font-family:"Microsoft YaHei","Microsoft JhengHei","Noto Sans CJK SC","Source Han Sans SC","PingFang SC",sans-serif;font-variant-numeric:tabular-nums}path,line,rect,circle{shape-rendering:geometricPrecision}</style>',
           '<rect width="297" height="210" fill="white"/>']
    put=lines.append
    def text(x,y,s,size=3.2,fill=INK,weight=400,align='start'):
        put(f'<text x="{fmt(x)}" y="{fmt(y)}" fill="{fill}" font-size="{size}" font-weight="{weight}" text-anchor="{align}">{html.escape(str(s))}</text>')
    def line(x0,y0,x1,y1,c=INK,lw=.22,dash='',ident=''):
        extra=(f' stroke-dasharray="{dash}"' if dash else '')+(f' id="{ident}"' if ident else '')
        put(f'<line x1="{fmt(x0)}" y1="{fmt(y0)}" x2="{fmt(x1)}" y2="{fmt(y1)}" stroke="{c}" stroke-width="{lw}"{extra}/>')
    def box(x,y,w,h,c=INK,lw=.18,r=0,fill='none',ident=''):
        ref=f' id="{ident}"' if ident else ''
        put(f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{fmt(w)}" height="{fmt(h)}" rx="{fmt(r)}" stroke="{c}" stroke-width="{fmt(lw)}" fill="{fill}"{ref}/>')
    def path(d,c=INK,lw=.2,fill='none',extra=''):
        put(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{fmt(lw)}" {extra}/>')
    def circle(x,y,r,c=INK,lw=.2,fill='none',ident=''):
        ref=f' id="{ident}"' if ident else ''
        put(f'<circle cx="{fmt(x)}" cy="{fmt(y)}" r="{fmt(r)}" stroke="{c}" stroke-width="{fmt(lw)}" fill="{fill}"{ref}/>')
    def cross(x,y,r,c=TEAL,lw=.15):
        line(x-r,y,x+r,y,c,lw);line(x,y-r,x,y+r,c,lw)
    def hdim(x1,x2,y,caption):
        line(x1,y,x2,y,TEAL,.19)
        for x,s in [(x1,1),(x2,-1)]:
            path(f'M {x} {y} l {1.8*s} -.56 v 1.12 Z',TEAL,.04,TEAL)
        text((x1+x2)/2,y-1.55,caption,3.0,TEAL,700,'middle')
    def vdim(x,y1,y2,capt,align):
        line(x,y1,x,y2,TEAL,.19)
        for y,s in [(y1,1),(y2,-1)]:
            path(f'M {x} {y} l -.55 {s*1.6} h 1.1 Z',TEAL,.04,TEAL)
        text(x+align*1.5,(y1+y2)/2+1.02,capt,2.95,TEAL,700,'end' if align<0 else 'start')
    def step(y,num,s):
        text(12,y,num,3.8,TEAL,700)
        line(19,y-3.8,19,y+.5,TEAL,.38)
        text(22,y,s,4.0,INK,700)
    def label(x,y,l,v):
        text(x,y,l,3.15,GREY)
        text(x+57,y,v,3.35,INK,700,'end')
    # Heading and scale checks
    text(12,17.4,'河妖后壳   锁扣尺寸核对纸',6.9,INK,700)
    text(285,16.9,'A4 横向      /      1∶1      /      单位 mm',3.5,TEAL,700,'end')
    line(12,23,285,23,INK,.52)
    step(31.2,'01','先校准打印比例')
    text(12,38.8,'选「实际大小」或 100%，关闭适应页面。',3.3)
    text(12,45.2,'关闭页眉页脚。用直尺量右侧刻度与方框。',3.3)
    text(12,51.6,'任一方向尺寸不符，停止比对并重新打印。',3.3)
    text(100,31.2,'100 mm 校准尺',3.35,INK,700)
    text(200,31.2,'量 0 与 100 两条刻线的中心距',2.93,GREY,400,'end')
    line(100,42,200,42,INK,.23,ident='scale100')
    for i in range(101):
        p=7.25 if i%10==0 else 4.8 if i%5==0 else 2.6
        line(100+i,42,100+i,42-p,INK,.24 if not i%10 else .14)
        if i%10==0:text(100+i,46.7,i,2.85,INK,400,'middle')
    text(100,52.4,'实测',3.05,GREY)
    line(109,52.5,131,52.5,GREY,.18)
    text(132.5,52.4,'mm',3.,GREY)
    box(222,30.2,20,20,INK,.2,ident='square20')
    text(247,35.4,'20 × 20 mm',3.55,INK,700)
    text(247,41.9,'横、纵都要量',3.15,GREY)
    text(247,48.1,'以线中心为准',3.15,GREY)
    line(12,58,285,58,HAIR,.23)
    step(66.4,'02','单侧锁扣局部正投影')
    text(285,66.3,'将拆下的原扣与对应图形逐侧比对。两图各用自己的安装平面。',3.25,GREY,400,'end')
    line(148.5,72,148.5,128,HAIR,.18)
    # Each plate uses its own local coordinates, with y pointing into the bowl.
    for i,(side,pitch) in enumerate(zip('AB',pitches)):
        dx=i*140
        cx=44+dx;cy=99.5
        left,right=cx-13.15,cx+13.15
        upper,lower=cy-6.35,cy+16.95
        yedge=cy-edge
        x1,x2=cx-pitch/2,cx+pitch/2
        put(f'<g id="plate{side}">')
        text(cx,76.3,side+' 侧',4.25,INK,700,'middle')
        for xx in [x1,x2]:line(xx,85.5,xx,cy-1.9,TEAL,.13,'1 .7')
        hdim(x1,x2,86.5,f'{pitch:.2f}')
        line(left-6,yedge,right+6,yedge,INK,.32)
        line(left-6,cy,right+1.9,cy,GREY,.15,'1.3 .65')
        # Visible carrier outline, posterior window and the slight relief at the mouth.
        path(f'M {left} {upper} h 7.435 v 1.175 a .35 .35 0 0 0 .35 .35 h 10.73 a .35 .35 0 0 0 .35 -.35 v -1.175 H {right} V {lower-3.6} a 3.6 3.6 0 0 1 -3.6 3.6 H {left+3.6} a 3.6 3.6 0 0 1 -3.6 -3.6 Z',INK,.26,'none',f'id="carrier{side}"')
        box(cx-5.16,cy+4.39,10.32,8.12,GREY,.18,.46)
        for j,xx in enumerate([x1,x2]):
            box(xx-length/2,cy-width/2,length,width,TEAL,.24,width/2,ident=f'slot{side}{j+1}')
            cross(xx,cy,1.64,TEAL,.15)
            circle(xx,cy,.24,TEAL,.13,TEAL,ident=f'axis{side}{j+1}')
        vdim(left-5,yedge,cy,f'约{edge:g}',-1)
        for yy in [upper,lower]:line(right+.65,yy,right+5.4,yy,GREY,.13)
        vdim(right+4.1,upper,lower,'23.3',1)
        for xx in [left,right]:line(xx,lower-.4,xx,lower+7.7,GREY,.13)
        hdim(left,right,lower+6.9,'26.3')
        x=79+dx
        label(x,77.4,'螺杆中心距估计',f'{pitch:.2f}')
        line(x,80.4,x+57,80.4,HAIR,.18)
        label(x,86.8,'背板外廓参考','26.3 × 23.3')
        label(x,94.6,'壳体试用短圆槽',f'{length:g} × {width:g}')
        label(x,102.4,'切边至两轴连线',f'约 {edge:g}')
        text(x,112.5,'原扣实测轴距',3.16,GREY)
        line(x+23,112.7,x+50.8,112.7,GREY,.18)
        text(x+57,112.5,'mm',2.97,GREY,400,'end')
        text(x,121.1,'上方粗线为切边，十字为螺杆轴心。',2.93,GREY)
        text(x,126.3,'短圆槽画在壳体上，背板仅示轮廓。',2.93,GREY)
        put('</g>')
    text(12,133.3,'短圆槽按总长 × 总宽标注，槽长沿两轴连线。实物两杆等径时，可用两杆外跨减去一根杆径核算轴距。',3.19,INK)
    line(12,138.5,285,138.5,HAIR,.23)
    step(147.2,'03','两侧安装中心的直线间距')
    text(285,147.0,'每侧安装中心取两根螺杆之间的中点，以壳体外表面为基准。',3.25,GREY,400,'end')
    x1,x2=corners;y=162.
    line(x1,y,x2,y,TEAL,.24,ident='straight_span')
    for side,x in zip('AB',corners):
        circle(x,y,2.15,INK,.28,'white',f'origin{side}')
        cross(x,y,4,INK,.18)
        text(x-6 if side=='A' else x+6,y+1.2,side,3.73,INK,700,'end' if side=='A' else 'start')
    text(148.5,y-2.35,f'约 {span:.2f} mm',4.4,TEAL,700,'middle')
    text(148.5,174.2,'此线只表示两侧原点的三维直线距离。沿壳面量得的弧长、开口宽度和扣件安装方向都需另行核实。',3.28,INK,400,'middle')
    line(12,181,285,181,RED,.36)
    text(12,191.2,'禁止按纸钻孔',4.62,RED,700)
    text(52,188.7,'照片拟合值仅供比对，图示小数不代表加工精度。必须实测原扣并试装，确认孔位、切边及闭合行程。',3.33,RED,700)
    text(52,195.3,'两张局部投影不能拼接为跨曲面的钻孔定位图。此页不包含打印材料的收缩补偿。',3.16,INK)
    put('</svg>')
    svg='\n'.join(lines)
    root=ET.fromstring(svg)
    elems={e.get('id'):e for e in root.iter() if e.get('id')}
    def diff(a,b,field):return float(elems[b].get(field))-float(elems[a].get(field))
    assert root.get('width')=='297mm' and root.get('height')=='210mm'
    assert abs(diff('originA','originB','cx')-span)<1e-5
    assert float(elems['scale100'].get('x2'))-float(elems['scale100'].get('x1'))==100.
    assert all(float(elems['square20'].get(z))==20. for z in ('width','height'))
    for side,pitch in zip('AB',pitches):
        assert abs(diff('axis'+side+'1','axis'+side+'2','cx')-pitch)<1e-5
        for n in '12':
            rect=elems['slot'+side+n]
            assert [float(rect.get(k)) for k in ('width','height','rx')]==[length,width,width/2]
    return svg
def webpage(svg):
    return '''<!doctype html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>河妖后壳 · 锁扣尺寸核对纸</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#e9eeef;color:#173544;font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif}
header{display:flex;align-items:center;justify-content:space-between;gap:24px;margin:24px auto 18px;max-width:1122px;padding:0 15px;line-height:1.6}
header p{font-size:14px;margin:0}button{background:#006a67;color:white;border:none;border-radius:5px;font:inherit;padding:11px 18px;white-space:nowrap;cursor:pointer}
main{width:min(100%,297mm);margin:0 auto 32px;background:white;box-shadow:0 8px 30px #1d405514}
svg{display:block;width:100%;height:auto}
@page{size:A4 landscape;margin:0}
@media print{
  html,body,main{width:297mm;height:210mm;margin:0;padding:0;border:none;background:white;box-shadow:none;overflow:hidden}
  header{display:none!important}main{break-inside:avoid;page-break-inside:avoid}
  svg{display:block;width:297mm!important;height:210mm!important;max-width:none}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
</style></head><body>
<header><p><strong>打印后再比对，屏幕预览会随窗口大小调整。</strong><br>选择 A4 横向、实际大小或 100%，关闭适应页面、页眉和页脚。先校准，再量原扣，禁止按纸钻孔。</p>
<button type="button" onclick="window.print()">打印核对纸</button></header>
<main>'''+svg+'''</main></body></html>'''
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pose',type=Path,default=None,help='Optional detail/local/pose.json')
    p.add_argument('--span',type=float,default=218.87)
    p.add_argument('--pitches',nargs=2,type=float,default=(20.14,20.46))
    p.add_argument('--slot',nargs=2,type=float,default=(5.4,2.6))
    p.add_argument('--edge',type=float,default=8.)
    p.add_argument('--out',type=Path,default=BASE)
    args=p.parse_args()
    if args.pose:
        data=json.loads(args.pose.read_text(encoding='utf-8-sig'))
        args.span=round(math.dist(data['A']['origin'],data['B']['origin']),2)
        args.pitches=[round(data[x]['local_fit'][0],2) for x in 'AB']
    svg=make(args.span,args.pitches,*args.slot,args.edge)
    target=args.out;target.mkdir(exist_ok=True,parents=True)
    for ext,contents in [('svg',svg),('html',webpage(svg))]:
        (target/('lock_check_A4.'+ext)).write_text(contents,encoding='utf8')
    print('Validated A4 landscape geometry. Pitch, span, slot dimensions in mm:',args.pitches,args.span,args.slot)
if __name__=='__main__':main()
