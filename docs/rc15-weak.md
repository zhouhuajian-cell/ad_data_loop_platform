# RC15 弱类别局部分类实验

对应 G3，以 P3、P4、P5 约束实验。目标是用原始检测框周围的真实场景区分区域限速、普通限速、解除限速及稀有出入口牌。冻结 RC14-P 定位结果。新分类只影响类别，不能增加检出框数，也不能据本实验宣布 G2 达标。

## 上游核查

只读比对 05_tlts/TLTS_overseas/tool/step1_parse_xml_crop_ts.py，SHA256 与 configs/tsr/rc12_36.json 中记录的 7ff7cea4 一致。第 174–226 行把 LimitTypeOverseas=TrafficReduce 下的 trafficReduceSubType 分为 ResidentialArea、PedestrianOrChild、NonMotorizedArea 和其他。type=RELEASE 指结束。CityLimit、Motorway、ExpressWay、Zone 直接按 LimitTypeOverseas 区分。源 ID 50、52、55 与当前工程枚举一致。上游第 250–259 行将 fuzzy 或 Level2 的速度类分到 58–61 检查项。RC14 仍保留其类别。本轮未改变原标、排除范围或计数分母。

RC14-P 的已知诊断集有以下情况。

- 区域限速误成普通限速 80 个均在奥地利，含 65 个同一录制目录。预测框高与参考框高之比中位数 0.69，正确者 0.88。
- 解除限速误成普通限速 59 个，其中 58 个为同一俄罗斯目录。误判 IoU 中位数 0.95。全体 59 个均为清晰且非 Level2。
- 解除降速（非机动车）2 个均来自同一奥地利目录，误成解除快速路。历史原训练集中同类 17 个，德国 16、捷克 1。
- 解除降速（行人）5 个均为捷克夜景，均标 fuzzy。城市限速 2 个均来自同一奥地利目录。均被归为 Other。
- 高速限速 32 个中 14 个漏定位，语义纠错只可能影响已定位部分。

## 实验与隔离

仅用 train.jsonl 的 16466 条真实目标训练，包含 20 个输出类，目录及图像 SHA 与 val 无交集。短边至少 17，按固定随机种子从全训练集选取。非专题类作 Other 背景。邻近帧相关性及不同目录同一路段仍需检查。网络只输入像素，不输入国家、文件名、目录、标签或日期。

输入为预测框左右各补 50% 宽，上下各补 62% 高的 BGR 裁图，保留边界内可读取部分。训练端使用同样的上下文，随机缩放、平移、颜色扰动，对两种区域限速额外模拟预测框纵向截短。全程 CPU，按训练集频率负幂加权，固定种子 15017，128 张一批，14 轮，每轮 128 批。未用历史验证图选择 epoch 或拟合参数。

原 RC14-P 历史有牌诊断面板 6666 帧、34 业务类，中近景原标 8466 个。原始输出框先在整帧按分数、IoU ≥ 0.50 一对一匹配，再按预测和原标各自的短边 ≥ 24 计精确率与召回率。该面板无 ignore 区，39 帧没有达到提取尺寸的预测框仍参与 GT 统计。原分子分别为 7626 和 7554。只在匹配结果之外改判类别，禁止凭输出所落的目录推断国家或语义。原始模型为 RC14-P 的类别分数，分歧暂存的 Other 按 0 分处理。

- speed 只允许 max_speed 候选变为 non_speed 或区域限速起止。
- conservative 允许专题类别互相纠正，专家置信度至少 0.90，原类别为 Other 或目标为三种稀有类时至少 0.97。原始置信度达到 0.96 时还须专家至少 0.98。分数领先第二类至少 0.55。
- explore 作为启发式上界，专家置信度至少 0.70，分数领先第二类至少 0.35。各模式均保留非专题输入、原类别与专家相同的输入、专家输出 Other 的输入。分数未经概率校准，不能当作实测正确率。

## 首轮真实测量

仅统计历史数据。全部实验以同一版本 RC14-P 为基底。

|模式|业务 P|业务 R|改判数|全部类别中由错转对|全部类别中由对转错|
|---|---:|---:|---:|---:|---:|
|base|92.21%|89.23%|0|0|0|
|speed|92.71%|89.71%|43|41|0|
|conservative|91.70%|89.75%|146|48|73|
|explore|87.62%|90.09%|608|85|404|

由错转对、由对转错按短边达到 24 的预测所匹配的所有原标计算，含 Other，与按参考框尺寸统计的业务召回分子可能不同。speed 在奥地利多正确找回 16 个区域限速，在俄罗斯和斯洛伐克多正确找回 24 和 1 个解除限速，2 个原错误转为另一个错误。捷克无变化。奥地利 P/R 从 87.49/88.70 到 88.14/89.37。conservative 和 explore 都有大量 Other 误转为业务类，不推荐。探索模式对解除行人 4/5、城市 1/2、解除非机动车 0/2，前两类只有 4/19 和 1/62 的精确率。

## 接口与回放

在本机仓库运行 `python -B -m unittest discover -s tests -p test_rc15_weak.py`。CPU 运行环境需有 numpy、OpenCV、PyTorch，模型摘要取自首轮训练日志。单框接口接收原图 BGR uint8，原始像素绝对 xyxy，国家双字母码，原输出类和该类的浮点概率。国家仅随结果返回，不参与预测。

```python
from rc15_weak import Expert
expert = Expert(weights_path, '83e3d7735aadf68139a5a7691129187e90111f2f171a6cd97fe13de28bed109c')
decision = expert.predict(image, box, country, code, class_probability, mode='speed')
```

返回字典保留原类、候选类、专家分数、次选与原因。读取相邻帧、图像路径或来源目录均不属于接口。低于 24 像素、超出词表者返回原类。仅作离线候选，无交付批准权限。

已确认隔离路径 `/data/models/tsr_sign_global/runs/rc15-20261229/weak` 保存训练、数据准备、评估和上级调度需要的权重。禁止覆盖已完成结果。复现应在另一个已确认本地实例中镜像该目录结构及输入（RC12 sign、sign-data、joint14、v3-ro-20261226/raw），设置工作目录为该 weak 路径，清空 CUDA_VISIBLE_DEVICES，HOME、TMPDIR、TMP、TEMP、XDG_CACHE_HOME、TORCH_HOME、HF_HOME、MPLCONFIGDIR 均指向该路径，OMP、OpenBLAS 和 MKL 各最多 2 线程，以 taskset 限制总共 3 个逻辑核。按顺序串行执行：

```sh
python -B rc15_weak_data.py train eval
python -B rc15_weak_fit.py
python -B rc15_weak_eval.py
python -B rc15_weak_smoke.py
```

实际 train.json 摘要 f246b7c1，eval.json 摘要 5afe0ad5，eval-summary.json 摘要 ecb5ad4c。七国 9 个原图预测接口置信度与单框裁图一致。训练采样固定，只跑一个种子。需用未参与筛选的新录制道路验证。测试包不含权重、训练原图、私有清单和逐帧标注。

## 第二轮双模型复核

从同一训练区追加 7200 个真实 Other，排除首轮相同框。总量 23666，种子 15018，类别频数指数 -0.35，16 轮，每轮 180 批。两个模型用同一像素输入，paired_speed 只对原 max_speed 中两模型均指向 non_speed 或区域起止的候选改判，要求几何平均分至少 0.70 且每个分数至少 0.50。保留其他所有结果。推荐该模式继续独立验证。

|模式|正确预测 / 预测|正确找回 / 应检|P|R|改判|原对改错|
|---|---|---|---|---|---|---|
|paired_speed|7685/8270|7613/8466|92.93%|89.92%|61|0|
|second_speed|7671/8270|7599/8466|92.76%|89.76%|46|0|
|paired|7687/8357|7615/8466|91.98%|89.95%|156|73|
|rare_probe|7687/8286|7615/8466|92.77%|89.95%|77|10|

paired_speed 收回区域限速 31 个和解除限速 28 个，另 2 个原错改为其他错误。奥地利 2178/2454、2158/2398，捷克 1760/1954、1738/2013。其他新增来自俄罗斯 27 个和斯洛伐克 1 个。解除行人区在 rare_probe 为 TP 2、预测 8、原标 5。城市限速 0/2、解除非机动车 0/2。三者不能按试验结果直接自动放行。局部目检提示红斜杠蓝底自行车结束牌与德国黑白样式不同，奥地利白底蓝框城市牌需补同域真图。

训练 XML 对账锁定 gt02/ledger.jsonl 状态 train 的 49313 帧，49213 有历史语义记录。11 个专题类未见上述 100 个整帧带来漏标。城市限速 XML 306，索引 304，漏 2 个越界框。解除非机动车 XML 18、索引 17，漏 1 个越界框。解除行人区 22 全收。三个越界目标均为德国，前两者框内面积约为原框 68%/89%，后者 97%，未自动裁边。原始标注抽查不代表独立人工真值。

首轮数据准备后，使用同一隔离环境运行以下程序。

```sh
python -B rc15_weak_distractors.py
python -B rc15_weak_fit.py second
python -B rc15_weak_pair.py
python -B rc15_weak_audit.py
```

接口用 `from rc15_weak_pair import PairedExpert`，`PairedExpert(primary_path, primary_sha256, secondary_path, secondary_sha256).predict(image, box, country, code, class_probability)`。首轮权重为 weak.pt。第二权重 second.pt 的 SHA256 为 c12e527df856ac1341ea109542150cc7a4fdfd78d67c14b7147303568af8a04d。默认 paired_speed，七国真实限速框各一帧已验证接口。pair-summary.json 的 SHA256 为 4b83294696df377b77fb22d187ecec95f450f653d38c1c87ea1e711f422e0094。旧诊断集用于观察选型，禁止据此宣称独立达标。
