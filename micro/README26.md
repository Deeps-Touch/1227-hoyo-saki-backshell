# 新款几何与检查

继承 v2.2 的毫米标定、相机转换、壳面、舌片、字形和锁座基准。项目根目录执行，先配好仓库的 Python 依赖、CGAL 验证后端与路径。在干净输出目录运行。不要混用其他构建留下的审核缓存。

1. v2.3 直接用 v2.2 的 back.stl 和 back.3mf。复制 v2.2 四槽版的 photo_frame/back.stl 和 datum.json 到对应 v23 子目录。光影程序 micro/shade23/build.py 读取 v3rev/views/back.glb。
2. python -B micro/light24/build24.py all 生成 v24。python -B micro/wing25/wing.py 生成 v25。python -B micro/wing25/reinforced.py 生成 v26。分别从同一外壁重建内壁和开孔，保留原厚过渡区。四槽件在各自根目录。solid 子目录留实锁座。photo_frame 只用于回投及渲染。
3. 打印件要求在单精度 STL 上重读检查。v2.6 对简化敏感，发布件使用未简化结果。禁止把简化后存在自交的网格送去切片。脚本自动寻找合格的局部简化容差，库版本变化可能改变网格。请逐次核对 audit、面数、位置与体积。
4. python -B micro/produce.py 26 prep glb 可生成 v26 对应的实物比例显示包。接着运行 micro/film26/run.py 与 micro/fast26.py 分别生成电影和视图。另两版替换数字。电影依赖本机 OpenGL、NVENC、FFmpeg 和 FFprobe。Web 索引与离线打包脚本依赖图册仓库的静态资源，通用第三方资源、大型网格和视频未重复打包。
5. 在 v3rev/photo_frame 备好 v2.2 对照后运行 micro/wing25/screen.py 和 screen26.py。以外形为参考面，按穿透查询估计各单元厚度。线性三角膜加相邻面折角能量，均匀各向同性假设，泊松比 0.34，边缘位移约束，四块局部法向载荷分别归一。数值仅用于同工况设计排序。接口接触、真实填充路径、材料方向性、屈曲、损伤及开裂没有建模。没有可据此推断的实际承重或寿命。
6. 本目录保留核查记录，线上模型、原片及大文件请从各作品的版本下载区领取。打印工单应以实测孔位和原扣转印为准。
