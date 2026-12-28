# RO 冻结盲审评分

仅供评估者在人工复核冻结后离线运行。使用 Python 3.10+ 标准库。不要将私有目录、命令实参或预测交给盲审人员。以下 PowerShell 示例假设已将四个本地 JSON 路径和独立核准的重跑任务 ID、模型名放入环境变量。

~~~powershell
python -B tools/ro_blind_eval.py --frozen "$env:FROZEN" --design "$env:DESIGN" --check "$env:CHECK" --evidence "$env:EVIDENCE" --task "$env:TASK_ID" --model "$env:MODEL" --seed 42 --repeats 2000
~~~

- frozen 为完整 state，含 revision、frozen=true、600 个不重复的小写 64 位十六进制 ids 及完全对应的 annotations。只接受 positive（至少一框）或 empty（无正框）。boxes 与 ignore 使用原图整数边界，满足 0 ≤ x1 < x2 ≤ 1920、0 ≤ y1 < y2 ≤ 1080。
- design.json 的 strata 和 by_id 须一致，10 批各含候选和非候选两层，每层 30 张。check.json 按匿名 ID 提供 cache_verified、hit 和唯一 sha。通过 sha 关联 ro-evidence.json 的 items 值中的 image_sha256。候选必须命中，非候选必须缺席。使用全部预测框，包括仿真不可用框。
- 工具仅适配交接中的这次 RO 快照，固定检查扫描 24,715 帧、有效总体 20,942 帧、8,187 张有效候选、19,456 框及 0.89 阈值等。换任务时要重新审核总体和设计。输入不一致时以非零码退出。工具不读取原图，依赖可信的冻结导出与私有清单，无法验证冻结来源、同层摘要互换或等量替换。应独立保全并核验四份文件的摘要。

## 结果解释

标准输出为汇总 JSON。预测按分数降序，优先匹配 IoU ≥ 0.5 的最高重叠未占用真框。与任何真框均未达阈值且中心落入忽略区（含边界）的预测免计，否则未匹配预测计 FP。重复预测不能借忽略区免计。图级至少一框匹配即 TP，未命中且有有效预测计 FP，未命中且有真框计 FN，后两项可同时发生。

image 与 box 下 tp、fp、fn 是按层乘 N/30 后求和的总体估计，可为小数。precision = TP/(TP+FP)，recall = TP/(TP+FN)，value 为 0 到 1 的比例，零分母输出 null。每次 bootstrap 在各层内有放回抽取 30 帧，保留同帧所有框，再按原权重汇总。ci95 采用最近秩 2.5% 和 97.5% 分位数，valid 为分母非零的次数，若任何一次无定义则区间为 null。至少重复 100 次。区间未做有限总体修正，也未考虑相邻帧相关、标注误差或训练泄漏，不能外推至其他日期。

合成数据测试可运行 python -B -m unittest discover -s tests -p test_ro_blind_eval.py。
