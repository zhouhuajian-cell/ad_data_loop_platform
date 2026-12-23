# 统一感知 V5.3-RC1 学习及验收记录

2026-12-23。候选代码和影子检索头在独立目录运行。未更改线上服务、原始媒体、生产权重、检测阈值、历史 Clip 或用户已停止的扫描任务。学习监听和临时推理服务仅在测试期间启动。

## 发布结论

**暂不发布。** 现有减速带、交通标牌样本的检测输出保持一致。增量检索头在多个类别出现退化，未接入正式判定。尚无覆盖所有受保护类别、车型、路线、天气、时段和距离的独立真值。

| 验证 | 对照结果 |
|---|---|
| 减速带 GPU 双版原视频回放 | 74 帧分别解码、校验和推理，65 TP，9 TN，0 FP，0 FN。候选区域变化 0。样本参与过开发 |
| 标牌 GPU 双版框级回放 | 8 个来源各抽 40 张，去重后 318 张。置信度 0.25，输入 960，按类别以 IoU ≥ 0.5 一对一匹配 |
| 既有 Clip 证据回放 | 2,400 个 Clip、86,750 帧。321 个 Clip 产生 331 条复核候选。含 170 个亮度判定夜晚片段，无已确认雪天片段 |
| 学习监听 | 首批 256，追加 240，开发校准 200，固定回归 232，共 928 张。相同快照重复执行未增加版本 |
| 未标注池 | 128 张中有 39 张出现分歧，共 42 项。分歧需复核，未当作真值重新训练 |
| 软件验证 | 本地 277 项，268 通过、9 跳过。Linux 专项 68 项通过。前端类型检查、构建和独立 CPU 服务的 Clip 至生产快照回放通过 |

标牌和减速带比较使用 V5.2-RC1 对照构建与 V5.3-RC1 候选构建。按当前标注测得的绝对效果与是否出现回归分开判断。标牌数据来自 tsr7_v4/val，未核实历史训练路线，不能作为全域发布证明。

### GPU 标牌回放

| 类别 | TP | FP | FN | P | R |
|---|---:|---:|---:|---:|---:|
| 限速 | 73 | 12 | 17 | 85.88% | 81.11% |
| 禁令 | 116 | 36 | 15 | 76.32% | 88.55% |
| 警告 | 79 | 24 | 16 | 76.70% | 83.16% |
| 指示 | 53 | 26 | 20 | 67.09% | 72.60% |
| 指路 | 57 | 30 | 13 | 65.52% | 81.43% |
| 信号灯 | 131 | 78 | 93 | 62.68% | 58.48% |
| 人行横道 | 3 | 8 | 4 | 27.27% | 42.86% |
| 微平均 | 512 | 214 | 178 | 70.52% | 74.20% |

按来源汇总，两个版本 318 张图的预测摘要相同。每个来源内仍可能缺类别或包含相邻帧，下表只做误差定位。

| 来源 | TP | FP | FN | P | R |
|---|---:|---:|---:|---:|---:|
| bddlight | 116 | 73 | 92 | 61.38% | 55.77% |
| gtsdb | 55 | 24 | 7 | 69.62% | 88.71% |
| mtsdfull | 87 | 33 | 48 | 72.50% | 64.44% |
| ownf | 42 | 22 | 10 | 65.63% | 80.77% |
| rtsdfull | 53 | 20 | 2 | 72.60% | 96.36% |
| ru | 69 | 23 | 13 | 75.00% | 84.15% |
| sign | 55 | 12 | 1 | 82.09% | 98.21% |
| starline | 35 | 7 | 5 | 83.33% | 87.50% |

### 影子检索头

使用已有 Mapillary 图像初标及只读 SigLIP 索引。只训练整帧检索分类头，没有重训基础检测器。首个参考头固定，追加样本只更新各类别特征和与计数。撤回或改标会从有效快照重建。阈值只在开发集上选择。回归集按类别排除未确定标签。

| 类别 | 初始 P / R | 增量 P / R | 进入生产的阻断原因 |
|---|---|---|---|
| 减速带 | 55.00% / 91.67% | 83.33% / 83.33% | 召回下降 |
| 水马 | 22.22% / 93.33% | 17.28% / 93.33% | 精确率下降 |
| 路桩 | 37.84% / 82.35% | 32.61% / 88.24% | 精确率下降 |
| 锥桶 | 75.00% / 78.26% | 70.83% / 73.91% | 两项下降 |
| 施工围挡 | 61.54% / 44.44% | 69.23% / 100.00% | 精确率未达 85% |

### 场景

前方货车 275、前方多行人 38、前方多骑行者 11、车间行人横移 3、城市道路急弯 4。按 Clip 和类别去重。结果只用于定位复核画面。时间、天气、骑行者、数量、持续帧数、画面范围、距离、前后关系可组合。米制关系要求与检测框、帧和类别对应的标定深度，点数、深度离散度均受约束。近距离目标不能证明 AEB 已制动，前方货车不能证明同车道跟随，年龄不由目标框大小推定。

## 运行说明

### 反馈与自动训练

清洗页的「整帧学习标注」记录指定类别是否存在，可撤回。确认框和人工补标可提供正例，驳回框只产生困难样本线索。整帧无目标才提供整帧负例。交付审批、自动命中、验证任务和冲突票不会直接变成训练真值。原始数据只读，学习目录保存版本、权重、摘要、评价和待复核索引。

从仓库根目录执行。新人工样本需通过候选引擎的私有套接字取特征。监听命令独立运行，按需由进程管理器托管。索引和直接读取的图片必须来自同一编码器。

```bash
python tests/prepare_learning_replay.py "$MAPILLARY/metadata.json" > reviewed.jsonl
python tools/perception_runtime.py --runtime "$RUNTIME" run python tools/perception_learning.py \
  --manifest reviewed.jsonl --index "$MAPILLARY/index.faiss" --reviews "$FRAME_SCREEN_DIR" \
  --reserve reserved.json --out "$LEARNING_ROOT" --watch 60
```

- 清单每行一帧，包含 sha256、group、split、truth 及 path 或 vector_id。truth 为类别到 0/1 的映射。train 参与训练，dev 只校准，regression 做已知样本回归，test 不参与监听训练和阈值选择。reserved.json 为禁止训练的帧摘要数组。
- 每个类别至少需要正负各 4 张训练样本、各 2 张开发样本才产生可评价的影子头。这是本版最小运行条件，不代表统计充分。当前版本只生成旁路模型和分歧建议，没有自动覆盖生产权重的路径。
- 可选 `--pool pool.jsonl` 输入未标注帧。split 使用 pool，将 truth 换成已有模型的 predictions，保留摘要、组和输入引用。输出 review-pool 文件，不自动回填人工标签。
- `shadow.json` 指向最新试验，包含父版本、固定对照、类别状态和报表索引。它不是生产指针。模型和报告在以运行摘要命名的子目录下。

### 场景复查

```bash
python tools/replay_clip_scenarios.py --limit 2400
python tools/replay_clip_scenarios.py --limit 2400 --query scene.json
```

组合查询示例使用历史检测已有的原始标签。无检测证据的类别需要先离线运行对应模型。

```json
{"classes":["truck","bus","car"],"time":"夜晚","frames":3,"corridor":[0.3,0.7],"min_m":30,"ahead_of":"motorcycle"}
```

### 发布验收

生产模式配置 `PERCEPTION_CHANNEL=production`。候选实验默认使用 candidate。生产检查在启动器和推理服务两处执行。批准计划、对照构建、完整评价报告均需由发布方固定，不能由候选训练进程改写。已运行的旧版服务不自动获得这一保护。

验收目录顶层为 plan.json，包含 baseline_build、protected（如 frame/减速带、box/warning、event/back_truck）以及 suites。每个套件含 name、contract、truth_sha256、baseline_sha256 和 policy。每个套件目录含 truth.json、baseline.json、candidate.json。使用 `perception_validation.digest` 计算规范 JSON 摘要。

- 真值为样本数组，逐帧或逐事件填写身份、训练与测试归属、路线、视频组、事件、近重复组、复核人和场景字段。每条明确列出可评分的类别。框真值使用归一化 xyxy 列表，空列表表示人工核实无该类目标。
- 预测文件包含 build、contract、predictions、sha256。predictions 以测试样本摘要为键，逐类输出框或 0/1。先封存预测再评分。事件模式每个独立事件只计一次。
- policy 定义 unit、classes、slices、independence_review、ground_truth_review 和可选的 min_groups、min_samples、floor、iou。slices 包含 region、vehicle、weather、time、distance；至少覆盖两个值，包含白天、夜晚、雪天。来源重合、缺失证据、零分母、缺少负例、未覆盖受保护类别、任一类别或场景 P 或 R 下降或低于 85% 都会阻断。当前注册的受保护范围可用 `perception_acceptance.required_scope()` 查询。
- 运行 `python tools/perception_acceptance.py "$DIR" --baseline "$BASE" --candidate "$BUILD"`。只有通过时，才允许为生产启动配置 PERCEPTION_ACCEPTANCE_DIR、PERCEPTION_BASELINE_BUILD、PERCEPTION_PLAN_SHA256、PERCEPTION_REPORT_SHA256。报告摘要不是数字签名，计划与产物需置于受控目录。门禁不能替代人工核实标注、来源及路线独立性。

服务器隔离实验目录为 `/opt/ue5_releases/perception-learning-1iGrxFsg`。主要结果包括 watch-proof、final-bump.log、final-signs/report.json、scene2400.json 和 cpu53.log。
