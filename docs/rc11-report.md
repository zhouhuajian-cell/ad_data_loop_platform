# RC11 对照结果验收

主实验的统计规则见[四组协议](rc11-study.md)。评分冻结后，额外工具只读预测与评测数据。独立报告输出到新的本地目录，不允许覆盖原采集或训练文件。下列变量指向用户目录 ADLoop 下的本地位置，训练主机地址由当前授权环境提供。

## 核对主实验

每组 104,736 次输入，3,273 次参数更新。必须有版本摘要和通过验证的最终权重。仅在日志出现对应阶段完成、模型文件与逐面板预测均已落盘后收取。primary 指实采加外部，all 再含旧验证。采集时可以只列完成的字母，全部五个字母含基线齐备后才生成四组归因。

~~~powershell
$pr = "$HOME/ADLoop/rc11-private"
$seed = 20261229
$run = "$pr/seed$seed"
python -B tools/rc11_collect.py $pr $seed primary MACBD --host $trainHost --model
python -B tools/rc11_effects.py "$run/primary" "$pr/check/split-v2.json" "$run/analysis-primary" --panels native external
python -B tools/rc11_collect.py $pr $seed all MACBD --host $trainHost --model
python -B tools/rc11_effects.py "$run/all" "$pr/check/split-v2.json" "$run/analysis-all"
~~~

使用 `rc11_images.py` 仅获取隔离实采面板的 572 张图像，按摘要核对本机副本，未访问 600 张盲评原图。图片仅用于本地查看。图中 GT 代表历史评测集提供的框，不代表罗马尼亚 P1 获得全帧人工标注。画廊编号与冻结面板一致，支持筛选、缩放、翻页和切换方案。查看时保留私有图像的原目录布局。

~~~powershell
python -B tools/rc11_images.py $pr --host $trainHost
python -B tools/rc11_report.py $pr "$HOME/ADLoop/platform/数据交付/RC11-RO/首轮" 20261229:all
~~~

## 同画面局部对照

在一个独立工作树 ADLoop/paired 的 rc11-paired 分支上运行。使用 291444b 的独立源码和对应说明，不覆盖主目录的同名脚本。配对任务在首轮四组分数到达前确定。419 张需三框互相吻合、未命中邻牌接触风险，原始区域只做弱监督对照。C 和 E 的标签及顺序逐项一致，D 和 F 同理。固定主种子，其余 641 张仿真图保持不变。

~~~powershell
python -B ../paired/tools/rc11_collect.py $pr 20261229 primary EF --host $trainHost --model
python -B tools/rc11_appearance_score.py $pr "$pr/counterfactual/analysis"
~~~

## 训练波动

主种子先完成全部面板，再按 GPU 预算复核独立种子的实采与外部面板。重复实验只比较全部种子都有的面板。每个种子单独训练 A、B、C、D。对同一国、同一层级先算每个种子的 P、R，再等权平均。重复出现的同一张图不能放大评估样本数。

以成套四组配对为单位重抽训练种子，同时按原始国家和采集组重抽评测数据。每次对所有模型共用相同的图像、计数权重和种子选择。主报告展示结果的均值、正向次数和 95% 经验区间，CSV 提供最低和最高变化量。少量种子及少量采集组无法证明线上增益。没有明确增益时应保留当前版本，待独立验收后再决定。

~~~powershell
python -B tools/rc11_repeats.py $pr "$pr/repeat-analysis" 20261229:all 20261230:primary 20261231:primary
python -B tools/rc11_report.py $pr "$HOME/ADLoop/platform/数据交付/RC11-RO/复测" 20261229:all 20261230:primary 20261231:primary --appearance "$pr/counterfactual/analysis" --repeats "$pr/repeat-analysis"
~~~

以真实已完成的种子替换参数。展示页面、逐国 CSV、同画面对照、重复验证结果和来源摘要均在本地。发布前复查验证文件中的 SHA256、浏览器中图级与框级切换及代表图片的框。不得将私有图像分发到外部。
