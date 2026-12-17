# 1.18.0 发布检查单

## 执行命令

```bash
# 1) 本地/服务器代码语法检查 + 生产回归
/opt/ad_mining/venv/bin/python /opt/ue5_synth/tools/predeploy_check.py \
  --root /opt/ue5_synth --base http://127.0.0.1:8010

# 2) 性能基线探针（对比 docs/perf_baseline_20261217.md）
/opt/ad_mining/venv/bin/python /opt/ue5_synth/tools/perf_probe.py \
  --base http://127.0.0.1:8010 --runs 7
```

## 当前 1.18.0 交付内容

- 任务中心非 TSR 行「分布」入口修正
- 按模块动态列标题/字段（TSR 指定标牌 / OBJ 目标类别 / GND 标线类型）
- 任务列表聚合接口 `/api/tasks/summary`（6 次轮询合并为 1 次，保留回退）
- 页面隐藏时停止任务中心渲染/检查
- 前端任务创建提交防重锁 `TASK-SUBMIT-LOCK`
- 后端任务创建 API 幂等（path+body 10 秒成功响应复用，错误不缓存）
- 任务中心详情请求 AbortController 竞态治理
- 隐藏视图/后台标签页暂停 video/audio（MEDIA-PAUSE）
- blob 对象 URL 30 秒未引用回收（OBJECT-URL-GC）
- 任务质量/配额/版本元数据统一（`job_detail`）
- 五维任务状态后端枚举 + 前端展示
- legacy TASKS-JS 禁用与重复 `/api/render/jobs` 死路由清理
- 性能基线探针 + 回归测试 20 项

## 需在 1.19.0 继续

- Canvas/WebGL 资源释放：随统一结果查看器/诊断查看器迁移一并处理，避免在旧复杂查看器上强行释放造成白屏。
- 新前端壳、统一导航、任务中心迁移、`/v2/` 试点与 `/legacy/` 回退。

