# 河妖后壳 · 版本间表面距离

本目录含 7 款打印件的 42 个有向组合。使用原印件毫米坐标，不平移、不缩放、不重新配准。每个 A-B 文件在 **B 壳** 着色，值为 B 上该顶点到 A 全部三角面最近点的无符号欧氏距离。反方向另算。0 表示该点落在参考表面上，距离无正负，不表示加厚或减薄的方向。

| 版本 | 原始 STL | 工作台模型 | 唯一顶点数 |
|---|---|---|---:|
| v12 | v1/back.stl | v1-back | 216721 |
| v14 | v1/light.stl | v1-light | 217094 |
| v16 | v2/back.stl | v2-back | 284594 |
| v17 | v2/light.stl | v2-light | 284751 |
| v18 | balanced/light.stl | v2-balance | 284790 |
| v20 | v3final/back.stl | v3-back | 292030 |
| v21 | v3next/back.stl | v4-back | 297376 |

## v2.1 相对 v2.0 的局部改动

在 v2.1 上采样并向 v2.0 求距，297,376 个顶点中，9,418 个量化后读数非零，约占 3.17%。超过 0.5 mm 的面积估计占整壳 0.0514%。变化集中于小范围，因而全壳中位数、95 分位数均显示 0。使用“铭牌”“头顶”“凸台”视角可查看局部，关闭 B 壳着色可直接比较刻字。

| 取样壳 → 参考壳 | 铭牌附近最大值 | 凸台附近最大值 | 舌根附近最大值 |
|---|---:|---:|---:|
| v2.1 → v2.0 | 0.874 mm | 0.225 mm | 0.884 mm |
| v2.0 → v2.1 | 0.612 mm | 0.082 mm | 0.858 mm |

此表采用热图存储精度。区域按打印坐标分组，Y 大于 100 mm 为铭牌侧，Y 小于 −100 mm 的一侧再以 Z 等于 −20 mm 分开，下部为凸台区、上部为舌根区。两组网格在其余区域中均未检出量化后非零点。各版本顶点采样密度不同，单向值不能代替双向检查。详见 areas21.json。

## 计算与读取

1. generate_delta.py 读取二进制 STL，保留 float32 位置，按 atlas/meshpack.py 的 np.unique(axis=0) 字典序去重和索引。读取工作台 KIG1 二进制，逐字节比较全部顶点和三角索引。
2. libigl 的 AABB 在 A 三角网格上构建包围盒树，以 float64 计算每个 B 顶点到 A 表面的最小平方距离并开根。最近点可以在面内部、边上或顶点处。
3. maps/A-B.bin 为单层 gzip 压缩流，解压后无头部，按 B 顶点顺序逐个写入小端 uint16。每个值乘 0.001 得毫米，原值最近取整、上限 65.535 mm。42 个文件均无截断，量化误差上限 0.0005 mm。浏览器在顶点间插值的色带只供观察。
4. maps/summary.json 中 n 为 B 顶点总数。median、p95 和 max 由未量化距离计算，中位数及 95 分位用 NumPy 线性分位数，mean 为算术平均。peakVertex 为最大值在 B 上的零基索引。bytes、hash 分别为压缩文件字节数和 SHA-256，clipped 为超出编码上限的顶点数。
5. 每个 B 三角面面积均分给三个顶点，按累计权重首次达到 50% 和 95% 计算 areaMedian、areaP95，areaMean 为加权平均。areaOver05mmPct 和 areaOver1mmPct 是距离严格大于 0.5 mm、1 mm 的权重占比，单位为百分数。该方法减轻局部密网对结果的影响，仅近似面积占比。

## 复核与适用范围

七个网页模型均已核对点序与面序，v18、v20、v21 另从 3MF 解包重建索引交叉比对。verify_delta.py 针对 42 个方向，逐一复查压缩文件、顶点数及量化后统计量，并用 trimesh 对各组峰值顶点穷举另一壳的所有三角面。两种算法所得峰值之差均小于 0.000001 mm。详见 mesh_checks.json 及 verification.json。

以上数据描述版本之间的几何差别，受细分密度、邻近内外表面及孔缘影响。最大值为顶点采样极值，不能用作连续曲面的精确 Hausdorff 距离，也不能推出实物精度、打印公差、锁扣间隙或局部壁厚。

## 复跑

在项目根目录下使用已有的 Python 环境和 numpy、libigl、trimesh。生成脚本默认按源 STL 及结果文件哈希复用匹配项，首次复算可指定 --rebuild。输出仅写入 delta4。

~~~powershell
python delta4/generate_delta.py --rebuild
python delta4/verify_delta.py
~~~

## 本机离线对比

双击“离线壳体对比.html”，在支持 WebGL 2 和 DecompressionStream 的 Edge 或 Chrome 中打开。断网也可读取七个内嵌网格与全部热图。点击右上角“说明”可查看读数规则及 Three.js 的 MIT 许可。

- 并排模式共用同一台正交相机。拖动旋转，滚轮缩放，按住右键平移。滑动分界模式使用同一画幅，在左右两版间拖动比较，双击分界线可居中。
- 单击 B 壳取样。标记和热图均使用三角形顶点的距离作线性插值。峰值定位使用原始顶点索引，标记可穿过壳壁显示。关闭 B 壳着色可看浅色实体。
- 初始 A 为 v2.0 原凹刻字牌，B 为 ★ v2.1 首选还原。选择“铭牌”可对比房、河、妖三字的留白，选择“凸台”可对比头顶内侧。换向可看反向距离。v1.4、v1.7 和 v1.8 为其他候选。所有数值按原尺寸计算，视图缩放不改变模型。

构建脚本读取邻近 atlas/site/print 和 atlas/site/vendor 的已审计模型、着色法线辅助函数、Three.js 模块、OrbitControls 与许可文本，不改网页。shade 为每款模型独立计算的顶点环境光遮蔽缓存，供预览着色。它不会改变距离、几何或统计。已存在该缓存时可跳过光照烘焙。

在 delta4 目录中复跑，需 Python 的 numpy、libigl、embreex。离线测试使用 Node.js、Playwright 及本机 Edge。test_desk.cjs 会在本目录写入界面测试截图和检查报告。

~~~powershell
python peak_views.py
python bake_ao.py
python build_desk.py
node test_desk.cjs --all
~~~
