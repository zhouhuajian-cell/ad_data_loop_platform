# 同画面牌面替换的补充实验

2026 年 12 月 29 日，主实验得分产生前确定选择标准和对照。此分支基于 7c9c149，不修改服务器正在执行的 A 至 D。脚本仅用于独立研究，沿用相同的评估策略和原对照种子。

## 设计

主四组估计这批仿真数据相对于同尺寸实采目标的收益。为减少路段和国家差异，增加 E 与 F 两个受控回放。E 完整沿用 C 的原始顺序、坐标、批次、增强、损失和终轮检查点规则。F 对应 D。在 1,060 个仿真目标中，对 419 个重复出现的同一画面局部换回原牌外观。每轮其余 641 个仿真目标完全保持原样。比较 C 减 E 和 D 减 F，报告两者及平均差。该差值只衡量局部干预在这一训练规模下的贡献，不能按比例放大到全部 1,060 张。

筛选条件包括原图两次检测唯一对应、独立检测置信度至少 0.35、原候选框、独立框、仿真框两两 IoU 均不低于 0.75、无已知邻牌接触风险。固定样本 328 圆、55 三角、36 方。未评估的其他原牌不做负监督。原图控制沿用仿真目标坐标作为弱实验约束，无人工认可的原图框坐标。不改交付资格。补充实验不能证明所有原牌的语义或真实替换渲染质量。

源图经同等 JPEG95 编码再解码。以替换框的 JPEG 16 像素块及一圈相邻块为范围，将同一原图的对照块以无损 PNG 保存，训练前按原坐标替换，在缩放及光度变换之前执行。区域外与 C 或 D 对应的渲染图像素完全一致。相对原图等质量重编码，区域外最大通道差为 3。419 张都至少有 393 个内部像素的最大通道差达到 20。没有把复制的文件写回共享路径。

## 复现

本机 C 盘工作树 ADLoop/paired，分支 rc11-paired。私有清单由本机内的已核验证据生成。

~~~powershell
python -B tools/rc11_pair_select.py ../rc11-private/truth/final/evidence.jsonl ../rc11-private/counterfactual/subset.json
python -B -m unittest discover -s tests -p "test_rc11*.py"
~~~

服务器使用主实验目录内单独的 pair 文件夹，仅能在核实的本地磁盘建立。预备子目录 code、logs、runtime、run、patches，放入 subset.json 及本分支的 rc11_common、rc11_split_audit、rc11_schedule、rc11_train、rc11_forward、rc11_pair 和 rc11_batch 脚本。复验主实验排程摘要。动态缓存、日志和产物严格隔离。

~~~bash
cd /data/models/tsr_sign_global/runs/rc11_ro_20261229/pair
V=/opt/ad_mining/venv/bin/python
"$V" -u -B "$PWD/code/rc11_pair.py" 20261229
"$V" -u -B "$PWD/code/rc11_train.py" 20261229 E probe probe1
"$V" -u -B "$PWD/code/rc11_batch.py" 20261229 primary EF
~~~

CPU 低分辨率 384 探针包含 14 次单目标，首次有一次没有正匹配。正式跑 1,536 分辨率，若任何单目标不产生监督则立即停止该组，不将漏过的样本计为有效训练。GPU 使用原租约。主机不可用时保留断点。结果读取以权重摘要、3,273 次参数更新、1,923 次仿真、1,257 次恢复原牌的曝光量为准。

~~~powershell
python -B tools/rc11_collect.py ../rc11-private 20261229 primary EF --host $trainHost --model
~~~
