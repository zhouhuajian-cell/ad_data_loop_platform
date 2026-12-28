"""Loopback-only preview for five-center demand workflows. Never imports dashboard.server."""
import argparse
import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qsl

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
MAX_BODY = 2 * 1024 * 1024


def demo(root):
    marker = root / 'demo.marker'
    return marker.is_file() and marker.read_text(encoding='utf-8').strip() == 'centers-demo-v1'


def build_server(root, dist, dispatch, port=18762):
    root, dist = Path(root).resolve(strict=True), Path(dist).resolve(strict=True)
    if not root.is_dir() or not (dist / 'index.html').is_file():
        raise ValueError('需明确指定隔离目录和已构建的前端目录')
    if root == dist or dist in root.parents or (REPO / 'dashboard') in root.parents or root == REPO:
        raise ValueError('业务数据必须与静态资源和服务源码分开存放')

    class Handler(BaseHTTPRequestHandler):
        def reply(self, code, data, content_type='application/json; charset=utf-8'):
            raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.end_headers()
            self.wfile.write(raw)

        def error(self, code, msg):
            self.reply(code, {'ok': False, 'error': msg})

        def handle_request(self):
            hosts = {f'{h}:{self.server.server_port}' for h in ('localhost', '127.0.0.1')}
            host = self.headers.get('Host', '')
            if host not in hosts or self.headers.get('Origin', 'http://' + host) != 'http://' + host:
                return self.error(403, '仅允许本机同源访问')
            u = urlsplit(self.path)
            path = unquote(u.path)
            if '\\' in path or '\x00' in path or '..' in path.split('/') or u.netloc:
                return self.error(400, '无效路径')
            body = {}
            if self.command == 'POST':
                if self.headers.get_content_type() != 'application/json':
                    return self.error(415, '仅接受 JSON')
                try:
                    length = int(self.headers.get('Content-Length','0'))
                    if not 0 < length <= MAX_BODY:
                        return self.error(413, '请求体为空或过大')
                    body = json.loads(self.rfile.read(length))
                    if not isinstance(body, dict):
                        raise ValueError()
                except ValueError:
                    return self.error(400, '请提交有效的 JSON 对象')
            if path == '/api/centers/health' and self.command == 'GET':
                return self.reply(200, dict(ok=True, sandbox=True, demo=demo(root)))
            if path.startswith('/api/centers/'):
                code, result = dispatch(root, self.command, path, dict(parse_qsl(u.query)), body)
                return self.reply(code, result)
            if self.command != 'GET':
                return self.error(404, '本地预览未开放此操作')
            if path in ('/', '/v2'):
                self.send_response(302)
                self.send_header('Location','/v2/requirements')
                self.end_headers()
                return
            if path.startswith('/v2/'):
                prefix = dist
                rel = path[4:]
                if not rel.startswith('assets/') and '.' not in rel:
                    rel = 'index.html'
            elif path in ('/static/tsr-loop/entry.js','/static/eu-cz-gps/entry.js','/static/bump-quality.js'):
                prefix = REPO/'dashboard'
                rel = path[1:]
            else:
                return self.error(404,'隔离预览仅连接需求与复核接口')
            file = (prefix / rel).resolve()
            if prefix not in file.parents or not file.is_file() or file.suffix not in (
                    '.css','.html','.js','.svg','.woff','.woff2','.png','.ico','.jpg'):
                return self.error(404,'找不到预览资源')
            mime = {'.js':'text/javascript', '.css':'text/css', '.html':'text/html'}.get(
                file.suffix, mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            data = file.read_bytes()
            if file == dist / 'index.html':
                data = data.replace(b'<html ', b'<html data-centers-preview ', 1)
            return self.reply(200, data, mime)

        def do_GET(self):
            try:
                self.handle_request()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as exc:
                self.log_error('preview request failed: %s', type(exc).__name__)
                self.error(500,'隔离服务读取失败，请检查数据和配置')

        do_POST = do_GET

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, required=True)
    ap.add_argument('--dist', type=Path, required=True)
    ap.add_argument('--port', type=int, default=18762)
    args = ap.parse_args()
    from dashboard.center_api import dispatch
    with build_server(args.root, args.dist, dispatch, args.port) as httpd:
        print(f'http://127.0.0.1:{httpd.server_port}/v2/requirements', flush=True)
        httpd.serve_forever()
