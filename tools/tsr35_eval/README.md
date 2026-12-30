# 35 类标牌离线补检与纠错

运行目录在 8010 主机本地 /opt/ue5_releases/tsr-cn-20261230/next35/exact。仅运行离线回放，不连接生产队列。原始图、标注、特征、权重和源文件索引均留在服务器本地。候选的输入为冻结的 M 框、补充检测器候选、RC16 语义分数和 224 像素视觉特征。训练使用 transfer 1,200 图拟合逻辑回归，图库取 15,669 个原始训练样本。推理不取国家、真值或文件名作判别特征。

## 运行

在独立的服务器本地实验目录放入本目录脚本，使用服务器归档的 semantic-guard.npz、model.npz、unseen.npz、selected.json 和已验证的运行环境。只读可信的本地缓存。不要从外部加载 pickle。固定工作目录为该实验目录。cache32.py 用于从归档重建去重样本的 CPU 特征和分层清单，仅在缺失时执行。export.py 读取上两级的 metrics.csv 中文映射。

```sh
export CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=2 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
py=/opt/ad_mining/venv/bin/python
sha256sum -c candidate.sha256
nice -n 19 ionice -c3 "$py" proposals.py transfer cal hold auxiliary extended unseen stratified site
nice -n 19 ionice -c3 "$py" final.py cross unseen extended stratified cal site
"$py" export.py
```

fit.py 作为脚本会重新拟合权重，勿在固定候选目录覆盖已有权重。guard_eval.py、checked.py 和 retrieval.py 的实验分支是对照试验，正式离线候选以 candidate.py 和 final.py 为准。所有数据集分开评分，分层组属于历史集。

## 选择与验证

按 IoU 0.5 一对一匹配。每个补框要求与原框和其他已选框重叠小于 0.4，排序分至少 0.8，7 个相似训练样本中至少 5 个同类且加权票份额至少 70%。原框只有原判为其他、出现一致的明确类别建议、7 票全同且相似度和校准分达标时才尝试改类。其余分歧输出复核建议。对疑似限高、限重、落石等额外检查类外图案。不移动原框，不能用于覆盖人工结论。

开发与诊断过程中比较过多版阈值和特征，含多次查看跨国和去重组。最终回放不是一次完全盲测。需另采新的车辆、日期或路线做验收。只有历史库覆盖全部 35 类，历史库缺少完整辅助候选池，不能单独验证全类补框增益。

[对比报告](../../docs/research/tsr35-eval.html) · [逐类明细](../../docs/research/tsr35-eval.csv)
