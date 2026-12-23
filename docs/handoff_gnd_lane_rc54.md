# GND 道路标线挖掘交接

后续实验见 [RC55](gnd_lane_rc55.md) 与 [RC56 至 RC60 进度](gnd_lane_rc59.md)。接手时先检查 RC60 的回放与独立评分状态，避免重复启动。

## 先看失败样本

用户指出任务 [4e7c31196e24421e85d83bc5477b9ffe](http://10.2.248.34:8010/v2/cleaning?tab=objects&mode=object&group=legacy&screenJob=4e7c31196e24421e85d83bc5477b9ffe) 全错。该任务是 RC44 的“实线分叉虚线”，与 RC54 多类验证分开看。180 包扫描 169,483 帧，候选 168 张来自 12 包。看过全部候选缩略区域，另查第 1、2、10、11、17、28 张原图，未确认一张符合要求。用户反馈整批误报。未命中帧没有完整真值，不能推算召回率。未改线上复核状态，不得将其自动写为正例或交付。负例限于被误报的目标区域，不代表整张图没有其他有效标线。

本机临时预览在仓库 .codex_work 目录的 check44full.jpg（六张原图缩放加框）、check440.jpg、check441.jpg、check442.jpg（三张拼图）。不提交图片。若临时文件丢失，通过平台任务查看。只读 GET /api/frame-screen?id=<任务号>&page=1 返回 job.rows，按 &image=<sha256> 查图。

1、2、11、17 主要为纵向减速菱形块，10 为路口，28 为路缘附近。40 条 source-lane-net，120 条 flow-roundtrip，8 条 flow-reanchor。跟踪稳定不能证明类别正确。旧回归只核对帧和方向，未核验交点。详见 [RC44 记录](lane_markings_rc44.md)。

## 当前状态

- 分支 codex/review-reuse。2e29e2e 联合训练，701a295 RC54 评估，0e298f8 清洗大图检测框开关 B 已单独上线。RC44、RC54 实验模型均未切到生产。未在本次交接启动训练或部署。旧 RC51 补充几何回放状态需重新查询，服务器 10.2.248.34 的 /opt/ue5_releases/lane-1797925570299 下查 btgraph51.jsonl、graph51.log、nodes51.log、graph_points51.json。
- [完整 P/R 报告](gnd_validation_rc53.md) 文件名为 rc53，内容含 RC54。多轮共 9 包 12,065 帧，不能汇总当同一模型成绩。RC54 新路线 Bytetree BCZJ0492 共 2,690 帧，其中 2,666 可评分，分叉点 TP/FP/FN 为 0/0/101，P 无定义，R 为 0。通用分叉点与实线分叉虚线专项定义不同。白实线属性 P/R 66.6%/67.9%，白虚线 99.9%/54.0%。[RC54 494 张展示样本](http://10.2.248.34:8010/v2/cleaning?tab=objects&mode=object&group=legacy&screenJob=abdec7cf397e4e048aba7acaa33d364a) 仅供查看，已停止为预览保护。
- 最新上线门槛是每类 P、R 均至少 85%，缺独立真值或分母为零不通过。不动历史 Clip，不影响在线业务。源数据只读，不复制原始图片、视频或特征库。仿真不能代替真实独立验收。

## 下一步按顺序做

1. 先核语义及正反例。对照 GB 5768.3-2025 正文、数据方标注说明和实际图像，逐项核查 docs/gnd_cn_taxonomy.csv、tools/gnd_taxonomy.py。之前只核过标准目录和部分公开资料，尚未逐条核实。区分涂线形状、边界功能、车道两侧、拓扑节点与连接边。不得将 OpenLane 数字 ID、Maxieye 掩码颜色、Bytetree 名称直接视为等价。核查 tools/train_lane_joint.py 的颜色规则及 train_lane_multitask.py 的名称前缀映射。当前 11 个输出通道不足以证明所有组合类别。
2. 首先攻克实线分叉虚线。主实线延续，另一虚线有独立延伸方向，可回溯共同分叉位置，校正透视后持续分离。允许首段虚线留空，覆盖左右、直弯、磨损和远距。对照平行虚实、纵向减速、路肩、导流区、桥缝和单线虚实变化。查 tools/lane_net.py 的 proposals、perception_lane_fork.py 的 match_batch、lane_track.py 和 road_markings.py。当前分数用支持量和框高计算，不能当成正确概率。光流传播需重新核查局部语义。先用上述 12 包做误报回归，同时用独立正例检查召回。
3. 训练源为 /mnt/done_data_new/31_ex_GND/05_maxieye 和 \\192.168.20.90\Done_data\12_bev_gnd\bev_gnd_Bytetree。用户给过的正例在 Maxieye/02_HS5-001 下，如 20261113/1794572788.741、20261207/1796620713.021、20261204/1796355229.688 和 1796373144.587。已用于学习或调参的包不可作新盲测。先按路线和包隔离，再查帧摘要去重。独立验证仅向推理进程提供 img_ori 原图，禁读 seg_lane、seg_line、GeoJSON 等标注，封存预测后独立评分。
4. 除帧级 TP/FP/FN，核对交点位置、主支线、左右方向、角度、连接关系和独立事件数，连续帧不可冒充多个独立场景。查 tools/score_lane_candidates.py 和 score_lane_nodes.py。补测夜间双黄、远距三色线、左右虚实、虚实变化、汇入、斑马线、停止线、导流及纵向减速标线。提供平台只读候选和逐类结果，未达标不部署。
