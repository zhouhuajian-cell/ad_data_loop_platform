# P1-06 同帧人工回流

仅在受控离线目录运行。新旧批次均先统一为 P0 schema 1 prelabel 摘要目录，可一次传多个目录。按包执行 readback，拒绝重复原图。调用方须先排除盲审和未授权帧，独立核准包清单，保证目录不可被并发修改，路径及父目录为可信本地文件。工具不搜索数据。

~~~sh
python -B tools/tsr_p1_returns.py pending OLD NEW --sources sources.json
python -B tools/tsr_p1_returns.py checked OLD NEW --sources sources.json --returns returns.json --approved approved.json --reviews reviews.json --confirmed confirmed.json
python -B -m unittest discover -s tests -p test_tsr_p1_returns.py
~~~

Python 接口 run(packages, output, sources, returns=None, approved=None, reviews=None, confirmed=None) 接受已解析 JSON，返回 summary。每次使用新输出目录。

* sources 是数据管理员独立提供的 frame_id 到原图绑定的映射。值为 tsr_p1_truth_search.candidates 返回的单帧元数据（frame_id、source_job、camera、timestamp_ms、width、height、path_sha256）加原始绝对路径 path。路径字符串必须和包完全一致，path_sha256 为其 UTF-8 SHA256。只从该白名单读取原图，复核字节 SHA256 等于 frame_id 和解码尺寸。原图证据失败只记缺口。
* 仅将 tasks 目录交标注员。frames.json 数组为上述元数据去掉 path，按 frame_id 加 .image 后缀读取原始字节（按内容解码）。不含模型提示、合成图或建议框。原始文件自身可能有 EXIF 等元数据，须在可信环境使用。
* returns 和 approved 完全沿用 [真值搜索](tsr-p1-truth-search.md) 的数组与独立审批映射。全帧复核员需核实人工来源、完整性及漏标。每个对象 category 使用正式类别名，bbox 为整数半开 xyxy。空帧可登记但无法匹配替换。
* reviews 是另一位语义复核员的记录数组。每项严格包含 frame_id、review_id（与原审不同）、truth_sha256（对应 approved 值）、image_sha256 和 json_sha256（对应包 manifest 帧条目）、shapes（按原标对象顺序逐个确认形状）、replacements（按 record.objects 顺序逐个确认 target_id、source_bbox、bbox、class、shape、material，仅这六项）。复核需对照两图、素材、原标和类别字典，确认所有未改标志仍有效及图像关联正确。忽略预标自带的语义通过声明。
* confirmed 是独立核准方签发的 frame_id 到整条 review 摘要映射。两种审批摘要均为 json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() 的 SHA256 小写十六进制。审批表须由受信调用方通过独立受控渠道加载，禁止提交者自行提供。摘要无法认证身份或证明人工判断、完整性和 QC，工具不负责验签、权限管理或判定图像内容。外部未完成核验时不得传入审批表。留存所有输入供审计，formal truth.source 记录 review 摘要。

P0 按 source_bbox 与原标精确一一匹配且要求形状一致，禁止近邻猜测或移动原标。保留其余原标。缺证、错位或语义不符的帧进入 gaps.json，有可信原图则同时进入 tasks。合格帧按国家和相机分组，使用包内 JPEG 构建 formal 并回读，仅限单相机。summary.json 最后写出，formal 为子目录摘要列表。包损坏、重复或未知回流帧、组内重复 JPEG、文件错误等可导致整次失败，不消费失败目录。真实集成和独立复核由总控执行。
