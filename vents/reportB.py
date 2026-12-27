"""Emit audit summary. Avoid interpreting reprojection or silhouette residuals as manufacturing tolerances."""
from patches import *
from collections import Counter
def summarize(name='Bfinal'):
 read=lambda suffix:json.loads((home/(name+'_'+suffix+'.json')).read_text())
 poses=read('aligned');transforms=read('transforms');summary=read('summary');cad=read('cad');checks=read('check')
 counts=Counter(k[:3] for k in poses)
 lines=['# 翻面配准与通风孔更新记录','',f'最终使用 {name}_cad.json。孔位沿用 A69_cad.json 的 69 个编号与毫米坐标，逐孔保存局部正交向量 u、v、n 和 60 个平面截面点。CSV 是便于检查的简表。保留原有孔位证据，不按镜像增孔。','', '## 数据范围','', '本次使用的相机为 '+ '，'.join(f'{k} 组 {counts[k]} 张' for k in sorted(counts))+'。', '',f'{name}_transforms.json 保存各组变换。对数字为 221 及以上的正放组，列向量遵循 X_A = R @ X_B + t，长度单位为毫米。{name}_aligned.json 中的相机已经统一到 A 空间，勿重复套用变换。']
 omitted=[str(g) for g in range(221,226) if not counts[str(g)]]
 if omitted:lines.extend(['', '未纳入本轮的组别为 '+ '、'.join(omitted)+'。'])
 lines.extend(['','## 控制点与翻面配准',''])
 for g,trans in transforms.items():
  if g=='221':
   lines.append('- 221 组使用主体工程校正后的转角和边缘对齐结果，记录的轮廓中位偏差为 0.246 mm，环标中位重投影误差约 1.41 px。')
  elif 'metrics' in trans and 'marker_direct' in trans['metrics']:
   m=trans['metrics'];d=m['marker_direct'];r=m.get('rings')
   line=f"- {g} 组采用 {d['markers']} 处环标的 {d['observations']} 次二维观测直接精化刚体变换。中位重投影误差 {d['median_px']:.3f} px，90 分位 {d['p90_px']:.3f} px。"
   if r:line+=f"另以 {r['n']} 个独立三角化的三维环标做留一检验，中位距离 {r['loo_median_mm']:.3f} mm，90 分位 {r['loo_p90_mm']:.3f} mm。"
   lines.append(line)
  elif g=='223' and counts[g]==6:lines.append('- 223 组使用主工程 compare/partial/group223 中 6 张经 AprilTag 标定的 A 空间相机，沿用其提供的 B222_to_A 刚体基准。六张图像各自的环标中位重投影误差再取中位数为 1.226 px，外轮廓同口径为 0.589 px。视角集中，只用作局部补充。')
  else:lines.append(f'- {g} 组采用主工程指定的 A 空间相机，本轮纳入 {counts[g]} 张。')
 lines+=['','## 新旧孔表比较','', '对关联到同一三维孔的多视角轮廓，拟合孔心、方向、截面尺寸与双侧边缘。尾号 1 的照片用于逐孔选择，尾号 6 的照片保留用于本轮拟合后的比较，其他照片用于拟合。每个孔最多抽取 192 次拟合观测。相机标定和旧孔表可能已经使用过这些照片，因此这项比较属于项目内部复核。','', '逐个截面投影 60 个点，统计靠相机一侧的预测孔边到最近图像边缘的平均距离，单点误差按 5 px 截断。像素基准为 2752 × 4128 图。表中的每次观测代表一张照片上的一个孔。','', '|范围|观测次数|A69 平均误差 px|新孔表平均误差 px|','|---|---:|---:|---:|']
 for label,text in [('all','全部孔'),('central','中心八孔')]:
  for h in summary[label]['holdout']:
   what={'total':'全部组','interior':'214–220','exterior':'正放组'}[h['subset']]
   lines.append(f"|{text} · {what}|{h['n']}|{h['old_px']:.3f}|{h['new_px']:.3f}|")
 lines+=['',f"共 {summary['accepted']} 孔采用更新参数，{69-summary['accepted']} 孔保留 A69 结果。正放组关联到 {summary['all']['B_views']} 次孔观测，其中中心八孔 {summary['central']['B_views']} 次。最小孔心间距 {summary['min_spacing_mm']:.3f} mm。",'','## 中心八孔','', '|编号|正放观测|采纳修正|位移 mm|轴角变化 °|','|---:|---:|---|---:|---:|']
 for c in checks:
  if c['id']<64:continue
  f=1 if c['accepted'] else 0
  lines.append(f"|{c['id']}|{c['B_observations']}|{'是' if f else '否'}|{c['adjustment_mm']*f:.3f}|{c['axis_delta_degrees']*f:.2f}|")
 lines+=['','## 解释和局限','', 'qaflip 内同名前缀的照片用绿线标示预测近侧孔口，橙线标示远侧孔口，浅蓝色编号表示原先受支架遮挡的八个孔。编号可能因透视而靠近，部分远侧环线会被孔壁遮挡。','', 'grade 中 dual 代表双侧轮廓拟合通过内部筛选，dual_uncertain 代表视角可用但表观孔深或形状参数仍有不确定性，partial 代表单侧或部分视角不足。detail 用于保留初始局部照片解的记录。沿轴方向的位置受壁厚、倒角和遮挡影响。切孔采用双向延长的穿透布尔体。普通壁厚按用户提供的约 3.5 mm 建模，不能把上述残差直接解释成绝对加工误差。', '',f'{name}_check.json 记录各候选参数的验证和测试数据，包括未采纳方案。以 {name}_cad.json 的实际坐标为准。']
 (home/(name+'_翻面配准说明.md')).write_text('\n'.join(lines)+'\n',encoding='utf-8')
if __name__=='__main__':summarize(sys.argv[1] if len(sys.argv)>1 else 'Bfinal')

