# 障碍物闭环运维

当前版本详见 [首轮报告](../../docs/research/obstacle-loop-1/README.md)。本工具在独立服务器实验目录运行。无生产写入口。

## 组件

1. sample.py、more.py 读取 logs_new 来源的统一索引，冻结面板，复用图像特征。定向抽样与随机抽检分别统计。labels.py 仅为本次私有目视记录转换工具，不分发原始参考标注。
2. detect.py 使用固定摘要权重和本地缓存。core.py 提供通用逐类匹配、混淆和图框指标，以及当前五类的目标关联。扩类须版本化更新标签映射、尺寸口径、提示词和预测适配器。
3. evaluate.py 为首个冻结面板产生独立版本目录。版本包含源码、权重、数据清单、预测输出和参考摘要。重复执行只接受内容一致的结果。首个版本保留在 versions/3937dbf493a75021；生产状态保持不变。复算只使用原目录里的冻结数据。模型文件、任务路径、帧、框和反馈不入 Git。
4. relay.py 以只读连接跟踪学习决定和框标签复核的修订号。只接收 logs_new、明确的国家代码和登记别名。拒绝记录作为疑似误报，手工补标作为查漏线索，撤销撤回当前结论。全量匹配、稀疏反馈、AI 辅助意见互不替代。
5. cycle.py 原子更新 human/current.json 和 feedback-status.json。新增人工记录放到服务器本地 inbox 中，以独立 JSON 修订文件提交。每份记录绑定 run、sha、country、segment，source 必须为 human，reviewer 填复核人，scope 为 near-v1，revision 从 1 递增，withdrawn 为布尔值。complete 列出五个英文类别，gt 由类别与四坐标框组成，ignore 是忽略区域列表。完整负图要显式给空 gt。先在本地临时路径完成编辑，再原子改名。冲突、源漂移、部分标注和未知类别不更新正式指标。修订通过后自动复算，历史版本保留。没有生产网页标注到此完整真值格式的自动转换。
6. human 下每个版本有独立 pr.csv、manifest.json 和 approved.local。只有明确 approve_training 为 true 的人工复核开发帧且整段不在审计集合中、无忽略框，才可进入候选文件。训练仍需独立验收。不得把定向面板当作独立泛化结果。
7. batches.py 按国家轮转。新国家首次至少 128 个向量，已有面板国家每增加 5000 个向量触发抽样，条件为仍有未使用的采集段。每批最多 5 个定向候选和 1 个随机样本。最多每半小时一个国家批次，负载过高延后。新批次需人工确认后才补正式指标。这个节奏面向低干扰试运行，不能替代全量生产评估。

## 运行与恢复

服务端 /data/avsynth/experiments/obstacle-loop-20261230。通过 systemctl status adloop-obstacle-shadow-1 和 journalctl -u adloop-obstacle-shadow-1 查看。后台是临时 systemd 单元，重启服务器后需在核验本地挂载和源码后用 bash start.sh 恢复。每五分钟同步，暂停创建本地 pause 标记，允许在途小批次结束。只读挂载 /mnt，输入限 logs_new，CPU 低优先级单核配额，不使用 GPU。现场工具版本见 revisions/shadow-v2.sha256。不要同时运行多个版本的采样器。

验证使用服务器环境的 python -B -m unittest discover -s . -p 'test*.py'。项目工作树根目录可使用 python -B -m unittest discover -s tools/obstacle_loop -p 'test*.py'。生产检测结果、人工标签和历史数据库都不应被测试改写。
