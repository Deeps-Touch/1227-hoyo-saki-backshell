# 河妖 · Kigurumi 后壳

[照片重建](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v10)　[装配视图](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v11)　[原厚裸壳](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v12)　[双锁试条](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v13)　[轻量实验](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v14)

![装扣外观与内腔](docs/cover.png)

本项目依据转台多高度照片、翻面照片和手持尺寸特写，分别完成高斯外观重建与可调整的壳体实体。用两套坐标保留盘面测角与翻面后统一物体的关系。照片没有覆盖的螺孔和内壁截面存在不确定性。

**首轮推荐 [mark 转印试条](https://github.com/Deeps-Touch/splat-atlas/releases/download/hoyo-backshell-1227/hoyo-mark.3mf)**。先核对原锁、前壳和安装基准。锁座下的孔形未拆验，首件只打留实试条。3MF 和 STL 同名二选一，单位毫米。[下载全部零件、装配 GLB、照片重建和工单](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227)。

| 目录 | 内容 |
|---|---|
| [实测与试印说明](docs/实测与试印说明.md) | 角度、精度、体积、结构和未证实项目 |
| [给师傅的简版](docs/给师傅的简版.txt) · [工单与试片](https://github.com/Deeps-Touch/splat-atlas/releases/download/hoyo-backshell-1227/hoyo-shop.zip) | 先报价的文字、A4 核对页和低成本样片 |
| [复跑方法](docs/制作与复跑.md) · [迭代记录](docs/迭代记录.md) | 锁距调整、网格复核和视觉对照 |
| [孔口实测](vents/Bfinal_翻面配准说明.md) · [角度表](aligned/tables/frames.csv) | 实测位置、匹配数及误差 |
| [网格清单](audit/dimensions.csv) · [相机回投](docs/实拍回投与尺寸不确定度.md) | 文件校验和、独立点读与局限 |
| [提示词](prompts) · [资料](reference) | 项目委托与技术参考稿、按版本整理的复现提示词、外部参考 |
| [仿真筛选](study/final01/comparisons.csv) | 不同支承方式与网格尺度下的相对变形 |

| 贴合曲面的浮字 | 单侧锁扣示意 |
|---|---|
| ![内字](docs/badge.png) | ![五金](docs/lock.png) |

仓库提供参数化生成器、拟合曲面和测量表，原始照片、编译器及第三方训练软件由使用者自行准备。几何重建结果没有实物试装或材料认证。