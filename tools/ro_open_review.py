"""Open the existing local RO review workspace, starting its loopback server if needed."""
import argparse
import http.client
import json
import re
import sys
import webbrowser
from pathlib import Path

from centers_preview import build_server, demo
from dashboard.center_api import dispatch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--dist', type=Path, required=True)
    parser.add_argument('--serve-only', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    key = (root / 'review-id.txt').read_text(encoding='ascii').strip()
    if demo(root) or not re.fullmatch('[0-9a-f]{32}', key) or not (root/'centers.sqlite3').is_file():
        raise ValueError('Invalid local review workspace')
    url = 'http://127.0.0.1:18763/v2/requirements?id=' + key
    try:
        server = build_server(root, args.dist, dispatch, 18763)
    except OSError:
        conn = http.client.HTTPConnection('127.0.0.1',18763,timeout=6)
        try:
            conn.request('GET','/api/centers/requirements')
            r=conn.getresponse()
            if r.status != 200 or not any(x['id']==key for x in json.load(r)['items']):
                raise RuntimeError('Another local service uses port 18763')
        finally:
            conn.close()
        if not args.serve_only:
            webbrowser.open(url)
        return
    with server:
        if not sys.stderr:
            server.RequestHandlerClass.log_message = lambda *a: None
        if args.serve_only:
            print(url, flush=True)
        else:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == '__main__':
    main()
