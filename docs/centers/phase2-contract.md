# 五中心第二批接口约定

目标为本地隔离的独立图片需求、库存、复核、冻结和内部样包清单。只运行合成数据及显式指定的本地样例。严禁自动搜寻或接入生产目录、启动旧 dashboard/server.py 或读写生产数据库。公开 API 不接受文件路径、数据库路径或上传。暂不出真实训练包。

## 分工和模块边界

- 总控负责 tools/centers_preview.py，本地 HTTP 服务和隔离验收。预览脚本用 python -B tools/centers_preview.py --root <隔离目录> --dist <Vite 输出目录> --port 18762 启动，绑定 127.0.0.1。只在调用时读取本地需求和 JSON 库存。默认不初始化示例、不代理旧服务，提供 GET /api/centers/health。入口 /v2/requirements。
- 数据模块 dashboard/center_inventory.py 提供 load_inventory(root: Path) -> list[dict]。从 root/inventory.json 读取数组，不访问源图片。提供 seed_demo(root: Path) 在不存在库存时写入示例，不得覆盖。提供 CLI python -B -m dashboard.center_inventory demo --root <隔离目录> 和文档。可额外支持显式离线导入。候选字段与下面约定一致。无库存返回空数组，非法库存抛 ValueError，非预期 IO 错误上抛。
- 后端模块 dashboard/center_api.py 提供 dispatch(root: Path, method: str, path: str, query: dict[str,str], body: dict) -> tuple[int, dict]。path 不含查询串，以 /api/centers/ 开头。用独立 SQLite 文件 root/centers.sqlite3 存储需求、选择、审计与冻结清单。通过 from dashboard.center_inventory import load_inventory 获取登记数据，基于 dashboard.center_manifest.freeze 做配额与去重。不得改旧服务、原预检或已有模块。允许新增 dashboard/center_store.py。
- 前端路由 /requirements，在首页和交付中心可见，并从数据、挖掘、质量等页面提供带上下文的入口。只走真实 API，服务不可用显示离线或未启用，不虚构数据。可将交付、库存、复核聚合为一张需求详情页。
- QA 独立验收工具 tools/centers_acceptance.py --base http://127.0.0.1:18762，仅限回环地址及合成库存，须先校验 health 返回 sandbox:true、demo:true。每次用独立需求 ID，不能删除现有数据。只用 Python 标准库。无需依赖其他分支运行，集成后总控执行。

## 数据和契约

库存每行是 dashboard.center_manifest.Candidate 的所有字段，加 id（唯一稳定、URL 安全的字符串）、eligible（布尔，表示来源质量资格）、name（展示文件名）。首期仅支持单张独立图片，camera、captured_at、source_id、asset_key、asset_sha256、image_sha256、target_id、task_id 等均可追溯。decision 取 pending、approved、rejected、withdrawn。eligible=false 或 readable=false 不能批准，不能计入配额。已冻结内容不随库存文件和后续撤回变化。

合成数据统一使用 country=RO、target=交通标牌、scene=前视。包括 real-1、real-2、real-3 三个不同内容的合格实采，real-copy 与 real-1 内容摘要相同、来源不同，sim-1、sim-2 两个不同合格合成，sim-blocked 为未通过质量门槛的合成，unreadable 为不可读图片，other-country 为德国。初始全 pending。合成文件还应在 root/demo.marker 中写入文本 centers-demo-v1，供预览隔离校验。库存中的 path 是元数据，不用它开放文件读取。

HTTP 接口全部 JSON，成功包含 ok:true，失败非 2xx 且 {ok:false,error:中文原因}。以下均省略 /api/centers 前缀，字段名不改。
- GET /requirements → {ok:true,items:[summary,...]}。summary 是 {id,requirement,version,quota,selected_count,approved_count,manifest_id}。id 为稳定不透明字符串，version 为从 1 开始的整数并发控制，manifest_id 为最近冻结 ID 或 null。quota = {real,synthetic,gap,real_needed,synthetic_remaining}。approved_count 为当前选中且已批准的条目数，合格独立图片数用 real + synthetic。未冻结要显示当前估算。
- POST /requirements 请求 {requirement:{project,demand_id,revision,line_id,country,target,scene,quantity,min_real_pct,max_synthetic_pct,acceptance,output_format,owner,deadline}}，即一期 Requirement 的全部必填项。revision 为字符串，deadline 为 YYYY-MM-DD，其余按 dataclass。以 project+demand_id+revision+line_id 为唯一业务键，重复一致返回同一详情，冲突返回 409。成功 200 或 201，返回 detail。
- GET /requirements/{id} → detail。detail 为 summary 所有字段平铺加 {ok:true,items:[...],manifests:[...]}。items 只列匹配国家、场景与目标的库存项，每项包含库存字段（decision/review_id 已按当前复核覆盖），以及 selected:bool、included:bool、reason:排除原因代码或null。未入选默认 selected=false。manifests 为 [{manifest_id,version,quota}]。
- POST /requirements/{id}/select 请求 {version,ids:[...]}，全量替换选择，支持清空；未知或越界 ID 拒绝，必须原子。POST /requirements/{id}/review 请求 {version,ids:[...],decision,reviewer,note}，仅复核选中条目，支持 approved、rejected、withdrawn，reviewer 非空，note 字符串。两接口返回更新后的 detail。过期 version 返回 409，不得部分写入。审核决定按需求、候选及内容版本绑定；库存内容替换后不能继承旧审核。复核操作需有独立审计记录。
- POST /requirements/{id}/freeze 请求 {version} → detail，冻结当前已验收、合格、去重、按配额截取的清单。允许有缺口的非空内部样包清单，禁止空包；同内容重复冻结不得产生新快照。后续撤回只影响当前估算和下次冻结。GET /requirements/{id}/manifests/{manifest_id} → {ok:true,manifest_id,requirement,quota,items:[入选库存记录含追溯信息],training_eligible:false}。只允许同一需求查询。前端提供清单 JSON 下载，清晰标注仅供内部复核。
- 所有写接口需要当前 version（创建除外）；成功返回的 version 为下次写入依据。前端遇 409 要提示刷新，禁止静默覆盖。

验收示例：需求 4 张，最低实采75%，最高合成25%。选中并批准 real-1、real-2、real-3、real-copy、sim-1、sim-2 后实采3、合成1、缺口0；撤回 real-2 后实采2、合成1、缺口1、至少补实采1。原快照保持4张。
