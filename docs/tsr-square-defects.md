# 方牌缺陷人工复核提示

调用 tools/tsr_square_defects.py 的 detect_defects(original, delivered, obj)。两图须同尺寸、逐像素配准，均为 uint8 H×W×3 BGR，分别提供原图和 JPEG95 解码交付图。obj 是映射，scene_shape 为 square 时检查，其他非空形状跳过。source_bbox 和 bbox 分别为原框与交付框，使用图内 xyxy 像素坐标，左上向下取整，右下向上取整且不包含。

返回英文字符串列表。有提示转人工，输入或处理错误也须核查。空列表只表示缺少提示，不能自动放行或替代、放宽任何既有要求。

| 原因码 | 触发依据 |
| --- | --- |
| yellow_edge_residue | 原框内靠近变化区的交付边缘有连续长条，前后均为饱和黄色且颜色变化小 |
| contour_distortion | 变化区主要外轮廓覆盖框宽高至少各 75%，凸包覆盖至少 55% 框面积，轮廓面积低于凸包的 78%，提示大幅凹陷 |
| fragmentation_risk | 闭运算后仍有两块各占框面积至少 12% 的变化区，沿一轴间隔至少 8%，另一轴各跨至少 55% |
| invalid_object | 对象非映射或缺失有效形状字符串 |
| invalid_image | 缺图、空图或数组类型、通道、维度错误 |
| image_size_mismatch | 图像尺寸不一致 |
| invalid_bbox | 任一框缺失、非有限数值、顺序错误或越界 |
| defect_analysis_error | OpenCV 处理异常 |

交付框短边小于 16 像素、两框无交集或框内最大通道差达到 42 的像素少于 28% 时跳过。差分只能近似替换轮廓。新旧图案同色、背景黄线、配准偏差可能误报，细裂缝、凸形拉伸、低对比残留可能漏报。阈值仅经合成图检查，未评估真实数据。

在仓库根目录运行：

    python -B -m unittest discover -s tests -p test_tsr_square_defects.py -v

集成版补充 24、42、60 三档像素差分，至少两档都有面积和深度足够的外轮廓凹陷才追加变形提示。色带检测增加原框边缘近邻的暖色残留检查。实测限制见 [回放结果](ro-square-v2-results.md)。
