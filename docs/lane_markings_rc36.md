# GND 试验记录 RC34–36

仅供平台人工复核，生产版本未变。入口为[双黄线盲测 234 张](http://10.2.248.34:8010/v2/cleaning?tab=objects&mode=object&group=legacy&screenJob=bc5bb4825d964a81a96d32c639ee924f)。前、中、末原图返回 HTTP 200。候选分数反映可见轨迹长度，未做概率校准。未写回资产标签。

## 训练

- Maxieye 在原有 104 包基础上增选 420 包。524 包中有 520 包成功配对，共 3731 帧。标注几何筛选得到 268 帧弱正例。RC34 热图训练 20 轮。分割模型未重训。权重 bundle34.pt 的 SHA256 为 3143c0e2cd38ac3a23e741fea0078c86e503efa2ae1a2ccab13a9ff7b77fc64e。
- Linux Bytetree 挂载沿用既有 86 个有效包，增加到 1795 帧。排除父目录 20230608 和 20231024。通过位姿与相机模型投影地图标注，训练 22 轮。多任务模型输入为亮度、局部对比度及两路色差，输出为白实、白虚、黄实、黄虚、人行横道、停止线、纵向减速、导流区、分岔点、汇入点、虚实变化点。投影可能被遮挡，地图点不直接表示原图里的父子线连接。multi34b.pt 的 SHA256 为 d3285a06312f31b850f612a995533f68586480ac499fc6fdb1d753b0ddce99e5。
- 三色线仍缺真实正例。车道级有向拓扑、跨帧实例关联和完整道路标线分类没有通过验收。

## 验证

新数据均从 img_ori 读取。划分按包隔离，未排除同路线复采。隔离工作目录为 /opt/ue5_releases/lane-1797925570299。

1. 分叉原 510 帧回归 TP 91、FP 18、FN 30。精确率 83.5%，召回率 75.2%。新 24 包 744 帧与另 30 包 930 帧分别为 test34.json 和 test36.json。两组均无分叉输出，缺少独立分叉真值，不能据此判定无漏检。
2. 多任务模型在 744 帧中有 704 帧产生虚实变化候选。黄虚线、汇入等类别响应稀少。禁止将未校准热图作为正式标签。回放脚本 multi34eval.py 输出 multi34pred.jsonl。
3. 双黄实线 RC36 使用两条漆面之间的亮度谷、颜色、透视约束及横向压缩视图。第一组已用于调参。第二组独立回放 fresh36.jsonl 第 20–29 窗口（从 0 计）逐帧缩略图目视可见双黄线 310 帧，命中 231 帧，召回约 74.5%。第 14 窗口的 3 个命中是双黄虚线。其余窗口未全部逐帧标注。未测实例位置准确率。后续针对这批数据的调参结果只能算回归。
4. 另外抽取 180 个未训练包，初筛步长 15，在命中附近按最多 41 帧逐帧回放。元数据记录于 explore38.jsonl。初筛会偏向已有模型能发现的场景，不得充当召回率分母。只有成功完成全部包且有候选才建立复核任务。

## 复现

在隔离目录指定 TOOLS 为本版本 tools 目录，输出用新文件名。

```sh
python "$TOOLS/train_lane_topology.py" focus34.json bundle22.pt run34.pt
python "$TOOLS/train_lane_multitask.py" /mnt/done_data/12_bev_gnd/bev_gnd_Bytetree bundle22.pt run_multi.pt
python "$TOOLS/validate_lane_raw.py" test36.json bundle34.pt train34.json --paired bt21.pt.jsonl --paired bundle34.pt.jsonl
python "$TOOLS/survey_lane_forks.py" packs14.json bundle34.pt new_survey.jsonl --exclude train34.json --exclude reserve34.json --exclude reserve36.json --paired bundle34.pt.jsonl --paired bt21.pt.jsonl --paired multi34b.pt.jsonl --paired paint30.json.jsonl
```
