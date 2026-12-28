# 第三批：罗马尼亚 RC10M 真实任务接入

集成分支已含第二批 /api/centers 和 /v2/requirements。新增真实数据独立目录，绝不混入 demo；只处理明确指定的本地已核验快照。总控已负责只读同步，无需访问生产。所有实际审核初始为 pending。禁止模拟人工通过、启动仿真、外发和接生产库。

## 数据接口（数据 Worker）

新增 dashboard/ro_inventory.py，提供 build_snapshot(snapshot: Path, root: Path) -> dict 以及 python -B -m dashboard.ro_inventory --snapshot ... --root ...。snapshot 为当前已完成同步目录，名为 890de4a3a0d44535826c9caf53492da4。文件格式见 tools/ro_read_snapshot.py、ro_sync_snapshot.py。root 为单独本地业务目录。输入样例：
- status.json 含 id/state/scanned/planned/matched；config.json 含 country=RO、target=交通标牌、confidence=0.89、detector=rc10m-front-v1-4178ea42ca6b-acb72cb22996、source_root、parent_job。
- rows.json 数组，每行有 path、sha256、width=1920、height=1080、ext=jpg、score、hits 数组。每个 hit 含 label=交通标牌、score、box（原图像素xyxy）、source（与detector相同）、tsr_class=traffic sign。示例路径 /mnt/logs_new/018_LYNK01-001/overseas/Europe/RO/20260916/Vin_device_2M/0916-1/vin_device_2M/cam_st_x2f_front/M57_2M_LYNK01_001_0916_2_20260916_163839_012/25467_1789548641049_13_0.jpg。用文件名第二段毫秒时间戳转 UTC，第一段为帧号。只取 0916-数字 批次、指定根和前视相机；无用数据和异常记录只计排除不放入 inventory。原图 SHA256 在同步时校验过。verified.json 为 {原图sha:缩略图sha}，同步根为 snapshot.parents[2]，缩略图在该根 thumbs/<原图sha>.jpg，核对缩略图摘要，缺失或不符须排除。errors.json 为 {sha:原因}、excluded.json 为已排除 sha 列表。
- sim.json 含 task=890de4a3a0、model、country、cut、results 数组，每个结果有 stem、path、sha、width、height、country、model、task、usable、dets（元素 bbox/usable/conf）。只把匹配本图本框且当前 usable 的记录关联为可仿真候选，不能将只有仿真列表的图当作库存。缺失/冲突时不关联。
- 输出 root/inventory.json 沿用 center_inventory 的严格字段；id='ro_'+完整图片小写sha，source_id='frame_screen'，task_id=上述任务号，country=RO、origin=real、scene=前视、target=交通标牌。只对已经源图、路径、缩略图、元数据及检测框核验的独立图片设 readable=true、eligible=true（仅表示可进入人工复核），不得批准。使用稳定的 target_id 绑定框、模型和阈值。兼容已存在库存时不得覆盖 demo 或其它来源；原子写，同一次重跑幂等，不碰 SQLite。
- 输出 root/ro-evidence.json 为 {"summary":{"task_id":...,"state":...,"scanned":整数,"planned":整数,"matched":整数,"available":整数,"excluded":整数,"sim_ready":整数,"model":...,"cut":0.89,"reasons":{原因:数量}},"items":{库存id:{"width":1920,"height":1080,"score":最高分,"boxes":[{"box":[x,y,u,v],"score":浮点,"usable":布尔}],"sim_stem":字符串或null,"thumb_sha256":缩略图摘要,"image_sha256":原图摘要}}}。build_snapshot 返回 summary。总控只会离线切换，不要求热更新。

## 服务接口（后端 Worker）

改 tools/centers_preview.py 并新增 dashboard/ro_evidence.py。只用标准库。读取 root/ro-evidence.json，缩略图放在 root/thumbs/<原图sha>.jpg，总控将使 root 与同步根一致。GET /api/centers/ro-evidence 返回 {ok:true,summary,items}，无此文件返回 {ok:true,summary:null,items:{}}；GET /api/centers/ro-images/{库存id} 返回已验证摘要的 JPEG。只允许上述精确 ID 及证据，不接受路径，防穿越/软链接/错配，异常不泄露本机路径。基于文件版本缓存只读证据，避免逐缩略图重解析全量。对较大 JSON 支持 gzip。保留原预览限制，演示库不提供真实图片。无需修改原需求 API。

## 前端接口（前端 Worker）

优化 RequirementsView 对真实需求的复核。兼容原演示流程。根据只读 ro-evidence 接口显示真实来源、进度及候选/仿真/排除统计，区分图片和框，明确缩略图与未确认状态。支持 ?id=需求id 自动打开；/requirements 无 id 仍可选择需求。对上万条图片按页渲染、缩略图懒加载、按证据叠框及放大，按分数、可仿真筛选。分页不丢选择，批量选择和批量复核务必限定当前页或明确范围，避免误批全量。支持从已冻结清单导出仅已批准且可仿真的交接清单 JSON（含 task、stems、country、关联 manifest_id；只导出不提交）。仍可下载完整内部清单。未核验的图不能批准。缺图或证据失败要明确提示。保持首页、旧路由和非真实库可用。不要链接生产写接口。

## 验收（测试 Worker）

新增 tools/ro_acceptance.py --base http://127.0.0.1:18763 --id <id>，只读 GET，禁重定向、只连IPv4回环、health sandbox=true demo=false。核实真实需求 country=RO target=交通标牌 scene=前视 和追溯，核对 summary、inventory 和 evidence 对齐及比例、缩略图抽样 SHA、坐标范围、可仿真计数、排除与来源限制；不强制任务已完成，明确是否部分。兼容已存在合法本地复核。不能 POST。提供离线单测与简短说明。
