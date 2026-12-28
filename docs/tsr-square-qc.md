# 方牌离线复核

调用方将 JPEG95 交付图解码为 BGR，传入同一目标的独立质检记录和独立检测器。调用方可把 evaluate(image, obj, record, model, defects) 返回的 JSON 字典挂到 obj.square_qc。模块不加载权重，不写输入，不更改 frame_qc、RC10M 结果或训练资格。

## 判定顺序

1. 原检查 failed、缺少明确的 pixel_check.passed 布尔真值、缺陷列表格式错误或不符合下述路径时返回 blocked。
2. 原 passed 需有完整 model_check 类别、置信度和 IoU，置信度至少 0.35 且 IoU 至少 0.5，记录为 original。无需再次调用模型。
3. 仅 scene_shape 为 square 且原记录为 unchecked、原因为 no_matching_detection 时补检。以渲染 bbox 为准，每侧扩展长边的 1.5 倍，按图像边界截断，长边不足 320 时用三次插值放大。沿用 ro_square_qc.probe 的分轴逆映射，取符合上述双阈值的最高置信度框。RPC 和本地模型均可使用 predict，也支持仅可调用的模型。命中为 wide，无合格框为 missing，模型缺失、异常或输出损坏为 unavailable。
4. 在上述有效路径中，有缺陷优先 review_defect。仅 rc10m_check.matched 明确为 true 时，original 保留 original_pass，wide 进入 review_located。其余进入 review_missing，包括定位成功但 RC 证据不足的情况。

方牌命中独立检测器的 warning（全局标牌模型 class_id 2）标为 conflict，保留 class_id、iou 和 confidence。其他情况为 unverified，无命中时三个检测字段均为 null。语义仅作提示，宽裁剪无法证明素材正确或没有缺陷，任何补检命中都不能自动放行。

在仓库根目录运行模拟测试 `python -B -m unittest discover -s tests -p test_tsr_square_qc.py`。测试不访问真实样本、服务或模型权重。
