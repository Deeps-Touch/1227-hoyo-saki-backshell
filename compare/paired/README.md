# 翻面新增高度的同点轮廓核对

在工程根目录运行。可直接使用现有 Python 环境，程序调用上级目录 compare.py 和 panels.py，读取现有相机、原图、扣件基准与照片坐标版 STL。默认读取 aligned2/cameras.json 与 source 目录。输出只能写到 compare/paired 的下级目录。若只有一两组拍摄高度，报告会标注缺失组别。

## 先判断 v1 是否需要调整

    python -B compare/paired/paired.py --single --new-only --out before

## 比较 v1 与 v2

    python -B compare/paired/paired.py --new-only --out after

两个命令默认都读取 223、224、225。--new-only 根据 prior_views.json 排除首批 223/0001 至 223/0006。该文件在新增素材进入工程前由旧版 aligned/cameras.json 固定。去掉该开关可核对整组。两次使用同一套相机、照片、排除规则时，报告中的观测点清单 SHA-256 应相同。程序在读取任何 STL 之前冻结图像观测位置及法向，不使用模型生成的训练遮罩、不按照片另调姿态。--out 后面填写目录名，不带上级路径。

若需要严格的未见数据对照，可以在修形前只分析 223、224 两组，并禁止将 225 的图像轮廓、环标、孔洞或拟合结论用于几何调参。待模型固定后单测 225。这样能限制用过的照片反过来评估模型所带来的偏差。若 225 已参与修形，其结果只表示回投一致性。

    python -B compare/paired/paired.py --single --new-only --groups 223 224 --out before_two
    python -B compare/paired/paired.py --groups 225 --out held225

## 读图、遮挡和复查

- 先打开 review 目录的缩略图。绿色是冻结的照片边缘，橙色是剔除点。每张图底部列出实际命中数与可用观测数。叹号提示需优先检查的画面。缩略图中有手、支撑、五金或衣物混入时，可在完整原片坐标中划定需同时排除的区域。若整张遮挡严重，用 --omit 后跟以空格分隔的图号，例如 --omit 224/0030 224/0031。
- 多边形排除文件使用 UTF-8 JSON。下例仅表示结构，坐标必须改为确实遮挡的位置。参数写成 --exclude compare/paired/omit.json。先看照片再定排除范围，两模型共用一份预先确定的规则。

    {"224/0030":[[[400,1800],[700,1800],[720,2200],[400,2250]]]}

- 核对同点轮廓对照.md 和 comparison.png，照片边界固定为橙点，另以青色和紫色表示模型投影。局部示例优先选有差异的区域。不要从三张局部图直接推断全组。
- views.csv 汇总每帧，spatial.csv 按近似世界位置列出同向偏差与涉及的照片组，regions.csv 比较壳顶、上弧、侧壁与开口区。优先检查 repeat，其次 watch。建议至少先核对两组不同高度的原片，再确定是否动曲面。单个拍摄组没有跨高度证据。
- frozen_points.json 含每张照片的 SHA-256、观测点摘要和排除原因。samples.csv.gz 记录每个图像点、方向、排除项、两个投影误差与近似空间位置。正值表示照片边界比模型更向外。像面毫米数为局部折算，不能据此直接加减壳体半径，也不能作为加工验收值。
- 支架和扣件用翻面场景的保守范围排除。该规律仅适合与第 222 组相同支架、翻面方向和画幅的拍摄。相机参数与孔位在同一标定下，外轮廓无法证明安装、内部结构或遮挡面正确。

## 本机流程验证

    python -B compare/paired/paired.py --cams aligned/cameras.json --groups 222 --a candidate02/photo_frame/back.stl --b v1/photo_frame/back.stl --test --out check222

check222 的 50 张照片共截取 19,886 个固定位置，两个 STL 全部命中。交换模型次序后复核了每帧统计，前后模型的误差互换、共同点数和观测点 SHA-256 保持一致。这里是早期候选对 v1 的流程测试。没有在此处声明 v2 已通过或第 223–225 组已完成。

## 自定义输入

--a 和 --b 指向任意两份 A 坐标下的二进制 STL。--cams 指向已统一坐标的转台相机字典。--source 必须包含按组三位编号与四位图号组织的 2752 × 4128 JPEG。--stride 5 可作快速预览，默认每张都检查。--workers 默认 3。--refresh 会重建当前运行目录的图像点缓存。对主张版本差异的正式报告，请保持相机与照片列表完全相同。
