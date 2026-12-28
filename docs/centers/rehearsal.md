# 一期隔离校验与恢复演练

在独立工作树仓库根目录用 Windows PowerShell 执行，使用自带 SQLite 的 Python 3.10+ 和本机临时目录。无需启动服务、安装依赖或配置数据库。命令不接收外部路径。每步退出码应为 0，任一步失败即暂停放行并保留终端输出。

```powershell
git rev-parse HEAD
python -B tools/centers_preflight.py check
if ($LASTEXITCODE) { throw 'preflight failed' }
python -B tools/centers_preflight.py rehearse
if ($LASTEXITCODE) { throw 'rehearsal failed' }
python -B -m unittest discover -s tests -p test_centers_preflight.py -v
if ($LASTEXITCODE) { throw 'tests failed' }
```

## 独立验收清单

- [ ] 复核候选提交和受信任的 phase1-baseline.json。检查比对 integrated 的 SHA-256，source 和 live 仅为历史记录。原始字节不匹配时再尝试将 CRLF 转为 LF，记录 normalized_crlf。bump-quality.js 使用 0f78fb5 的 LF 摘要单独校验。
- [ ] 在候选构建完成后执行 check。确认 errors 为空，19 项齐全。检查 frontend 和 dashboard/v2 两份 index.html 各有一次 TSR、EU 和 bump 脚本引用，两条独立页面链接、国家配置和 bump 状态引用保留。逐项复核漂移，包含重新打包导致的 HTML 变化。未经审核不得刷新基线。
- [ ] 检查 Vite JS、CSS 入口和可达分块。0f78fb5 本地实测 29 项，数量随构建变化。工具识别当前 Vite 格式的字面量引用，无法证明动态拼接 URL、脚本运行效果或运行时生成的 bump-quality.json 可用。实际页面操作和接口联调须另行验收。
- [ ] 执行 rehearse 两次。每次在全新临时目录创建合成任务，wal_bytes 大于零。唯一写入者暂停时使用 SQLite backup API 和 JSON 快照，核对 integrity_check 与相同版本。恢复只写新目录，恢复版本为 1，源版本保持 2。
- [ ] 确认 overwrite_rejected 为 true，两种文件均列于 tamper_rejected。可信摘要保存在进程内，逐个追加字节应在创建目标前失败。演练结束自动清理，保留输出作为证据。
- [ ] 独立运行 7 项测试，确认缺文件、内容漂移、入口丢失、非法引用、清单异常、版本不一致可检出，循环依赖能终止。

## 边界与回退

本次只验证合成数据和已有本地构建。未验证并发写入下的跨文件原子性、真实备份介质、恢复耗时或业务数据完整性。真实恢复需另行授权并协调停写或一致性屏障，独立保管可信摘要。出现异常应停止扩大范围，关闭新入口和写入，保留旧入口与现场记录。在隔离目录核对新增审核和任务差异后再决定切换，禁止用旧快照覆盖后续有效数据。
