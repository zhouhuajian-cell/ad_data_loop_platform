# RO 方牌独立质检审计

2026-12-29，基线 8af226e。对 50 个 primary 方牌目标各回放五种素材，主要损失出现在像素通过后的独立检测匹配。194 条进入该环节，15 条通过，179 条待复核。现有证据不足以归因于缺少方牌类别、类别过滤或缩放错误。

## 清单交叉核对

每行计一次目标与素材组合。RC10M 列包含离线对像素失败项所做的额外检测。

|素材尾码|像素失败|待复核|独立通过|RC10M 命中|联合通过|
|---|---:|---:|---:|---:|---:|
|f06|0|45|5|36|4|
|f13|4|46|0|0|0|
|f27|21|28|1|36|0|
|p17|17|32|1|18|0|
|p49|14|28|8|6|0|
|合计|56|179|15|96|4|

RC10M 在上述三组分别命中 27、65、4 条。另有 11 条独立通过但回检未达标。即使允许每个目标从五次中任选，独立通过也仅覆盖 11/50，联合通过覆盖 4/50。这是事后上限，五次共享原目标，不能当作 250 个独立场景或线上通过率。f27 的 36 次命中含 18 次像素失败，真实流程在此前已终止。

## 线上配置和离线实现

- 审查面板服务配置及覆盖项、感知 hub 的 production 配置、部署目录与本地源码。面板要求感知服务，部署 dashboard/server.py 从相邻 tools 启动 render_selected.py。部署 auto_qc._get_model 直接走 perception_rpc.detector，本地经 perception_engine.detector 转交 RPC。两者默认 SIGN_MODEL 及 production 注册路径均指向 tsr_sign.pt。线上文件流式 SHA-256 与 tools/tsr_mining.py 的 4fe725a134cb… 完整摘要一致。docs/tsr_mining_rc3.md 将其关联到 tsr7_v3。未见此调用切到备用模型、V4 或 RC10M。
- 部署与基线的 tsr_engine、render_selected、rc10m_loop、rc10m_infer、pipeline6 按 LF 比较一致。quality_contract、auto_qc、perception_pipeline、perception_engine 有版本差异，包括视觉证据模块和检测入口。hub 的 production 工具副本也有差异，其 render_selected 没有 RC10M 回检代码，不能用它代表面板执行脚本。这里确认的是磁盘配置和代码，未取进程环境、驻留模型或任务记录，无法证明某次任务实际内存版本。
- tools/ro_jpeg_model.py 的平台回放拒绝已配置的服务端点，独立检测走本地 YOLO。tools/ro_multi_asset.py 规划阶段禁用检测器，以 model_unavailable 搭配像素证据筛候选，不能计为正式质检通过。方牌回放保留全部尝试。平台适配器按单目标最终 JPEG 调用 verify_render，RO 默认 cut 为 0.89，真实任务使用记录中的 cut。
- RC10M 的权重及策略文件摘要前缀分别为 4178ea42ca6b、acb72cb22996，与 rc10m_infer 固定值对应。它用整图 1536 tiles、编码器和辅助头再筛选，策略文件 cut 0.3 在候选阶段被覆盖为 0.001。rc10m_loop.verify_render 对整数框取最大 IoU，达到 0.50 即消耗候选，再判任务分数。多目标存在顺序竞争。回放 conf、iou 属于这条链，不能用于判断独立检测器分数或调其阈值。

## 类别与坐标

七类为 speed_limit、prohibition、warning、mandatory、guide、signal、crosswalk。square 描述轮廓，标签描述语义，指路、人行横道等可含方牌。挖掘规则排除 signal，独立输出检查没有传 classes 或比较素材类别。tsr_engine.confirmed_speed 的类别 0 条件也未用于该 check_frame。通过仅表示位置匹配，semantic_status 仍为 not_checked。已有训练说明没有提供这五种 RO 素材对应的训练覆盖率，不能证明训练缺类或语义正确。

1. tools/quality_contract.check_frame 对合成 bbox 检查边界、短边 24 px 和像素。用原始 box 关联清单，用输出 bbox 验收。按长边 35% 向外补边并裁到图内，长边不足 320 才放大。整数取整后分别以实际宽高比 sx、sy 将 xyxy 除回并加裁剪原点。部署 RPC 传 BGR 数组，production Engine 返回 boxes.data，客户端按原输入构建 Results。服务允许 classes 选项，但本调用未设置。静态未见重复反缩放或固定比例误用。
2. crop 以 conf 0.35 取任意类别最大 IoU，达到 0.50 通过。tools/tsr_engine.py 586 行起只对像素通过且 no_matching_detection 的记录用同一模型整图重试一次，imgsz 1280，阈值相同。整图异常仅写 context_error，仍可保留原原因。清单没有独立候选、上下文异常或重试明细，179 条无法细分为空框、低分、低重叠或重试异常。需另行取得这两轮的候选、变换参数和异常记录，并按语义与训练分布核对，才能判定具体机制。

## 待复核的去向

tools/render_selected.py 181 行起对编码后再解码的 JPEG 做帧检查。聚合优先级为 failed、unchecked、passed。失败计 fail 并跳过保存及回检。unchecked 保存相同 JPEG 和标注，计入 ok 和 qc_unchecked，quality.passed 为 false。带检测记录时仍回检，全对象命中才计 rechecked，异常标 unavailable，均不改 frame_qc。通用 unchecked 也可来自过小、模型不可用或推理异常，本批全为 no_matching_detection。

dashboard/static/tsr-loop/index.html 235、261 行将产出、回检命中、待复核分列，并逐对象显示帧级原质检与回检结果。计数可重叠。页面源检测审核与输出待复核是不同环节。此路径未见待复核自动转正、自动创建人工工单或自动准入训练的依据。

## 只读复现

在清单目录运行 Python 标准库片段即可复算，不读取图片。线上核对仅做源码、配置和流式文件摘要检查，未加载权重、使用 GPU 或重跑推理，未独立验证原图字节。

```python
import collections, json, pathlib
a, b = [json.loads(pathlib.Path(n + ".json").read_bytes())
        for n in ("replay570", "multi-platform")]
def key(r):
    return r["index"], r["sha"], tuple(r["box"])
s = {key(r) for r in a if r["primary"] and r["shape"] == "square"}
x = [r for r in b if key(r) in s]
assets = {r["asset"] for r in x}
assert len(s) == 50 and len(assets) == 5 and len(x) == 250
assert {(key(r), r["asset"]) for r in x} == {(k, v) for k in s for v in assets}
for v in sorted(assets):
    print(v, collections.Counter((r["status"], r["reason"], r["rc10m"], r["joint"])
                                 for r in x if r["asset"] == v))
print(len({key(r) for r in x if r["status"] == "passed"}),
      len({key(r) for r in x if r["joint"]}))
```
