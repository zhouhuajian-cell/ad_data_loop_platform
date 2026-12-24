# AD Data Loop Platform — 自动驾驶数据闭环平台

面向自动驾驶感知训练数据生产的统一数据闭环平台，覆盖 **数据挖掘与清洗**、**统一感知调度（Perception Hub）**、**交通标牌（TSR）**、**三维目标障碍物（OBJ）** 与 **道路标线（GND）** 全流程生产、质检与交付。

- **平台版本**：`2.14.3`（调度 `hub-1.0.1` / `TSR 1.14.0` / `OBJ 1.15.1` / `GND 1.3.0`，版本基线见 `dashboard/release_versions.json`）
- **访问入口**：`http://10.2.248.34:8010/`

---

## 仓库目录结构

```text
ad_data_sim/（建议 GitHub 重命名为 ad_data_loop）
├── frontend/               # 平台前端源码（Vue 3 + TypeScript + Pinia + Vite）
│   ├── src/
│   │   ├── views/          # 工作台、任务中心、清洗/复核、Clip 挖掘、质量报告、交付、素材工坊
│   │   ├── components/     # 数据源选择器、侧滑抽屉、安全缩略图、SVG 图标库、Toast
│   │   └── stores/         # 任务索引、素材缓存与全局 UI/GPU 状态
│   └── scripts/build.mjs   # 生产构建脚本（输出至 dashboard/v2/）
├── dashboard/              # 后端 API 服务、减速带质量监控（bump_watch）与构建产物
├── tools/                  # Perception Hub 1.0.1、V5.5 多场景挖掘、TSR/OBJ/GND 渲染与交付导出
├── mining/                 # 原 ad_data_mining 代码快照（000c049，含 venv 锁与新机部署文档）
├── config/                 # 配额模板（FI_STRICT_*）、默认素材与标定配置
├── modules/ · engine/ · common/ · post/   # 仿真算法与后处理模块
├── datasets/               # 数据集索引与导入清单
├── docs/                   # 架构说明、验收报告与回放记录
├── linux/ · windows/       # 跨平台环境与同步脚本
└── VERSIONING.md           # 版本管理规范
```

---

## 服务器目录布局与迁移说明（勿强行合并）

线上服务器保持三个职责清晰的目录，**代码单仓管理，运行时按原路径部署**：

| 服务器路径 | 角色 | 迁移方式 |
|---|---|---|
| `/opt/ue5_synth` | 平台主目录（前端、后端、调度与工具代码） | `git clone` 本仓库 |
| `/opt/ad_mining` | 运行时底座（共享 Python `venv`、基础权重、`index_store`、`mining.db`） | 按 [mining/docs/DEPLOY_NEW_MACHINE.md](mining/docs/DEPLOY_NEW_MACHINE.md) 恢复环境或 `rsync` 迁移 |
| `/opt/ue5_releases` | 不可变策略快照（`Hub 1.0.1` 锁定各 build 包） | 同步当前线上 `registry.json` 引用的目录 |

其余大体积数据（`/data/avsynth`、`/data/models`、`/data/assets_global`、`/root/.cache/huggingface/hub` 等）通过 `rsync` 迁至新服务器对应路径即可直接启动。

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
