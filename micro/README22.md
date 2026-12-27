# 河妖后壳 v2.2 · 字牌形体与打印复核

[工作报告与三版切换](https://deeps-touch.github.io/splat-atlas/#docs/hoyo-backshell-v22?doc=hoyo-report) · [打印件和渲染原片](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-lettering-refined) · [检查记录](audit22/report.md) · [回到 v2.1](README21.md)

在仓库根目录，使用 64 位 Python 3.12、仓库依赖版本和启用断言的解释器。制件脚本创建 micro/build/v3rev。若该目录已经存在，请先保留上一轮产物并使用独立工作目录。

~~~sh
python -m pip install -r requirements.txt
python -B micro/make22.py --solid
python -B micro/verify22.py --solid
~~~

- 四槽整壳 back、曲面试片 badge 各提供毫米制 STL 和 3MF。solid/solid.stl 是供工作台单独开孔的留实底模。photo_frame 为展示坐标副本。
- [局部毫米轮廓](glyph22/letters.svg) 和 [各刻区](glyph22/parts.json) 保留弧面变换前的设计尺寸。字牌框、斜面和坡度见 style.json。其余 14 字沿用 v2.1 轮廓，按原件比例修改房、河、妖。
- [三个版本的投影比较](audit22/comparison.json) 记录了两张近照和边缘测量方法。照片隐私与授权范围不随代码发布。轮廓指标只用作相对参考，实际字槽要在最终材料和工艺上试印。
- [打印网格剖面](audit22/badge_sections.png) · [工作台导出数字复量](audit22/metrology.json) · [粗刻](../docs/cut20.png) · [分笔](../docs/cut21.png) · [精修](../docs/cut22.png)

本版发布前做了一次独立复跑。打印和展示坐标的 6 份 STL 与基准文件逐字节相同。两份 3MF 的网格内容也完全一致。每次导出的对象 UUID 和归档时间可变化。

## 可选渲染

~~~sh
python -B micro/catalogue22.py --full
python -B micro/film22/film.py
python -B micro/film22/check.py
~~~

静帧输出在 micro/build/v3rev/plates。视频输出在 micro/build/film22，复用原运镜和棚拍。图形环境要求同 v2.1。

## 本地查看

从 splat-atlas 站点仓库补齐大体积网格、第三方依赖和页面所需媒体。复制其 print、vendor 和 mark.svg 到 atlas/site 后，运行 python atlas/offline22.py 可制作内嵌网格的离线工作台。单独打开 docs/prepare.html 即可离线填表。

[三版对照数据与 56 组距离验证](../delta5/README.md)
