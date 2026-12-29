# RC11 切换前的 RC10M 现场契约

2026-12-29 09:27:53 UTC，服务器磁盘与可见进程快照。对照工作树 `0e87079`。本次仅通过 SSH stdin 运行隔离的 Python 标准库，未提交业务请求，未加载模型、使用 GPU、操作数据库、加锁、发信号或写服务器。**建议保留当前入口，等独立评测和发布审批完成后再决定是否切换。** 本文不提供部署命令。

## 先看风险

- 改写现有 `WEIGHT` 或 `POLICY` 会改变 `VERSION`。历史记录的 `restore` 要求版本相等，旧任务随后无法选帧仿真。若改变推理逻辑却沿用版本，命中缓存时会直接返回老框。复用原 `Inference` 还会改变最终 JPEG 的 RC10M 回检和 QC3 候选判定。
- 7 个有可用帧的任务共 2,093 份记录，引用的缓存文件都存在。3 组任务的临时结果和进度文件均存在，另 4 组两者均不可用。只做文件类型和非空检查，不能由此保证页面恢复。RO 这次 24,715 帧回放的两个临时文件都在。
- 未见目标业务 worker 或已匹配的排队进程，TSR 筛帧活动状态为 0。另见 `rc11_batch.py` 1 个进程、`rc11_train.py` 4 个进程。这是进程计数，不能推断有四次训练或 GPU 空闲。库存返回 3。切换前须重查活动状态。
- 31 份现场应用文件有 11 份与本分支按 LF 归一后的内容不同，包括 `dashboard/server.py` 以及 `tools/` 下的 `pipeline6.py`、`auto_qc.py`、`quality_contract.py`、`replace_sign.py`、`perception_pipeline.py`、`perception_visual.py`、`perception_engine.py`、`frame_tags.py`、`tsr_queued_runner.py`、`batch_walk.py`。整树覆盖会混入其他改动。渲染回放若走到 pipeline6，须复核现场版本。

## 只读复验

在已核实的本机工作树执行。服务端仅从标准输入读取脚本，结果写到本机控制台。工具按固定清单计算字节摘要，拒绝跳转链接、特殊文件、非预期根卷和被其他挂载覆盖的检查路径。权重只分块算 SHA256。它不导入生产代码，不连接数据库、模型服务或 HTTP，不遍历网盘、原图或标注。测试只在本机工作树创建临时合成数据。

~~~powershell
python -I -B -S -m unittest discover -s tests -p test_rc11_live_inventory.py -v
Get-Content -LiteralPath tools/rc11_live_inventory.py -Raw -Encoding UTF8 |
  ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ClearAllForwardings=yes root@10.2.248.34 python3 -I -B -S -
$LASTEXITCODE
~~~

[工具与完整固定摘要清单](../tools/rc11_live_inventory.py)覆盖 51 份文件，实测全匹配。退出 0 表示本次范围内检查一致且没有识别到活动，2 表示漂移、历史异常或检查不完整，3 表示观察到相关活动。SSH 异常须另行排查。任何退出码均不包含上线授权。采集是顺序读，无法排除并发变化。没有检查常驻进程已加载的代码、RPC 服务实际驻留权重、未列举的训练依赖和缓存框内容。

历史记录树 SHA256 为 `cea329995411e44809c9d85261b871fec31badfb688b1b6bfe4dc6f776d509df`。24,836 份缓存的文件名集合摘要为 `872c468dd95f99af98acd7a85fb409aa16cf4ecd0e8ce9e22b5b5ae89b7e196f`。工具检查记录标识、版本、国家格式、源图摘要字段和缓存索引关联，报告数量下降与等量替换。新增记录后总量上升可能掩盖旧项变动，发布期间应暂停新任务准入并对比前后两次聚合摘要。不要为补齐历史重建、删除或改写记录。

## 权重及推理依赖

下表中 `R` 为 `/data/models/tsr_sign_global/runs/rc10_1228`，`A` 为 `R/serial1/rc10m`，`Q` 为 `/opt/ue5_releases/qc3-dual-20261229-01`。均实测位于本机 ext4 根卷 `/dev/nvme0n1p2`。

|文件|SHA256|
|---|---|
|`A/fit/fit/weights/best.pt`|4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7|
|`A/policy/policy.json`|acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e|
|`R/heads1/frozen.json`|bce91f1a8e6a8fe34bf6c59b52e3dc0fbebca4714c6084ee6adde76937362b81|
|`R/heads1/face64.npz`|5838c812558d1217297eb9a9633afd110cffd7961cebe73ddb3af7ea64f12f0a|
|`R/heads1/surround64.npz` 与 `surround.npz`|17a953ab9ec2a4e43b9ea63e5b1310e17c880d1df461abbbb5c68003e1017978|
|`/opt/ad_mining/tsr_sign.pt`|4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd|
|`Q/qc3.pt`|5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9|

`tools/rc10m_infer.py` 的版本为 `rc10m-front-v1-4178ea42ca6b-acb72cb22996`。子进程核验权重、策略、头清单和每张图片的字节摘要。策略内 cut 为 0.30，实际选择候选时改为 0.001，support 0.4、face 0.5、isolated_tile 和 surround 均为 0。最终国家阈值在父进程应用。推理调用 `infer(net,image,1536,0,'tiles')`、`single_front=True`、`attach` 与 `select(..., WEIGHT)`，持有训练互斥锁。依赖 RC10 Arm、RC8 forward/eval/features/face、tsr_training_guard、tsr_country、Ultralytics、Torch、OpenCV、NumPy、Pillow。外部源码检索顺序以 [推理脚本](../tools/rc10m_infer.py) 为准。线上逐图 attach，实验 [rc11_forward.py](../tools/rc11_forward.py) 每批至多八张，切换前应核对同图、同分、同框及阈值附近决策。

## 两条筛帧路径

1. 独立页面 `/static/tsr-loop/index.html` 向 `/api/tsr/prescreen` 传 `dir, conf, min_px, limit, pin_class`。国家由 `pin_class=RC10M:RO:DEFAULT` 表达，手调阈值省去末尾 `:DEFAULT`。大写 `AUTO` 从目录推断并取默认值。服务端创建十位十六进制任务号，由 `prescreen_yolo.py` 识别前缀。其他前缀会走通用代码，新增入口必须防止误路由。现场默认解释器为 `/opt/ad_mining/venv/bin/python`，检测缺失该解释器时回退到 python3。
2. 通用 `frame_screen.py` 的标牌检索使用 `tsr_mining.contract()`、`tsr_hub` 和 `tsr_sign.pt`。现场 2 份当前 `tsr-mining-1.0-rc3`、1 份历史 `tsr-global-v2-primary-1.0`、1 份特殊 RC10M 回放均在 review，只有 1 份当前任务标记可恢复并有断点文件。恢复依赖路由、服务身份、查询键、任务和已扫数量，不能修改 `tsr_mining.py` 后沿用旧断点。历史 RO 由 `/opt/ue5_releases/tsr-countries-20261228/stage/rc10m_replay_task.py` 另行发布，`resumable=false`。这份程序会写扫描历史、标签库和两个入口的状态，现场 tools 下没有这份脚本，禁止拿它做探针。

国家、缓存和任务的具体约束如下。

- `S:` 已核实映射到 `\\192.168.20.206\logs_new`，服务器为 `/mnt/logs_new`，CIFS 永远只读。现场 `normalize_net_path` 仅显式登记 V/W/Z，直接传 S 盘会把首级目录当共享名。使用核实后的 Linux 挂载路径。目录按相机与分辨率预先分开，同场景有 2M 时优先取 2M，不重复挖掘 8M。独立检测按排序递归读取 JPG、JPEG、PNG，跳过链接和隐藏子目录，不自动区分 2M 与 8M。
- `countries.json` 规定 BR/DE 0.85，AT/TH 0.92，CZ 0.90，RU 0.47，SK 0.74，RO/ID 走通用 0.89。检查根路径及各图片父目录与 ISO 国家一致。以上九国为 existing。其他国家仿真须有 `task_reviews/tsr_rc10m_<task>.json` 中逐帧 approved 且 note 等于 `国家:原图SHA`。issue 一律拒绝。无同国可用素材只检测。
- 网页默认 100 张、最短边 24，worker 接受 1 至 3,000 张、阈值 0.01 至 0.99、最短边 16 至 512。`std_shape` 另要求短边至少 24、宽高比 0.85 至 1.18 和形状确认。仅有命中框不会产生可仿真记录。
- `/data/avsynth/state/rc10m-loop/<VERSION>/<原图或最终JPEG的SHA256>.json` 保存应用国家阈值前的框和分数。命中时不启动模型，不重新核验模型文件。未命中时按需启动推理并临时文件原子替换。独立检测创建版本目录，子进程把 YOLO 配置指向同根 runtime。有效帧另写 `jobs/rc10m_<task>_<六位序号>.json`。其他自动缓存必须在发布前确认仅落本机。
- 页面恢复依赖 `/tmp/prescreen_prog_<task>.json` 与 `/tmp/prescreen_<task>.json`。选帧仿真从结果中重取路径，只传 stem、path、seq，另传国家与素材。worker 再从 jobs 检查 stem、路径、国家、原图 SHA、尺寸、模型和审核。不能只改 stem 前缀，否则可能落到普通检测逻辑。网页最多选 100 张。`render_selected` 按秒命名，`derive_sim` 复用 `<task>_sim`，都可能复用已有位置。不要对历史任务重发。

## 仿真与 QC3

- 默认素材目录 `/data/tsr_library_v2` 可由 dashboard 配置覆盖。复核原图形状和素材后最多尝试五次。`tsr_sign_render` 可走 tsr-sim-2.0.0、TSR 1.10.0 或 pipeline6，受形状、环境和拟合结果影响。按 JPEG 95 编码并解码验收，保存相同字节。输出位于 `/data/render/tsr_v3_10/walk_<tag>`，包括逐帧标注、进度、summary 和 qc3_routes。检测记录和输出的路径都应保持原样。
- 原独立 QC 使用 `auto_qc → perception_rpc.detector`，配置有端点时走 RPC，否则本地 YOLO。磁盘声明为 perception-v5.3.0。短边 24、像素边缘和亮度上限各 38、定位置信度 0.35、IoU 至少 0.50。像素通过但定位未命中时再用整图 1280。failed 阻断，unchecked 保留独立状态。另用原 RC10M 按记录 cut、IoU 至少 0.50 对最终 JPEG 逐目标一对一复检。
- 仅方牌且原 QC 为 unchecked/no_matching_detection、像素明确通过时尝试 QC3。独立 CPU 子进程按任务复用，临时目录在 /tmp，核验权重、JPEG 和类别表，先裁剪 960 后整图 1280，置信度至少 0.75、IoU 至少 0.50。同图整图结果在子进程内复用。candidate 要求双命中、无冲突和缺陷、QC3 类别不含 2 或 5。缺陷提示或未命中可暂存，不可用或冲突等走异常。分流不改变原 QC、语义或训练资格。
- `Q` 内两份清单、发布脚本、五份 stage、两份 before 均已按固定 SHA256 实测复核。before 对应更早的国家版入口，恢复它会撤销 QC3。不要用旧发布脚本回退 RC11。

## 最小切换与回退方案

1. 若[评测](rc11-report.md)没有在指定国家和面板证明收益，保留 RC10M，生产改动为零。核对独立图级和框级 P/R、可仿真绝对数、最终 JPEG 与独立质检结果。分清探索阈值与独立验收。不要把回检命中率当实采精确率。
2. 如候选通过，仅为获批国家的新任务启用。先将完整权重、融合策略、特征头和推理代码固定在独立版本目录。保留原 `rc10m_infer.py` 及其缓存。以权重、策略、头、推理代码和后处理的完整摘要生成新缓存版本，将选择策略、国家与阈值快照写入新任务。单独保留原 JPEG 复检模型和原 cut，明确区分检测 cut 与复检 cut。
3. 先在隔离环境验证缺依赖、缓存命中与未命中、历史与新任务恢复、跨国拒绝、未知版本拒绝、混合任务拒绝、QC3 异常分流和回退。优先保留原 API、前缀和 stem。可让 `rc10m_loop.py` 仅在新任务开始时读取一次策略，按受控版本表选择推理器并恢复旧记录。渲染器须显式记录实际检测身份，避免把 RC11 结果标成 RC10M。若仅改阈值且原始候选算法完全相同，可复用原始分数缓存，仍须隔离策略身份并保留原复检阈值。
4. 取得上线授权后再暂停新任务准入并等在途任务自然结束。重新核验清单、队列、实验进程和本机输出卷，按现场字节保存独立 before/stage 清单。先装可兼容新旧任务的读取端及依赖，默认仍选旧版。核验后原子切换新任务选择配置，最后更新页面标识。保持常驻 dashboard、通用筛帧、原 QC 和 QC3 不变。单文件原子替换不能保证整组同时生效。
5. 发生偏差时先关闭新任务选择，保留可读两版的兼容层、已创建任务、权重、素材、缓存和审核记录。无在途任务后按本次清单逐文件核对，只有当前摘要仍等于本次发布内容时才可恢复对应 before。出现额外漂移就停止覆盖。已产生的新任务仍需要兼容读取端，不可直接撤销全部依赖。前后对比历史摘要和独立 QC 不变项，未经明确批准不动数据库或历史输出。所有网盘始终只读。
