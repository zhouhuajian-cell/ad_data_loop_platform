# RO 原图外形 AI 目检

仅限授权环境。使用 Python、Pillow 和 SSH。工作目录必须是本机私有临时目录，清单所在目录不得已有 visual.json。保持两阶段清单内容及顺序不变。

```powershell
python -B tools/ro_visual_review.py $manifest $work
# 在本机按页判读，保存 ASCII notes.txt 到 $work
python -B tools/ro_visual_review.py $manifest $work --finish
python -B -m unittest discover -s tests -p test_ro_visual_review.py
```

第一步按清单顺序筛选 primary，仅将路径、SHA-256 和 xyxy 框传给指定源机的单进程 Python。逐张校验原始字节，按框长边的 1.45 倍居中取正方形，双三次缩放到 140 像素。每页最多 30 格，仅显示从 1 开始的连续编号。仅用本机 view_image 查看，不分享或提交图像。

按编号顺序每框三个字符，空白分隔。首字符 c/s/t/o/u 对应圆、近方形、三角、其他、不确定。按目标牌面外缘判读，忽略内部符号和外围独立背板。第二字符 f/n/? 表示可见正面、非正面、无法确定，允许轻微斜视。第三字符 y/n/? 表示疑似遮挡、未见明显遮挡、无法判断。固定判读后再执行第二步。输出清单同目录的 visual.json，控制台按（目检，预测）计数。核验后清理临时拼图和记录。

本次 190 帧 198 框中，圆 130、近方形 50、三角 18，一致 198，不一致 0。正面性不确定 3，疑似遮挡 4，遮挡状态不确定 24。放大无法恢复细节，近方形与短矩形边界有主观性。此为选定样本的 AI 目检，非人工真值，不能据此推断总体准确率或合成质量。
