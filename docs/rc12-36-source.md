# 海外标牌 36 项来源核查

2026-12-29。找到两份一致的工程枚举，合计 **34 个业务类、Other、Hard_recog**。[完整对照表](../configs/tsr/rc12_36.json)逐项记录原始编号 source_id、[历史统一词表](../configs/tsr/taxonomy_35.json)编号 model_id、英文码 code、中文名 cn_name 与类别类型 type。数组顺序不表示编号。未找到原始《海外标识牌需求明细》，尚不能确认用户原表与工程枚举完全相同，或把两种兜底计为成功识别的业务含义。

## 可核验证据

- 本地桌面项目和 ADLoop 的 Git 历史中，ee493df 引入 taxonomy_35.json 和按国训练映射，注明源自《海外标识牌需求明细》。本地与服务器配置按 LF 换行核对，内容一致。检索范围内未见原始工作簿。旧 taxonomy_34.json 不作为补类依据。
- 在只读隔离下静态解析完成标注库 05_tlts/TLTS_overseas/tool 下 step1_parse_xml_crop_ts.py 与 simulation_pre-label.py 的 class_name 字典，第 16 至 93 行各 40 项。第 88 行注明 for check，排除 58 至 61 四个 0_check_* 检查项后，两份均剩相同的 36 对编号和代码，包含历史 35 项全部英文码。未执行共享脚本。
- 同目录 tool_python/分类台/classify_server.py 第 44 行起默认列表有 34 个中文名，与旧词表排除 Other 后相同。分类台账 202611、202612 的类别列分别仅命中 31、26 个词表名称，台账不能替代完整枚举。
- 源编号 0 是 Other，包含不在目标集中的类别及部分不清晰非数字牌。源编号 8 是 Hard_recog，中文取自两份脚本第 41 行注释，表示遮挡严重或者模糊的数字牌。它没有旧词表 model_id。旧词表编号 8 对应源编号 29 解除高速限速。不能把两个编号空间混用。
- 两份脚本处理模糊或遮挡的速度牌时分别在第 253 至 259 行及 263 至 269 行分流到四个检查项。第 260 和 270 行的旧编号 8 赋值均已注释。仅凭枚举无法证明有该类训练样本或模型输出。[按国头历史说明](tsr_country_rc1.md)中的模型也只覆盖各自子集。

## 使用与复算

业务类按 code 关联。按国模型需先用各自类别列表将局部索引转成 code。Other、Hard_recog 分列报告，无法判断的模型输出另记 unknown。不能把未知读数自动标为 Hard_recog，也不能把所有人行横道图形映射成 Warning_SideWalk。源编号 40 的 XML 语义为 WARNING_SIDEWALK，蓝底过街图形仍需核对标注规则。

对照表保留两份脚本摘要。复核时只读提取字典常量，排除四个检查编号，将剩余的 [source_id, code] 按编号递增排序，紧凑 JSON 编码为 UTF-8 后取 SHA256。两份均为 3149786ccf7f38bb8fd854860015c16d27fb77f9acd8791c75de4b178d58dac5。运行 python -B -m unittest discover -s tests -p test_rc12_taxonomy.py 可在离线环境核验该摘要、词表及两种兜底的区别。
