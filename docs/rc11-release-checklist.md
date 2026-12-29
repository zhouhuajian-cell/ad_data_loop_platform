# RC11 顺序、数据锁与回滚

先复核[四组及逐国评估](rc11-report.md)、[选模方案](rc11-selection.md)、[实机边界](rc11-live-contract.md)及[仿真失真](rc11-distortion.md)。四组主试验的 raw 检测结果、精准优先层和可仿真候选是三个不同指标。展示优先层不能改写原始检测或改变模拟资格。

## 计算环境

平台工程在 ADLoop/platform，自有代码工作树为 ADLoop/rc11。使用同级 paired 的独立分支 291444b 执行 419 张局部干预研究，不能用该分支覆盖主训练代码。服务器 R 为 /data/models/tsr_sign_global/runs/rc11_ro_20261229。其下 code、pair/code、evaluation/code 是三个隔离执行目录。文件挂载和目标目录都要先检查，包括本机输出 C 盘。已验证 R、/opt/ue5_synth、/opt/ue5_releases、/data/avsynth/state 是服务器本地 ext4，重新进入仍要复核。所有网盘只读，CPU 检查在 bwrap 的只读根目录、独立本地输出和禁网命名空间内进行。GPU 用已有设备租约和缓存重定向，不能抢占现有任务。

## 预先固定的验证顺序

1. 主种子 20261229 的实际评测流程为 A、C、B、D，先每组 native、external，再补四组 site。先核对 running.json、进程、日志和各阶段收据，避免同一组重复运行。只有图像评分和模型同时验证后才能展示结果。
2. 同画面实验在 R/pair 下单独跑 GPU probe 和 E、F 主面板，按[验收说明](rc11-report.md)配对。确认所有单目标产生正锚，不能把低分辨率试跑当正式训练。
3. 使用候选训练相同的主代码，在 R 按种子 20261230、20261231 顺序重复 A、C、B、D，主要面板使用 primary。在实采和外部主面板上做同规则重复比较，首轮已覆盖旧验证集。禁止取最好看的一次代替重复结果。
4. 192 张补充挑战中的 102 张来自四国新抽，90 张是五国旧车队保留帧。固定为九国、77 个录制分组。输入在 R/evaluation/inputs/challenge，清单为 inputs/screen.json。先核对 rc11_challenge_infer.py 的 SHA 和只读输入，主种子 M 的 reference 单张路径应与基线 native 572 条决策一致。最终只对原版和锁定候选运行 challenge。若候选仍为 M，只需一次。使用一张一张的实时调用方法检查与离线批处理差异。命令参数依次为 20261229、模型字母、reference 或 challenge。
5. 主机预测文件夹 evaluation/run/种子-字母-challenge 下的 identity.json、done.json、output.jsonl 复制到私有目录 challenge/results/同名文件夹。三人盲评锁 SHA256 为 2fa6e40d2ef21339696989b8831edb7b38e369d022833e2e3ac7bb04ddf667d8。选模前不读结论，不能用新挑战调参。保留挑战清单和评估证据私有。

## 决策与候选包

以下是命令模板。先检查主机活动、输入和本地输出名。历史结果不覆盖，明确缺失项。primary 评分需先按前述说明生成全部 MABCD。

~~~powershell
$pr = "$HOME/ADLoop/rc11-private"
foreach ($seed in 20261229,20261230,20261231) {
  python -B tools/rc11_priority_study.py $pr "$pr/priority/s$seed" --seed $seed
}
python -B tools/rc11_lock_candidate.py "$pr/repeat-analysis/repeats.json" "$pr/priority/nomination.json" "$pr/priority/s20261229/scores.json" "$pr/priority/s20261230/scores.json" "$pr/priority/s20261231/scores.json"
$nom = (Get-FileHash "$pr/priority/nomination.json").Hash.ToLowerInvariant()
python -B tools/rc11_challenge_score.py $pr --proposal "$pr/priority/nomination.json" --proposal-sha $nom --ratings-sha 2fa6e40d2ef21339696989b8831edb7b38e369d022833e2e3ac7bb04ddf667d8 --output "$pr/priority/challenge-score.json"
~~~

最优方案必须先通过既有评测与未读复测。若当前检测器仍最佳，rc11_delivery.py 只支持对其新增优先分层，需要原检测相同、挑战精度不下降、隔离实图回放计数守恒、原生图级 P 达到 95% 等证据。未改模型或阈值时必须明确说明。若新权重胜出，先实现全新版本缓存和历史兼容，不可拿分层器代替权重发布。

## 实施与恢复

- 服务器 evaluation/run/primary1 及本机 priority/replay1 已完成候选 large16 的旧缓存一致性实验，只含开发期候选规则，不代表实际配置激活。最终应核对受控配置、服务分数与浏览器。只读测试脚本为 rc11_prescreen_compare.py，入参为新回放目录、规则名和 trial、package 或 installed 工作阶段。先确保原脚本、候选和输入的摘要一致。
- 变更前用 rc11_live_inventory.py 校验固定摘要、原记录、运行状态。若活动中、未能确认或发生漂移，保持现状并调查。单次发布仅涉及闭环新任务入口和静态列表。平台服务、通用筛帧、交付库、历史任务、模型权重与阈值不做原位修改。
- 安装前确认目标目录本地、备份完整、预演通过，核对 manifest.json 与发布脚本的独立 SHA。部署程序 rc11_publish.py 的调用为动作和清单摘要，动作按顺序为 preflight、apply、verify。若出现异常，先核对当前状态，按清单 rollback。程序先关闭分层，再恢复原页面与入口，保留新建的被动依赖供已缓存页面使用。动作仅在确认的本地发布目录执行，未经用户对新任务明确授权不得自动重放。
- 浏览器 GET 检查不能代替脚本运行。上线后必须在隔离日志及状态目录用安装版做一次真实输入验收，检查原任务摘要、缓存及可仿真列表未变，然后再更新交接。渲染问题的诊断规则另有验证要求，不随分流自动放行。
