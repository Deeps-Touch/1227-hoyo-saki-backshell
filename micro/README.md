# 河妖后壳 v2.0 · 弧面凹刻字牌与装配展示

[v2.1 修订版的制件、网格核对与展示说明](README21.md)

这组脚本从仓库里的拟合曲面、通风孔表和字形轮廓重新构造完整后壳。可分别导出打印件、字牌试片、棚拍静帧和 58 秒环绕视频。内部目录名沿用 v3final，对外版本号为 **v2.0**。

[制件](incise.py) · [几何核对](verify.py) · [四视图与九视图](catalogue.py) · [相机轨迹](film/cams.py) · [离屏渲染](film/render.py) · [逐帧检查](film/check.py)

## 从仓库根目录开始

使用 64 位 Python 3.12，建议在独立虚拟环境中安装[仓库依赖](../requirements.txt)。运行时保留 Python 的断言检查。仅生成模型和棚拍静帧时无需显卡编码器。模型和静帧均可离线构建。

~~~sh
python -m pip install -r requirements.txt
python -B micro/incise.py --coupon
python -B micro/verify.py --coupon
python -B micro/catalogue.py
~~~

所有新文件写入 `micro/build/`。如需保留第一次结果，重新制件前先移动整个输出目录。制件脚本遇到已存在的 v3final 目录会停止，以免混合两套参数。只需完整后壳时，两条带 --coupon 的命令均可省略该选项。

| 结果路径，相对于 micro/build/ | 用途 |
| --- | --- |
| v3final/back.3mf、back.stl | 59 cm 合戴参考下的完整后壳。3MF 附毫米单位，STL 按毫米读取 |
| v3final/badge.3mf、badge.stl | 可选曲面试片，取自最终壳体。先试印文字笔画、细线和边框 |
| v3final/datum.json、offset.json、settings.json | 双锁基准、局部拟合参数及制件配置 |
| v3final/back_audit.json、check/back/ | 落盘网格拓扑、自交、厚度射线筛查和体积 |
| v3final/photo_frame/back.stl | 用于对齐锁件和展示相机的坐标副本，切片使用上面的打印件 |
| v3final/proof/、plates/ | 棚拍预览与正式静帧，包括组合图、单角度、字牌、锁扣和舌片 |
| film/ | 视频、相机轨迹、编码记录、解码验收和缩略总览 |

## 字牌的坐标和几何

1. [inspectbase.py](inspectbase.py) 读取 [final2.json](../final2.json) 所指的 [cap3 曲面](../cap3/model.npz) 和 [69 孔轮廓](../vents/Bcomplete_cad.json)，沿用 [原有放样与舌片](../code/fittings.py)。关闭上一版局部字牌增厚，保留其余加强带。此版采用 3.50 mm 面板，未应用轻量减薄。
2. 由 [内壁局部坐标](../detail/local/interior.json) 的 nameplate 确立四角中心和三根轴。字牌坐标向右为 x、向下为 y、向壳内材料进深为 z。以 0.6 mm 网格沿 z 轴探测未改动的外表面，拟合总次数不超过六的局部多项式，迭代剔除偏差超过 0.25 mm 的样本。沿外表面法线偏移 5.50 + 1.09 mm，再拟合字牌基面。参考运行保留 11,815 个样本，拟合残差的第 95 百分位为 0.0267 mm。此值只反映局部拟合，不代表实物测量精度。
3. [style.json](style.json) 中 field_xy 给出底座边界。周期三次样条闭合底座，三道内缩轮廓构造过渡边。rail_y 的每行是关于 x/27 的二次多项式系数，依次约束上边、分隔线和下边。将原字形横向校正到 53.90 mm，按三道弧线插值纵坐标，再叠加基面曲率和纵向坡度。
4. [字形目录](glyph/) 的四份 GeoJSON 仅记录局部平面轮廓，单位毫米。既有内圈也有外圈，须保持闭合和孔洞关系。按层生成带拔模和小倒角的切削实体。窄笔画若会闭口，逐级减小倒角。约束三角化后先把底座和刀具映射到曲面，再按层做实体差集。以上过程不需要额外字体、原始照片或预制壳体。
5. 最后开四个装配槽，转到双锁中心基准，按二进制 STL 精度复检后导出。参考整壳为单封闭实体，69 个通风孔与 4 个装配槽，584,348 个三角面，包围尺寸约 231.798 × 292.766 × 225.109 mm，净体积 574.294 cm³。参考整壳和试片的 CGAL 自交对数均为 0。

| 轮廓 | 设计切深，mm | 作用 |
| --- | ---: | --- |
| [letters](glyph/letters.geojson) | 1.12 | 凹刻文字 |
| [border](glyph/border.geojson) | 0.91 | 环框 |
| [divider](glyph/divider.geojson) | 0.27 | 内部分隔 |
| [tail](glyph/tail.geojson) | 0.14 | 细尾线 |

切深沿局部 z 方向给定。材料、层高、成型方向和后处理会影响细线是否可见。安装孔及锁件未经过拆件试配，展示画面不能代替实物验证。

[verify.py](verify.py) 比较打印件、曲面试片和展示网格的参考 SHA-256，并核对制件时生成的审计记录。二进制哈希受依赖版本与浮点计算影响。若自行改动轮廓或参数，请依据新审计报告判断实际变化。工具不会将不同哈希的结果自动判为参考版。

## 棚拍静帧

~~~sh
python -B micro/catalogue.py --full
~~~

默认命令可先用每格 600 像素检查构图。正式模式使用 [Studio](../studio/studio.py) 和 [短程二次光线](../studio/paths.py)，按 [五金模型](../detail/hardware.py) 将两套锁扣置入壳体坐标系。用 440 个方向估计可见性，单格 1920 像素，横纵各两倍采样。拼接时统一背景并衰减格边软影。四视图为 3840 × 3840，九视图为 5760 × 5760，三张细节图为 2560 × 1440。透明度、柔光和金属反射用于展示。

## 连续环绕与细节漫游

此实现使用 Windows 桌面会话中的 WGL、OpenGL 4.3 及以上和 8 倍多重采样。将 FFmpeg、ffprobe 加入 PATH，或分别设置 FFMPEG、FFPROBE 环境变量指向可执行文件。默认编码使用支持 h264_nvenc 的 FFmpeg 和兼容 NVIDIA 显卡。也可给 film.py 添加 --software，改用 libx264 编码，图形渲染仍需要上述 OpenGL 环境。

~~~sh
python -B micro/film/gpu.py
python -B micro/film/cams.py
python -B micro/film/film.py
python -B micro/film/check.py
~~~

- 前两步分别查询图形设备及最大采样数、输出相机预览，均可选。首次运行会在输出目录按网格指纹缓存 1,024 个方向的可见性。渲染器以三阶球谐近似平滑入射光，保留实际几何、折角法线和逐像素反射。地面阴影按最低接触区投影近似。
- [cams.py](film/cams.py) 中每行依次为秒数、偏航角、仰角、局部目标位置 xyz、视场宽度、视距、滚转、地影权重和字牌侧光权重。长度单位为毫米，角度单位为度。宽度和距离在对数域插值，整条轨道使用分段三次 Hermite 插值和时间平滑。先完整环绕，分别近看两侧锁座，再看孔阵、壳顶、舌片和内壁加强带，最后停在凹刻字牌。
- [film.py](film/film.py) 在编码前检查每帧相机到网格的距离与 31 × 17 条视锥采样射线。参考轨迹最小相机至网格距离 41.03 mm，采样射线最近命中 172.91 mm。射线为离散抽查，不能代替观看成片。每帧采样四个时刻，以 8× MSAA 渲染。默认 H.264 High、BT.709、2560 × 1440、60 fps、无声，总时长 58 秒。编码结束后得到 Hoyo_v2.0_Assembly_1440p60.mp4。再次渲染前请移走同目录下的同名成片或中断时留下的 encoding.mp4。
- [check.py](film/check.py) 用 ffprobe 验证单视频流、帧率、分辨率与显示时间戳，再完整解码 3,480 帧，生成 video-qa.json 和 film-contact.jpg。最后约 1.5 秒是刻意停留。显卡、驱动和编码器会影响压缩码流，不能据此要求不同设备的视频逐字节相同。

### 复跑对照

在同一环境中从曲面重建后重新渲染，整壳、试片、展示坐标副本三份 STL 均与参考文件逐字节一致。默认 NVENC 成片的 SHA-256 为 `5dbe0d9ddc134846e662e10eb63b8d31c550dfab5ded107f5fd6f224f411dd69`，重新编码的文件与参考成片相同。实际逐帧解码 3,480 帧，显示时间戳的最大舍入误差低于 0.34 微秒。此条记录只针对默认配置和同一环境。
