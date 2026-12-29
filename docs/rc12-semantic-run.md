# 罗马尼亚 30 组牌面语义复查与第 86 页拦截

2026-12-29 在本机实跑。30 组专项样本中，16 组均有行人过街图案，14 组红圈数字牌均改变数字。另取 P1 第 86 页作已知冲突对照，排除在上述分母外。结论仅针对每张图的一个目标，来自 AI 看图和自动图像比对。没有人工真值、全帧召回或训练资格。

## 看到了什么

|原牌可见数字|合成牌可见数字|组数|
|---|---|---:|
|50|30|5|
|70|50、60、80|各 1|
|100|80|3|
|100|90|2|
|130|110|1|

红圈数字牌记录为 speed_limit，牌面未明示单位，unit 为 unknown。changed_value 只比较可见数字，不能作为现场合法车速或允许改变道路规则的依据。过街牌记录为 crosswalk，value 和 unit 为空。consistent 表示可见功能和数字相同，未核验细节样式、道路适用性或逼真度。

[第 86 页](rc11-distortion.md)原牌为行人过街图案，合成图为蓝底 60。保留 visible_text 60，功能和单位 unknown，数值为空。过街图案消失足以判 conflict / lost_crossing，不推断蓝底牌属于建议或禁令。自动行人模板相关度从 0.7335 降至 0.3589。该例事先已知，不能当独立盲测。

## 来源、方法与复算

1. 以本地 ADLoop/platform/数据交付 下 RO-890de4a3-语义复核的 30 个帧编号及第 86 页定位。核对 P2-原标回流的 frames.json、原图 SHA256、P1 渲染摘要、专项 alternate 渲染摘要与 rc11-private/truth/final/evidence.jsonl。每对使用相同 source_bbox，仅将其用作裁片坐标。第 86 页使用 P1 渲染。
2. 先单独看原图裁片，原框向外加 4 像素，放大到 160 × 160，按页记录。保存原图判断后，按反序看合成裁片。两份记录均由同一 AI 逐牌读取，未以素材名或合成结果填写原牌。过街记 c，红圈牌记数字串，蓝底数字记 blue 加数字。两侧均以原图帧摘要索引。已有 original_independent 中关联 replacement_parent 的原图检测结果为 14 个 speed_limit、10 个 crosswalk、5 个 guide、1 个缺失。粗分类保留作对照。
3. [离线脚本](../tools/rc12_semantic_run.py)另取原始框像素，先独立处理所有原牌，再处理合成图。缩放为 80 × 80，偏蓝时比较程序绘制的三角行人图案，相关度至少 0.45 才提示过街。其余比对本机两种字体的 10 至 150 整十数字，多尺度、多角度最高相关度至少 0.5 才提示速度。这是为这批已筛选目标开发的辅助方法，范围有限，缺少其他牌类和通用红圈验证，不能直接用于全帧识牌。
4. 每侧自动候选与 AI 目检的功能一致 30/30，红圈数字一致 12/14。原牌第 60、705 页自动均给 130，放大复查均读 100。合成第 38、151 页自动分别给 80、10，放大复查读 60、90。保留 automatic 和对应分差。confidence 为约定等级，一致给 0.9，分歧给 0.75，功能未知给 0。上述一致数受同批开发和样本筛选影响，不能解释为识别准确率或概率。
5. 在本机工作树运行 python -B tools/rc12_semantic_run.py 和 python -B -m unittest discover -s tests -p "test_rc12_semantic*.py"。需 Python 3.12 以上、Pillow、NumPy、OpenCV、本机 Arial Bold 和 Arial Narrow，以及私有目录 ADLoop/rc11-private/rc12 下的 original_reviews.json 与 rendered_reviews.json。脚本重放已有 AI 记录并重新计算像素法。已有结果不一致时停止，不覆盖旧文件。

私有目录中的 original.png、rendered.png、mismatches.png 供目检。semantics.json 的 rows 为 30 条，negative_control 为第 86 页。实跑文件 SHA256 为 f73f03fe5476dd44cd23637a75d7cffae000546ae20a0a7e7252490bceb325b3。该文件为观察记录，不能当作[确认契约](rc12-semantic-transition.md)中的 reviewed 输入。数字单位仍需独立核验，保留 verified_truth 和 training_eligible 为 false。
