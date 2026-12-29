# TSR P1 国家离线校准

从仓库根运行 `python -B tools/tsr_p1_country.py input.json`，或以 `-` 读取标准输入。输入为单个 UTF-8 JSON 对象，标准输出为 JSON。格式错误退出 2，调用方必须拒绝结果。Python 接口为 `from tools.tsr_p1_country import evaluate`，调用 `evaluate(data)` 返回字典，字段错误抛 ValueError 或 KeyError。程序无生产连接、写入或发布操作。

合成抽样示例

```json
{
  "country":"RO","version":"v1","existing":false,"withdrawn":[],
  "seed":"trial","per_stratum":5,
  "rows":[
    {"country":"RO","version":"v1","id":"s1","group":"trip1","digest":"synthetic1",
     "split":"pool","stratum":"night/rain","score":0.93,"quality":0.8}
  ]
}
```

- country 为两位大写 ASCII 字母，不验证国家注册表。existing 表示是否已有配置。version 是区分大小写的不可复用实验版本，绑定国家、模型、质量算法、数据、划分和规则。withdrawn 必填，传入本国完整撤回版本字符串数组。命中立即返回 withdrawn，不再生成建议或样本。调用方须持久化清单、作废历史报告并在使用前重新核对。工具无法发现清单遗漏或回滚。
- 每行与顶层国家、版本一致。id、内容摘要 digest、相关来源组 group 分别全局唯一，忽略大小写。先按行程或关联轨迹分组，每组只取一个代表。重复或跨集污染整批拒绝。摘要、关联关系及人工独立性由上游核验，本工具只检查声明。
- score 是目标置信度，quality 是独立提供的质量分，均为越高越好的 [0,1] 数值。stratum 是预设场景。按 split、场景、分数四等分区间（左闭，末段含 1）、质量是否达到 0.75、是否未标分层。每层按 seed 与 id 的 SHA-256 排序取前 per_stratum 项，默认 default 和 5。samples 给出层容量和待复查 ID。
- pool 只供未标抽样。预先冻结 dev 开发、accept 验收和 audit 独立抽检，分别提交互斥样本。缺失或 null 的 label 仅参与抽样。已标行增加 `"label":true,"source":"human","independent":true,"reviewer":"r1"`，负例用 false。审核员须独立于预测和调参流程。抽检指标使用提供的全部 audit 人工真值，samples 仅为抽样计划。应独立取得代表性评估样本，分层等额抽样可能改变类别比例，指标未经总体加权。
- 各集至少各 20 正、20 负。开发集搜索 score 下限 0.05 至 1 步长 0.05，quality 下限 0 至 1 步长 0.25，同时达到才判正。最大化召回率、特异度和精确率三者 Wilson 双侧 95% 区间下界的最小值，同分优先更高评分门槛，再选更高质量门槛。分母为零下界记零。evidence 给出混淆矩阵和下界。每集三项均须达到 0.8。这些是合成试验规则，未经真实验证，区间未修正多重选择。
- 开发或验收缺证返回 insufficient_truth，抽检缺证返回 audit_pending，未达标返回对应 split 加 _failed。仅 manual_review 输出 recommendation，供人工复核。禁止根据验收或抽检结果继续调参复用留出集。所有状态下 auto_release 和 auto_update 恒为 false，新国缺证禁止放行，已有配置保持原值。失败时由管理方登记撤回并保留原配置。

验证命令为 `python -B -m unittest discover -s tests -p test_tsr_p1_country.py`。
