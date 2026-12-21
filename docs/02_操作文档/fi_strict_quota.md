# 芬兰 TSR 定额跑批与复核

FI 是通用 TSR 的配额配置，版本由运行时写入。每类 50 个标牌，合计 1000 个标牌，多牌图只计一帧。形状分布为圆形 450、八角 50、方形或矩形 250、正三角 250。

## 任务中心

在 TSR 任务中心选中芬兰，填写底图目录，清空数量和指定标牌，点击「导入配额」选择 config/fi_strict_20x50.json。其他国家可使用同样格式，或直接输入类似 `{"speed_limit_20":1}` 的 JSON。类别必须能唯一对应所选国家的本地素材。留空按普通批量策略执行。

POST /api/tsr/walk 接收 root、country 和 quotas。在线任务读取指定目录，使用本机素材库，导入配置只读取国家、类别和数量。每一张通过质检且成功写入图像、预标注与记录的图按实际合成标牌数量计数。缺额写入 distribution_stats.json 的 missing，任务标为失败，禁止整包交付。缺原始 XML 的预标注不具备训练资格。

## 离线预扫描运行

在服务器项目根目录使用以下命令。运行账户需要能读取槽位、原图、素材、检测权重并写入实验目录。代码依赖项目内 tsr_shape_guard 和 pipeline6、OpenCV、NumPy、Ultralytics，使用服务器已有的 Python 环境。

~~~bash
/opt/ad_mining/venv/bin/python tools/tsr_quota_entry.py config/fi_strict_20x50.json
~~~

每次创建独立的 tsr_ 随机目录，位于 /data/avsynth/experiments/tsr_crossshape_test。旧 quota_scheduler.py 入口安装相同的启动脚本。历史任务和线上发布目录不作为输出。禁止复用已有目录。单独冒烟测试可指定新路径。

~~~bash
/opt/ad_mining/venv/bin/python tools/tsr_quota.py config/fi_strict_20x50.json NEW_REVIEW_DIR --quota 1
/opt/ad_mining/venv/bin/python tools/review_tsr_quota.py NEW_REVIEW_DIR NEW_AUDIT_DIR
~~~

## 输入与判定

- 配置列出槽位版本、素材相对路径、SHA-256 和真实外轮廓。素材根目录为 /data/tsr_library_v2，检测权重为 /opt/ad_mining/tsr_sign.pt。Git 不含原始数据和权重。
- 底图扫描结果可能互相矛盾。用图像内容去重，保留实际选用的槽位文件。红色八角和圆形轮廓有独立冲突检查。方牌按四角投影，三角按顶点拟合，圆形和八角沿轮廓框定位。方牌首轮失败时用分通道轮廓再试，仍需满足同样的覆盖率和邻牌保护条件。
- 预留 guide、signal、crosswalk、aux、supplement。每帧其他目标一起规划。任一计划失败不扣配额。原图和成片都做全帧检测，检测器异常终止。检测框与规划区域重合只代表位置证据，不能证明类别或视觉无缺陷。
- review/progress.json 记录缺额与失败计数，rejections.jsonl 记录进入合成规划后失败的尝试。重试也计入尝试数。annotations 中 objects 为仿真标牌，existing_objects 只保留未换槽位。auto_checked 未经人工完整性验收。
- audit/review.html 可离线筛选对照，audit/misses.json 列出成片检测未命中。命中指单次全帧检测置信度至少 0.35、框 IoU 至少 0.5、一框只匹配一次。统计结果不代表语义准确率或视觉合格率。原始标注框与最终标注框 IoU 低于 0.65 会报告偏移。
- 进程正常退出仅表示生成和检查完成。release_ready 始终为 false。严禁仅凭配额或命中率发布。交付前核对漏边、同杆双牌、方向、亮度、真实标签完整性和缺额。旧版 ALPHA 目录不能当作复核后的正式版。

## 上线检查

服务器 auto_qc.py 的 qc_check 使用原始默认阈值，所有最终标牌计入分母。Gate1 检查轮廓，Gate2 检查边缘亮度跳变，Gate3 检查原图与成片亮度差。too 为尺寸过小。每个目标仅记录第一个失败原因。报告中 auto_qc_rate 是质检通过率，detector_recall 是检测框匹配率。两者不可混用。source_xml_present 仅统计原图旁同名 XML 文件是否存在，不证明标签正确。

脚本在配额、文件结构、图像来源、标注框冲突、弱变化等检查失败或自动质检低于 90% 时返回非零。通过以上检查后仍需人工抽验，严禁将 auto_checked 标成 verified。离线预扫描和在线任务共用轮廓拟合、光照、邻牌保护和 XML 处理函数。离线复核目录不会自动发布到生产。

## 扫描版本与回归

同一图像路径的多个版本按框 IoU 至少 0.80 对齐，以编号较高的已知形状优先，保留 shape_evidence。图像内容相同的文件最多录用一次。扫描路径必须存在且含标注。启动时将各版本文件数和形状更新情况写入 scan_inventory.json。回归用例包括 1785290331.808 的蓝色圆牌、1785591048.022 的 STOP 和同杆邻牌。

~~~bash
python -m unittest discover -s tools -p test_fi_strict_quota.py
~~~
