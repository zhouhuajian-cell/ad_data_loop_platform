# P1-06 罗马尼亚同帧真值核验 · 2026-12-29

基线 47e2cbe，沿用 [P0 验收](tsr-p0-acceptance-20261229.md) 的原图 SHA256 身份。任务 890de4a3a0d44535826c9caf53492da4 在本次可核验范围内，完整人工 TSR 真值覆盖 **0/1,888**。维持合成目标预标注资格。不能推断其他归档不存在标注。

## 只读实测

- P0 轨迹 1,948 帧与 600 个盲审摘要相交 60 帧，整帧排除。余下 1,888 帧中几何未确认 1,093 帧。逐帧核验 scan 候选、原任务 rows 的 SHA256、路径和尺寸，以及 24,715 项原任务采样清单的位置。1,888 个不同毫秒值，逻辑相机取原路径相机段。复用 P0 的图像摘要，未打开图片、私有标注、队列或原始 XML。
- 参照 tsr_p0_truth.py 和 train_tsr_sign_global_multi.py，检查 TLTS 海外 OCR 已标注目录第一层，44 个符合 overseas_tsr 命名的条目，RO 标记 0。无递归。runs 直接子目录的两个 sources.json 取 selected 或顶层映射（57,786 和 1,160 项），一个 copies.jsonl 取第三列图像标识（58,640 项）。共 117,586 条含重复，均可提取毫秒时间。图像标识和时间分别命中 0 帧。早期清单键未独立核实为原图摘要。忽略 augmented，过滤常见预标注、模型和仿真名称，清单只用于定位。
- ClipFlow 的 clips 表以 mode=ro&immutable=1 查询活跃且 video 含 done_data 的 3,146 个片段，仅比较名称、视频路径段与原图末三级非相机长目录段（至少 12 字符）及完整时间戳文件名，均命中 0 帧。目录筛选是已标注来源的近似条件，可能遗漏其他挂载、改名、区间内帧和未合并 WAL。片段不证明帧级标注。未查私有详情、模型输出或评审内容。
- 一个 CPU 进程通过 stdin 执行，服务器无落盘。默认输出包含按清单类型及路径排序的文件摘要，复测应比较 index_hashes 和计数。活跃索引可变，目录、数据库未冻结。未核实物理相机、时钟偏移或重编码等价性。

## 接口

在具备相同只读挂载的环境，P0 指向本次隔离根目录。仅标准库。命令输出单个 JSON，输入异常非零退出。

~~~bash
python3 -B tools/tsr_p1_truth_search.py "$P0"
python3 -B tools/tsr_p1_truth_search.py "$P0" --gaps
python3 -B tools/tsr_p1_truth_search.py "$P0" --returns returns.json --approved reviewed.json
python3 -B -m unittest discover -s tests -p test_tsr_p1_truth_search.py
~~~

默认只汇总。--gaps 仅供受控环境程序消费，禁止展示、提交或外发。gaps 每行含 frame_id（原图 SHA256）、source_job、camera、timestamp_ms、width、height、path_sha256（原 POSIX 路径 UTF-8 摘要）、leads 和 reason。按 frame_id 排序。脚本固定本批计数，依赖受控原始排除表，计数无法防止同规模篡改。

回流为 JSON 数组。每项复制缺口行去掉 leads、reason，添加 origin 固定 human_original_tsr、complete 固定 true、非空 review_id 和 objects 数组。每个对象仅含非空 category 和整数 bbox，采用左上含右下不含的 xyxy 像素坐标。允许人工确认的空帧。只接收已授权并预先隔离盲审的回流。独立复核方提供 reviewed.json，按 frame_id 映射到整行 json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() 的 SHA256 小写十六进制值。不得由提交者自行核准。

工具拒绝重复帧、重复框、越界、来源声明异常、身份或批准摘要不符。通过数仅记 pending_review。摘要仅校验一致性，不能证明签发者、人工来源、类别语义或全帧完整性。后续需独立核对原图字节、来源授权、签发记录、类别字典、漏标及目标一一对应，再走 P0 正式合并与语义质检。工具始终不签发 trusted 或训练资格，missing 保留全部未获独立验证的帧。本次只用合成数据验证回流，五项单元测试通过。
