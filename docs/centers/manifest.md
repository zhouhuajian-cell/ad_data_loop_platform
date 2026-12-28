# 一期独立图片清单

在仓库根目录使用 Python 3.9+ 标准库运行。命令仅处理内存模拟记录。

```powershell
python -B -m dashboard.center_manifest
python -B -m unittest discover -s tests -p test_center_manifest.py -v
```

示例需求为罗马尼亚正面标牌 10000 张，实采至少 80%，合成最多 20%。输出如下。

```json
{"real": 7600, "synthetic": 900, "gap": 1500, "real_needed": 400, "synthetic_remaining": 1100}
```

## 输入与追溯

以模块末尾的示例为模板。每次调用 `freeze(line, candidates, previous=None)` 提供一条 Requirement 和完整 Candidate 当前快照。空输入返回全额缺口，不扫描目录。需求版本、负责人、验收方法等必填文字不能为空，比例为 0 到 100 的整数，数量为正整数。字段类型或必填身份不合法时抛出 ValueError。

- 来源系统提供稳定 source_id 和来源内唯一 asset_key，跨日同名文件需分配不同键。二者生成 asset_id。原文件小写 SHA-256 参与 version_id。移动 path 不改变资产身份，冻结记录保留当时路径、相机和采集时间，路径变化会改变快照 ID。
- frame_id 绑定版本、相机、非负帧号和图片内容摘要。单图用帧号 0。视频需按统一提帧算法计算 image_sha256。object_id 再绑定来源 task_id 和帧内 target_id。调用方负责校验摘要、可读性、来源及复核真实性。本模块不打开文件。
- 每个目标传入当前 review_id 和 decision。只接纳 approved，同一对象存在 withdrawn 或 rejected 时阻止旧批准记录回流。撤回目标不影响其他独立通过的目标。显式传入撤回记录和上版 previous 时，withdrawn_ids 提示上版入选对象中需修订的 ID。仅省略记录无法推断撤回。
- Manifest 为只读快照。manifest_id 由带版本前缀的规范 JSON 摘要生成，包含需求、候选记录、排除原因、配额和上版引用。输入顺序无关，记录重复次数会影响审计内容，配额不重复计算。相同快照再次以上版调用返回原对象。调用方可用 dataclasses.asdict 导出快照，另存 manifest_id。无持久化或生产接口。

## 计数与排除

included 每张保留一个代表目标，excluded 为原记录与首个排除原因的配对。缺路径、不可读、摘要无效、来源类型无效、国家或目标或场景不符、未批准均排除。同一来源资产同时出现多个文件摘要时以 version_conflict 阻断选取，需明确当前版本后重算。

先实采 real 后合成 synthetic，各自按 Candidate 字段顺序稳定排序。同帧多框记 duplicate_frame，跨来源同图记 duplicate_image。总量满额记 quota_full。合成上限取需求量乘以合成比例上限与实采最低比例补数中的较小值，向下取整，超出记 synthetic_limit。禁止合成设 max_synthetic_pct 为 0。synthetic_remaining 受剩余缺口限制，缺口扣除它即最低实采补量。

范围限单行独立图片，未实现跨行互斥、近似图分组、框数或里程换算。不同版本的库存须分批计算。
