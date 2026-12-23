# V5.4-RC1 检测与时序增量训练

2026-12-23，训练组件 `adaptive-models-1`。**候选未通过验收，不上线。** 线上仍使用 V5.3.0、V5.0 权重和原判定阈值。标注页面、训练进程及新权重均未切入生产。原图与视频只读，实验在独立目录进行。

## 人工反馈

- 清洗大图选择「精确框标注」，选类别并拖框标出该类的全部实例。明确的「全图无此类」才产生负例。候选区域、旧框的单次驳回、整帧是否适合交付均不能推导出完整目标框真值。切换图片或类别前提交当前标注。
- Clip 证据面板选择「时序训练标注」，选事件，指定含起止帧的 3–512 帧区间，并确认发生或未发生。界面帧号从 1 开始，存储从 0 开始。一个 Clip 的每类事件保留一个有效区间。重新提交替换旧标注，撤销保留历史。
- 两类标注分别存放在清洗根目录和 Clip 根目录的 `model-feedback.sqlite3`。每次提交检查修订号。事件绑定源版本、检测证据修订和有序帧摘要；源或证据更新后旧反馈不能继续训练。无效标注不会回填正式标签。

## 模型和版本

| 类型 | 实际更新参数 | 保留部分 |
|---|---|---|
| YOLOv8、标牌 YOLO、YOLO-World | 各检测尺度原生分类和回归分支的末层 | 主干及归一化统计量固定。仅对标全的目标类别提供分类梯度 |
| Grounding DINO | 最后一层解码器及框预测 MLP | 固定其余参数，单短语匹配，分类、框距离和广义 IoU 联合优化 |
| DINOv2 | 末层 Transformer、归一化及新增的密集框预测头 | 原模型只提供视觉特征，新检测头没有直接可用的生产基线 |
| 时序 GRU | GRU 与二分类输出层 | 单事件独立训练。使用有序类别、数量、位置、尺度和亮度，可加入标定距离、车速、时间间隔和转向特征及缺失标记 |

每个任务使用固定词表、输入尺寸、阈值和训练参数。最低启动条件为正负各 4 个样本、至少 2 组来源，由此只允许生成实验候选。默认使用 CPU。单次 GPU 训练需取得调度锁，持续监听禁止使用 GPU。

新样本追加时从上次候选恢复可训练参数，抽取历史样本混合回放。优化器每轮重新初始化。撤销、改标导致成员变化时从冻结基线重建。训练参数、基础权重、训练器代码、运行环境或引擎构建变化会分配新版本空间。每次保存父版本、标注清单、训练损失、梯度范数、参数增量、权重摘要和回归报告。相同输入重复轮询不产生新版本。生产推理没有读取 latest.json 的路径。

## 验证结果

| 项目 | 基线 P / R | 更新后 P / R | 判定 |
|---|---|---|---|
| 标牌 YOLO 限速，GTSDB 开发 6 帧 | 80% / 100% | 80% / 100% | P 未达标 |
| 标牌 YOLO 限速，GTSDB 回归 16 帧 | 100% / 100% | 100% / 100% | 小样本保持一致 |
| 标牌 YOLO 限速，另取 ownf 64 帧 | 52% / 86.67% | 52% / 86.67% | 两版都是 13 TP、12 FP、2 FN。P 未达标 |
| Grounding DINO 与 YOLO-World，限速回归各 16 帧 | 无定义 / 0% | 无定义 / 0% | 各有 8 个漏检。小目标和当前提示词下未检出，不能通过 |
| 时序 GRU，前方货车回归 8 段 | 100% / 66.67% | 66.67% / 66.67% | 误报从 0 增到 1，阻断 |

限速样本来自 tsr7_v4 的 GTSDB 子集，按编号段隔离训练、开发、回归。另取 ownf 图像时按内容排除了此前的 318 帧标牌回放样本。采用冻结阈值、类别内 IoU ≥ 0.5 一对一匹配。上述结果为适配器口径，未证明所有路线与历史预训练数据独立。时序试验根据片段首尾画面初标，比较六帧窗口与既有前方货车规则，不能替代人工事件验收。未把这些试验标注写回线上。

自动监听测试使用隔离标注库。检测模型首次 8 帧，新增 8 帧、回放 8 帧。时序模型首次 8 段，新增 4 段、回放 8 段。两轮共 4 个快照。普通 YOLO、标牌 YOLO、YOLO-World、Grounding DINO、DINOv2 和 GRU 均通过原生参数更新与恢复校验。构造样本的梯度测试不代表精度。普通 YOLO 缺少新人工框的独立评估，DINOv2 检测头缺少同口径参考结果。

软件验证包括本地 288 项（279 通过，9 跳过）、Linux 专项 76 项通过、前端类型检查和生产构建。服务器实验目录为 `/opt/ue5_releases/feedback-train-5o1xaZHg`，最终监听和留出报告在 `final/acceptance-demo`，检测适配器试跑在 `trial/models`。

## 隔离运行与验收

参考 [训练计划示例](../config/incremental_training.example.json)。文件中的类别与阈值是实验配置。按实际标签修订，指定已冻结的保留帧摘要数组。每个 profile 可配置独立的 manifest，格式为 JSON 数组，提供 train、dev、regression 样本。没有开发或回归数据时不会放行。时序与 DINOv2 样本需在开发与回归集给出同口径冻结 baseline 值。不可把测试集输入训练监听器。

```bash
CUDA_VISIBLE_DEVICES=-1 python -B tests/replay_native_updates.py
CUDA_VISIBLE_DEVICES=-1 python -B tools/incremental_training.py \
  --plan /path/to/plan.json --out /path/to/isolated-versions --watch 60
```

独立验收用未参与训练的输入引用和另存的真值文件，预测封存后再读真值。

```bash
CUDA_VISIBLE_DEVICES=-1 python -B tools/assess_incremental.py \
  --folder /path/to/scope/version --root /path/to/clip-root \
  --inputs /path/to/inputs.json --baseline /path/to/frozen-results.json \
  --truth /path/to/labels.json --policy /path/to/policy.json --out /path/to/new-report
```

输入引用含 split、sha256、group 和来源定位信息。框样本使用 path 以及归一化 xyxy 框；事件使用 uid、source_hash、evidence_revision、start、end、event。训练和验证行以 truth 指定目标类别及标注。独立测试输入不带 truth。独立真值及参考预测以摘要为键，值为类别到框列表或 0/1 的映射。policy 需固定 contract、unit、classes、inputs_sha256、baseline_sha256、truth_sha256，并按 [V5.3 验收规范](perception_53_acceptance.md) 提供域分组及独立性证据。

单项报告不授权上线。候选仍须在完整模型发布流程通过所有受保护类别、地区、车型、时间、天气和距离分组的最新回归。任一 P 或 R 下降、低于 85%、分母为空、独立真值不足，均不切换。不得用纯引擎许可替换任何检测权重。
