# RO 方牌独立质检复现（8af226e）

## 结论

50 个目标来自 48 张不同 SHA 的原图，按目标配对。F06 的像素检查全部通过，主要损失出现在独立检测。生产紧裁剪对原图和 F06 都是 0/50，降至 0.01 后也只有原图 1、F06 0。全图补检原图通过 27，F06 通过 5。逐目标两者都通过 2、仅原图通过 25、仅 F06 通过 3、都失败 20。原图换回检测框或先重编码 JPEG95，再用渲染框检查，两组通过集合都与原图渲染框完全相同。这个样本里，坐标选择和单独重编码解释不了主要损失。

F06 全图 conf 从 .35 探至 .01，IoU ≥ .5 的目标由 5 增至 32，原图由 27 增至 39。保持 .35 仅将 IoU 放宽到 .4，五素材均没有新增通过。F06 的 45 个失败中，27 个有低分匹配，6 个两路均无候选，另 12 个有候选但未达 IoU，其中 8 个甚至与目标完全不相交，仅 4 个有局部重叠。不能把其他路牌误计为目标定位偏差。

同样保持 .35/.5，将裁剪每边外扩从长边的 0.35 倍增加至 1.5 倍，F06 单独裁剪通过 50，原图 48。上下文和目标相对尺度同时变化，无法分离效应。F06 宽裁剪匹配全部为 warning，生产全图救回的 5 个全部为 prohibition。质检只看空间重叠，不校验语义。与清单 RC10M 同时通过的 F06 从生产 4 个变为宽裁剪模拟 36 个。没有负样本或独立语义标注，无法估计误放率，不据此建议修改阈值。

## 五素材计数

每行 50，像素失败优先，其余按生产裁剪通过、全图救回、低分匹配、定位未达标、完全无候选互斥归类。定位列括号为其中有正重叠的数量。末列只统计像素通过且宽裁剪匹配。生产裁剪通过及推理异常均为零。

|素材|像素失败|全图救回|低分|定位未达标|无候选|宽裁剪|
|---|---:|---:|---:|---:|---:|---:|
|F06|0|5|27|12 (4)|6|50|
|P49|14|8|21|7 (7)|0|21|
|P17|17|1|15|17 (12)|0|33|
|F13|4|0|5|41 (35)|0|29|
|F27|21|1|5|23 (23)|0|17|

F06 配对明细如下，行是原图渲染框，列是 F06。

|原图 / F06|救回|低分|定位未达标|无候选|
|---|---:|---:|---:|---:|
|救回|2|20|4|1|
|低分|3|5|3|1|
|定位未达标|0|2|5|3|
|无候选|0|0|0|1|

## 运行与证据

确认远端 GPU 空闲后，在仓库根目录执行：

~~~powershell
python -B -m unittest discover -s tests -p test_ro_square_qc.py
python -B tools/ro_square_qc.py
~~~

只读 LOCALAPPDATA 下 TSR-PR/shape-1229 的 replay570.json 和 multi-platform.json，按 index、sha、box、shape、asset 和 attempt 校验。独占新建同目录 square-qc.json，已有文件会拒绝覆盖。复用 ro_jpeg_model 的 remote 临时环境、training_lease 互斥及 trial 单框 JPEG95。当前 perception_pipeline 默认使用服务套接字，本次仅在隔离解释器内将 service_endpoint 置空，使 auto_qc._get_model 经 perception_rpc.detector 本地 YOLO 分支加载，未调用在线服务。核实 cuda:0、detect、/opt/ad_mining/tsr_sign.pt，SHA256 为 4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd。类别 0 至 6 依次为 speed_limit、prohibition、warning、mandatory、guide、signal、crosswalk。未核对常驻服务内存状态。250 条原图 SHA、渲染 bbox、jpeg_sha 均核验，pixel、status、reason 全部复现。

record 为真实 check_frame 单框记录。其余诊断绕过像素门，独立强制跑 crop（长边至少 320，双三次，模型 imgsz 960）与 full（1280）。original 为原图用渲染框，detection 为原图用原检测框，jpeg_control 为原图 JPEG95 用渲染框，rendered 为合成 JPEG95 用渲染框。wide 和 original_wide 是加宽裁剪。prod 和 low 为两次推理；top 是最高分，closest 是最大 IoU，match 是 IoU ≥ .5 中最高分，at40 表示有 .35/.4 匹配。空值表示该条件无候选。result 中 localization 表示存在候选却没有低阈值空间匹配，包含零重叠。原图对照只测模型，不把未修改图像送入合成像素门。RC10M 字段来自清单，未重新推理。
