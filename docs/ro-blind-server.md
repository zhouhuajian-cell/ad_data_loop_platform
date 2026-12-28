# RO 本地盲审服务

使用 Python 3.9+ 标准库。在仓库根目录运行，示例路径均为占位符。请将原图、标注文件和锁文件留在仓库外的本机私有目录。

```powershell
python tools/ro_blind_server.py --frames C:\review\frames --state C:\review\annotations.json --port 8765
```

浏览器打开终端打印的 http://127.0.0.1:8765/ 。端口默认 8765，传 0 自动分配。用 Ctrl+C 退出。首页 / 和 /index.html 仅加载 tools/ro_blind/index.html，需要前端文件就位。禁止反向代理或共享端口。本机其他进程能访问接口，服务没有用户认证。

## 数据与请求

- 只枚举 frames 直属普通文件中名称为 64 位小写十六进制加 .jpg 的文件，跳过符号链接。使用已核验的 1920×1080 匿名 JPEG，服务不解码、不检查元数据或图像摘要。复核期间保持目录与文件内容不变。
- GET /api/state 返回完整 JSON，包含按字典序排列的 ids、以无扩展名 ID 为键的 annotations、布尔 frozen 和整数 revision。新文件从版本 0 开始，每帧都是 pending，两个框列表为空。GET /frames/<id>.jpg 读取对应图像。
- POST /api/save 提交如下 JSON，替换单帧记录。POST /api/freeze 只提交最新版本号，例如 `{"revision":1}`。两个写接口均要求精确匹配的 Host 和 Origin、application/json、Content-Length，正文最多 1 MiB。不要使用 localhost 别名。

```json
{
  "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "revision": 0,
  "record": {"status":"positive","boxes":[[10,20,30,40]],"ignore":[]}
}
```

框均使用原图整数边界，满足 0 ≤ x1 < x2 ≤ 1920 和 0 ≤ y1 < y2 ≤ 1080。positive 至少有一个正框，empty 的 boxes 必须为空，均可有忽略区。pending 和 uncertain 可暂存框，都会阻止冻结。

## 保存与恢复

每次写成功后版本加一并返回完整状态。请求错误返回 4xx 和中文 error。遇到 409 请重新读取状态并核对本地编辑，避免覆盖他人修改。文件读写故障返回 500。请求中断后先读取最新状态再决定是否重试。

服务持有同级 .lock 文件的系统锁，退出时释放，残留锁文件可保留。请勿在运行中删除锁文件或外部编辑状态。写入使用同目录临时文件、fsync 和原子替换。全部帧确定后冻结，原状态文件即完整冻结 JSON，服务拒绝后续写入。冻结是应用层约束，不能防止外部程序篡改。重启使用相同参数，已有文件损坏或帧 ID 清单变化时拒绝启动。请备份冻结文件，另一次独立复核使用新的状态路径。

仅用临时合成数据运行测试：

```powershell
python -B -m unittest discover -s tests -p test_ro_blind_server.py
```
