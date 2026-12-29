# RC11 与 RC10M 的独立离线评分

本工具只读三套冻结面板和待评估模型的预测，使用标准库和 CPU。基线读取 RC10M 已保存的多视角和正面证据，按原策略恢复完整分数。候选模型直接读取预测，不加载模型权重。原生、外部、站点三套结果各自计算，不混合成一个总分。

## 复现

从项目根目录执行。示例变量指向独立本机私有目录。路径可替换为同一快照的其他位置。每次选择新的输出目录。

```powershell
$pr = "$HOME/ADLoop/rc11-private/metrics"
python -B -m unittest discover -s tests -p test_rc11_metrics.py
python -B tools/rc11_metrics.py --panels "$pr/panels1" --countries "$pr/config/countries.json" --rc10m "$pr" --out "$pr/reference-check"
python -B tools/rc11_metrics.py --panels "$pr/panels1" --countries "$pr/config/countries.json" --predictions "$pr/reference-check/predictions" --out "$pr/replay-check"
```

对 A、B、C、D 及其他重复实验，将 `--predictions` 替换为各次预测目录，按模型分别指定 `--out`。保留未筛阈值的原始预测，全流程不更改线上配置。候选模型和数据划分版本由上游实验账本绑定，评分器只核对输入文件和面板身份。

- `panels1/` 来自 `runs/tsr-recovery-rc8-20261227/panels1`，包含 `panels.json` 和 `native.jsonl`、`external.jsonl`、`site.jsonl`。
- `config/countries.json` 对应 `/opt/ue5_synth/dashboard/static/tsr-loop/countries.json` 的冻结版本。AT 与 TH 用 0.92、BR 与 DE 用 0.85、CZ 用 0.90、RU 用 0.47、SK 用 0.74、ID 与 RO 通用 0.89。
- `--rc10m` 读取 `runs/rc10_1228/serial1/rc10m` 下 `policy/policy.json`、`features/ready.json` 和三套特征 JSONL、`comparison/report.json` 和三套 `*-paired.jsonl`。脚本固定版本摘要并逐级核验，使用项目已有 `rc10_pr_fusion.confidence` 复算，逐帧校验原 0.30 阈值下的框、分数、漏检、误检、广告、背面及忽略数，再核对国家阈值下的选择。基线模式额外输出 `predictions/` 便于直接回归。
- `--predictions` 读取与面板同名的三个 JSONL。每行以面板 SHA256 为键，必须覆盖每个样本且无重复、无额外帧。未检测到目标也须提供空数组。传入经相同后处理的全部置信度 ≥0.001 的检测，原图像素 xyxy 坐标，保留浮点精度和同分顺序。若上游已按国家阈值截断，无法推断被删掉的预测，阈值探索就失效。

```json
{"sha":"0000000000000000000000000000000000000000000000000000000000000001","detections":[{"box":[100,40,122,66],"score":0.93732654123219}]}
```

## 输出和判定

- `summary.json` 最后写出，含快照和预测摘要、逐国与汇总结果。按 `panels.native.countries.RO` 等路径读取。若运行失败则不复用原输出目录。CSV 采用带 BOM 的 UTF-8，比例均为 0–1。无定义值在 JSON 为 null，在 CSV 留空。
- `metrics.csv` 按面板、国家、micro、macro 展开。micro 合并逐帧计数，每帧仍使用本国阈值。macro 对有定义的国家 P、R 分别等权，记录各自有效国家数。macro 行不生成虚构的 TP、FP、FN 或统一阈值。
- `frames.jsonl` 按面板真值顺序保存逐帧计数。配对键为 panel 和 sha。native 以源路径的父目录、site 以原标注 group 的 SHA256 关联组，external 缺失来源组时保留 null。组标识只用于聚类，不能证明组间独立。
- 按置信度降序处理，遇到同分保留输入顺序。若检测框中心在 ignore 区且与所有正面框的 IoU 均低于 0.50，排除该预测。其余框按最大 IoU 匹配尚未使用的正面真值，每个真值只用一次。原图浮点坐标不取整。box、box75、box85 分别在 IoU ≥0.50、0.75、0.85 时重新独立分配。
- image 要求至少一框定位正确。正帧只有错误框会同时增加一项 FP 和一项 FN。空帧误报另记 empty_fp。ad_fp 和 rear_fp 按误框中心是否落入已标广告或背面区域统计，可能重叠。没有对应区域标注时，零计数不能说明模型从未误检。
- small16 和 small24 的 n、tp、fn、r 按真值短边严格小于 16、24 像素统计。predicted 和 fp 按预测短边统计。两者分母不同，不能把这里的 tp 与 fp 直接相加来算精确率。
- p95 分别在图级和框级按所有不同分数扫描，同分整批纳入。要求有输出且精确率至少 95%，依次选择召回最高、精确率最高、阈值最高的点。每点提供预测数、真值数和 TP/FP/FN，未达到时为 null。micro 的 p95 是整套面板共用一个扫描阈值的诊断。**这些点在同一面板上事后选择，不能用于独立验收。** 特别是只有少数预测或没有空帧时，线上精确率可能不同。

## 2026-12-29 实测基线

逐帧 SHA 共 8,706 个，三套面板互不重复。原 0.30 阈值与线上国家阈值下的选择全部复现。Windows 和历史运行环境之间的最大分数差为 2.22×10⁻¹⁶，未影响计数。单独读取预测再次评分，`frames.jsonl` 与 `metrics.csv` 摘要分别一致。下表均为线上国家阈值下的离线结果。

| 面板 | 帧数 / 空帧 | 图级 TP / FP / FN | 图级 P / R | 框级 TP / FP / FN | 框级 P / R |
|---|---:|---:|---:|---:|---:|
| native | 572 / 279 | 205 / 32 / 88 | 86.50% / 69.97% | 371 / 150 / 343 | 71.21% / 51.96% |
| 其中 RO | 120 / 58 | 52 / 8 / 10 | 86.67% / 83.87% | 105 / 44 / 46 | 70.47% / 69.54% |
| external | 1,468 / 14 | 831 / 62 / 623 | 93.06% / 57.15% | 1,259 / 218 / 2,549 | 85.24% / 33.06% |
| 其中 RO | 38 / 0 | 28 / 1 / 10 | 96.55% / 73.68% | 40 / 3 / 58 | 93.02% / 40.82% |
| site | 6,666 / 0 | 6,594 / 10 / 72 | 99.85% / 98.92% | 25,099 / 1,264 / 16,341 | 95.21% / 60.57% |

native 的 150 个误框中，94 个预测短边不足 16 像素，121 个不足 24 像素。相应真值短边范围的召回分别为 37/149 和 99/308。减少误检时需同时观察小目标漏检。site 无 ID 和 RO，且全部是正帧。external 只有 14 个空帧。上述两个面板不能独立代表日常挖掘的负例分布。
