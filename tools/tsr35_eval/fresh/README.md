# TSR 新样本回放与仿真几何试验 · 2026-12-30

只在本地实验目录离线执行。固定结果在 8010 主机 /opt/ue5_releases/tsr-cn-20261230/next35/fresh35。使用 /opt/ad_mining/venv/bin/python -B，PYTHONPATH 指向 ../exact，CUDA_VISIBLE_DEVICES 为空，nice 19、ionice 3。发布系统和生产库无变更。归档图片、投影索引和模型权重未进入版本库。

## 复查步骤

在以上实验目录读取 frozen.sha256、second.sha256，先核对版本。使用独立本地副本复验，不要覆盖冻结文件。scan.py、de.py 和 auditpool.py 负责样本选择与哈希检查。第二轮用 reserve.py 及 wide.py 选取独立批次，recover.py 只取对应原图。detect.py 读取无标注的图片清单，使用 RC10M 原始多视图和标牌正面筛选模型。未对线上 GPU 服务发出推理请求。semantic.py 计算类别分数；expert.py、specialist.py、weakcheck.py 和 policy.py 生成并评估弱类策略。validate_panel.py、summarize35.py 输出逐类报告。oracle.py 测给定框分类。fewshot.py 用第一轮样本做追加训练。final_weak.py 和 second_eval.py 分别跑独立给定框和整图。小目标按标注短边小于 24 像素定义。分尺寸时精确率按预测框尺寸，召回率按标注尺寸。IoU 0.5 一对一匹配。固定检测器 CPU 回放未复现生产所有附加流程。

## 数据资格

- 第一轮 340 张按图像文件 SHA-256 与 157347 条历史索引比对，另查 6652 条区域实验摘要，未发现相同图片。与历史选用分组及开发图像无精确重复。不能排除同一路段、相似模板或未登记过的训练使用。
- done_data_new 中 316 张来自 ocr_overseas_label_done（66 张印尼实采预标注，250 张意法瑞墨仿真预标注），24 张来自“仿真无用”德国批次，只补管制区起终点诊断。8 个越界框不参与评分。不能把这些参考标签等同正式人工验收。
- to_label_new 中比利时、荷兰、西班牙 149 个裁图用于第一轮开发。第二轮追加第一轮样本，独立验证使用瑞士、芬兰和英国仿真预标注 128 张，未与前两组混用。整体 248 框正确数 137→156，芬兰 62→81，英国 18→18，瑞士 57→57。第一轮 340 张不能再作为第二轮盲测。

## 仿真框与交付

geometry.py 和 boxcheck.py 从 2252 对历史框学习偏移。新样本 713 对匹配框平均 IoU 0.9362→0.9205，故不采用统一缩放。simcheck.py 调用平台渲染器，246 个初筛对象中得到 183 个同形状可回放结果。anchor.py 对有唯一参考 XML 的框按原图坐标拟合贴图，三角牌保存三点。XML 和 JPEG 回读校验，保留原始标注，禁止用于直接发布。候选的原始贴图 alpha 掩膜框与参考框平均 IoU 0.9717，原渲染器输出框为 0.8308；两者测量对象不同，不能当独立检测精度提升。回读顶点误差最多 0.0049 像素。几何条件为顶点误差不超过 0.01 像素、掩膜框 IoU 至少 0.90、边界误差不超过 2 像素且有至少 20 个明显变化像素。qa_geometry.py 和 tone.py 在 JPEG 解码后按原有质检阈值检查，曝光匹配只保留通过的候选。基础质检和几何均通过 67→104，79 个未通过。只覆盖四种素材和两种形状，未跑完正式准入；所有输出 training_eligible=False。缺源 XML、邻框冲突、最终图像与标注不一致、语义复核未过都不能直接交付。

[新样本对比](../../../docs/research/tsr35-fresh.html) · [逐类 CSV](../../../docs/research/tsr35-fresh.csv) · [仿真质检明细](../../../docs/research/tsr35-box-review.csv)
