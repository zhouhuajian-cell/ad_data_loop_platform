# RC1 原图预测框分类回放

2026-12-29，在训练机本地磁盘上回放旧 RC1 的实际检测框。冻结路线为 CN 使用 V2，其余使用 V1。只重新计算图像特征和国家分类头，不重新检测。工程表为 `configs/tsr/rc12_36.json`，来自 rc12-hard 的 3a7b51e。按 code 对应旧网络输出，工程 source_id 与 model_id 不可互换。34 个目标类别加 Other 由旧模型体系表示，各国头覆盖不同。第 36 项 Hard_recog 没有分类输出和独立验收标注，始终标为未验证。RO 没有分类头。SK 只有单批历史样本。两国均不参与本次前向。

## 原图与模型

- AT、CN、CZ、DE 为历史外部样本。BR、ID、RU、TH 为旧流程开发验证留出。共 384 张，每国 48 张，非独立盲测。参见 [逐类历史回放](rc12-semantic-score.md)。
- 对已核验的原图 JPG 按实际检测框四周扩展长边 14% 后裁剪。检测分至少 0.35，沿用旧候选及其顺序。模型输入不使用类别、素材、XML 或历史细类预测。真值来自冻结公司 XML、非虚拟 POS 对象，短边至少 8 像素。按检测分降序、IoU 至少 0.5 做类别无关一对一匹配。
- 特征路径、所有模型文件摘要、国家分类头摘要及标签均对照冻结发布清单。仅本地加载 SigLIP 视觉编码器与 DINOv2。分别归一化 SigLIP 池化特征、DINOv2 的 CLS 与 patch 均值拼接特征，按 0.75 与 0.66 缩放，拼接归一后送入本国 1,920 维分类头。沿用原权重、温度和融合公式，未调参。只读原图，未访问记录中的原始网络路径。
- 预测类别取最大概率，无另加分类阈值。没有输出的类别填 null。按 code 对齐后保留每一项分数，不能把空值解释为零概率或把 Other 当作 Hard_recog。最大限速类别不能给出数值或单位。

## 实跑

每国按帧 SHA 排序，取前 8 个非空帧中检测分最高的候选，单框 CPU 运行 197 秒。64 框与历史首选类别一致 64 框，其中 62 框匹配 XML，含 Other 的分类正确 48 框。该便利样本只验证管线。

全量任务另行读取全部 979 个候选，先处理 859 个匹配框，再处理 120 个未匹配预测。另记 662 个未匹配原标，其中包含 Other。全部匹配与未匹配均进入端到端计数。不将小批样本重复累加。

## 全量实测与逐项复验

2026-12-29 22:25 完成。先绑定 CPU 0–3，因与其他任务竞争，随后仅把本进程改绑到 8、10、12、14 四个物理核上的逻辑 CPU。批量为 2，耗时 2,051.9 秒。384 帧中 351 帧有候选。33 帧无候选，仍保留其 XML 原标计入漏检。979 个框首选类别均与归档一致，各国混淆矩阵相同。该一致性表明 CPU 分类回放能复现旧结果，无法证明旧预测正确。

|国家|实跑框|首选类别变化|匹配框分类正确/匹配框（含 Other）|
|---|---:|---:|---:|
|AT|82|0|57/69|
|BR|149|0|125/136|
|CN|111|0|29/88|
|CZ|94|0|51/83|
|DE|91|0|60/78|
|ID|141|0|107/134|
|RU|211|0|165/187|
|TH|100|0|78/84|
|合计|979|0|672/859|

- 匹配框 Top-1 含 Other 为 78.23%。未匹配的 662 个原标中 143 个属于目标类，519 个属于 Other。端到端 34 目标类 TP 308、FP 204、FN 221，P 60.16%、R 58.22%。其中 143 个目标未匹配，另 78 个目标虽匹配但分类错误。逐类结果与 [历史复算](rc12-semantic-score.md) 中的八国汇总相同。
- 复核脚本在服务器归档为 rc12_head_infer_verified.py。逐行核验框、顺序、原路径、XML 匹配、国家可用输出、概率和及首选类别，复算混淆，检查 engineering.json 的八国与合计各 36 项。Hard_recog 的分类概率与指标均为空，状态 unverified。没有重新标注严重遮挡牌。旧版 XML 映射仍可能将其并入其他类别。

|服务器 E 下的证据文件|SHA-256|
|---|---|
|full.jsonl|c5bf36145b37814f80441a3a75cb869abfdff4aac3656d297929258dbf11aae8|
|missed.json|05cd37637858ef2d39df885c1ab9984343241949d9151ca997c50a0db8e0ca23|
|full-summary.json|bb320eaa5b195b1de2985f80b816be12e7f7c8e87db17896ddff788452a91537|
|engineering.json|4ec37869b7fdf22fd95517f86c14c07b2b73fa0c951a3eefbbde31b999c07027|

## 复现与检查

服务器 E 为 `/data/models/tsr_sign_global/runs/rc12_small_20261229/neg/heads`。先核实 realpath 及 findmnt 指向服务器本机 ext4，原始归档、特征路径也须位于本机。仅在该目录保存脚本、工程表、缓存与结果。该目录已有实跑产物，不覆盖。首次运行需在空目录备好 rc12_head_infer.py、rc12_semantic_score.py 及按固定 SHA-256 校验的 rc12_36.json。以下示例只用于已核实的位置，在同一环境中将 --full 改为 --verify 可作最终复核。省去选项是单框小批流程。

```sh
E=/data/models/tsr_sign_global/runs/rc12_small_20261229/neg/heads
test "$(realpath "$E")" = "$E" && test "$(findmnt -T "$E" -no FSTYPE)" = ext4 &&
taskset -c 0-3 bwrap --ro-bind / / --proc /proc --dev /dev --bind "$E" "$E" --chdir "$E" --unshare-net \
  --setenv CUDA_VISIBLE_DEVICES none --setenv HF_HUB_OFFLINE 1 --setenv HF_HOME "$E" \
  --setenv HOME "$E" --setenv XDG_CACHE_HOME "$E" --setenv TMPDIR "$E" \
  --setenv OMP_NUM_THREADS 4 --setenv MKL_NUM_THREADS 4 --setenv OPENBLAS_NUM_THREADS 1 \
  --setenv TOKENIZERS_PARALLELISM false /opt/ad_mining/venv/bin/python -B -u rc12_head_infer.py --full
```

- 小批 predictions.jsonl 与 summary.json。全量 full.jsonl 每行以 country、frame_id 即原图 SHA、index 即原始候选序号为键，含 path、像素 box、检测 score、gt_code、gt_box、matched_iou、fine_code、fine_score、scores 及 archive_code。匹配不到的真值字段为空。missed.json 逐项保存漏检。原路径只供内部关联。
- full-summary.json 同列新旧混淆与版号。--verify 逐张回读 XML、匹配关系和完整输出，检查 36 项映射、空值、概率归一化、首选类别及矩阵，生成 engineering.json。按国家和八国混合汇总，包含无头、无样本、未验证状态，以及全部首选类别变化记录。结果文件均独占创建。
- 服务器全量脚本归档为 full_run.py，SHA-256 为 2e937ebffc949a3b125463a3bea0a47263c66a10d206390dc6a0fecee50177bf。工作树版本增加包导入支持及 --verify。前向没有通过业务服务，未使用 GPU。
