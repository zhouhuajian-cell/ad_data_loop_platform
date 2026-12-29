# TSR P0 看板报告

在仓库根目录调用标准库模块。在线接口可将返回字典序列化为 /api/summary 的响应，离线文件通过 file: 打开。

```python
from tools.tsr_p0_report import summarize, write_html

report = summarize(info, results, stats, delivery=delivery, samples=samples)
write_html(report, "dashboard/static/tsr-p0/index.html", "output/report.html")
```

- 每次传入同一任务的完整终态列表。同帧相同记录去重，冲突记录报错。终态状态决定通过和失败，原因只统计最终失败。尝试次数逐次累计，渲染按帧去重，恢复要求首次未通过且最终通过。异常取末次 route，无末次路由时读取帧级 route。
- stats 只提供 pending 与 running。done 由终态通过加失败得到，避免重复累计调度器的 done 和 failed。建议在同一快照内读取，核对 queued + running + done = candidates。报告保留不同步的在途数字，便于排查。
- 从 1 开始按 candidates 和 batch_size 展开计划批次，末批取余量。缺批号的失败帧单列“未归批”，总量留空，已计入候选总量，无法还原所属计划批次。
- delivery.readback 仅接受布尔真，此时 delivered 取 count，否则为零。训练资格独立读取。未设 target 时不显示缺口。
- 使用可信的看板模板，首个 `<script>` 前插入转义后的 JSON 解析语句。输出文件原子替换。离线样本用 base64 图片 data URL，报告包含传入的交付和样本字段，调用者应先筛除敏感信息。

运行 `python -m unittest discover -s tests -p test_tsr_p0_report.py` 验证合成数据。
