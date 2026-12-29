# RC12 罗马尼亚专项预标交付

此入口打包已有的 30 组原图与合成图，使用同一批次的新检测回放及语义复核。结果限于单个替换目标。即使同义预标合格，整帧其他区域仍为未知，不可直接当作负例。训练、正式真值、道路语义、多相机与融合资格均保持关闭。工具不训练、不上传、不联网。

## 离线使用

在独立工作树中通过本机 Windows Python 与 Pillow 运行。首次必须指定 `rc11-private/rc12` 内全新的输出目录，父目录需已存在。下例第二次调用只读复验，须保留原始输入与两份回放结果。

```powershell
$base = Join-Path $HOME ADLoop
$private = Join-Path $base rc11-private/rc12
python -B tools/rc12_delivery.py $base "$private/detection.json" "$private/semantics.json" "$private/ro-prelabel-01"
python -B tools/rc12_delivery.py $base "$private/detection.json" "$private/semantics.json" "$private/ro-prelabel-01" --verify
```

固定检查专项 ZIP、P2 原图索引和 evidence.jsonl 的 SHA256。逐项对照专项包展开文件、内层清单、JSON 和 XML，检查 P2 图像原始字节、尺寸、相机、时间、源路径摘要、目标编号、原框和合成框。29 个返工目标和 1 个沿用目标均按 evidence.alternate 核验。原 P1 的渲染摘要仅用于确认历史版本。所有图像均从本机读取，不访问原记录中的网络路径。

两份输入各含 `rows` 数组，依据 `frame_id` 和 `render_sha256` 精确关联。只取这 30 行，额外的顶层对照样本不纳入产量。

- 检测行须含 `model`、`source_sha256`、`target_id` 和 source、render 两组 `_box`、`_matched`、`_score`、`_iou`。检测框为原分辨率 xyxy，分别对 source_bbox 和 bbox 重算 IoU，允许回放小数误差 0.002。无框时 matched 必须为 false，框为 null，分数和 IoU 为 0 或 null。模型分数阈值沿用回放 matched，不作二次调参。
- 语义行须含 `original`、`rendered`、`decision`、`reason`。两侧均须有 kind、value、unit 和 confidence。数字牌按素材类别交叉确认读数，过街牌按原包两款素材确认功能。语义为 AI 复核，单位未知时不推断法定限速。出现矛盾时不会提升资格。

## 分流与回读

|目录|分流规则|用途|
|---|---|---|
|qualified|原包 QC 通过，双侧均匹配且实算 IoU ≥ 0.5，原牌和合成牌功能及读数一致|同义专项预标|
|pending|其余闸门通过，语义不确定或改值|仅研究或待复核，改值不按同值计入|
|rejected|任一侧未匹配、原包 QC 失败或语义冲突|仅保留审计证据|

每张对应 `source.jpg`、`render.jpg` 和单目标 `annotation.json`。整包 `delivery.zip` 含三类审计资料，不能整体导入训练。`details.jsonl` 保留每帧原始回放、实际分流和原因，`exclusions.jsonl` 包含所有待核或拒绝项，`manifest.json` 记录输入及成员摘要、分组计数和权限。三份文件在 ZIP 内外均有副本。回读成功后才写入 `receipt.json`，其中含 ZIP 与清单摘要。复验会重新读取源证据和回放并逐字节比对所有成员。缺行、重复、串帧、摘要异常、IoU 证据不符或权限提升均中止整批，不生成成功回执。
