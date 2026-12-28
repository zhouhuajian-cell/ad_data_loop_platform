# RO 方牌固定 F06 目检

在 8af226e 基线上执行以下命令。预览需要 Pillow，查看临时目录中的 assets 和五张编号拼图后按回车清理。第二条脚本命令只在结果不存在时创建 square-visual.json，复用已冻结的 READS，不会重新生成目检意见。

```powershell
$d="$env:LOCALAPPDATA/TSR-PR/shape-1229"
python -B tools/ro_square_visual.py $d --preview
python -B tools/ro_square_visual.py $d
python -B -m unittest discover -s tests -p test_ro_square_visual.py
```

仅读 replay570.json 的 primary 方牌。通过 SSH 在任务主机用隔离目录和 CPU 核验原图 SHA，复用 ro_jpeg_model.py 的路径、邻牌保护和 JPEG95 编码段，每例重置 OpenCV 和 NumPy 种子 1229。源码截取依赖该版本的函数布局。固定输入顺序及全帧 JPEG SHA 序列摘要以阻止漂移。清单里的质检字段在首次目检记录固定后才读取。按 index、sha、box、asset 校验五素材共 250 条唯一关联，只有 F06 重渲染和核对 jpeg_sha，50/50 一致。

用 view_image 查看左原右合成的匿名局部图，编号按清单顺序。50 例均看似正面或近正面。fit 表示贴合、扩大或变形，rim 和 old_graphic 表示疑似残边和旧图案透出，? 表示无法确认，no 表示未见。neighbor 的 - 表示局部未见明确邻牌，clean 表示可见邻牌未见明显污染。visibility 分 clear、soft、broken，后两者分别表示模糊和局部破碎。放大插值不能恢复小字，白边、阴影和原图光晕难以区分。未见可明确辨认的旧箭头透出，无法排除局部混色。

|AI 目检|例数|pixel 通过|status passed|RC10M 匹配|joint|
|---|---:|---:|---:|---:|---:|
|C 未见明显缺陷|22|22|4|22|4|
|U 无法判定|15|15|0|10|0|
|D 疑似明显缺陷|13|13|1|4|0|

45 例 unchecked 均为 no_matching_detection。其中 18 例 C 仍被 RC10M 匹配，值得复核质检检测匹配环节。另有凹口、黄边和文字带扭曲等可见问题，index 407 的红条疑似折断却通过 status，RC10M 未匹配。AI 目检不是人工真值，不能据此计算误拒率或判定模型因果。连续相似机位也不应视为独立样本。

原素材按顺序为 F06 蓝底多行地名和红色封路提示、F13 浅底街区绕行示意和禁左标、F27 蓝底三条箭头与限速圈、P17 白底 STOP 50m、P49 白底黑色眼镜人脸与手杖图标。缩小后文字密度、对比度及图形轮廓差异明显。本次仅看其原样，未对其余四种合成做视觉排名。
