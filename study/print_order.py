"""Build a standalone Chinese print order. Relative source directories resolve under Hoyo1227."""
from pathlib import Path
import json,math,hashlib,runpy,html,argparse,xml.etree.ElementTree as ET
H=Path(__file__).resolve().parent
a=argparse.ArgumentParser()
a.add_argument('--source',default='candidate02')
a.add_argument('--out',default='printshop')
a.add_argument('--revision')
opt=a.parse_args()
src=H.parent/opt.source;out=H/opt.out
if not out.resolve().is_relative_to(H):raise ValueError('Choose an output folder under study.')
out.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
revision=html.escape(opt.revision or src.name)
cfg=read(src/'settings.json')
fast=cfg['fasteners'];pitches=[fast[k] for k in ['pitchA','pitchB']]
d=fast['diameter'];l=d+fast['travel']
datum=read(src/'datum.json')
span=math.dist(*[[r[3] for r in datum[side]] for side in 'AB'])
red=cfg['panel_reduction_mm']
count=len(read(H.parent/cfg['hole_table']))
parts={};pending=[]
for n in ['mark','strip','back','solid','light']:
    path=src/(n+'_audit.json')
    if not path.exists():
        pending.append(n);continue
    state=read(path)
    assert state['name']==n and state['units']=='mm'
    assert state['check']['single_closed_oriented_shell_check'] and state['check']['cgal_pairs']==0
    assert digest(src/(n+'.stl'))==state['stl_sha256']
    if state.get('mf3_sha256'):
        assert digest(src/(n+'.3mf'))==state['mf3_sha256']
    parts[n]=state
assert all(k in parts for k in ('mark','strip','back'))
titles={'mark':('转印试条','双座连成一条，锁位留实','本轮 1 件'),
        'strip':('开槽试条','4 个短圆槽，复核原五金','另确认'),
        'back':('标准整壳',f'{count} 个通风孔，4 个锁槽','另确认'),
        'solid':('留实整壳',f'{count} 个通风孔，锁位留实','另确认'),
        'light':('实验整壳',f'4 槽，面板减薄 {red:.2f} mm','暂不印')}
def dims(n):
    return ' × '.join(f'{v:.2f}' for v in parts[n]['extents']) if n in parts else '待复核'
def volume(n):return f"{parts[n]['volume_cm3']:.2f}" if n in parts else '待复核'
rows=''
for k,(desc,tag,status) in titles.items():
    rows+=f'<tr><td><b class="file">{k}</b></td><td>{desc}</td><td>{tag}</td><td class="num">{dims(k)}</td><td class="num">{volume(k)}</td><td>{status}</td></tr>'
notice='、'.join(pending)+' 尚未核定外廓和净体积，请先留空。' if pending else '五款尺寸均来自对应数字模型。'
gauge=runpy.run_path(str(H.parent/'gauge'/'gauge.py'))['make'](span=round(span,2),pitches=pitches,length=l,width=d,edge=8.)
root=ET.fromstring(gauge)
assert root.get('viewBox')=='0 0 297 210'
svgcontent=gauge.split('>',1)[1].rsplit('</svg>',1)[0]
has_coupons=all((src/(k+'_audit.json')).is_file() for k in ('letter','gauge'))
coupons='附加样片 gauge 用于试孔和槽宽，letter 用于试内字。两款可另报价，本轮不印。第 3 页纸尺仅作尺寸比对。' if has_coupons else ''
full='''<!doctype html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>河妖后壳 · 首件试印工单</title>
<style>
:root{--ink:#163545;--teal:#006964;--muted:#465f68;--line:#b8c9c9;--pale:#e8f3f0;--rust:#923719}
*{box-sizing:border-box}body{margin:0;background:#e6eced;font-family:"Microsoft YaHei","Microsoft JhengHei","PingFang SC","Noto Sans CJK SC",sans-serif;color:var(--ink);font-size:10pt;line-height:1.48;font-variant-numeric:tabular-nums}
h1,h2,h3,p,table,ul,ol{margin:0}header{display:flex;width:210mm;margin:16px auto;align-items:center;justify-content:space-between;gap:18px}header p{font-size:14px}button{background:var(--teal);border:none;border-radius:6px;padding:10px 16px;white-space:nowrap;color:white;font:inherit;cursor:pointer}
.page{width:210mm;height:297mm;background:white;position:relative;padding:10.5mm 12mm 13mm;margin:0 auto 8mm;box-shadow:0 8px 32px #153c4d16}
.kicker,footer,.row,.spec,.order,.item{display:flex;align-items:center;justify-content:space-between}
.kicker{font-size:9.3pt;font-weight:700;letter-spacing:.4pt;border-top:1.1mm solid var(--teal);padding-top:2mm;color:var(--teal)}
h1{font-size:22pt;letter-spacing:.7pt;line-height:1.2;margin:3mm 0 2mm;font-weight:700}
.sub{font-size:9.4pt;color:var(--muted)}h2{font-size:12pt;line-height:1.35;display:flex;align-items:center;gap:2.4mm;margin:4mm 0 1.9mm;font-weight:700}
h2 em{font-family:Arial,sans-serif;font-style:normal;color:var(--teal);font-size:11.2pt;font-weight:bold}
b{font-weight:700}strong{color:var(--rust)}.file{font-family:Consolas,Arial,sans-serif;font-weight:bold;font-size:10.8pt}
.order{padding:3mm 3.8mm;border:1px solid #8cbbb1;border-left:1.5mm solid var(--teal);margin:3.6mm 0 2.5mm;background:var(--pale);gap:4mm}
.order .big{font-size:15pt;font-weight:700;color:var(--teal);margin-bottom:.8mm}.order .sm{font-size:9.1pt;line-height:1.55}
.order .shape{width:34mm;height:23mm;flex-shrink:0;color:var(--teal)}.order .full{width:32mm;text-align:center;color:var(--muted);font-size:8pt}
table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:9.1pt}
th,td{padding:1.8mm 1.8mm;vertical-align:middle;word-break:normal;line-height:1.38;border-bottom:1px solid var(--line);text-align:left}
th{font-size:8.7pt;background:#eef3f3;color:var(--ink);font-weight:700;border-top:1px solid #91a7ab}
.sku td{padding:1.9mm 1.3mm}.sku th{padding:1.6mm 1.3mm}.sku td:first-child,.sku th:first-child{padding-left:2mm}
.sku tbody tr:first-child{color:var(--teal);font-weight:bold;background:#f0f7f5}
.sku td:nth-child(3),.sku td:nth-child(4){font-size:8.7pt}.sku td:last-child,.sku th:last-child{text-align:center}
.num{text-align:right;white-space:nowrap;font-family:Arial,"Microsoft YaHei",sans-serif}.hint{color:var(--muted);font-size:8.85pt;line-height:1.55;margin-top:1.6mm}
.lines{border-block:1px solid var(--line);padding:.4mm 0 1.6mm}
.row{gap:4mm;align-items:flex-end}.row+.row{margin-top:.8mm}
.slot{display:flex;gap:1.6mm;align-items:flex-end;flex:1;font-size:9.2pt;white-space:nowrap}
input{font:inherit;color:var(--ink);border:none;border-bottom:1px solid #9bb1b1;display:block;background:transparent;min-width:0;flex:1;width:100%;padding:0 .5mm;height:7.1mm;border-radius:0}
input:focus{outline:1px solid var(--teal)}.tick{appearance:none;height:3.55mm;width:3.55mm;display:inline-block;border:1px solid var(--muted);margin:0 1mm 0 0;padding:0;vertical-align:-.6mm;position:relative}
.tick:checked:after{content:'✓';position:absolute;font-size:10pt;left:.22mm;top:-1.35mm;color:var(--teal)}
.item{display:grid;grid-template-columns:20mm auto;gap:2.5mm;align-items:start;font-size:9.25pt;line-height:1.49}
.item+.item{margin-top:1.65mm}.item b{font-weight:700;color:var(--teal)}
.warn{border-top:.4mm solid #b57762;color:var(--rust);font-size:9.1pt;padding-top:1.8mm;font-weight:600;margin-top:3.1mm}
footer{position:absolute;bottom:7.6mm;left:12mm;right:12mm;border-top:1px solid var(--line);padding-top:1.65mm;color:var(--muted);font-size:8.4pt}
.record td{padding:.9mm 1.4mm;line-height:1.35;height:8.2mm}.record th,.record td:not(:first-child){text-align:center}
.record td+td{border-left:1px solid #d2dede}.record td:first-child{font-weight:600}.record td input{height:6.1mm;border:0;text-align:center;padding:0}
.record th{padding:1.4mm 1mm}.record td:nth-child(2){color:var(--muted)}
.actions td{font-size:8.95pt;padding:1.45mm 1.7mm;line-height:1.46}.actions td:first-child{color:var(--teal);font-weight:700}.actions td:last-child{color:var(--muted)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:5mm;align-items:start}.grid p{font-size:9.1pt;line-height:1.54}
.box{background:var(--pale);border-left:1.1mm solid var(--teal);padding:2.5mm 3mm;font-size:9.2pt;line-height:1.5}
.sign{display:flex;gap:4mm;align-items:baseline;justify-content:space-between;margin-top:2mm;font-size:9.2pt}
#ruler{padding:0}#ruler>svg{display:block;width:210mm;height:297mm}
@page{size:A4 portrait;margin:0}
@media print{
 *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
 body,html{background:white;margin:0;padding:0;width:210mm}
 header{display:none}.page{margin:0;border:0;box-shadow:none;break-after:page;page-break-after:always;break-inside:avoid;page-break-inside:avoid}
 #ruler{break-after:auto;page-break-after:auto}
}
</style></head>
<body><header><p><b>三页工单，可直接填写后打印。</b> A4 纵向，100% 实际大小，边距选无，关闭页眉页脚。第 3 页已旋转排版，取出后横放使用。填写内容只保留在当前页面。</p><button onclick="window.print()">打印工单与核对尺</button></header>
<section class="page"><main>
<div class="kicker"><span>河妖后壳　／　树脂试配</span><span>@@revision@@　·　首件控制</span></div>
<h1>双锁座试条　首件工单</h1>
<p class="sub">本轮核对两座跨度、曲面贴合和原扣落位。请先报价、回传切片图，获开印确认后再排产。</p>
<div class="order"><div><div class="big">仅印 mark　× 1 件</div><p class="sm">整条一体，A、B 两端锁座留实。不要预钻、开槽或分段。</p><p class="sm">只选一份同名 3MF 或 STL。<strong>其他文件不排产。</strong></p></div><div class="full">@@shape@@<div>试条示意</div></div></div>
<div class="row"><label class="slot">店家 / 联系人<input></label><label class="slot">工单号<input></label><label class="slot">日期<input></label></div>
<h2><em>01</em>文件与用量</h2>
<table class="sku"><colgroup><col style="width:11%"><col style="width:14%"><col style="width:27%"><col style="width:26%"><col style="width:10%"><col style="width:12%"></colgroup>
<thead><tr><th>文件名</th><th>用途</th><th>结构区别</th><th class="num">X × Y × Z　mm</th><th class="num">净 cm³</th><th>排产</th></tr></thead><tbody>@@rows@@</tbody></table>
<p class="hint">@@notice@@　尺寸按文件原方向、旋转前的包围盒核对。净体积不含支撑和耗损。整壳均保留 @@count@@ 个通风孔，solid 仅将锁扣安装位留实。电子文件按 mm、100% 导入，勿重复应用纸张缩放补偿。</p>
<h2><em>02</em>开印前请回填</h2>
<div class="lines">
<div class="row"><label class="slot">设备型号<input></label><label class="slot">树脂品牌 / 牌号<input></label><label class="slot">层厚<input>mm</label></div>
<div class="row"><label class="slot">清洗与干燥<input></label><label class="slot">后固化设备 / 条件<input></label></div>
<div class="row"><label class="slot">设备已用的尺寸 / 孔径补偿<input></label><label class="slot">静置时间<input>h</label></div>
<div class="row"><label class="slot">约定跨度偏差<input>mm</label><label class="slot">约定翘曲上限<input>mm</label></div>
<div class="row"><label class="slot">试条报价<input>元</label><label class="slot">交期<input></label><label class="slot">切片图编号<input></label></div>
</div>
<h2><em>03</em>工艺要求</h2>
<div class="item"><b>材料</b><span>请推荐适合反复装拆的韧性树脂，附牌号和技术资料。曝光、清洗、干燥及后固化按该机型与材料的验证流程执行。尚未确定的参数请先反馈。</span></div>
<div class="item"><b>摆放</b><span>尽量模拟整壳的相对摆放方向。先检查悬空、长弧变形、截面突变和排液。支撑避开两座贴合面、壳口及测点。回传原始尺寸、方向与支撑截图。</span></div>
<div class="item"><b>后处理</b><span>勿镜像、抽壳、全局缩放、自动补孔或打磨配合面。后处理完成、冷却并静置后，先量自由状态，再配合前壳复测。请保留读数照片和切片设置。</span></div>
<p class="warn">本单不含原扣加工、开孔或整壳生产。若尺寸或工艺无法满足约定，请停下并附图沟通。</p>
<div class="row"><label class="slot">店家复核<input></label><label class="slot">委托方确认开印<input></label><label class="slot">日期<input></label></div>
</main><footer><span>河妖后壳　／　@@revision@@　·　试印工单</span><span>01　/　03</span></footer></section>
<section class="page"><main>
<div class="kicker"><span>河妖后壳　／　首件验收</span><span>@@revision@@　·　单位 mm</span></div>
<h1>原扣转印与复测记录</h1>
<p class="sub">先认 A、B，再量数据。文件 +X 指向 A，+Y 指向铭文，+Z 指向壳口外。A、B 不按观察者左右互换。</p>
<h2><em>01</em>按顺序核对</h2>
<div class="item"><b>纸尺</b><span>将第 3 页横放，量 100 mm 刻线中心距与 20 × 20 mm 方框两个方向，任一失准即停用。核对纸只比尺寸，<strong>严禁按纸钻孔。</strong></span></div>
<div class="item"><b>转印</b><span>由持有原件的一方操作。在试条外侧贴可移除定位胶带，前壳自然落位。按原扣方向贴合背板，将两杆中心分别转到胶带上，标 A1、A2、B1、B2。取下再放回核对，不靠夹紧拉正。</span></div>
<div class="item"><b>复测</b><span>两杆等径且平行时，中心距等于最外跨减一根杆径。两座中心取外表面各自两点的中点，量两中点三维直线距离。沿面弧长、开口宽度均不能替代此值。</span></div>
<div class="row"><label class="slot">机台 / 试件编号<input></label><label class="slot">量具 / 分辨率<input></label><label class="slot">固化后<input>h</label></div>
<h2><em>02</em>每次松开再放置，记录三次原始读数</h2>
<table class="record"><colgroup><col style="width:28%"><col style="width:15%"><col style="width:12%"><col style="width:12%"><col style="width:12%"><col style="width:21%"></colgroup><thead>
<tr><th>测量项目</th><th>参考值</th><th>第 1 次</th><th>第 2 次</th><th>第 3 次</th><th>读数图 / 备注</th></tr></thead>
<tbody>@@measures@@</tbody></table>
<p class="hint">参考来自 CAD 或照片拟合，小数位仅为识别版本。无原扣、前壳或合适量具时请填“待复核”。翘起量按约定三点支承和同一测点对齐后，与名义离面量比较。不得把整条弧形压平。</p>
<h2><em>03</em>发现偏差时先停印，附照片回改</h2>
<table class="actions"><colgroup><col style="width:22%"><col style="width:51%"><col style="width:27%"></colgroup><tbody>
<tr><td>整体或跨度偏差</td><td>检查单位、方向、静置和翘曲。仅跨度异常，复核两座中心与姿态，勿整件缩放。</td><td>设备补偿、座位姿</td></tr>
<tr><td>同侧两杆对不上</td><td>A、B 独立复测实扣轴距。回改后重新核对槽中心，不将两侧平均。</td><td>pitchA / pitchB</td></tr>
<tr><td>短圆槽夹杆</td><td>先排除支撑残留。区分横向槽宽和轴向余量，勿直接锉大锁座。</td><td>diameter / travel</td></tr>
<tr><td>拱起或闭合费力</td><td>先检查摆放、支撑、后固化和座面倾角，再核对前壳、舌片和边唇，切勿强拧。</td><td>支撑、配合面、舌根</td></tr>
</tbody></table>
<p class="box" style="margin-top:2.8mm">下一步可另行确认 strip 验槽。每侧两槽沿两杆连线，总长 × 总宽为 @@length@@ × @@width@@ mm。须先验证双扣能同时自然闭合和释放，再确定 back 或 solid 首件。light 只供后续对照。</p>
<p class="hint">@@coupons@@</p><div class="sign"><label><input class="tick" type="checkbox">待实物核对</label><label><input class="tick" type="checkbox">需回改试条</label><label><input class="tick" type="checkbox">可讨论下一版</label><span>验收人　________________</span></div>
</main><footer><span>记录结果不等于下一阶段开印授权</span><span>02　/　03</span></footer></section>
<section id="ruler" class="page"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 210 297" width="210mm" height="297mm" role="img" aria-label="锁扣尺寸核对纸，使用时横放"><g transform="translate(210 0) rotate(90)">@@gauge@@</g></svg></section>
</body></html>'''
measures=[('mark 外廓 X 总宽',f'{parts["mark"]["extents"][0]:.2f}'),
          ('A 侧原扣两杆中心距',f'约 {pitches[0]:.2f}'),('B 侧原扣两杆中心距',f'约 {pitches[1]:.2f}'),
          ('A 侧试条转印中心距','比原扣'),('B 侧试条转印中心距','比原扣'),
          ('两座转印中心直线跨度',f'约 {span:.2f}'),('自由状态最大翘起量','按约定'),('前壳配合最大间隙','按约定')]
slots=''.join(f'<tr><td>{name}</td><td>{val}</td>'+''.join(f'<td><input aria-label="{name} {i+1}"></td>' for i in range(4))+'</tr>' for name,val in measures)
for key,value in {'coupons':coupons,'revision':revision,'rows':rows,'notice':notice,'shape':(H/'shape_mark.svg').read_text(encoding='utf8'),'gauge':svgcontent,'count':str(count),'measures':slots,'width':f'{d:.2f}','length':f'{l:.2f}'}.items():
    full=full.replace('@@'+key+'@@',value)
assert '@@' not in full
(out/'河妖后壳_首件试印工单.html').write_text(full,encoding='utf8')
text=f'''师傅您好，河妖后壳 {revision} 先请报价和发切片截图，确认后首轮仅做 mark 无槽转印试条 1 件。3MF、STL 是同一件，二选一。单位 mm，原始方向尺寸 {dims('mark')}，净体积 {volume('mark')} cm³。请按原尺寸 100% 一体成形，保留两侧实心锁座，不开孔、不分段、不镜像、不磨配合面。

请回复机型、树脂品牌牌号、层厚、摆放方向、支撑、已有尺寸补偿、清洗与后固化方案、可保证的跨度及翘曲范围、报价和交期。希望沿用计划做整壳的材料和工艺。支撑避开两座贴合面、壳口和测点。完整处理并冷却静置后请测自由状态外廓和翘曲，附读数照片。

转印由持有原扣和前壳的一方完成。拟合参考为 A、B 侧轴距约 {pitches[0]:.2f}、{pitches[1]:.2f} mm，两座中心直线跨度约 {span:.2f} mm，均待实物核对。纸尺只比尺寸，不按纸钻孔。strip 开槽试条、back 标准整壳、solid 锁位留实整壳和 light 局部减薄 {red:.2f} mm 实验整壳本轮均不打印。其他样片也不排产。若有偏差请先停下沟通，谢谢。'''
(out/'给师傅的简版.txt').write_text(text,encoding='utf-8-sig')
print(out,parts.keys(),pending)
