# TSR P1 原图标牌关联

按相机、父目录分组，保留按毫秒升序的空检测帧。目标 ID 必须全局唯一，使用字符串或整数。输入帧字段为 frame_id、sha256、path、width、height、camera、timestamp_ms、targets。每个目标提供 target_id、box（左上右下，右下不含）、score、shape、usable。

~~~python
from tools.tsr_p1_track import link
import json

with open("suppress-samples.json", encoding="utf-8") as f:
    blocked = set(json.load(f))
result = link(frames, suppressed=blocked)
~~~

仅对已排除盲审的输入直接调用 link(frames)。模块不自行查找清单。传入 suppressed 时，命中帧在读取前整帧跳过，无输出且断轨。空目标帧断轨且无需读取。其余逐帧核对文件 SHA256、忽略 EXIF 方向解码、检查尺寸和框界，异常中止。批跑由调用方设置单线程并禁用 OpenCL。

结果以 target_id 为键。track_id 取首目标 ID 的 JSON 摘要前 24 位加 trk_ 前缀。track_size 包含桥接框。rank 从 1 开始，quality 降序，同分按输入顺序。可用目标加 1，其余分量合计最高 0.99，考虑尺寸、清晰度、对比度、置信度、边缘距离及邻框覆盖。reason 为 mutual_flow_appearance 或 singleton。排名不改变 usable 或任何质检结论。

只比较相邻帧，要求间隔 250 至 1800 毫秒，轨迹最长 6 秒。中心位移按图宽高归一化，随时间增加，上限 0.20。宽高倍率 0.65 至 2，限制比例漂移及已知形状冲突。短边至少 10 像素，允许不可用框桥接。比较归一化裁片灰度相关、颜色差和双向 LK 残余光流，要求角点分散且互为唯一明显最佳。每帧对复杂度随两帧框数乘积增长。

同款重复牌可能误合，急转、大尺度变化、低纹理、断检和时间上限会拆轨。邻框重叠不能证明遮挡，也无法发现未检出的遮挡物。裁片光流依赖检测框对齐，不能独立证明世界坐标身份。勿用于真值认定或推算全量独立牌数。

本地运行 python -B -m unittest discover -s tests -p test_tsr_p1_track.py。P0 首个扫描分片过滤排除项及 600 个盲审 SHA 后，按父目录及文件名相机后缀分组，最长组按 13 位时间排序取前 40 帧。服务器 Python 3.8 单线程只读演练得到 285 框、109 轨，其中 65 单帧。仅为流程验证，未测真实精确率或召回率。
