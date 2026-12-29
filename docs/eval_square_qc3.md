# QC3 独立实拍验证

仅由总控在训练完成后运行。PowerShell 的 $private 指向已存在的本地私有目录，$sha 为训练交付的 best.pt 小写 SHA256。

```powershell
python -B -m unittest discover -s tests -p test_eval_square_qc3.py
python -B tools/eval_square_qc3.py $private --weight /data/models/tsr_sign_global/runs/qc-square-20261229/best.pt --sha256 $sha --output qc3-holdout.json
```

SSH 通过 stdin 运行，临时目录隔离配置、权重副本和缓存。只用本地 YOLO，持有 training_lease 后在 GPU 0 串行运行两臂，核验基线和候选摘要、detect 任务、七类顺序。只返回汇总，独占创建 JSON。失败不输出部分成绩。训练目录须有 train-sha.txt 和 sources.json，脚本校验训练集合一致，再排除两者包含的全部源（含选模 val）。面板按 sha、source_sha、pixel_sha 的可用值排重，v3 val 按文件名和文件字节摘要排重。两臂共用同一有序清单，cohort 为清单摘要，每次读取核对图像 SHA。不能排除未记录的重编码、邻帧、基线历史训练重合。

## 读数

- audit 给出排重情况。面板初始 native 341、external 718，其中 RO 120 和 38，另含 AT、CZ、DE、SK、RU。分国家、来源查看 baseline 和 candidate。不要重复累加 square 子集。
- front 为正面目标，ad 为广告负框，rear 为背面干扰框，ignore 不计。boxes 为短边至少 24 像素的分母，square 宽高比在 0.8 至 1.25。每个模式的命中数除以 boxes 为正框定位率或负框误放率。每个目标单独匹配，可共享预测，不能解释成检测器一对一召回。更小框仅给出分组下各类型 small 数量及 small_full 命中数。
- 四种标签均空时计 empty_labels。empty_with_predictions 和 empty_predictions 分别为全图有检出帧数和检出框总数。排重前 native 有 106 个空标注帧、103 个广告框、120 个背面框，external 有 2 个空标注帧且无显式负框。空标注可能漏标，不能当成已确认误检。未匹配背景不作负框。
- crop 外扩 35%，wide 外扩 150%，长边至少 320，推理尺寸 960。full 全图 1280。任意类置信度门槛 0.35，取最大 IoU 达 0.5。crop_then_full 只在裁剪失败时用全图结果，crop_then_full_then_wide 再补宽裁剪。为独立分列，所有分支均计算。只测检测器定位，不运行合成像素门，不使用 RC10M。
- v3-ro 的 val 按 SHA 文件名顺序，每类取最多 64 个合格近方框。val/guide 等组的 correct 是定位且语义正确数，accuracy 分母为所有入样框，conditional 只看已定位框，无定位时为空。配置有七类，8,701 份标签只观察到 0–4，无 signal 和 crosswalk。未出现的组无样本。该分层小样本无法推断总体类别准确率，也不验证特定合成素材。
