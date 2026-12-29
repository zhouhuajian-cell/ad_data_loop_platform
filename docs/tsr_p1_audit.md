# RO P1 离线账本审计

在封存的工作目录中运行，ROOT 指向 RO-890de4a3-P1。仓库内将 code 换成 tools。Python 3.8，依赖标准库、OpenCV、NumPy 和同目录的 P0/P1 模块，包括 tsr_p0_audit、tsr_p0_package、tsr_p1_batch 及其导入项。

```sh
python -B code/tsr_p1_audit.py ROOT
python -B code/tsr_p1_audit.py ROOT --package PACKAGE --selection chosen.json
python -B tests/test_tsr_p1_audit.py
```

ROOT 需有 job.json、selection.json、materials.json、pools 和 queue.db。保留相邻 WAL。父目录需有 screen.json、tracks.json、history.json、suppress-samples.json 和完整 scan JSON 分片。P0 按 tsr_p1_sources.BASE 使用已封存基线、回执和素材账本。根据扫描账本重建候选和目标，并在临时目录复验 SQLite。只读取 JSON、数据库和交付目录文件，不打开原图、素材、尝试 JPEG 或模型。

标准输出为一行 JSON。通过返回 0，失败返回 1 并报告首个错误。counts 区分尝试次数、已渲染尝试、已渲染帧、渲染对象和终态通过对象。reasons 统计终态原因。retry_same_target 按先前尝试的目标计算，retry_same_rendered_target 只计先前已渲染的目标。计数器缺项为零。

recovery 对 P0 通过帧使用最终替换对象，对 P0 失败帧使用历次尝试目标。same_target 表示至少命中一个相同 target_id，other_target 仅同帧，missing 表示本集合没有该帧。same_objects 按目标计数。另按 P0 历次实际渲染对象统计 same_rendered_target 和 other_than_rendered_target。new_frames 表示 P0 队列之外的帧。package.recovery 单独统计交付集合。

PACKAGE 指向以 manifest 摘要命名的 prelabel 目录。先核对每帧 JSON、XML、胜出记录和轨迹，再调用 P0 readback 复验交付 JPEG、摘要和文件集合。record 允许新增顶层追溯字段。仅检查实际替换对象的轨迹唯一性。可选 chosen.json 是无重复 frame_id 字符串数组，忽略顺序，必须与包集合相等。省略则只要求通过集子集。

审计检查双模型命中、像素和视觉风险记录的一致性。RO 未核验的细类可入预标包。QC3 只作复核线索。账本无法独立证明模型实际执行、未替换区域像素保持或原牌语义正确。检查回放、重试顺序约束、模式和素材资格，不重演动态素材排名、重试穷尽性或交付质量排序。需要外部可信入选清单才能发现漏交。
