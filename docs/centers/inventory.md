# 五中心独立图片库存

在仓库根目录运行以下 PowerShell 命令。每次创建新的隔离目录，只用虚构数据。

```powershell
$base = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
python -B -m dashboard.center_inventory demo --root "$base/demo"
$task = New-Item -ItemType Directory -Path "$base/task-123"
@{target='交通标牌'} | ConvertTo-Json | Set-Content "$task/config.json" -Encoding UTF8
ConvertTo-Json -InputObject @(@{path='missing/sign.jpg'; sha256=('a' * 64)}) | Set-Content "$task/rows.json" -Encoding UTF8
python -B -m dashboard.center_inventory import-frame-screen --snapshot "$task" --root "$base/import" --source-id camera-1 --origin real --country RO --scene 前视 --camera front --captured-at 2026-01-01T00:00:00Z
Get-Content "$base/import/inventory.json" -Encoding UTF8
python -B -m unittest discover -s tests -p 'test_center*.py'
```

## 文件和隔离

- load_inventory(root) 只读取 inventory.json，缺文件返回空列表。UTF-8 可带 BOM。数组元素严格包含 Candidate 全字段及 id、name、eligible。字符串非空，ID 只用 ASCII 字母、数字、下划线和连字符且全局唯一，摘要为 64 位小写十六进制，frame 为非负整数， readable、eligible 均须为 JSON 布尔值。origin 取 real 或 synthetic，decision 取 pending、approved、rejected 或 withdrawn。approved 要求可读且合格。重复键、非法行和非法 JSON 整批抛 ValueError，其他 I/O 异常向上传递。
- 两种初始化均先验证全批，再独占创建文件。已有 inventory.json 或 demo.marker 时拒绝，不能追加或覆盖。写盘中断时可能留下不完整文件，请另选空目录重试。仅 demo 写入 demo.marker，九条记录都是虚构的，real 表示模拟实采类别。路径仅供追溯。
- 只传可信本地隔离目录和已复制的单个任务目录，保留原任务 ID 作为目录名。不要使用网络盘或链接。程序只读取指定目录下的 config.json 和 rows.json，不枚举任务，不访问原图、配置中的目录、审核文件或数据库。

## 快照映射

rows.json 必须是非空数组，每行需要 path 和 sha256，只支持 jpg、jpeg、png、webp、bmp 独立图片。摘要同时用于图片和资产，不重新计算。来源 source_id、国家 country、来源类型 origin、场景 scene、相机 camera、采集时间 captured_at、目标 target 可由行、配置或命令行提供。任一缺失、显式空值或多处不一致都拒绝全批。只对同质批次使用统一参数，不推测采集时间或来源。

task_id 取目录名，已有 task_id 必须一致。每行 asset_key 默认原路径，target_id 默认目标文本，frame 默认 0。ID 由任务、来源、资产键和目标 ID 的 JSON 数组计算 SHA-256，内容变化可由摘要区分。重复 ID、同来源同资产不同摘要、显式图片或资产摘要与 sha256 不一致均拒绝全批。不同资产的同内容记录保留，冻结时按图片摘要去重。

导入只登记检测候选，忽略旧审批和训练标志。decision 和 review_id 均为 pending，eligible 和 readable 均为 false。未独立核实来源质量及可读性前无法批准或计入配额，本工具不提供放行或训练导出功能。
