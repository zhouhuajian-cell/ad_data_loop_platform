# RO P1 业务净增对照

合入后由总控在队列关闭并完成 WAL checkpoint 后运行。仅需 Python 3.8 标准库。

```sh
python -B code/tsr_p1_compare.py ROOT PACKAGE
```

ROOT 为 RO-890de4a3-P1 作业目录，PACKAGE 为最终 prelabel 的 manifest SHA256 目录。P0 固定使用 tsr_p1_sources.JOB 同路径。测试可调用 compare(root, package, p0) 传入三个 Path。两代作业需 job.json、queue.db，P0 另需 frame-trace.json，P1 另需 selection.json。若 ROOT 同级存在 screen.json、tracks.json 则使用，按 job.bindings 校验已有绑定。工具只读，标准输出为一份汇总 JSON。队列不完整、P0 追踪摘要不符、包摘要或入包编辑与队列不符等会报错退出。

## 统计口径

- p0 取 P0 通过集。passed 取 P1 通过集，package 只取 manifest 指定且逐帧 JSON 核对过的通过子集。两者均相对 p0，total 是本集合，gained 是新增帧，lost 是流失帧数，retained_changed_image 是保留但成图摘要变化。net_frames 与 net_edits 分别计算净帧和净编辑。目标增减按帧与 target_id 联合键。每千产出分母统一使用两代 job 一致的 valid。
- geometry_inputs 取 P0 最终原因 face_geometry_unverified 的全部帧。geometry_unselected 与 geometry_failed 分列未选和选后失败。geometry_usable_targets 为原可用目标数，geometry_selected_usable 和 geometry_selected_other 为 P1 选项数。geometry_same 至少命中一个原 usable 的相同 target_id，geometry_other_only 只命中该帧其他牌。混合帧归 same，另计 geometry_mixed_frames。两类 profile 包含所属帧全部编辑，精确目标数看 geometry_same_targets 和 geometry_other_targets。原可用并不证明该目标曾单独触发几何失败。
- sources 按 P0 最终原因或新增来源 stage；非 P0 来源仅覆盖已选帧。batches 按 P1 batch_id，因此不含未选 P0。两表 gained 和 lost 按最终包。regressions 是 P0 通过但 P1 未通过的原因，excluded_after_pass 是通过后未入包的汇总，无法推断剔除原因。
- modes 按帧，shapes、transitions、materials 按编辑。transitions 从原始形状到成图标签。top1_share 为最大材料份额，hhi 为按材料名份额平方和。tracks 为已知轨迹数，repeated_tracks 为多次出现轨迹数，extra_edits 为每轨迹超过一次的编辑总量，保留样本占位轨迹和未知轨迹计入 untracked。轨迹是估计值。
- source_score、rc10m、fit 分别汇总原检测、成图检测、screen 几何拟合置信，列已知数、缺失数、最低值和均值。拟合证据不代表实际采用 refit。无真值精度结论，不读取或验证图片和 XML，不替代验包。

仓库根目录合成测试命令为 `python -B -m unittest discover -s tests -p test_tsr_p1_compare.py`。
