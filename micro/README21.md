# 河妖后壳 v2.1 的离线复现

[制件](make21.py) · [头顶局部修复](topfix.py) · [字牌矢量](glyph21/) · [网格核对](verify21.py) · [原版 v2.0](README.md)

## 整壳、试片和自定义开孔底模

在仓库根目录用 64 位 Python 3.12 运行。使用仓库的依赖版本，保留 Python 断言。所有输出写在本地的 `micro/build/` 目录。

~~~sh
python -m pip install -r requirements.txt
python -B micro/make21.py --solid
python -B micro/verify21.py --solid
~~~

两条命令都省略 --solid 时只制作和核对整壳及试片。输出目录 v3next 已存在时，制件脚本会停止，避免把两次结果混在一起。

| 文件，相对 micro/build/v3next/ | 用途 | 三角面 | 体积 cm³ |
| --- | --- | ---: | ---: |
| back.3mf、back.stl | 原厚整壳，69 个通风孔和 4 个锁孔 | 595,040 | 574.160 |
| badge.3mf、badge.stl | 从同一实体裁出的曲面字牌试片 | 36,574 | 23.882 |
| solid/solid.stl | 保留 69 个通风孔，双侧锁座留实，供自定义开孔 | 594,134 | 574.336 |

3MF 写入毫米单位，STL 按毫米导入。两款整壳外接尺寸同为 231.798 × 292.766 × 225.109 mm。photo_frame 中的文件采用展示坐标，仅供渲染和配准。建议先按成品比例试印 badge，检查细缝、刻线和表面收缩。

## 几何与验证

- [头顶修复](topfix.py) 沿既有凸台的等高线布置 27 圈轮廓，每圈采样 320 个位置。保留原边界，局部重新三角化，凸台标称总厚仍为 8.40 mm。舌根在合并前修顺内壁，舌片伸出段沿用原形。
- [字形轮廓](glyph21/letters.geojson) 对「房」「河」「妖」修订笔画间隙。其余 14 字及外框、分隔线和尾线沿用原轮廓。[雕刻参数](style.json) 中四层深度依次为 1.12、0.91、0.27、0.14 mm。主壳面板厚度仍为 3.50 mm。
- 制件过程复读落盘模型，检查连通性、体积和自交。每件的审计保存在同目录的 *_audit.json。核对脚本另比对打印和展示两种坐标下的 STL SHA-256，核对形体尺寸、属数和 3MF 单位。3MF 的归档时间会影响文件校验值，因此各次构建分别核对本次审计记录。
- 本次独立复跑的 6 份 STL 与参考文件逐字节相同。两份 3MF 重新加载后，顶点和索引也完全相同。三个实体均为单一闭合体，自交面片对为 0。数值结果仅对应数字模型，实物适配仍需试印。

## 可选的棚拍展示

~~~sh
python -B micro/catalogue21.py
python -B micro/film21/film.py
python -B micro/film21/check.py
~~~

静帧预览位于 v3next/proof，加 --full 则输出到 v3next/plates。视频及逐帧核对结果位于 micro/build/film21。视频复用 [v2.0 相机轨迹](film/cams.py)，读取 v3next 下的展示网格，每帧的四个时间偏移为 [−0.1875, −0.0625, 0.0625, 0.1875] 帧，输出 2560 × 1440、60 fps、58 秒的无声视频。渲染需要 Windows、支持 8× MSAA 的 OpenGL 4.3 环境、FFmpeg 和 ffprobe。默认使用 NVENC，可在 film.py 命令后加 --software 使用 libx264 编码。两种编码方式都需要图形设备。
