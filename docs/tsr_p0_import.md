# TSR P0 只读导入

在原 Linux 挂载点使用，图片路径、任务目录配置和传入的根目录必须一致。只读取指定清单，不遍历目录，不做补检。调用方负责从受信的状态目录提供原始导出、审核文件及独立确认的任务号、根目录、国家、版本和阈值。导入器不能证明一整套同时被篡改的导出真实可信。重跑时传入首次保存的 snapshot，避免接受替换后的同名导出。使用仓库的 rc10m_countries 规则和系统 ISO JSON，判形使用 batch_replace.std_shape。

## 接口

在 tools 位于 PYTHONPATH 时可直接交给现有 prepare。任务目录另选空目录，避免与原始数据或状态目录重叠。

```python
from tsr_p0_import import import_frames
from tsr_p0_run import prepare

frames, info = import_frames(
    source, root=root, country=country, source_job=job, model=model, cut=cut,
    min_px=24, screen_dir=None, prescreen_file=None, reviews=reviews_dir,
    expected_snapshot=None)
prepare(run_path, frames, info, size=100)
```

source 和各目录接受 Path 或字符串，root 必须是绝对路径。测试可额外传 std_shape(image_bgr, box)。返回值 frames 为 manifest.make_frame 的标准列表，保留不可用邻框。info 含 source_job、model、country、cut、min_px、inputs（元数据文件路径到 SHA-256，缺省审核文件记 null）、snapshot、scanned、excluded、valid、detected、boxes、candidates 和 stages。计数分母是本次输入清单，不代表上游遍历总数。没有可执行框的帧计入 stages.unusable。整池无可执行帧、任何越界、冲突、缺证、驳回或源变化会抛异常，调用方应终止，不允许回退为扫描目录。

CLI 的 source 和 output 是两个位置参数。output 是独立快照目录。成功时 stdout 返回 JSON，pool 为 freeze_pool 发布的 CLEAN_P0 文件路径，info 同上。可追加 --expected-snapshot HASH。以下为参数示意，环境变量由调用方指定。

```sh
python tools/tsr_p0_import.py "$POOL" "$OUT" --root "$ROOT" --country "$CC" --source-job "$JOB" --model "$MODEL" --cut "$CUT" --screen-dir "$SCREEN"
python tools/tsr_p0_import.py "$PRESCREEN" "$OUT" --root "$ROOT" --country "$CC" --source-job "$TASK10" --model "$VERSION" --cut "$CUT" --min-px 24 --reviews "$REVIEWS"
python tools/tsr_p0_import.py "$CLEAN" "$OUT" --root "$ROOT" --country "$CC" --source-job "$TASK10" --model "$VERSION" --cut "$CUT" --prescreen-file "$PRESCREEN" --reviews "$REVIEWS"
```

## 证据与限制

- SK_OTHER_SIM 必须给 --screen-dir，读取 status.json 的 config、rows.json、approved.json 和 excluded.json。核对完整任务号与短前缀、非空 labels、纯 OTHER、原框、score、det、图像摘要、尺寸、policy、detector 和每个 hit.source。保留真实模型名。不能确认模型版本的旧任务会被阻断。新国须在 approved 中，excluded 优先。
- 普通 CLEAN 只选择 frames 的精确路径，必须另给一套 screen 或 prescreen 证据。mining_bridge 的 boxes 仅是历史提示，不作为模型输出。没有原摘要的路径列表以可信检测明细中的摘要为基准，无法追溯检测前的变化。已有 targets 时逐项比对，CLEAN_P0 还要验证快照 ID。重导冻结文件仍需原证据，以复核当前审核状态。
- RC10M 直接给 prescreen 结果，或通过 --prescreen-file 关联 CLEAN。--source-job 是十位小写十六进制 task，--model 是 rc10m_infer.VERSION。普通任务必须 ok 且完成，回放格式用顶层 task 与完成计数验证。--reviews 指向可信 task_reviews 目录，读取 tsr_rc10m_<task>.json。旧国允许无记录，issue 阻断。新国或任一 review_required 为真时逐 stem 核对 approved 和 COUNTRY:sha。回放任务走此入口，以免丢失 stem。CLEAN 所关联的 prescreen 整批会检查审核。
- 只接受原图绝对路径及 JPG、JPEG、PNG。拒绝符号链接跳转、无用数据目录和跨国路径。缺少路径可推断的相机、毫秒时间时须有明确 camera、timestamp_ms。按原始方向解码，重验 SHA、尺寸、框、分数和判形。cut 范围 0.01–0.99，min_px 范围 16–512。审核和输入摘要反映导入时点，执行前如需最新状态应重新导入核对。
- 合成测试命令为 python -m unittest discover -s tests -p test_tsr_p0_import.py。测试替换 ISO 与国家规则，不访问线上目录。
