# v2.2 装扣版 · 补齐内壁光影

[同一机位滑动对比](https://deeps-touch.github.io/splat-atlas/records/hoyo-backshell/inside22.html) · [检查内腔](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v22?view=1) · [模型、图和 2K60 环绕片](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-inner22-refined)

早期装扣版的内腔光影采样不足，在平坦壁面上留下了视觉斑块。此版保留原装扣模型的几何与所有 40 个五金网格，替换壳体的 COLOR_0 数据和对应的缓冲区描述。新壳体与 v2.3 裸壳使用完全相同的坐标、法线、颜色、三角索引和材质。对照记录见 [模型复验](model/audit.json)、[加载器复验](model/loader_audit.json) 和 [内腔截图测量](qa/metrics.json)。

关闭双锁后，原始灯光下的同机位内腔截图逐像素相同，柔光下单个通道最大差异 2/255。这是该机位和浏览器的对照结果。壳体使用裸壳烘焙，金属件接触处的投影可能略淡。打印用四槽壳与刻字试片未改动。

## 重新生成

从项目根目录执行。两个原始 GLB 可从图册仓库 [00f10f2 对应目录](https://github.com/Deeps-Touch/splat-atlas/tree/00f10f2/media) 取回。分别将 hoyo-backshell-v22/main.glb 和 hoyo-backshell-v23/main.glb 按下列命令传入，勿将修好的装扣版当作旧输入。

```sh
python clean22/model/build22.py --assembly original-v22.glb --bare original-v23.glb
```

影片和静帧沿用原工程的光照缓存与拍摄轨迹。需先按原工程重建 v3rev 的 photo_frame、datum 和 micro/shade23 的原始 2048 方向采样与 GLB。模型和体积缓存单独存放。重新运行下面流程前须满足原工程的 OpenGL、编码和 Python 依赖，指定本机兼容的 FFMPEG、FFPROBE 可执行文件。

```sh
python clean22/film/relight.py
python clean22/film/stills.py
python clean22/film/run.py
```

[烘焙核验](film/light-check.json) · [静帧](film/plates-check.json) · [原片](film/video-qa.json) · [网页预览](film/published.json)
