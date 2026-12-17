# PerceptionSim 2.0 — 自动驾驶感知仿真平台

面向自动驾驶感知训练数据生产的统一合成平台，覆盖 **交通标牌（TSR）**、**三维目标障碍物（OBJ）** 与 **道路标线（GND）** 全流程生产、质检与交付。

- **平台版本**：`v2.0.0`（与算法引擎 `TSR 1.9.0` / `OBJ 1.12.2` / `GND 1.0.10` 独立管理，见 `dashboard/release_versions.json`）
- **访问入口**：`http://10.2.248.34:8010/`（自动进入 PerceptionSim 2.0 工作台）

---

## 目录结构

```text
ad_data_sim/
├── frontend/               # PerceptionSim 2.0 前端源码（Vue 3 + TypeScript + Pinia + Vite）
│   ├── src/
│   │   ├── views/          # 工作台、任务中心、结果诊断查看器、质量报告、数据交付、素材库/工坊、系统配置
│   │   ├── components/     # 数据源选择器、侧滑抽屉、安全缩略图、SVG 图标库、Toast
│   │   └── stores/         # 任务索引、素材缓存与全局 UI/GPU 状态
│   └── scripts/build.mjs   # 生产构建脚本（输出至 dashboard/v2/）
├── dashboard/              # 后端 API 服务与构建产物
│   ├── server.py           # 统一 HTTP 服务、任务聚合、质检/预检/交付与图片缩放缓存
│   ├── clip_task_api.py    # TSR / OBJ / GND 任务调度与路径校验
│   ├── obj_scene_batch.py  # OBJ 多片段批量调度
│   ├── release_versions.json / version.txt  # 平台与算法版本基线
│   └── v2/                 # 前端生产构建静态资源
├── tools/                  # 渲染管线、质检、XML 融合、交付导出与预发布回归测试
├── config/                 # 配额模板（FI_STRICT_*）、默认素材与标定配置
├── modules/ · engine/ · common/ · post/   # 仿真算法与后处理模块
├── datasets/               # 数据集索引与导入清单
├── docs/                   # 架构说明、开发计划、操作文档与验收记录
├── linux/ · windows/       # 跨平台环境与同步脚本
└── VERSIONING.md           # 版本管理规范
```

---

## 本地开发与构建

```bash
cd frontend
npm install
npm run typecheck
npm run build        # 构建产物输出到 dashboard/v2/
```

## 预发布回归验证

```bash
/opt/ad_mining/venv/bin/python /opt/ue5_synth/tools/predeploy_check.py \
  --root /opt/ue5_synth --base http://127.0.0.1:8010
```
