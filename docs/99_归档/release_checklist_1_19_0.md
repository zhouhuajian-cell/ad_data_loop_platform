# 1.19.0 发布检查单（V2 试点壳）

## 范围

- Vue 3 + TypeScript + Vite + Pinia + Vue Router 前端基础工程（`frontend/`）
- 统一顶栏 / 侧栏导航壳（`/v2/`）
- V2 任务中心只读试点：分页、模块/状态筛选、搜索、任务详情、质量/配额/五维状态/缺额明细
- V2 TSR 结果查看器只读试点：原图/仿真对比、逐帧、缩略图、BBox 诊断叠加、缩放/平移
- `/legacy/`、`/legacy/<path>` 旧版回退路由
- 构建产物 `dashboard/v2/`
- 保留旧版 `/` 与全部旧 API 不变

## 发布前检查

```bash
cd frontend && npm run build
/opt/ad_mining/venv/bin/python /opt/ue5_synth/tools/predeploy_check.py \
  --root /opt/ue5_synth --base http://127.0.0.1:8010
```

预期：

```
SUMMARY 24 checks, 0 failed
PREDEPLOY PASS
```

## 当前验收事实

- `/v2/` 返回构建产物
- `/v2/tasks`、`/v2/results/FI_20261216_ACTUAL_950` SPA fallback 返回 200
- `/legacy/` 可回退到旧版首页
- 旧版 `/` 仍为生产默认入口，未切换
- 未在 V2 试点壳内创建任何生产任务

## 转入后续版本

- Element Plus 按需引入、复杂表单/弹窗统一设计令牌：随 1.20.0 工作台迁移再引入，避免当前试点包体无谓增大
- 结果查看器异常帧跳转、Mask/遮挡诊断层：结合 1.21.0 质量诊断一起做
- V2 任务创建入口：1.20.0 工作台迁移时接入统一任务服务
