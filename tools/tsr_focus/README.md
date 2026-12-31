# 海外标牌离线候选 v1.3.0-rc.1
冻结基线为 RC10M B2 + QC3 生产策略的 RC16 Lite v3 分类器。实验单独运行，未修改生产策略、标签或任务。模型放在服务器本地 /data/avsynth/experiments/tsr-focus-1231，不提交原图、私有清单或权重。复算时复制到新的本地实验目录，避免覆盖冻结的结果。

## 复算
- detect.py 和 idle.py 生成候选，使用 960 输入和 0.22 探索阈值。实际冻结结果以服务器 crop 下的 JSON 和哈希为准。共享目录仍可能发生移动。不要依据文件夹直接赋予框级标签。
- extra.py、blind.py、guard.py 按顺序使用本地 Panoramax 比利时、德国和荷兰标志裁图包。按对应数据集 README 记录的 CC BY-SA 4.0 约定使用，样本溯源在本地 ext.json、blind.json 和 guard.json 中。variants.py 只用于截图诊断。
- score.py 使用已安装的 RC16 Lite，抽取 768 维向量。首次只处理原始候选、extra 和用户裁图，运行 panel.py 固定 data.npz 和人工目视复核的 sel 系列顺序。后续附加面板单独评分，禁止更改 sel 索引。复算使用冻结清单，勿重新枚举动态采集目录后套用人工序号。
- train3.py 拟合基础分类与对照头，final.py 拟合三角牌辅助头。确认模型和 summary.json 摘要匹配。focus.py 是推理规则，multi.py 是离线原图回放，control.py 是对照目录回放。以上脚本均在实验目录内运行，使用工作区中的本地缓存、只读挂载和离线模型，GPU 运行前检查生产任务。
- 模型输出 Other 代表转复核，落石未单独列为第 36 类。历史模型预训练是否见过外部同源数据不可完全排除。报告中的原图回放不含生产检测前置筛选，不能外推线上召回率。
