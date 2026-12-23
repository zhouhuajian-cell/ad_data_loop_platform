# 独立感知引擎 V5.2-rc1

本版使用 `perception-ipc-v3`、生产感知适配器 `1.5.0` 和减速带融合 `1.0-rc2`。当前为候选版本。生产服务和在途清洗任务未切换。

## 运行边界

业务调用 [perception_engine.py](../tools/perception_engine.py)。独立服务 [perception_server.py](../tools/perception_server.py) 管理模型、缓存、队列、优先级和推理。通过同一台主机上的私有 Unix 套接字传递张量和结果。客户端负责从已授权数据源解码、验证帧摘要、处理同一任务的时间窗口和保存证据。服务不接收待打开的源图路径或客户端提供的任意权重文件。

| 能力 | 引擎执行 | 任务或业务执行 |
|---|---|---|
| 目标、标牌、障碍物 | YOLO、YOLO-World 和 Grounding DINO | 搜索条件、阈值、复核、仿真选材 |
| 视觉语义、图像检索 | SigLIP、CLIP、DINOv2 | 查询、同任务反馈校准、排序 |
| 语义分割及视觉提示 | Mask2Former、YOLOE、SAM、GND U-Net | 原图尺寸还原、质量门槛 |
| 条件复核、标牌形状、Clip 描述 | Qwen 视觉问答与生成 | 类别解析和证据绑定 |
| 减速带 | 每批窗口初筛分数、图文编码 | 原视频的连续帧补查、融合、人工决策复用 |
| 分叉与道路标线 | 分叉模型、方向热图、多任务标线模型 | 轨迹关联、坐标系及相邻帧检查 |
| 场景、激光雷达、Clip | SDK 组合轨迹、光照和几何证据 | 原生标注、标定、人工结论归属原任务 |
| TSR、OBJ、GND、质检和交付 | 共用检测、分割及生产感知接口 | 依据任务绑定的快照验收，历史证据只读 |

模型由服务按需加载。GPU 服务不会把模型传给客户端。路由器的上一帧分数、分叉的邻帧缓存、查询词及复核决定不在不同任务间共享。训练、权重拟合、用于对照的离线直推及生成式渲染不随在线服务启动。反馈只用于同类检索的受控校准，不自动发布新权重。

## 版本和启动

1. 给每个版本准备独立目录和只读模型挂载，保留旧目录。服务与业务使用同一代码目录、权重路径、模型缓存、DINO 路径及 SAHI 依赖。检查 `dashboard/release_versions.json`、`tools/perception_pipeline.py` 和 `tools/check_perception_release.py`。模型身份包含路径、大小、修改时间，路由和 GND 专项权重还记录内容摘要。不同挂载路径可能产生不同构建号。
2. `UE5_LANE_FORK_WEIGHTS` 指定分叉模型。需要试验标线时配置 `UE5_GND_TRIAL=1`、`UE5_GND_HEADS`、`UE5_GND_PALETTE` 和可选的 `UE5_GND_STYLE`。U-Net 可用 `UE5_GND_UNET` 指定。视觉提示的可选权重来自 `PERCEPTION_LAB_MODELS`。仅登记算子不表示已装好其可选模型。
3. 在新版本目录执行以下命令。服务命令前台运行，健康检查和业务命令在相同配置的其他进程执行。运行目录必须由运行账号独占。生产环境通过进程管理器托管服务。

```bash
python tools/perception_runtime.py --runtime /run/ue5-perception-52 serve
python tools/perception_runtime.py --runtime /run/ue5-perception-52 health
python tools/perception_runtime.py --runtime /run/ue5-perception-52 run python tools/check_perception_release.py --models --service
```

4. 新的业务进程也用 `run` 包装其正常启动命令，继承构建号和私有套接字。启动前校验完整清单，服务不可用或版本不匹配时拒绝继续。直接执行未配置服务的脚本仍可用于离线对照。仪表盘 `/api/platform/versions` 展示构建和配置，实际在线状态通过 `health` 确认。
5. 发布时先在独立 GPU 或维护窗口验证 GPU 专项、内存峰值、队列延迟及吞吐，再切换新任务入口。旧任务继续绑定原目录和套接字。回滚只切回旧启动命令与旧配置；已绑定的新版本快照应由对应版本处理。

## 回归记录

本次在 `/opt/ue5_releases/perception-engine-DqkcWD47` 使用隔离 CPU 和临时私有套接字。最终候选目录为 `release`。未替换 `/opt/ue5_synth`，未写入历史 Clip 库。测试用的 GND 模型仅用于运行一致性检查。

| 检查 | 结果 |
|---|---|
| Windows 全量单测 | 258 项，249 通过，9 跳过 |
| Linux 专项与兼容回归 | 56 项通过，与本地测试有重合 |
| 独立服务与离线参考 | 减速带路由、分叉候选、方向热图、多任务标线和 U-Net 掩码一致 |
| 东南亚、南美各 5 帧 | 72 个目标、3 个标牌检测。两组均有非空标牌结果可对照。执行了道路分割、对象保护及标牌质检 |
| 生产证据 | 1 帧真实来源经独立 Clip 临时库写入生产快照，通过来源、版本、摘要和读取检查 |
| 减速带开发回归 | 4 帧原视频推理、70 帧使用融合前候选重新判定，65 个正例保留、9 个负例排除 |

这些数据检查链路和已知样本，不能用于推断新路线的精确率、召回率或 GPU 性能。未实测 GPU 上的 Qwen 生成、可选视觉提示权重和 TensorRT。此次回放未重新训练或切换生产模型。

可从仓库根目录重跑。模型和只读源数据应事先挂载。附带的减速带参数用于复现融合判定回归。省略整组参数时只执行跨业务回放；提供前三项、去掉 `--saved-specialist` 时对复核集全部原视频重新推理。

```bash
python -B -m unittest discover -s tests
CUDA_VISIBLE_DEVICES=-1 PERCEPTION_CPU_REPLAY=1 REPLAY_LIMIT=5 OMP_NUM_THREADS=3 \
  nice -n 19 python -B tests/replay_perception_engine.py \
  --manifest ../docs/bump_review_20261223.csv \
  --directory "$VIDEO_DIR" --review-job "$REVIEW_JOB" --saved-specialist "$PRE_FUSION_ROWS"
```

减速带参数由工具目录下的子进程解析。回放结束后只关闭本次创建的临时服务。测试日志中保留服务构建号，功能回归与最终发布目录的路径可能不同。
