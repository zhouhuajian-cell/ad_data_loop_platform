# RO 需求只读验收

在仓库根目录运行合成测试，HTTP 连接由内存模拟，无需服务或快照。

```sh
python -B -m unittest discover -s tests -p test_ro_acceptance.py
```

总控在已启动的隔离预览上将 REQUIREMENT_ID 替换为需求 ID 后运行。

```sh
python -B tools/ro_acceptance.py --base http://127.0.0.1:18763 --id REQUIREMENT_ID
```

仅直连 127.0.0.1，拒绝重定向。先 GET health 核对 sandbox=true、demo=false，再 GET 需求详情、证据和缩略图。失败返回非零。成功输出 JSON，partial 为 true 表示尚未扫描完或任务状态尚非 review。允许部分任务，要求至少一张可核验图片。

- progress、match_rate、available_rate、sim_rate 分别为扫描/计划、匹配/扫描、可用/匹配、可仿真图片/可用图片。要求匹配数等于可用加排除，排除原因计数之和等于排除数。boxes 和 usable_boxes 按框计数。
- 对需求详情返回的全部图片核对来源、帧号、毫秒时间、原图摘要、库存 ID、证据、框和仿真关联。按库存 ID 的 SHA-256 排序取前 10 张（不足则全取），核对 JPEG 标记和缩略图摘要，samples 输出摘要对。HTTP 无原图和排除明细，无法独立重算原图摘要或复查被排除的文件。
- approved_selected 只计算已选且已批准的图片，quota 按当前复核核对。检测结果可能误检，ground_truth_verified 固定为 false。验收不作人工判定，不更新审核或冻结记录。
