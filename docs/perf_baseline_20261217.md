# Dashboard 性能基线（2026-12-17）

采集方式：

```bash
/opt/ad_mining/venv/bin/python tools/perf_probe.py \
  --base http://127.0.0.1:8010 --runs 7
```

每个接口先预热 1 次，再统计 7 次请求；服务端为生产 `10.2.248.34:8010`。

| 接口 | 说明 | HTTP | 响应大小 | 中位数 ms | P95 ms |
|---|---|---:|---:|---:|---:|
| `/` | dashboard HTML | 200 | 813,364 B | 3.0 | 3.4 |
| `/api/tasks/summary` | 任务中心聚合接口 | 200 | 116,730 B | 31.2 | 31.9 |
| `/api/tsr/job_list` | TSR 任务列表 | 200 | 19,066 B | 7.1 | 35.1 |
| `/api/taskclip/list?module=tsr` | 片段任务 TSR | 200 | 44,925 B | 5.6 | 5.9 |
| `/api/taskclip/list?module=obj` | 片段任务 OBJ | 200 | 27,901 B | 20.3 | 23.2 |
| `/api/render/jobs?module=tsr` | 手动任务 TSR | 200 | 25 B | 0.4 | 0.5 |
| `/tsr_dataset?job=FI_20261216_ACTUAL_950` | TSR 分布页 | 200 | 10,495 B | 0.4 | 0.5 |

## 基线结论

- 首页 HTML 为 **813 KB** 单文件；这是首屏与交互复杂度的主要前端基线。
- `/api/tasks/summary` 单次响应约 **31 ms / 117 KB**；任务中心已从 6 个列表轮询合并为 1 个请求，但汇总响应体仍需后续分页/按模块裁剪。
- `/api/taskclip/list?module=obj` 单次约 20 ms；后续应优先做按模块、按任务 ID 的增量摘要。
- 静态资源/分布页响应本身很快（<1 ms），前端卡顿主要来自单文件脚本与 DOM 重绘，而不是这些接口。
