# 河妖 · Kigurumi 后壳

[小平台分件与定位扁榫](split27/README.md)　·　[打开 v2.6 自动分件](https://deeps-touch.github.io/splat-atlas/print/?series=v8&part=back&origin=v26&split=1&bed=180x180x180)　·　[v2.2 内壁光影修复](clean22/README.md)　·　[滑动查看修复前后](https://deeps-touch.github.io/splat-atlas/records/hoyo-backshell/inside22.html)

## v2.3 至 v2.6　从原厚裸壳到分段风口

[在线看最新设计](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v26)　·　[四款试印与结构说明](prompts/hoyo-structure.txt)　·　[实物字牌对照](https://deeps-touch.github.io/splat-atlas/#docs/hoyo-backshell-v26?doc=hoyo-report)　·　[对照两款锋翼](https://deeps-touch.github.io/splat-atlas/compare/?a=v25&b=v26)

v2.3 沿用 v2.2 打印实体，取消预览五金并重新采样内壁遮蔽。v2.4 保留三角孔布局，主薄区 2.00 mm。v2.5 改为 44 道长风口。v2.6 用 74 个分段风口与连续桥接改善模拟刚度。后三款都是改型，只有实物试验才能确认佩戴、扣合、粘接与耐久性。首件先打复核版留实双锁试条。

[新款复跑与计算假设](micro/README26.md)　·　[热图定义](delta8/实体对比核验.md)　·　[检查数据](micro/runs)

## 从其他款后壳开始

[一键查看河妖案例](https://deeps-touch.github.io/splat-atlas/records/hoyo-backshell/prepare.html?case=hoyo)　·　[填写一个新项目](https://deeps-touch.github.io/splat-atlas/records/hoyo-backshell/prepare.html)　·　[完整提示词](prompts/hoyo-master.txt)　·　[参考库](prompts/hoyo-07-resources.txt)　·　[公开脱敏对话](prompts/hoyo-transcript.txt)　·　[分类工程资料](https://deeps-touch.github.io/splat-atlas/#docs/hoyo-backshell-v21?doc=hoyo-master)

也可下载 docs/prepare.html，双击打开后在本机填写 18 项项目卡，生成完整或单阶段的委托。按「手动测量」「AI 可分析」「你来提供」筛选字段，或下载[空白测量单](docs/measurement-sheet.txt)。案例和自己的草稿分开，关闭前请下载。案例中的口沿外跨来自尺照估读，槽孔是模型设计值，其他实物须重新标定和试配。

## ★ v2.2 字形精修

[三版字牌与工作报告](https://deeps-touch.github.io/splat-atlas/#docs/hoyo-backshell-v22?doc=hoyo-report) · [新版字牌近景](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v22?view=3) · [打印件和影像](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-lettering-refined) · [复现与审计](micro/README22.md)

按实拍收低「房」字的顶点，收紧女旁，略加厚「河妖」。实际打印网格三层均保持 4、5、2 个独立刻区。字牌试片与双锁试条仍需实物验证。

## v2.1 精修版与装配孔

[字牌近景](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v21?view=3)　·　[头顶凸台](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v21?view=6)　·　[新旧对照](https://deeps-touch.github.io/splat-atlas/compare/?a=v20&b=v21&view=0.000276,-0.0265,0.0435,0.000276,-0.134848,0.021662)　·　[打印件、视图及 2K60 原片](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-refined)

「房、河、妖」保留分开的笔画与字内空隙。壳顶凸台按原轮廓加密，舌片根部过渡更平顺。默认网页视频为 720p30，可切换至 1080p60。模型的后壳外形、69 个通风孔与复核版锁座保留。四槽整壳 595040 面，几何检查通过，未实际试装。

- [固定孔径、位置和独立补偿](docs/装配孔.md) · [62 cm 五组导出复量](micro/audit21/draft21-audit.md) · [座面坐标](micro/holesdata/README.md)
- [v2.1 复现](micro/README21.md) · [v2.0 凹刻初版](micro/README.md) · [七款打印壳对比](delta4/README.md) · [网页工作台](atlas/site/print)
- 网站主仓库 [splat-atlas](https://github.com/Deeps-Touch/splat-atlas) 提供完整页面和网格资源。本站代码快照仅附实现及网格清单，大型模型、视频、厂商库使用网站仓库对应路径。复制其 print、vendor 和 mark.svg 到 atlas/site 后，运行 python atlas/offline21.py 可内嵌打印网格。

## v1.0 至 v1.9 对比与试制选择

[并排看首版与复核版](https://deeps-touch.github.io/splat-atlas/compare/?a=v12&b=v16)　·　[原厚与均衡的热图](https://deeps-touch.github.io/splat-atlas/compare/?a=v16&b=v18&m=heat)　·　[两版装配滑动对比](https://deeps-touch.github.io/splat-atlas/compare/?a=v11&b=v19&m=wipe)　·　[新增文件](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-compare)

**★ v1.6 首选试制。** 十二组照片复核过壳形，保留 3.50 mm 面板设计厚度，配套试条可先验证两侧锁扣。v1.8 局部减薄 0.20 mm，净体积减少约 2.01%。v1.7 减薄 0.35 mm，减量更大，模拟按压时也更容易变形。v1.9 是带扣装配预览。版本号按制作顺序排列。

[选版、方法与复跑](docs/版本对比.md)　·　[均衡壳质检](balanced/均衡减薄壳_质检与对照.md)　·　[表面距离与离线版](delta/README.md)　·　[对比页代码](atlas/site/compare)

## 后续实拍与打印工作台

[头围、两点测距、切层与导出](https://deeps-touch.github.io/splat-atlas/print/?series=v2&part=mark)　·　[十二组重建](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v15)　·　[复核裸壳](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v16)　·　[复核轻量壳](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v17)

**先印 [v1.6 留实条和工单](https://github.com/Deeps-Touch/splat-atlas/releases/download/hoyo-backshell-1227-full/hoyo-mark-v16.zip)**。按 59 cm 前后壳合戴参考进行比例换算。首版试条与复核整壳弧面有变化，两版不可混用。先用廉价 FDM 样核形，再按最终材料试印同版双锁条。未拆扣、试戴或实物验证。

- [后续全部下载](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227-full)　·　[十二组实拍复核](docs/十二组复核.md)　·　[试印与机型指南](docs/打印工作台.md)
- [后续复跑步骤](docs/补图复跑.md)　·　[实际打印件的检查记录](audit/second/原厚裸壳_质检与试条核对.md)　·　[逐张角度](aligned2/tables/frames.csv)　·　[工作台代码](atlas/site/print)
- [未用第 225 组前的检验](compare/paired/candidate_audit/轮廓核对.md)　·　[修顶三版对比](compare/paired/report_final/三版轮廓复核.md)

![十二组转角](audit/second/角度分布.png)

## 首批快照 v1.0 至 v1.4

[照片重建](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v10)　[装配视图](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v11)　[原厚裸壳](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v12)　[双锁试条](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v13)　[轻量实验](https://deeps-touch.github.io/splat-atlas/#work/hoyo-backshell-v14)

![装扣外观与内腔](docs/cover.png)

本项目依据转台多高度照片、翻面照片和手持尺寸特写，分别完成高斯外观重建与可调整的壳体实体。用两套坐标保留盘面测角与翻面后统一物体的关系。照片没有覆盖的螺孔和内壁截面存在不确定性。

**仅搭配首版整壳的 [mark 转印试条](https://github.com/Deeps-Touch/splat-atlas/releases/download/hoyo-backshell-1227/hoyo-mark.3mf)**。先核对原锁、前壳和安装基准。锁座下的孔形未拆验，首件只打留实试条。3MF 和 STL 同名二选一，单位毫米。[下载全部零件、装配 GLB、照片重建和工单](https://github.com/Deeps-Touch/splat-atlas/releases/tag/hoyo-backshell-1227)。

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
