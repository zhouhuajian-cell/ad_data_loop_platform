# TSR P1 合成投影回归

基线 395b3be。在仓库根目录运行以下命令。

```powershell
python -B -m unittest discover -s tests -p test_tsr_p1_projection.py -v
```

Python 3.14.7、OpenCV 5.0.0、NumPy 2.5.2 实测 7 项通过。测试文件通过 Python 3.8 语法解析，本机没有 3.8 解释器。仅用内存中的 BGR 帧和 BGRA 素材，不读样本、不写图、不启动模型。

## 接口与断言

- tsr_p1_screen.classify 识别红圆、红三角和含白三角的蓝方牌。蓝牌检查外框坐标及 blue_rim 证据。小框应弃权。
- tsr_p1_project.project 返回整帧与证据字典。正视、斜视覆盖圆、方、正三角和倒三角。检查 coverage ≥ 0.95、mask_iou ≥ 0.72、原图不变、中心变化及融合区外无改动。bbox 与 blend_bbox 用整帧坐标，face_hull 用融合区局部坐标。标签与合成外框逐边偏差上限 5 像素仅适用于本夹具，业务 footprint_guard 照常执行。
- polygon 拒绝过度透视。project 检查凹折、裁边、低对比、缺失或空 alpha、形状与方向冲突、轮廓覆盖不足的拒绝原因。
- Engine.apply 通过真实 protect_neighbors 检查相邻区域逐像素不变及侵入目标时拒绝。隔离两处随机种子设置。检查范围为编码前像素。
- tsr_p1_batch.execute 用替身提供图像、排序及失败的 attempt，实际调用投影。连续 pixel_check_failed 应交替 refit 和 relight，累计 12 次后失败。正常和异常路径均恢复原渲染器。未验证真实排名、JPEG 复检、模型召回或批量通过率。

## 独立缺陷复现

方牌顶点自交时，quad 重排顶点完成投影，project 计算覆盖率使用凸包，却将原始 contour 作为 face_hull 返回。以下诊断在基线会触发最后一个断言，独立于上述 7 项常规回归。

```powershell
@'
import sys
sys.path.insert(0, "tests")
from test_tsr_p1_projection import scene, projection, cv2, np
src, target, geom, art = scene()
geom["points"][1:3] = geom["points"][2:0:-1]
_, info = projection.project(src, target, geom, art)
if info["ok"]:
    x, y, r, b = info["blend_bbox"]
    face = np.zeros((b-y, r-x), np.uint8)
    cv2.fillConvexPoly(face, np.int32(info["face_hull"]), 1)
    print(info, face.sum())
    assert face.sum() == 81 * 81
'@ | python -B -
```

实测 coverage 为 1，局部轮廓为 [[7,7],[87,87],[87,7],[7,87]]。按 Engine.apply 的填充方式仅得到 3361 像素，完整方牌为 6561 像素。建议拒绝折叠轮廓或返回与覆盖率一致的有序凸包。此例证明证据不一致，未证明实际邻框被改写。protect_neighbors 对源框内的重叠另有拒绝检查。
