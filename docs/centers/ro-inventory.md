# RO 单任务离线库存

在仓库根目录运行。仅向命令传入已完成同步的本地快照和独立业务目录。示例中的 SYNC 和 VERSION 分别替换为同步根与版本目录名。

```text
python -B -m dashboard.ro_inventory --snapshot SYNC/snapshots/VERSION/890de4a3a0d44535826c9caf53492da4 --root SYNC
python -B -m unittest discover -s tests -p test_ro_inventory.py
```

也可调用 dashboard.ro_inventory.build_snapshot(snapshot, root)，返回值和 CLI 打印的 JSON 均为证据摘要。业务根与同步根相同时预览可直接读取 thumbs。分开输出仅生成两个 JSON，不复制图片。工具信任同步阶段的源图核验，重新计算缩略图 SHA256，不打开行内源路径，不读写 SQLite。

仅接受契约指定的根、0916- 加 ASCII 数字、vin_device_2M、前视相机、单层序列目录和带帧号与毫秒时间的 jpg 文件。时间按 Unix 毫秒转 UTC。兼容生成脚本的空 target 配单项 labels。状态可为运行中，统计原样保留上游进度。available 和 excluded 按 rows 逐行核算，同一路径不同摘要全部排除，相同摘要保留首个合格行。未出现在 rows 的仿真结果不会新增候选。

仿真按唯一 stem、路径和摘要关联，模型、任务、国家、尺寸、坐标和置信度须一致。图片级 usable 可为正整数计数或 true，框级须为布尔值。缺失或冲突时保留合格图片，全部框标记不可用。target_id 绑定模型、阈值和整条证据。所有库存均为 pending，仍需人工复核。

仅限单写者离线切换。拒绝 demo、来源冲突或缺一份输出的旧目录。两个文件先暂存再分别原子替换，库存替换失败时恢复证据。两次替换之间断电或强制退出可能留下不一致版本，需从同一快照在新目录重建并核对后再启用。
