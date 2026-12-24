# 多场景挖掘 V5.5 RC1

本版为隔离候选。业务扫描、线上推理、原始证据、人工复核和训练权重保持原状。新能力通过统一感知 SDK、IPC 和离线命令使用，未切换线上流量。索引版本为 scene-index-1.0-rc1，多帧复核版本为 scene-review-1.0-rc1。

## 复核入口

- [开发批次](scenes_v55_pilot.html) 含 180 个 Clip 中筛选的 90 条记录，涉及 57 个 Clip。
- [跨项目批次](scenes_v55_holdout.html) 含 200 个 Clip 中筛选的 39 条记录，涉及 33 个 Clip。
- [查询配置](scene_queries_v55.json) 含 17 条结构化查询与 5 组视觉提示。名称相同的目标可以由多条线索召回。表中数量不能相加作为独立事件数。

打开 HTML 后点击关键帧，可在内网进入原 Clip 清洗页。新前端支持校验证据版本后预填已注册事件的时间范围，已有人工结论优先。未部署新前端时请按清单核对区间。只有人工明确提交的框或事件标签可进入原有增量训练流程。相似图、轨迹推断与 VLM 投票均不写入人工标签。

## 能力与边界

- 单独的 SQLite 索引按源版本、原检测证据、标签与上下文摘要增量构建。保留来源、主题索引、时间戳、轨迹和已验证环境信息。删除与失效条目在项目全量同步时移除。抽样同步不清理历史记录，生成清单前会检查所选证据是否仍有效。模型变更后向量按版本分开保存。
- 对已有目标复用 Clip 关联算法。开放词检索使用 SigLIP 文本及示例图，按需补建帧向量。采用分块精确余弦检索，耗时随向量数量增长。未建向量的帧不能参与语义检索。当前没有逐目标全量 DINOv2 向量、自动车道拓扑或经过验证的单目米制估距。
- 物理量来自标定点云或外参加时间同步核验后的原生标注。原生投影仅选框中唯一且未被其他目标重复使用的同类中心，跨帧身份冲突时放弃。米制走廊是车身坐标中的几何区域，不能代表同车道。相对速度为连续相邻观测差分，纵向 TTC 为匀速接近的粗筛量，不能判断真实碰撞或制动行为。无可靠时间戳、标定或有效观测时不补造数据。
- 候选按轨迹形成区间，记录前后文、来源、关键帧和难度。关键帧按目标分数及面积排序，难度是可见性启发式，尚未按人评校准。去重使用帧摘要重叠和可选的同版本关键帧余弦相似度。配额仅影响挑选清单，不删原始候选。当前区间限定在原 Clip 内；上下文不足、缺时间或存在缺帧时不标记完整。
- 7B 模型使用本地 Qwen2-VL-7B-Instruct，NF4 量化，支持 3 至 5 帧和目标编号框，输出支持、反对、不确定三种建议及其相对分数。只投票和排序，不删除候选。分数不是准确率保证。多帧复核在隔离服务运行，未通过验收前生产通道禁止加载。时序 GRU 接口仅接受构建、类别和摘要一致的已有权重。本次没有新人工标签，不训练或发布伪标签模型。

## 实测

候选检测构建为 `81b4100cd355b76f4959f7f6e154e55feaa0a75310c367f3de8f24681a878989`。[冻结回放明细](scene_v55_paired.json) 记录了新旧结果及输出摘要。独立复核进程使用本地 Qwen2-VL-7B-Instruct 的 eed13092ef92e448dd6875b2a00151bd3f7db0ac 快照和隔离的 bitsandbytes 0.45.5。配置不同，构建号独立，详见 [23 条多帧复核投票](scene_v55_votes.csv)。

开发批按 20 帧间隔生成 457 个不同帧的向量，其余帧未跑全局向量。每个视觉提示取相似度靠前的样本供人工检查，不能以返回数量统计真实目标。独立项目只运行结构化查询。多帧模型在独立项目 10 条前方货车、3 条多行人、10 条骑行候选中，给出 12 条反对、11 条不确定、0 条支持。结果存在明显的否定倾向，模型不能用作自动过滤器。建议按清单对照完整原片并收集真实例，复核准入前另做正负样本校准。

检测和索引等相关测试共 266 项，265 项通过，1 项因原任务目录缺失跳过。四张旧反馈帧已经由原视频回放覆盖。前端类型检查与隔离构建通过。

| 数据范围 | 结论 |
| --- | --- |
| 俄区、南美、东南亚各 60 个 Clip | 7,426 帧、6,751 条轨迹。二次同步复用 180 个 Clip |
| 泰国和欧洲各 100 个 Clip | 8,115 帧记录、7,997 个不同帧摘要、6,640 条轨迹。与开发批次的视频标识、帧摘要交集均为 0 |
| 跨项目预设查询 | 直接从缓存检测结果处理与读取新索引均为 26 个候选，类别、帧、轨迹集合一致。没有整段人工真值，不能据此计算实际场景 P/R |
| 俄区 10 个原生传感器 Clip | 1,566 条目标与激光雷达标注关联。80 米内、左右 3 米、至少连续 3 帧的车辆候选 13 条，去重筛选后 7 条，前后各 1 秒完整的 2 条 |
| 87 张跨视频减速带预评估 | 50 TP、0 FP、21 FN，P 100%、R 70.42%。仍低于正式召回门槛，真值为看图预判 |
| 74、97、210 张人工历史集 | 分别命中 65、41、1 个正例，均无新增误报或漏检。属于训练回放。旧任务目录不全，使用已保存框、人工结论与冻结输出摘要对齐，重新解码原视频 |
| 标牌及目标 | 320 个标牌输入按摘要归并为 318 张，IoU 0.5 一对一匹配，512 TP、214 FP、178 FN，P 70.52%、R 74.20%。与原基线一致。80 张目标图按摘要逐框一致 |

上述外部数据没有用于训练本版。独立项目只验证了缓存和规则等价，不能证明场景挖掘召回达标。完整投产还需独立人工标注的连续事件和非事件片段、多天气与昼夜覆盖、各场景分桶验收、实测吞吐及人工复核成本。未通过前保留原在线版本。

## 使用

隔离工作目录 `/opt/ue5_releases/scenes-w8rnqbeo`。以下命令从包根目录执行，使用项目 Python 环境。已有 `multi.sqlite` 和 `transfer.sqlite` 分别为开发和跨项目抽样，示例输出须选新目录。完整同步省略 `--limit`。同一项目可重复同步。

```sh
python tools/scene_query.py sync my.sqlite --project RU_compensate_2026 --limit 60
python tools/scene_query.py native my.sqlite --project RU_compensate_2026 --limit 10
python tools/scene_query.py query my.sqlite --rule '{"classes":["truck","car"],"frames":3,"max_m":80,"ego_half_width_m":3,"pre_s":1,"post_s":1}' --complete-only --output corridor.json
python tools/scene_batch.py my.sqlite candidates --platform http://10.2.248.34:8010
python tests/replay_scene_index.py /data/avsynth/state/clip_flow/clips.db multi.sqlite transfer.sqlite
```

以下命令要求匹配构建的私有推理服务。视觉向量、示例图和文本使用同一编码器。多帧复核端与服务端必须同时配置相同的 UE5_SCENE_VLM 本地模型目录。受显存限制，实测时先释放隔离检测服务，再串行运行多帧复核服务，原生产服务不动。

```sh
python tools/scene_query.py embed my.sqlite --stride 20 --limit 128
python tools/scene_query.py visual my.sqlite --text "a forklift loading a truck" --image example.jpg --output forklift.json
python tools/scene_batch.py my.sqlite visual-review --visual --platform http://10.2.248.34:8010
python tools/scene_query.py review my.sqlite --model "$UE5_SCENE_VLM" --events candidates/truck_front.json --description "Truck ahead in the ego vehicle path" --limit 5 --output truck-votes.json
python tools/scene_regression.py /opt/ue5_releases/bump-head-4nwzw4tr replay-new
```

