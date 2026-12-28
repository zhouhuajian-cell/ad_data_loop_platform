# 本地需求与复核 API

宿主调用 `dashboard.center_api.dispatch(root, method, path, query, body)`，返回 HTTP 状态码和 JSON 字典。宿主指定隔离目录，服务只用该目录下的 `centers.sqlite3` 和库存模块。请求不带查询参数，GET 传空字典。库存中的 path 仅为元数据。此服务无认证，reviewer 是调用者填写的名称，只适合隔离预览。

以 `/api/centers/requirements` 为基址。字段见 [第二批契约](phase2-contract.md)。成功返回 200 和 ok=true。输入错误返回 400，记录不存在返回 404，方法错误返回 405，业务键或版本冲突返回 409，存储失败返回 500。失败响应包含 ok=false 和中文 error。

| 方法和相对路径 | 请求与结果 |
| --- | --- |
| GET 基址 | items 为当前需求摘要，按创建顺序倒排 |
| POST 基址 | 传 requirement 对象。相同项目、需求号、修订号、行号且内容一致时返回已有详情 |
| GET /{id} | 详情含当前配额、匹配的库存 items、历史 manifests |
| POST /{id}/select | version 和 ids 全量替换选择，空数组清空 |
| POST /{id}/review | version、非空 ids、decision、reviewer、note。支持 approved、rejected、withdrawn |
| POST /{id}/freeze | 传 version，允许非空且有缺口的内部清单 |
| GET /{id}/manifests/{manifest_id} | 返回冻结时的需求、配额、入选记录及 training_eligible=false |

创建版本为 1。每次成功选择、复核或冻结均返回新详情，下一次写入使用返回的 version。写事务先取得 SQLite 写锁再检查版本，批量请求整体提交或回滚。409 后应刷新并重新确认选择。需求列表、详情及写操作均按需求同步匹配库存。以候选 ID 为键，按键排序序列化完整库存记录并计算 SHA-256。行顺序、字段顺序及无关库存变化不影响版本。首次发现匹配库存变化时递增一次版本，即使旧页直接写入也会保存这一变化并返回 409。刷新后库存未变则版本稳定。外部文件只在加载时采样，SQLite 锁不约束外部文件写入。

选择按需求、候选 ID 和 object_id 保存。候选移出范围或内容替换时清除对应选择。仅资格或可读性变化时保留原内容选择和审核，重新计算配额并禁止批准不合格项。旧库自动增加选择的 object_id 列，首次同步时清除无法证明内容版本的旧选择并递增需求版本，保留审核和历史清单。复核逐条追加至 reviews，记录需求、候选、一期 object_id、复核编号、版本、决定、复核人、备注和 UTC 时间。只应用对应内容的最后一次决定，未复核显示 pending。取消选择保留历史，撤回应显式提交 withdrawn。未选择的原因是 not_selected，资格不符是 ineligible，其余原因沿用一期清单规则。approved_count 包含重复及超额的已选批准项，实际计数看 quota。

相同需求下，入选候选 ID 和 object_id 集合相同则复用首次快照和当时的复核编号。详情中的 manifest_id 指向最近一次冻结结果，历史列表按首次冻结版本倒排。快照只保存 JSON，不复制图片，不提供训练包。读取历史无需当前库存。

离线验证使用临时目录和注入的合成库存，在仓库根目录运行 `python -B -m unittest discover -s tests -p test_center_*.py -v`。
