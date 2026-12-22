# 感知服务候选版 2.2-rc2

本版本仅供隔离验证。未设置 PERCEPTION_SOCKET 时沿用本地推理。服务协议为 perception-ipc-v1，分级调度为 visual-schedule-1.0-rc2。

## 运行边界

- 在单卡 Linux 主机按 tools/ue5-perception.service 配置。服务和客户端使用相同的系统账号，套接字父目录归该账号所有且权限为 0700。先在隔离环境确认只读模型目录、离线 Hugging Face 缓存、SAHI、FAISS、FRAME_DINO_PATH 和 CUDA 环境可用。测试脚本所用的临时权重目录不能作为生产依赖。
- 每张卡独立设置 CUDA_VISIBLE_DEVICES、运行目录和套接字。服务端和客户端均配置 PERCEPTION_SOCKET。仅对试验清洗进程设置 FRAME_FUSION_PREVIEW=1。切回本地推理前先排空试验任务，再清除客户端的试验变量并重启对应进程。
- 通过 perception_rpc.call("health") 检查队列和计数。队列容量 12，同模型同参数同尺寸检测请求最多合并 8 帧。PERCEPTION_PRIORITY 为 0 至 2，数值越小越优先。模型缓存按实例数淘汰，容量不代表显存保证。生成模型、渲染和训练不由该服务管理。
- 生产启用前需另测多进程混跑、持续负载、模型切换、显存峰值、重启恢复、服务不可用时各消费方的失败行为。单进程回放不能替代这些测试。

## 只读回放

CSV 每行包含 project、vector_id、sha256、role 和各物体名称列。类别值为 0 或 1。role 为 reference 的图片不计分。按内容哈希去重并核对源数据。回放统计图片级命中，不评估框位置。指定物体以图片和类别组合计算微平均。吞吐包含索引查询、读取、解码和推理，不含模型初始化、人工确认和导出。

```sh
python tools/perception_replay.py "$MANIFEST"
python tools/perception_replay.py "$MANIFEST" --query 锥桶 Oversea_南美 1084104 300 680 450 930
```

单次回放任一类别无有效分母、P 或 R 小于 0.90、速度低于 10 帧/秒，命令会非零退出。通过只说明本次样本的数字达标。发布仍需独立复标并按采集序列分组隔离，覆盖不同地区、参考图、夜间、遮挡和罕见姿态。同一序列的相邻帧即使哈希不同，也不能视为独立样本。
