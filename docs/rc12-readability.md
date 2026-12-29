# 最大限速数字可读性复核

2026-12-29。仅为[冻结索引](rc12-sign-data.md)中 max_speed 追加独立的可读性代理记录。目标是检查拒读行为，不能代替 Hard_recog 的人工标注或识别准确率。两份原始逐框索引均未改变。

|数据|全部 max_speed 框|clear|unreadable_proxy|unknown|
|---|---:|---:|---:|---:|
|val|2,270|1,406|771|93|
|train|20,097|15,423|3,803|871|

## 判定

- XML 需明确为 LIMIT、SPEED、MAXSPEED、LimitTypeOverseas=no。仅对原图中非虚拟 POS 的同框对象判读。重复匹配和类型歧义留作 unknown。
- clear 要求 definition=obvious、isCovered=Level0，且原 XML 有明确的正整数读数，与冻结索引相符。
- unreadable_proxy 要求 definition=fuzzy，索引无读数，且 XML 的 fValue 缺省、空串或零。未找到足够依据将某个遮挡编号单独当成严重遮挡，不据此强制拒读。
- unknown 不参与两组比较。验证集有 85 个证据不足、7 个类别属性存疑、1 个模糊但仍带数值。训练集三项分别为 755、57、59。只可用训练组选择阈值。验证时分别报告模糊无值组的拒读比例和清晰组被拒比例，列明各自分母。

## 文件和复核

在训练机原 sign-data 本地隔离目录执行 python -B rc12_readability.py。依赖同目录的 rc12_sign_data.py、summary.json 和冻结逐框索引。核验账本、索引、XML 摘要与原切分后优先生成 val。两份文件逐行按 sha 与未取整 box 回读匹配，每个 max_speed 框恰有一条，verified_truth 均为 false。保留字段 code、readability、reason、definition、isCovered，仅 clear 填写 number。

|文件|SHA256|
|---|---|
|val_readability.jsonl|9033c8d79f8f8b7398620c38f0b31f2b0b02e85e80c23c95127e668efbf037ad|
|train_readability.jsonl|3706ae5bd0a5785415913462ad2461be445c714f4f34c214fcc8c5fd038bd502|

[生成程序](../tools/rc12_readability.py)的离线测试命令为 python -B -m unittest discover -s tests -p test_rc12_readability.py。
