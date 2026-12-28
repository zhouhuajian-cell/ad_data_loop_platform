# 一期候选集成预检

本次核对的本地 Git 快照为 `52cb0d661de5981654480e46e7bd6bf0ac529a18`。在集成工作树根目录显式运行以下命令。预检只读本地文件，不需要 Git 历史或服务。退出码非零时停止放行。

```powershell
python -B tools/centers_preflight.py candidate
if ($LASTEXITCODE) { throw 'candidate preflight failed' }
python -B -m unittest discover -s tests -p test_centers_preflight.py -v
if ($LASTEXITCODE) { throw 'tests failed' }
```

原命令 `check` 继续按原始 19 项 integrated 摘要及 bump 脚本检查。候选模式还固定原始清单的 SHA-256，采用下表四项替代摘要，并强制检查两项新增文件。两种模式均保留静态扩展和构建引用检查。按原有规则允许 CRLF 转 LF 后匹配。完整摘要固定在 tools/centers_preflight.py 的 BASELINE_HASH、CANDIDATE_REPLACEMENTS 和 CANDIDATE_ADDITIONS，运行时不从待测代码生成许可值。后续修改须逐项复核并更新对应摘要。

| 文件 | 处理 | 核对依据 |
| --- | --- | --- |
| dashboard/server.py | 替代 | 按任务 ID 停止，校验进程归属，重启不向历史 PID 发信号，传递进度路径 |
| dashboard/clip_task_api.py | 替代 | 校验任务元数据、配置和运行命令，保留旧渲染进度，停止请求等待执行器确认 |
| tools/batch_walk.py | 替代 | 仅为匹配输出目录的协作任务加入扫描和发布前检查点 |
| tools/tsr_queued_runner.py | 替代 | 排队、准备、扫描阶段检查停止请求并写回停止状态 |
| tools/tsr_stop.py | 新增 | 按输出目录仲裁停止与发布，记录执行器确认 |
| dashboard/center_manifest.py | 新增 | 离线清单冻结、版本冲突排除、去重和合成配额核算 |

复核了从 0f78fb5 到 bb20736 的停止逻辑和 9506e2f 的兼容修正。上述前五个文件在 9506e2f 与 52cb0d6 间无差异。第六项来自 cf1316a，与 52cb0d6 内容一致。原清单未改动。

## 本地复核结果

| 快照 | check | candidate |
| --- | --- | --- |
| QA 分支 61825d3 加本次预检代码 | 通过 | 阻断四个旧版本及两项缺失 |
| 本地 git archive 提取的 52cb0d6 检查范围加本次预检代码 | 阻断四项替代 | 通过，19 项基线、2 项新增、29 个构建资源 |

10 项测试通过，含清单改写、替代文件和未授权文件漂移、新增文件缺失与篡改。预检只证明列出的文件和可识别的静态引用符合本次快照，未启动业务服务或验证实际进程停止、页面交互与生产数据。合入后在最终工作树重跑，恢复演练仍按 rehearsal.md 执行。
