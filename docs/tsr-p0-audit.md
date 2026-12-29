# TSR P0 离线审计

在可读取原始帧、素材、尝试文件及相同版本工具的主机上执行。ROOT 必须保持原任务名和绝对路径。只使用标准库、NumPy 和 OpenCV，不加载推理模型。

```sh
python tools/tsr_p0_audit.py ROOT
python tools/tsr_p0_audit.py ROOT --package PATH
python tests/test_tsr_p0_audit.py
```

PATH 指以清单 SHA256 命名的交付目录。单行 JSON 的 ok 为 true 且退出码为 0 才表示所选范围通过。package 为 null 只表示队列审计，摘要已声明回读时必须提供包。错误仅输出固定代码或异常类型。审计期间保持输入静止。临时目录需容纳 queue.db 和 WAL 的副本，原目录不打开 SQLite 写连接，也不生成共享内存文件。运行中、暂停、队列未清空、工作进程重试耗尽、摘要过期或审计期间数据库变化均拒绝。

- counts.first_passed、qc_passed、recovered 分别是生产首轮成功帧、最终成功帧、重试新增成功帧。first_objects、objects、recovered_objects 为相应的成功替换目标数。分母为 candidates，重试不重复累计。worker_failures 单列队列异常。batches 按 seq 和冻结批大小重算。
- routes 按帧终态统计，qc3 按所有完成复检的尝试中的补检对象统计。候选不能自动转为成功。逐轮重排同形素材及多目标单独回退，核验首个成功即停止。独立检测使用裁剪或全帧证据，RC10M 使用记录的 IoU、置信度和阈值。像素关失败分支未落盘 JPEG，不能重算其图像摘要。未记录检测框 ID 时无法从分数独立证明跨对象检测框唯一性。
- 复用 normalize_pool 校验冻结来源和文件摘要，复用 readback 校验整包目录、清单、JPEG、XML 和合并标签。另按帧集合和完整 record 对账。explicit_batches 是带显式批号的帧数，基线包无此字段时按帧 ID 关联队列批号。国家由任务和池绑定，支持范围取决于配套 readback，本次已验证 RO 预标注包与 DE 单相机对照包。
- 一致性审计不能证明上游真值真实性、未冻结的外部扫描明细或预测精度。合成测试覆盖带 WAL 的队列、首轮和回退、多目标缺证、QC3 错分、运行中、源图及素材替换、错误批号、漏包、失败混入和 XML 篡改。
