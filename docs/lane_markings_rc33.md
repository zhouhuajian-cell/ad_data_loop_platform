# GND 原图标线专项实验

状态为离线候选，两批平台任务仅供复核。未更新生产感知版本。发布要求为各拟开放类型独立验证精确率、召回率均达到 95%，并核验位置和拓扑。不得将同一路段多帧当作独立场景。

## 检测边界

|类型|当前能力|仍缺少的证据|
|---|---|---|
|实线分出虚线 RC26|按左右方向提候选，结合几何、光流、拓扑热图|磨损、远处和右分叉独立真值，父子线及连接点定位验收|
|双黄实线 RC33|独立原图成对色带检测，两条折线、线间路面、透视和局部色差|褪色、极短残段、远处弯道、跨地区验证|
|黄白实线、虚线|颜色分类与片段候选，低证据输出 unknown|颜色模型大量拒判，分割会漏线。单段虚线不能直接代表完整车道边界|
|三色线|沿单个已检出标线找顺序稳定的三条不同色带|仅合成单测，未取得明确真值。三条独立长线和其他配色尚未验证|
|平行、分叉、汇入、虚实变化|图像端记录局部并行、分叉父线和两个分支片段及估计交点。地图端提取分岔、汇入、虚实变化点及 0.8 米内标线编号|邻近不代表连通，未建立跨帧持久实例、道路级有向连通关系及汇入和虚实转换推理|
|潮汐、可变导向、公交专用、导流、横纵减速、停止线、人行横道等|未验收|需补各类真值、专项推理与负例测试|

## 训练和数据隔离

服务器隔离目录为 /opt/ue5_releases/lane-1797925570299。标注仅训练时读取。未复制媒体文件。训练排除清单为 train18.json、bt21.pt.jsonl、bundle26.pt.jsonl 和 paint30.json.jsonl。按日期与包名去重，未做跨包路线去重。

1. Maxieye 104 包 1,235 帧，248 帧通过标注几何生成弱正例。冻结 Maxieye 分割及 Bytetree 辅助模型后训练双向热图 20 轮。bundle26.pt SHA256 为 a592f2741e028e7405c8c403e12a1e8263105fcdd9fc2914beb0fb02eb7c1cac。
2. 192.168.20.90 的 Bytetree 110 个非留出目录统计到黄色实线 324 条、黄色虚线 213 条、黄色导流线 11 条。没有明确三色线类名。统计为标注记录数。Linux /mnt/done_data 为另一挂载，未假设两处内容一致。后者使用 pose_opt 配合激光雷达到相机变换投影，86 个有效包、369 帧、93,728 个局部采样点，其中黄色 21,250 点。paint30.json SHA256 为 cb0e705df09b8a2447b025ffc1f51f77619e54928e61a8ffc35b73d504625afa。双黄线专项结果来自独立成对检测器，不计作颜色分类模型成绩。

## 原图回放

- 分叉开发回归 510 帧 TP 91、FP 18、FN 30，精确率 83.5%、召回率 75.2%，与 RC25 一致。新增 hold26.json 14 包 714 帧输出 [67 张待复核](http://10.2.248.34:8010/v2/cleaning?tab=objects&mode=object&group=legacy&screenJob=0f86ebd5d4234374939fab2257ba23b6)。路肩旁短虚线可能误报，缺少逐帧完整真值。
- 双黄线开发回放 double33.jsonl 共 1,303 帧，其中 19 包 589 帧来自 Bytetree 留出日期，另 714 帧来自 hold26。目视 5 段正例共 155 帧，检出从 133 提高到 145，已知正例召回率 93.5%。两帧黑黄隔离墩误报消除。[145 张待复核](http://10.2.248.34:8010/v2/cleaning?tab=objects&mode=object&group=legacy&screenJob=4be205d5d4294adc960bb517aaa7169c)。排序分数表示轨迹可见长度占比，未经概率校准。
- other33.json 为同 19 包另一时段 589 帧，抽查各窗口首中末帧，逐张看过其中 3 个窗口。按窗口从 0 起算，第 12、15 窗口各 31 张可见，第 16 窗口前 9 张可见，命中 30、31、8 张。该子集召回率 69/71，不能外推独立精确率或召回率。未验收实例位置。窗口已用于分析，正式验收需另选包。

## 复现

在隔离目录运行，TOOLS 指向本版本 tools。训练输出使用新文件名。验证输入为原图绝对路径 JSON 数组。只返回元数据。

```sh
python "$TOOLS/train_lane_topology.py" focused.json bundle22.pt new_bundle.pt
python "$TOOLS/train_lane_paint.py" /mnt/done_data/12_bev_gnd/bev_gnd_Bytetree new_paint.json
python "$TOOLS/validate_lane_raw.py" hold26.json bundle26.pt train18.json --paired bt21.pt.jsonl --paired bundle26.pt.jsonl
python "$TOOLS/lane_instances.py" other33.json --training train18.json --paired bt21.pt.jsonl --paired bundle26.pt.jsonl --paired paint30.json.jsonl
```

最后一条默认为双黄线专项。添加 `--bundle bundle26.pt --paint paint30.json` 可检查综合实例图，使用全分辨率解码，单独评估。
