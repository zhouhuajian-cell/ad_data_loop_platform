# PerceptionSim 2.0 改造记录

## 1. 改造原则

- 按已确认的 `1.18.0 → 1.19.0 → 1.20.0 → 1.21.0 → 1.22.0 → 2.0.0` 顺序推进，不跳阶段。
- 先统一数据模型/任务服务/质量口径，再做新前端壳；复杂 3D/BEV/诊断查看器先用 legacy 适配，不一次性重写。
- 每个版本先在本地开发、备份、同步测试入口验证，再决定是否切换生产；保留 `/legacy/` 回退。
- 平台版本与 TSR/OBJ/GND 算法版本独立管理。

## 2. 启动基线（2026-12-17 核查）

| 项目 | 基线值 |
|---|---|
| 平台版本 | platform 1.17.0 |
| TSR 算法版本 | tsr 1.9.0 |
| `dashboard/index.html` | 16,795 行 / 830,896 字节（单文件） |
| `dashboard/server.py` | 5,485 行（单文件 API） |
| 前端工程 | 无根 `package.json`、无 `frontend/` 目录 |
| 任务真相源 | `/data/render/tsr_v3_10/walk_*` + 平台任务记录 |
| 已完成的生产 TSR 任务 | `FI_20261216_ACTUAL_950`：777 帧 / 950 张 / `FI_STRICT_950` |

## 3. 版本计划与当前状态

| 版本 | 范围 | 状态 |
|---|---|---|
| 1.18.0 | 现有平台治理：任务中心字段/状态/链接修正、任务索引与摘要、防重复提交、列表增量刷新、性能基线、回归测试 | **完成（治理范围，Canvas/WebGL 释放转入 1.19 查看器迁移）** |
| 1.19.0 | Vue 新壳 + 统一导航 + 任务中心 + TSR 结果只读接入；`/v2/` 试点、`/legacy/` 回退 | **完成（试点范围）** |
| 1.20.0 | TSR 工作台、快速/精细模式、配额可视化、缺额补齐、父子任务、底图去重 | **进行中（快速仿真骨架）** |
| 1.21.0 | 统一结果查看器、诊断层、人工复核、质量报告 | 未开始 |
| 1.22.0 | 素材库/素材工坊、素材能力字段与质量分级 | 未开始 |
| 2.0.0 | 数据交付中心、质量中心、跨模块验收与默认入口切换 | 未开始 |

## 4. 1.18.0 任务清单

- [x] 记录改造启动时间与基线
- [x] 任务中心：模块行按钮修正——非 TSR 任务不再显示 `分布` 链接（涉及 OBJ 行的错误 TSR 分布入口）
- [x] 任务中心：按模块动态字段/列标题（TSR「指定标牌」、OBJ「目标类别」、GND「标线类型」；非 TSR 产出单位统一为帧）
- [x] 任务中心：质量/配额/版本统一数据来源——`job_detail` 输出 `auto_qc_rate/quota_gap/targets_planned/targets_actual/version/training_eligible`；任务行显示版本、QC 通过率与配额缺口（后续再做五维状态完整枚举）
- [x] 五维任务状态后端枚举：`job_detail.statuses` 输出 run/quota/quality/annotation/delivery；缺少证据保持 unknown/未检查
- [x] 五维状态前端展示：任务行显示质量状态（未检查/待复核/通过/未通过）与 QC 通过率，进度单元格 tooltip 展示 run/quota/quality/annotation/delivery 全量状态
- [x] 任务列表：新增 `/api/tasks/summary` 聚合接口，任务中心同步由 6 个列表请求合并为 1 个（前端保留旧路径回退）；页面隐藏时停止任务中心渲染与检查
- [x] 前端提交防重锁：对 TSR 批量/预检/选中渲染/检测及任务片段创建 POST，相同 URL+body 在途复用同一响应、成功后 6 秒内复用，失败不缓存
- [x] 后端幂等校验：任务创建类 POST 以 `path + sha256(body)` 为指纹，10 秒内成功响应复用；错误不缓存；`/api/tsr/render` 统一走 `_body()` 以兼容预读 body
- [x] 播放器资源释放第一步：隐藏视图/后台标签页时暂停 video/audio，切换导航/模块后触发清理
- [x] 图片对象 URL 释放：跟踪 `URL.createObjectURL`，页面/导航变化时回收未被 DOM 引用且超过 30 秒的 blob URL
- [x] 任务中心详情请求竞态：每次渲染使用新的 AbortController，取消上一轮未完成的 detail 请求；渲染 revision 校验保留
- [ ] Canvas/WebGL 资源释放
- [x] 性能基线脚本：新增 `tools/perf_probe.py` 并采集生产 7 组接口基线（见 `docs/perf_baseline_20261217.md`）
- [x] 任务中心渲染器收敛第一步：禁用已被 TASK-CENTER/TASK-CENTER-2 取代的 legacy `TASKS-JS`（不再轮询错误接口）；删除 `server.py` 中不可达的重复 `/api/render/jobs` 路由
- [x] 回归测试自动化：新增 `tools/test_dashboard_regression.py`，生产运行 16 项检查全部通过
- [x] 生产备份、同步、验证与 git 提交（1.18.0 各次改动均先备份再同步，回归通过后提交）
- [x] 发布前检查脚本：`tools/predeploy_check.py` + `docs/release_checklist_1_18_0.md`；生产执行 PREDEPLOY PASS（20/20）

## 5. 改造时间记录

| 日期时间（Asia/Shanghai） | 阶段 | 工作内容 | 耗时/备注 |
|---|---|---|---|
| 2026-12-17 11:33 | 启动 | 创建改造目标与工作记录；核对平台/前端/后端基线；开始 1.18.0 治理 | 启动 |
| 2026-12-17 11:40 | 1.18.0 | 修复任务中心非 TSR 行错误显示 TSR「分布」入口（静态 HTML 两处渲染器）；内联脚本语法回归通过（11 个 script block，0 失败） | 已完成 |
| 2026-12-17 11:50 | 1.18.0 | 任务中心按模块动态列标题与字段：TSR 指定标牌、OBJ 目标类别、GND 标线类型；非 TSR 产出单位改为帧；内联脚本语法回归通过 | 已完成 |
| 2026-12-17 11:37 | 1.18.0 | 新增任务列表 `/api/tasks/summary` 聚合接口；任务中心同步改为一次汇总请求（旧接口回退保留）；增加页面隐藏时跳过渲染/检查；生产重启验证 summary 返回 manual/clip 数据正常，首页 HTTP 200 | 已完成 |
| 2026-12-17 12:20 | 1.18.0 | 新增 `tools/perf_probe.py` 性能基线探针，采集生产 dashboard/任务接口/分布页 7 组延迟与响应体基线，输出 `docs/perf_baseline_20261217.md` | 已完成 |
| 2026-12-17 11:38 | 1.18.0 | 收敛任务中心渲染器：禁用已被替换的 legacy TASKS-JS，移除 server.py 中不可达的重复 `/api/render/jobs` 路由；生产重启后首页、手动任务列表、summary 接口均验证正常 | 已完成 |
| 2026-12-17 12:30 | 1.18.0 | 新增前端任务提交防重锁（TASK-SUBMIT-LOCK）：任务创建 POST 在途合并 + 成功后 6 秒同请求复用，错误不缓存；生产页面验证标记生效 | 已完成 |
| 2026-12-17 12:40 | 1.18.0 | 后端 API 幂等：任务创建 POST path+body hash 10 秒成功响应复用，错误不缓存；`/api/tsr/render` 统一 `_body()`；生产重启后 summary 与 render 参数校验正常 | 已完成 |
| 2026-12-17 12:50 | 1.18.0 | 新增 dashboard 回归测试脚本 `tools/test_dashboard_regression.py`；生产执行 16 项检查 0 失败（页面标记、summary/manual/job_list 契约、分布页、错误参数不建任务、延迟阈值） | 已完成 |
| 2026-12-17 11:42 | 1.18.0 | 新增隐藏媒体清理（MEDIA-PAUSE）：视图隐藏或标签页后台时暂停 video/audio，切换导航/模块触发检查；生产页面验证标记生效 | 已完成 |
| 2026-12-17 11:43 | 1.18.0 | 任务中心详情请求竞态治理：引入 AbortController，新一轮渲染取消上一轮未完成详情请求，配合 revision 防止旧数据覆盖；生产页面验证标记生效 | 已完成 |
| 2026-12-17 11:50 | 1.18.0 | 任务中心质量/配额元数据统一：job_detail 从 summary/dataset/distribution 输出 auto_qc_rate、quota_gap、targets、version；任务行显示版本/QC/缺口；生产回归 18 项 0 失败 | 已完成 |
| 2026-12-17 12:00 | 1.18.0 | 五维任务状态后端枚举：job_detail.statuses 输出 run/quota/quality/annotation/delivery（actual-950: done/satisfied/pending_review/partial/not_exported）；生产回归 20 项 0 失败 | 已完成 |
| 2026-12-17 12:10 | 1.18.0 | 任务中心前端展示五维状态：QC 行增加质量状态标签，进度列 tooltip 显示完整 statuses；生产页面验证标记生效 | 已完成 |
| 2026-12-17 12:20 | 1.18.0 | 新增发布前检查脚本 `predeploy_check.py` 与 1.18.0 发布检查单；生产执行 PREDEPLOY PASS，回归 20 项 0 失败；Canvas/WebGL 释放转入 1.19 查看器迁移 | 已完成 |
| 2026-12-17 11:48 | 1.19.0 | 建立 `frontend/` Vue3+TS+Vite+Pinia+Router 工程；完成统一顶栏/侧栏导航壳与任务中心只读试点（汇总 manual/clip + TSR job_list）；构建到 `dashboard/v2`；服务端增加 `/v2/` 静态与 SPA fallback；旧版 `/` 保持不变；生产 22 项回归通过 | 已完成首版骨架 |
| 2026-12-17 11:42 | 1.18.0 | 新增对象 URL 垃圾回收（OBJECT-URL-GC）：跟踪 blob URL，导航/页面变化时释放未被 DOM 引用且超过 30 秒的 URL；生产页面验证标记生效 | 已完成 |
| 2026-12-17 11:49 | 1.19.0 | V2 任务中心增强：分页（15条/页）、点击任务加载 job_detail、详情面板展示版本/数据集/国家/配额/QC/训练资格/五维状态/缺额明细；构建并部署，22 项回归通过 | 已完成 |
| 2026-12-17 11:49 | 1.19.0 | V2 TSR 结果查看器只读接入：/v2/results/:job，左右对比/单图切换、逐帧/缩略图、键盘左右键、旧版查看器入口；验证 /v2/results 路由与 /api/tsr/src、/api/tsr/result 图片接口 200 | 已完成 |
| 2026-12-17 11:51 | 1.19.0 | V2 结果查看器增加 BBox 诊断叠加：原图（橙）source_bbox 与仿真图（紫）bbox 对齐显示、可开关；统一真实/仿真目标颜色规范；构建部署回归 24 项通过 | 已完成 |
| 2026-12-17 11:52 | 1.19.0 | V2 结果查看器增加缩放/平移：工具栏 ±/重置、滚轮缩放（1~5x）、指针拖拽平移、左右图同步；构建部署回归 24 项通过 | 已完成 |
| 2026-12-17 11:52 | 1.19.0 | 1.19.0 试点范围收尾：任务中心增加统计卡（全部/运行排队/完成/失败）与详情强制刷新；新增 `release_checklist_1_19_0.md`；生产 predeploy PASS，24 项回归通过 | 已完成 |
| 2026-12-17 11:53 | 1.20.0 | 开始 TSR 工作台迁移：`/v2/workbench` 快速仿真（数据来源检查、国家/高级参数、自动匹配提交、进度轮询、完成后进结果查看器）；新增 `/api/tsr/path_info` 数据检查；OBJ/GND 暂留旧版入口；生产构建部署与路径检查验证通过 | 已完成首版骨架 |
| 2026-12-17 11:55 | 1.20.0 | TSR 工作台策略增强：指定标牌模式接通素材库类别选择与真实提交；按类配额可视化模板表（FI_STRICT_20x50 / FI_STRICT_950）、素材预览、数量编辑、总量、全部设50/清空、JSON导入导出；新增 `/api/tsr/quota_templates`；回归 27 项通过 | 已完成 |
| 2026-12-17 11:56 | 1.20.0 | 严格配额任务真实提交接入：新增 `/api/tsr/quota_start`（模板+配额快照、素材/正整数校验、单配额任务互斥）与 `/api/tsr/quota_progress`；新增 `tools/quota_job_runner.py` 串联 tsr_quota→audit→XML→stage；V2 配额模式可提交并轮询进度，任务摘要与任务中心展示运行中配额任务；生产无效配额提交验证 400 不创建任务 | 已完成 |
| 2026-12-17 11:57 | 1.20.0 | 配额可视化增加形状可用槽位/需求缺口估算：`/api/tsr/quota_templates` 缓存统计（当前 circle 8873 / triangle 3226 / rect_or_square 1386 / images 9747），V2 配额表按形状显示可用与需求并高亮超量；模板接口首次统计 0.36s；回归 28 项通过 | 已完成 |
| 2026-12-17 12:03 | 1.20.0 | 严格配额 runner 端到端冒烟：临时 2 类各 1 张配置跑通 review(2帧/2目标)→audit(structural_pass=true)→XML(1 matched/1 synthetic_only)→stage；发现并修复 runner 把 XML 预标注非零退出码当失败的问题（索引/summary 有效且 errors 为空即继续 stage）；验证 job_detail quota_gap=0/QC=1.0/五维状态；测试任务与目录已清理，回归 28 项通过 | 已完成 |
| 2026-12-17 12:05 | 1.20.0 | 缺额补齐/父子任务：任务详情展示缺额明细与“仅补齐缺额”入口；/v2/workbench?parent= 自动读取父任务 quota_shortfall 预填配额并随配额任务提交 parent_job；quota_start 允许 0 配额并按 >0 保留类别，校验父任务存在；runner 将 parent_job 写入状态与产出 summary/task/distribution，job_detail 暴露 parent_job_id；生产部署回归 28 项通过（仅验证无副作用路径，未提交新任务） | 已完成 |
| 2026-12-17 11:50 | 1.19.0 | V2 任务中心增加状态筛选；新增 `/legacy/`、`/legacy/<path>` 回退重定向到旧版并保留查询参数；新增前端构建/部署说明 README；生产 predeploy PASS（24 项回归） | 已完成 |

## 6. 下一步（1.19.0 继续）

1. 扩展 V2 结果查看器：异常帧跳转、Mask/遮挡诊断层（当前已完成基础对比、BBox、缩放/平移）；
2. V2 任务中心继续补齐任务操作菜单与真实状态筛选/排序；
3. 接入 Element Plus 与统一设计令牌（按需引入控制体积）；
4. 增加 `/legacy/` 显式回退路由与部署脚本固化；
5. 开始准备 1.20.0 TSR 工作台迁移（保留旧版能力，不一次性重写）。
