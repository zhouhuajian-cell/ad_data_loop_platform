# 单相机 TSR 交付

从 tools.tsr_p0_package 导入 build_package(records, output_dir, mode="prelabel", truth=None) 和 readback(path)。前者在 output_dir 下暂存、全量回读、同文件系统重命名发布，返回 Path。目录名是 manifest.json 原始字节的 SHA256。相同包再次发布抛 FileExistsError。后者仅依赖包内文件，成功返回清单 dict，失败抛异常。传入的路径字段使用绝对路径字符串。构建时原图和合成图必须可读，尺寸一致，摘要各自正确且不同。

每帧以原图摘要为文件名前缀，包含 .jpg、.xml 和 .json。JSON 的 record 是输入快照，objects 是输出标注，truth 为正式包原标注快照。同包国家必须一致。XML 采用 Image/LabelInfo/TrafficSign/Object，每框两个 edgePts 点，坐标为整数像素左上和右下，右下允许取宽高。semanticClass 保存类别，数字限速写入 fValue，未映射的类别族写 OTHER。只支持二维框，不提供原始 XML 其他节点或标定、融合资格。

preview 和 prelabel 只输出实际合成对象，忽略 truth，标记 synthetic_only 和 training_eligible=false。三种模式都要求每帧 quality.status 为 passed、passed 和 rc10m 严格为 true，任一失败拒绝整包。auto_qc_rate 分母仅为包内帧，不表示上游跑批通过率。每个合成对象必须唯一对应可用目标且 source_bbox 完全相同。未替换目标无需进入合成对象列表。

## formal 的 truth 参数

以 frame.sha256（等于 frame_id）为键的 Python 字典，值示例如下。示例摘要占位须换为实际 64 位小写摘要。

```json
{
  "sha256": "<原图 SHA256>",
  "source": "人工验收批次及版本",
  "trusted": true,
  "complete": true,
  "objects": [
    {"class": "speed_limit_30", "shape": "circle", "bbox": [5, 10, 40, 45]}
  ]
}
```

调用方负责验证来源、原图关联和全帧真值完整性。trusted 与 complete 同时声明所有原标注可信且已确认语义，若对象显式提供 semantic_verified 必须为 true。原框不得重复。逐个按 source_bbox 精确消费一个同形原框，保留其余原标注。替换对象必须 semantic_verified=true，类别不可未知。一个正式包只允许一个 camera。此契约没有近似匹配或自动推断语义。

清单 frames 逐帧记录三个文件的 SHA256。回读时校验目录名、文件集合、图像解码及尺寸、重算合并结果和逐项 XML 属性。应将返回的目录名另存到可信任务记录并在接收时比对。摘要不提供签名，无法鉴别连同目录名整体替换的包。离线回读不访问源路径，不会重跑视觉质检。

运行 python -B -m unittest discover -s tests -p test_tsr_p0_package.py -v，测试只使用临时合成数据。
