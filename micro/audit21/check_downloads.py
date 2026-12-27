"""Replay five 62 cm download checks. Runs inside holesdata.
Usage: python check_downloads.py [--prefix draft] [--cached]
"""
import argparse,hashlib,html,json,re,subprocess,sys,zipfile
from pathlib import Path
import numpy as np
from verify_export import D
a=argparse.ArgumentParser()
a.add_argument('--prefix',default='draft')
a.add_argument('--cached',action='store_true',help='only use measured geometry if both file SHA256s still match')
a.add_argument('--folder',type=Path,default=D.parent/'exports')
o=a.parse_args()
if not re.fullmatch(r'[A-Za-z0-9_-]+',o.prefix): raise ValueError('choose a simple filename prefix')
opts=' --pitch 20.1 20.33 --edge 8.722307 8.5 --dx .25 -.1'
cases=[('fixed','固定原扣',''),('scaled','整件等比','--scaled'),
       ('custom','自定长槽','--size 5.75 2.9'+opts),('circle','自定圆孔','--size 2.9 2.9'+opts),
       ('strip','圆孔试条','--series v2 --part strip --size 2.9 2.9'+opts)]
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def maxabs(x,y): return float(np.max(abs(np.array(x)-np.array(y))))
def mm(x): return ' / '.join('%.5f'%(v if abs(v)>=.000005 else 0) for v in x)
results=[]; rows=[]; errrows=[]; detailed=[]
for key,label,args in cases:
    name=o.prefix+'-'+key
    stl,mf,job=[o.folder/(name+e) for e in ('.stl','.3mf','.zip')]
    path=D/(name+'.json')
    if not o.cached:
        subprocess.run([sys.executable,D/'verify_export.py',stl,mf,'--out',path.name,*args.split()],check=True)
    r=json.loads(path.read_text(encoding='utf8'))
    if [p['sha256'] for p in r['measurements']]!=[digest(stl),digest(mf)]:
        raise ValueError('sources changed, remeasure '+key)
    with zipfile.ZipFile(job) as z: q=json.loads(z.read('settings.json'))
    with zipfile.ZipFile(mf) as z:
        x=z.open('3D/3dmodel.model').read(38000).decode('utf8')
        m=json.loads(html.unescape(re.search('<metadata name="atlas:Settings">(.*?)</metadata>',x,re.S)[1]))
    a=q['assembly']
    metrics={k:[] for k in ['lengthWidth','pitch','along','edge','origin3D','rimAtHole','depthVariation','box','volumeCC','profile']}
    for i,x in enumerate(r['measurements']):
        metrics['volumeCC'].append(abs(x['topology']['volumeCm3']-q['referenceVolumeCC']))
        metrics['box'].append(maxabs(x['extents'],q['extents']))
        holes=[h for k in 'AB' for h in x[k]['holes']]
        def pair(field): return mm([x[k][field] for k in 'AB'])
        for k in 'AB':
            s=x[k]; ref=a['sides'][k]
            for what,got,asked in [('pitch','pitch','pitchMm'),('along','dx','alongMm'),('edge','edge','edgeMm')]:
                metrics[what].append(abs(s[got]-ref[asked]))
            for j,h in enumerate(s['holes']):
                metrics['lengthWidth'].append(maxabs([h['length'],h['width']],[a['lengthMm'],a['widthMm']]))
                metrics['origin3D'].append(float(np.linalg.norm(np.array(h['originMm'])-ref['originsMm'][j])))
                metrics['rimAtHole'].append(abs(h['rimAtCenter']-ref['rimAtCentersMm'][j]))
                metrics['depthVariation'].append(h['maxDepthVariation'])
                metrics['profile'].append(h['profileResidual'])
                detailed.append('| %s | %s | %s%d | %.6f × %.6f | %.6f | %.6f | %s |'%(
                    label,['STL','3MF'][i],k,j+1,h['length'],h['width'],h['rimAtCenter'],h['clearanceAtCenter'],mm(h['originBed'])))
        rows.append('| %s | %s | %.5f × %.5f | %s | %s | %s | %.5f |'%(
            label,['STL','3MF'][i],np.mean([h['length'] for h in holes]),np.mean([h['width'] for h in holes]),
            pair('pitch'),pair('edge'),pair('dx'),x['topology']['volumeCm3']))
    metrics={k:max(v) for k,v in metrics.items()}
    metrics['STLvs3MF']=r['maxOrderedCoordinateDifference']
    good=bool(m==q and r['ok'] and a['source']==('v2-strip' if key=='strip' else 'v4-back') and
              max(v for k,v in metrics.items() if k not in ['profile','volumeCC'])<=.005 and metrics['volumeCC']<.0001)
    results.append(dict(case=key,label=label,passed=good,zipSettingsEqual3MF=(m==q),workOrderSHA256=digest(job),
                        equalFloat32=r['sameFaceOrderAndFloat32XYZ'],maxAbsError=metrics,
                        extents=q['extents'],clearanceOK=q['clearanceOK'],printerSpace=q['size'],margin=q['margin'],
                        target=r['target'],files=[dict(file=x['file'],sha256=x['sha256'],topology=x['topology']) for x in r['measurements']]))
    errrows.append('| %s | %s | %s |'%(label,' | '.join('%.7f'%metrics[k] for k in
        ['lengthWidth','pitch','along','edge','origin3D','rimAtHole','depthVariation','profile']), '通过' if good else '需复查'))
maxima={k:max(r['maxAbsError'][k] for r in results) for k in results[0]['maxAbsError']}
overall=all(r['passed'] for r in results)
rep=dict(passed=overall,unit='mm',volumeUnit='cm3',tests=results,maxAbsError=maxima)
name=D/(o.prefix+'-audit')
name.with_suffix('.json').write_text(json.dumps(rep,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
state='通过' if overall else '需复查'
md=f'''# 打印工作台下载件复量 · 62 cm

**{state}**。用 5 组下载件分别读取 STL、3MF，检查 10 份实体网格、40 个孔和 5 份 ZIP 工单。前四组使用 v2.1 精修版整壳，试条使用 v1.6 双锁试条。全部按合戴 59 cm 基准换算到 62 cm，摆放角 X、Y、Z 均为 0°。以下线性量均为毫米。

## 输入和判定

- 固定原扣采用 5.4 × 2.6 长圆槽，A / B 中心距 20.14 / 20.46，中心离边 8.422307 / 8.517863。等比组对三项分别乘以 62/59。
- 自定长槽最终总长 5.75、宽 2.9，圆孔版直径 2.9。三组使用相同位置，A / B 孔距 20.10 / 20.33，沿边 +0.25 / −0.10，离边 8.722307 / 8.500000。
- 原网格只提供坐标基准和摆放前包围盒。对每份导出件直接剖切，在锁座厚度的 10%、50%、90% 处分别提取闭合孔壁线，按局部 X、Y 极值量取端到端总长和宽度。以中厚剖面为主读数，逐孔检查轴线贯穿。离边从本侧锁座固定中线 x=0 的实际开口边缘量至孔组中心 Y，沿边偏移独立计入 X。
- 模型尺寸、位置及外包框的数字复核阈值为 0.005 mm。体积核对阈值为 0.0001 cm³。曲面离散误差单列，圆弧轮廓允许偏离理论边界小于孔宽的 1%。数字阈值不代表实物精度或装配保证。

## 复量结果

槽尺寸列为四孔均值。孔距、中心离边与沿边偏移各列按 A / B 顺序排列。

| 方案 | 格式 | 总长 × 宽 | 孔距 | 中心离边 | 沿边偏移 | 体积 cm³ |
| --- | --- | --- | --- | --- | --- | --- |
'''+'\n'.join(rows)+f'''

## 各组最大绝对差

前六项与对应工单比较。三剖面差取相对中厚层的最大长度、宽度和中心坐标变化。轮廓差取中厚剖线各端点及线段中点至实测外接尺寸下理想长圆或圆周的最大径向差。孔轴坐标误差为三维欧氏距离。

| 方案 | 长宽 | 孔距 | 沿边偏移 | 中线离边 | 孔轴坐标 | 各孔离边 | 三剖面差 | 轮廓差 | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
'''+'\n'.join(errrows)+f'''

- {sum(r['equalFloat32'] for r in results)}/5 对文件逐面展开后，三角面顺序和全部浮点坐标转成单精度时完全一致。转精度前的最大单坐标差 {maxima['STLvs3MF']:.9f} mm。
- {sum(r['zipSettingsEqual3MF'] for r in results)}/5 对 3MF 内嵌参数与 ZIP 内 settings.json 逐字段相同。实体包围盒三轴尺寸与工单最大相差 {maxima['box']:.8f} mm，网格有向体积最大相差 {maxima['volumeCC']:.9f} cm³。
- {sum(f['topology']['ok'] for r in results for f in r['files'])}/10 份网格满足按精确单精度坐标合并后的边双向各一次、无零面积面、总体有向体积为正。3MF 另按原始顶点索引检查边配对。没有据此推断网格一定无自交。
- 中线离边按整壳原版参考值定位。重开孔所用留实底模以及试条在实际开口边缘都存在微小网格差异。各孔离边在工单中采用间隔 0.5 mm 的基准轮廓插值，复量直接与网格求交，差值见上表。
- 整壳外包尺寸 {mm(results[0]['extents'])}，试条 {mm(results[-1]['extents'])}。工单设定机台空间 {mm(results[0]['printerSpace'])}，每侧余量 {results[0]['margin']} mm。当前摆放整壳{'满足' if results[0]['clearanceOK'] else '超出'}该空间，试条{'满足' if results[-1]['clearanceOK'] else '超出'}。未验证支撑、材料收缩、五金接触或实体试装。

## 逐孔坐标

同侧两孔按锁座局部 X 从小到大编号。各孔离边在本孔中心所在剖面沿 Y 量取。净距为该值减半孔宽，不代表全周最短距离。床坐标取孔轴与名义锁座外平面交点，原点为打印床中心，Z 从最低点起算。

| 方案 | 格式 | 孔号 | 长 × 宽 | 各孔离边 | 剖面净距 | 床坐标 X / Y / Z |
| --- | --- | --- | --- | --- | --- | --- |
'''+'\n'.join(detailed)+'\n'
name.with_suffix('.md').write_text(md,encoding='utf8')
print(name.name,state,maxima)
if not overall: raise SystemExit(1)
