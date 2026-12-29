# P0 历史 QC3 转交与尝试审计

从仓库根目录运行 python -m unittest discover -s tests -p test_tsr_p0_routes.py。测试只生成临时图片与 JSON。

## import_routes(output_dir, frames, country, source_job)

传入已按原任务完成审核过滤的标准帧和完整任务号。目录只读，读取 qc3_routes.json、annotations 下对应标注、合成 JPEG、标准帧指定的源图，并校验存在的 summary.json。历史任务只保存任务前十位，完整任务号由标准帧绑定。标准帧如另带 index 或 stem 会核对，否则依靠检测摘要、路径和标注身份匹配。旧格式没有签名，无法识别所有证据被同时替换的情形。

历史渲染目录默认没有独立人工审核账本。调用方须先使用原任务的 check_review 规则过滤并排除其他批次已完成帧。可在离线副本根目录提供 tsr_rc10m_任务前十位.json，内容按 stem 映射到审核记录。issue 阻断整帧，显式 review_required 要求 approved 及国家与摘要匹配的 note。模块不访问线上任务或审核目录。

全局协议、任务清单不合法时抛出异常。每个路由 stem 只归入一次 retry_frames、exceptions 或 skipped，audit 保留索引、摘要与路由依据。重复索引、缺失路由、多个 stem 争用同一摘要、像素失败、异常路由或人工驳回均隔离。原通过及完成帧跳过。仅对原可用且独立检测未命中的 hold 和 candidate 打开 usable，保留其余框供邻框保护。引擎从原图重新合成，原通过对象的历史合成像素仍留在旧 JPEG，不会自动拼入新图。调用方按 frame_id 与任务账本去重，函数本身不写完成状态。

## consume_attempts(results)

按 frame_id 合并完全相同的终态，冲突或尝试序号不连续时报错。attempts 为所有尝试条数，auto_rework 为多次尝试帧数，rework_attempts 为追加尝试次数，rework_success 为最终通过的返工帧数。队列纯错误历史计入尝试和异常，不计作素材返工。passed、final_exceptions、terminal_rejected 三者之和为 frames。末次整帧或任一对象为 exception 时归异常，其余未通过归淘汰。qc3_counts 按对象跨次累计，audit 逐帧、逐次保留原因、输出摘要、素材计划及每个 QC3 对象证据。无 QC3 的尝试也保留。统计不改变资格，不触发提交。
