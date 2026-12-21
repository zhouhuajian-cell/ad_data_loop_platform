# 事件 & 静态障碍物检测与判定 · 交接（2026-12-20）

## 当前状态（12:47）
- 主线 `detect + context` 合并运行中：`detect done 29,459 / queued 70,258 / running 14`；`context done 29,459 / waiting 70,272`；`failed=0`。
- 静态障碍物 verified：`3,148 条 / 2,339 段`；旧片段约 2.5 万段还没补静态（独立 worker 让路中，见下）。
- events verified 只剩 3 类：`行人横穿 240`、`摩托车横穿 60`、`非机动车横穿 57`。
- 服务：`clip-evidence-detect.service`、`clip-evidence-context.service`、`clip-static-obstacles.service` 均 active。
- 最新代码提交：`573978d`（`origin/main`，本地/服务器本次改动一致）。

## 已做

### 静态障碍物（已进生产 verified）
- `tools/clip_static_obstacle_worker.py`：YOLO-World `yolov8l-worldv2.pt`，12 类提示词（锥桶/水马/路桩/防撞桶/隔离墩/施工围挡/警示柱/护栏/停车挡车器/路障/施工机械/施工牌），每段 8 个等间隔帧，raw conf ≥0.03、**verified 阈值 0.15**。按操作者决定：**误检可接受，直接 verified，不走 observed**。
- 已并入 `clip_review_worker.detect()`：每段 detect 一次同时产出静态标签 → `summary.confirmed.static_obstacles` / `summary.proof.static_obstacles`；新片段不再靠独立 worker。
- `clip_refresh.publish()` 统一写入 `confirmed/verified_facet/facet/review_facet/clip_final_tags/label_dict/clip_quality`，并把静态 `verified/proof` 放入 context；`context.static_obstacle_observations` 保存逐帧框。
- `clip_flow.frame_boxes()` 已从 context 读取静态框，Clip 播放器可显示；`/api/clip-flow/boxes` 已验证。
- 独立 worker 仍保留用于补旧的 context-done 片段（`static_obstacle_backfill.sqlite3`，`static_obstacles_worker.log`）；**主线优先**：主队列有任务时它自动让路（日志 `main queue busy: independent static backfill yielding`），主队列空闲后才继续补存量。
- 状态库 `static_passes` 记录 done 4,383 段（含 merged 新片段）；独立 worker 之前补出的 observed 已全部提升为 verified。
- 速度：合并后主线约 0.3 段/秒（18–20 段/分）；静态 worker 独占时约 4.3 段/秒。CPU 显存共用 `/data/render_hybrid/.objtask.lock`。

### 事件
- 统一规则标签：`行人进入车道/离开车道 → 行人横穿`、`非机动车进入车道/离开车道 → 非机动车横穿`（`clip_evidence.observed_crossing_label` 后续直接产出统一标签；历史数据已迁移）。
- 生产 events 仍来自 `RoadVerifier.crossing()` 的轨迹/道路位置几何规则，当前 verified 仅 3 类。
- 研究原型已写但**只在旁路**（`/data/avsynth/state/clip_flow/pilot/`，本地复核材料在 `数据交付/clip_pilot_20261220_observed/`）：
  - `clip_pilot.py`：Qwen2-VL-2B 事件描述 + YOLO-World 小样，12 段；2B 慢但描述粗，2/12 JSON 解析失败，大量“车辆在行驶”这类非事件；
  - `clip_event_rules.py`：轨迹 + Mask2Former 车道线规则，12 段只出 1 条「车辆压线」候选，变道 0 条；
  - `clip_traffic_rules.py`：拥堵/排队/超车 v2，12 段 10 条 observed 候选（排队 3、缓行 4、超车 3 条轨迹），纯启发式。

### 其他相关
- TSR 候选层级已删除：检测到的 traffic_sign/traffic_light 直接并进 `traffic_sign` 标签（含 `crosswalk → 人行横道类`）；历史回填 23,609 段 / 53,854 条。
- Clip 播放详情改为全屏弹窗；「显示 TSR 候选」按钮和候选框已移除。

## 未做 / 风险
- **事件规则尚未接入生产**：Qwen2-VL-2B context 事件候选、车道线规则、拥堵/排队/超车规则都未上线；目前只有上面的 3 类横穿事件。Qwen2-VL-7B 在 12GB 卡上 CPU offload 约 **271 秒/6 帧**，不可生产。
- 未做：加塞、变道、急减速/前车刹停、前车刹车灯、拥堵/超车等事件的可靠判定与人工真值评估；刹车灯颜色/框尺度信号试过噪声大，未成规则。
- 事件规则没有精度/召回评测；现有小样结果不能当验收。
- 静态障碍物 **未做人工准确率评估**；按指示接受误检，已看到「施工机械」「路桩」等误报，下游不要把 static_obstacles 当高精度真值。
- 旧片段存量静态补跑未完成（约 2.5 万段）：主队列跑完后独立 worker 会自动继续；主队列预计还要约 1.5–2 天（按当前 0.3 段/秒估）。
- 服务器不是完整 repo 镜像：部分 docs/frontend/engine 未部署，另有 9 个历史文件与 GitHub 有差异（不属于本次改动）。

## 关键文件 / 入口
- 静态：`tools/clip_static_obstacle_worker.py`、`clip_review_worker.py`、`clip_refresh.py`、`clip_flow.py::frame_boxes`
- 事件：`tools/clip_evidence.py`（`observed_crossing_label`/`RoadVerifier`）、原型 `clip_event_rules.py`、`clip_traffic_rules.py`、`clip_pilot.py`
- 状态/日志：`/data/avsynth/state/clip_flow/{static_obstacle_backfill.sqlite3,static_obstacles_worker.log,evidence.log,context.log}`
- 本地复核：`数据交付/clip_pilot_20261220_observed/review.html`、`traffic_rules/review.html`、`track_lane_rules/track_lane_rules_report.md`
