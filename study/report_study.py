"""Draw computation fields and write a standalone comparison sheet from a completed run."""
from shell_study import *
from PIL import Image,ImageFont,ImageDraw
import base64
from functools import lru_cache
LABELS=dict(back='壳背中心',side_A='锁座 A 侧',side_B='锁座 B 侧',tongue_side='舌片侧',letter_side='铭文侧',squeeze_AB='双侧对压')
ORDER=list(LABELS)
INK='#142e3a';BLUE='#137274';LIGHT='#edf2ef';ORANGE='#b04a27';SOFT='#657886'
@lru_cache(maxsize=64)
def font(n,bold=False):
    return ImageFont.truetype(str(Path(os.environ['WINDIR'])/'Fonts'/('msyhbd.ttc' if bold else 'msyh.ttc')),n)
def text(d,x,y,s,size=22,bold=False,color=INK,anchor='la'):
    d.text((x,y),s,font=font(size,bold),fill=color,anchor=anchor)
def image_map(run,ell):
    f=np.load(run/f'field_{ell:.2f}.npz')
    V,F,uv,t,fix,q,P=[f[k] for k in ('V','F','uv','thickness','fixed','intensity','load_points')]
    where=uv[F].mean(1)
    loc=V[F].mean(1)
    edge=cKDTree(V[fix]).query(loc)[0]<=25.
    with (run/'hotspots.csv').open(encoding='utf-8-sig') as h:
        peaks={row['case']:row for row in csv.DictReader(h) if int(row['rank'])==1 and float(row['light_mm'])==ell}
    pic=Image.new('RGB',(1512,1226),'#f5f7f4');d=ImageDraw.Draw(pic)
    caption='基准厚度' if ell==0 else f'面板最多减薄 {ell:.2f} mm'
    text(d,38,27,'变形能较集中的位置',40,True)
    text(d,1472,34,caption,30,True,BLUE,'ra')
    text(d,40,94,'展开示意图，舌片在上，铭文在下。灰色为加载和约束邻域，白色为通风孔，圆环标出其余区域的最高值。',21,False,SOFT)
    colors=np.array([[221,231,235],[158,199,210],[70,157,166],[50,128,126],[237,176,77],[184,65,36]],float)
    table=np.array([np.interp(np.linspace(0,1,256),[0,.15,.32,.5,.73,1],c) for c in colors.T]).T.astype('uint8')
    def transform(uv):return np.rint(uv*(732./530)+[366,359]).astype('int32')
    xy=transform(uv)
    for j,key in enumerate(ORDER):
        y,x=divmod(j,3);l=34+486*x;top=145+490*y
        target=P[[j]] if j<5 else P[[1,2]]
        shade=edge|(cKDTree(target).query(loc)[0]<=33.)
        field=np.full((718,732,3),255,'uint8')
        values=np.uint8(np.minimum(1.,np.log1p(q[:,j])/np.log(10))*255)
        c=table[values];c[shade]=[208,213,211]
        for points,rgb in zip(xy[F],c.tolist()):cv.fillConvexPoly(field,points,rgb,lineType=8)
        mark=peaks[key]
        j0=np.argmin(norm(loc-np.array([float(mark[k]) for k in ['x_mm','y_mm','z_mm']])))
        hxy=transform(where[j0])
        cv.circle(field,hxy,18,(255,255,255),8,cv.LINE_AA)
        cv.circle(field,hxy,18,(25,38,49),4,cv.LINE_AA)
        for p in target:
            idx=np.argmin(norm(V-p));cv.drawMarker(field,xy[idx],(50,65,74),cv.MARKER_CROSS,26,4,cv.LINE_AA)
        pic.paste(Image.fromarray(field).resize((430,422),Image.Resampling.LANCZOS),(l+20,top+53))
        text(d,l+4,top+3,LABELS[key],26,True)
        text(d,l+461,top+6,f"局部峰值 {float(mark['density_vs_shell']):.1f} 倍",20,False,SOFT,'ra')
    for x,c in enumerate(table.tolist()):d.rectangle((38+2*x,1148,39+2*x,1169),fill=tuple(c))
    text(d,36,1175,'低',18,False,SOFT);text(d,550,1175,'9 倍及以上',18,False,SOFT,'ra')
    text(d,626,1142,'颜色表示 14 mm 邻域的能量密度相对该工况全壳平均值的倍数。',21,False,INK)
    text(d,626,1178,'十字为施力中心。高值提示需要进一步复核，不能据此断定开裂。',21,False,SOFT)
    out=run/f'map_{ell:.2f}.png';pic.save(out,optimize=True)
    return base64.b64encode(out.read_bytes()).decode()
def compare(path):
    runs=json.loads((path/'runs.json').read_text(encoding='utf8'))
    meta=json.loads((path/'inputs.json').read_text(encoding='utf8'))
    mode=meta['options']['supports']
    ref=min([r for r in runs if r['stats']['mode']==mode and r['stats']['hinge_factor']==1],key=lambda r:r['stats']['chart_pitch_mm'])
    heading='双锁座固定' if mode=='both' else '双锁座与舌片根部固定'
    records=ref['comparisons']
    lev=[r['light_mm'] for r in ref['summary']]
    assert len(lev)==4 and lev[0]==0.
    evals=[r for r in runs if r['stats']['mode']==mode and r['stats']['hinge_factor']==1]
    worst_delta=max(abs(i['change_at_load_pct']-j['change_at_load_pct']) for r in evals for i,j in zip(r['comparisons'],records))
    variants=[]
    for v in ref['summary']:
        ell=v['light_mm']; selected=[r for r in records if r['light_mm']==ell]
        variants.append(dict(ell=ell,saving=v['mass_saving_pct'],volume=v['volume_cm3'],minimum=min(x['change_at_load_pct'] for x in selected),
                             maximum=v['max_load_defl_increase_pct'],cases=selected,peak=v['max_peak_disp_increase_pct'],
                             sensitivity=max(r['max_load_defl_increase_pct'] for k in runs for r in k['summary'] if r['light_mm']==ell)))
    save(path/'selection.json',dict(summary=variants,largest_change_across_pitches_pp=worst_delta,display_grid=ref['folder']))
    pic=Image.new('RGB',(1520,1080),'#f5f7f4');d=ImageDraw.Draw(pic)
    d.rectangle((0,0,1519,12),fill=BLUE)
    text(d,48,44,'河妖后壳    /    轻量化方案对比',44,True)
    text(d,1470,57,heading+'    ·    69 个通风孔',25,False,SOFT,'ra')
    text(d,50,118,'仅改变薄面板，保留筋、边唇和安装区厚度。按同一材料比较壳身，未计入锁扣、舌片实体与内字。',25,False,INK)
    for k,v in enumerate(variants):
        x=49+k*359;y=191;c=BLUE if k==1 else INK
        d.rounded_rectangle((x,y,x+341,y+217),20,fill='#e2f1ec' if k==1 else '#ffffff')
        text(d,x+23,y+18,'基准版' if k==0 else f"最多减薄 {v['ell']:.2f} mm",25,True,c)
        text(d,x+23,y+64,f"{v['saving']:.2f}%",42,True,c)
        text(d,x+210,y+82,'壳身减重',21,False,SOFT)
        text(d,x+23,y+138,f"估算壳身体积    {v['volume']:.1f} cm³",21,False,INK)
        text(d,x+23,y+174,f"加载挠度增幅    {v['minimum']:.1f}–{v['maximum']:.1f}%",21,False,INK)
    text(d,50,449,'相同载荷下，加载位置的挠度增加多少',31,True)
    text(d,1470,461,'每一行与基准版同一工况比较，增幅越小越硬',20,False,SOFT,'ra')
    y=519
    for i,v in enumerate(variants[1:]):text(d,303+i*402,y,f"减薄 {v['ell']:.2f} mm",23,True,INK)
    for j,key in enumerate(ORDER):
        yy=574+58*j;d.line((50,yy-9,1470,yy-9),fill='#dae3df',width=1)
        text(d,52,yy+3,LABELS[key],23,True,INK)
        for k,v in enumerate(variants[1:]):
            x=305+402*k;value=v['cases'][j]['change_at_load_pct']
            factor=max(16.,max(w['maximum'] for w in variants))
            d.rounded_rectangle((x,yy+10,x+236,yy+27),6,fill='#dfe6e4')
            d.rounded_rectangle((x,yy+10,x+236*max(0,value)/factor,yy+27),6,fill=[BLUE,'#607c96','#bc6038'][k])
            text(d,x+338,yy,f'{value:.2f}%',22,True,INK,'ra')
    text(d,50,948,'本页为线性离散壳计算，输入的弹性模量与力均归一化。表中数字不表示实际承载力、绝对位移或材料强度。',22,False,INK)
    text(d,50,996,f"最细网格共 {ref['stats']['faces']:,} 个三角片。主约束下，网格间的相对挠度增幅最大差 {worst_delta:.2f} 个百分点。",22,False,SOFT)
    pic.save(path/'comparison.png')
    intro=base64.b64encode((path/'comparison.png').read_bytes()).decode()
    imgs=[image_map(path/ref['folder'],ell) for ell in lev]
    buttons=''.join(f'<button data-page="{i}">'+('基准' if ell==0 else f'减薄 {ell:.2f} mm')+'</button>' for i,ell in enumerate(lev))
    figures=''.join(f'<img class="map" alt="减薄 {ell:.2f} mm 的各视角受力分布示意" src="data:image/png;base64,{img}">' for ell,img in zip(lev,imgs))
    doc='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>河妖后壳 · 轻量化筛选</title>
    <style>body{margin:0 auto;max-width:1180px;background:#f5f7f4;color:#142e3a;font-family:Microsoft YaHei,sans-serif}
    img{display:block;width:100%;height:auto}nav{display:flex;gap:10px;flex-wrap:wrap;padding:18px 3.3%;position:sticky;top:0;background:#f5f7f4f5;border-block:1px solid #d3dcd8}
    button{font-size:15px;font-weight:600;font-family:inherit;background:white;color:#135d5c;border:1px solid #acc7c3;border-radius:9px;cursor:pointer;padding:.75em 1.15em}
    button[aria-pressed=true]{background:#137274;color:white} .map{display:none}.visible{display:block}footer{padding:1em 3%;font-size:15px;line-height:1.8}</style>
    <img alt="各方案壳身体积、相对减重及六种按压情形对比" src="data:image/png;base64,'''+intro+'"><nav>'+buttons+'</nav>'+figures+'''
    <footer>本页共用同一几何和约束。图上的通风孔、施力位置和能量分布均来自计算。展开图会改变画面上的距离和形状，请用同目录的报告查找原始三维坐标。</footer>
    <script>let tabs=document.querySelectorAll("button"),maps=document.querySelectorAll(".map");
    function set(k){tabs.forEach((t,i)=>t.setAttribute("aria-pressed",i===k));maps.forEach((m,i)=>m.classList.toggle("visible",i===k))}
    tabs.forEach((t,i)=>t.onclick=()=>set(i));set(1)</script></html>'''
    (path/'轻量化对比.html').write_text(doc,encoding='utf8')
if __name__=='__main__':
    compare(HERE/sys.argv[1])

