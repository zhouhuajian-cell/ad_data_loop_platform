# RO P2 原标覆盖复核

在仓库根目录运行以下命令。$dir 指向交付目录下以清单 SHA-256 命名的子目录，Windows 长路径可用带 \\?\ 前缀的绝对路径。

~~~powershell
python -B tools/tsr_p2_coverage.py $dir
python -B -m unittest discover -s tests -p test_tsr_p2_coverage.py
~~~

## P1 只读实测

固定 manifest.json 摘要 82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70。核对 1060 份 JSON 摘要、帧号及唯一性，仅统计汇总，未读图或 XML。原因代码按帧计，可重叠。

- 1060 帧均缺原真值，covered 为 0。原检测 3015 框全部待解，包括 1060 个替换源框。
- 731 帧有 1955 个未替换框，其中 669 帧有 1675 个不可仿真框。余下 329 帧只有替换目标，也需独立标全。
- 107 帧替换后框与待解邻框相交，建议优先核图确认遮挡、重复检测或漏标。框相交不能证明实际像素被遮挡。以上数字不能估算真实漏标率。

## 纯函数约定

assess(record, originals=None, decisions=None) 接收交付 JSON 内层 record。originals 为 P1 returns 的 objects 列表，每项有非空 category 和 bbox。所有框沿用整数像素边界 [左, 上, 右, 下]，宽高为正，允许右下端点等于图宽高，越界不裁切。

remaining_targets 等于 frame.targets 数减去有效替换数。替换须以唯一 target_id 对应原候选且 source_bbox 等于 box，合成框须与源框相交。unresolved 统计所有仍无唯一解释的候选，含缺精确原标的替换源。issues 去重排序。缺失或空列表优先返回 missing_truth，其他有问题的返回 review，无问题才返回 covered。

所有候选包括 usable=false 均参与。先锁定双方唯一的完全相同框。重复框、重复 ID 均需复核。替换源不得近似认领。其余近似框不按最高 IoU 自动分配。独立复核后可传 decisions 列表，每项含 target_id、非空 review_id 和 action。

- match 需另给 bbox，精确指向仍可用且与候选相交的一条原标。多候选争用同一原标全部退回。
- false_positive 不带 bbox，仅用于独立确认的误报。真漏标应先补全原标，存疑或重复检测不能直接忽略。
- 每个候选最多一条处置。调用方须先验证同帧绑定、处置来源与人员独立性，函数只检查结构和几何关系。

未被检测到的其他原标允许保留。合成框与保留原标、未解邻框或其他合成框有正面积交集均提示复核，贴边不算。covered 仅代表所给候选均有解释，无法发现检测和原标同时遗漏的目标，也不验证类别语义、形状或图像真实性。必须保留 P1 原审批与训练限制，严禁据此签发训练资格。
