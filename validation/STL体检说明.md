# 河妖后壳｜STL 只读体检工具

## 复查一个模型

在工程根目录中运行。将模型和报告目录换成实际路径。报告目录需为新目录或空目录。直接省略 --out 可在 validation/results 下按文件名和时间新建目录。

~~~powershell
$py = "$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
Set-Location -LiteralPath <项目根目录>
$mesh = '模型所在目录\后壳.stl'
$report = 'validation\results\检查01'
& $py -B validation\check.py $mesh --out $report --thickness
& $py -B validation\field.py $mesh $report
~~~

第一条检查命令生成核心报告。去掉 --thickness 可跳过射线检查。第二条按需生成三角形质量报告和厚度着色 PLY。两者只读源 STL。换版后请另建报告目录，field.py 会重新核对文件摘要，避免把旧报告的颜色套在新模型上。

## 怎样定位问题

| 文件 | 读法 |
|---|---|
| summary.json | 总表。single_closed_oriented_shell_check 为真表示单一边连通、无已检出的自交、重复面、退化面、坏边或坏点，绕向一致且有向体积为正。它不验证尺寸、公差、孔数或打印强度 |
| pairs.csv | 每行一对自交或非正常接触面。face_a0 / face_b0 从 0 起，face_a1 / face_b1 从 1 起。witness_x、y、z 为定位点。segment_or_polygon_xyz 写交段端点、接触点或共面交叠多边形。末尾为两面各自原始三个顶点 |
| bad_faces.csv、bad_faces.ply | 所有拓扑和相交异常面。CSV 保留完整编号和原始坐标。若有异常则额外输出仅含异常面的着色 PLY，可与原 STL 在同一坐标叠加。红为相交，紫红为重复，蓝为非流形边，紫为非流形点，黄为其他异常。一码多因以 CSV 为准 |
| edge_issues.csv、vertex_issues.csv | 裂边、超过两个面的共边、绕向冲突、顶点黏连。face_ids0 为原始面号列表 |
| duplicates.csv | 坐标完全相同的三角面，含反向重叠。CGAL 检测每组只取首面，重复项在这里独立列出 |
| components.csv | 按共享边连通的各分量。检查孤立小壳、重叠外壳、内部游离件、负体积。开放面片的有向体积不作实体体积使用 |
| inward_flags.csv、outward_flags.csv | 向内法线短弦和向外近缝候选，包含起始面、命中面、起点和命中点 |
| inward_field.npz、outward_field.npz | 全面索引数组，位置直接对应 STL 从 0 起的面号。distance_mm 为空值表示没有符合判定条件的命中。--no-field 可省略大数组 |
| shape_warnings.csv | field.py 另行筛查最小内角小于 0.5° 或面积小于 10⁻⁸ mm² 的面。狭长面仅为复核提示 |
| thickness_view.ply、shape_and_colors.json | field.py 生成的独立厚度显示副本及色标。只为查看而拆开了顶点，禁止送印或用来替代原模型 |

所有面号均指输入 STL 中原始三角形出现顺序。有的软件导入时会重排、焊接或重算面序，无法按号选择时请按原始 XYZ 定位。工具按毫米解释文件，不缩放、不居中输出、不修复、不焊接近邻顶点。仅数值完全相等的空间点共享索引。

## 如何理解检测结果

拓扑与空间相交分开检查，参见 [CGAL 多边形网格处理](https://doc.cgal.org/latest/Polygon_mesh_processing/index.html)。空间检测使用 [libigl 的 CGAL 检测接口](https://libigl.github.io/dox/structigl_1_1copyleft_1_1cgal_1_1RemeshSelfIntersectionsParam.html)，启用 detect_only，遍历全部相交面组。正常共享边不会被当成自交。若两个闭壳只在一个顶点黏连，重点看非流形点。完全嵌套而表面不接触的内壳不会产生相交面组，仍会反映在连通分量中。

CGAL 决定面组是否异常。定位段由双精度计算，共面时在主平面求交多边形再还原 XYZ。极端近退化几何可能只返回面号与顶点，不返回交段。不能因交段为空而跳过相交面组。cross_segment 表示相交线段穿过两个面的内部，edge_contact 表示相交线段落在至少一条边上，coplanar_overlap 表示共面面积重叠。全部中间坐标仅用于定位几何问题。

厚度采用 [EmbreeX](https://pypi.org/project/embreex/) 从每一非退化唯一三角面中心，沿向内和向外法线分别发射首交射线。计算时剔除共顶点邻面和法线距正对方向超过 35° 的命中，默认最大射程 12 mm。面积覆盖率与分位数按源面面积加权。未命中不作零厚度。先检查模型闭合与朝向，若绕向反了，内外判读也会反过来。

默认 --thin 2.5、--gap 0.25 和 --limit 12 的单位均为毫米，都是筛查设置，可按产品条件调整。默认色表为灰色无有效命中、红色低于 2.5、橙色 2.5 至 3.2、青绿色 3.2 至 3.8、蓝色 3.8 至 5.0、靛色 5.0 至 6.0、紫色 6.0 以上。具体以导出色标为准。孔尖、弯折、极薄缝隙和斜对面可能漏测。法向弦长不能代替严格全局最小壁厚、最近点距离、装配试验或实体测量。任何预期存在的孔被平滑填上而几何仍闭合时，应另与照片和截面对照。

## 可复核的自测

~~~powershell
& $py -B validation\tests.py --stress --million
~~~

本机这次 16 组自测记录在 tests/20261228_035026/tests_passed.json，各子文件夹含原始测试件和输出。普通共边与完整盒子没有误报自交。两个相穿盒子检出 15 对，拓扑正常的折入八面体检出 3 对，1,100 组交叉逐一检出。0.1 mm 间距的分离闭盒没有误报穿模，向外检测标出四个对应面。另测了共面重叠、点黏连、线黏连、重复面、退化面映射、反向面、ASCII 输入和 327,680 面球体。百万面圆环的理论截径为 3.5 mm，面积加权中位法向弦长约 3.49972 mm，单次全检约 7.15 秒。这些数值仅是人工测试模型的结果。

本机 Python 3.12，validation/libs 中独立存放 libigl 2.6.3 和 embreex 4.4.0.post1。脚本从工程 libs 读取 Shapely、Trimesh，从同级 Tavern1227/libs 读取 SciPy。未修改系统 Python。移机时可在独立环境准备 NumPy、SciPy、Shapely、Trimesh 和上面两项二进制依赖。
