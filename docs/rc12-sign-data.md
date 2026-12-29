# 海外真实标注牌面索引

2026-12-29 在训练机本地 ext4 隔离实跑。使用 rc8 的 gt02 账本原有 train 和 val，未重新分配。只做标签和文件一致性核验，未读预测或评测成绩。以下是带框语义分类输入，无法单独评估全帧检测。

|指标|训练|验证|
|---|---:|---:|
|账本图数|49,313|8,717|
|至少一个可用框的图数|49,213|8,701|
|相对父目录数|296|89|
|可用框|196,792|51,705|
|其中 Other|133,613|35,674|
|有明确速度读数的框|16,794|2,736|
|速度数字种数|19|16|
|业务类数|34|34|
|非 POS 排除|784|17|
|虚拟或未声明真实排除|33|1|
|反向、空框或越界排除|4,873|1,382|

## 数据口径

- 以 /data/models/tsr_sign_global/runs 为根。输入为 tsr-recovery-rc8-20261227/gt02/ledger.jsonl 和 v3-ro-20261226/raw 中同名 JPEG 与 XML。58,030 条原图和 XML 均按账本逐文件核验 SHA256。JPEG 读取真实头尺寸，训练组另与账本尺寸核对。验证条目无尺寸字段。
- [索引程序](../tools/rc12_sign_data.py)只保留 TrafficSign/Object 中 labelType 为 POS、isVirtualScene 为 false 的有限正面积原图内框。按 edgePts00X、edgePts00Y、edgePts01X、edgePts01Y 原始浮点坐标输出。全量复查排除 3,773 个反向或空框、2,482 个越界框。保留框的 XML 属性值未见 BACK。以 POS 作为正面标注依据，仍缺逐图人工方向复查。
- 映射严格沿用 tsr9-g8do9j6_ 发布版 train_per_country_heads.py 的 map_xml_object_to_class，与本机函数源文摘要一致。保留旧版宽泛映射，包括 LIMIT/SPEED 非 MINSPEED 且非解除时可能将 UNKNOWN 分到 max_speed。Other 是统一兜底。没有单独可靠的 Hard_recog 标签，不凭模糊标记推断该类。两组均只有[36 项表](rc12-36-source.md)中的 35 种编码。
- number 仅在普通或区域速度及解除类，XML 明示 LIMIT、SPEED、MAXSPEED 或 RELEASE，definition 为 obvious、isCovered 为 Level0 且 fValue 为 1 至 999 的整数值时填写。其他行填 null，不推断单位。训练包含 4 个数字 35，旧词表 speed_values 未列出，未擅改原读数。
- 没有按旧裁图脚本的 18 像素下限删框。248,497 个保留框中 81,275 个短边小于 18 像素，76,105 个标为 fuzzy，两组条件可重叠。按国、尺寸、清晰度和类别分层复核，不能把全部 POS 视为肉眼可辨。

## 切分和局限

原图摘要、相对路径和父目录跨集交集均为空，不保证跨目录没有同一实体。训练八国，验证七国，印尼仅训练，罗马尼亚两组均无。训练中泰国和德国合计 110,859 框，验证中两国只有 2,368 框。验证中住宅区解除与行人区解除各 5 框。Other 占两组约三分之二，报告需单列业务类及每类样本量。历史切分不能当新盲测，未额外验证标签正确性或来源审批。

## 复验入口

输出在 rc12_small_20261229/sign-data。train.jsonl 和 val.jsonl 每行含绝对路径 path、原图摘要 sha、国家 country、坐标 box、标准英文码 code、读数 number、相对父目录 group。summary.json 包含逐国逐类及排除计数。实跑后逐行复核两个文件的字段、路径、图数、分组、类别、数字和摘要。

|文件|SHA256|
|---|---|
|账本|a3dfc7cfc47bc7e64c9a0b5d9394008a32c814d912015bb817ffee581f0c19c8|
|train.jsonl|1fd66891b63eacd17c6aa8f6b33ab6908d6721eea885e8f96c64bc482afb6ea5|
|val.jsonl|907088a15764fede4af9fe9c66d80e77635e701f95b0b32c9df803134b837dc2|

运行 python -B -m unittest discover -s tests -p test_rc12_sign_data.py 可离线验证映射、筛选和跨集保护。服务器生成时先核验输入输出实际挂载，使用 bwrap 全根只读、仅输出目录可写、禁网，工作目录、临时目录和缓存均设在输出目录。使用两核上限、两个工作线程，rc12_36.json 与脚本同目录，运行 python -B rc12_sign_data.py。已完成的目录拒绝覆盖。
