"""Read-only local RO evidence. The explicitly configured root is trusted."""
import hashlib
import json
import os
import re
import stat
from threading import Lock


IMAGE_ID = re.compile(r'ro_[0-9a-f]{64}')
TASK = '890de4a3a0d44535826c9caf53492da4'


def _check(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError('不允许链接或特殊文件')
    return info


def _read(path, info):
    with path.open('rb') as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError('文件已更换')
        return stream.read()


def _parse(raw):
    data = json.loads(raw)
    summary, items = data['summary'], data['items']
    if summary['task_id'] != TASK or summary['available'] != len(items):
        raise ValueError('证据任务或数量不匹配')
    for key, item in items.items():
        if (not IMAGE_ID.fullmatch(key) or item['image_sha256'] != key[3:]
                or not re.fullmatch('[0-9a-f]{64}', item['thumb_sha256'])):
            raise ValueError('证据摘要无效')
    return dict(ok=True, summary=summary, items=items)


class Evidence:
    """One cache per server. Snapshot changes happen offline."""

    def __init__(self, root):
        self.root = root
        self._lock = Lock()
        self._version = None
        self._data = None

    def load(self):
        with self._lock:
            path = self.root / 'ro-evidence.json'
            try:
                (self.root / 'demo.marker').lstat()
            except FileNotFoundError:
                try:
                    info = _check(path)
                except FileNotFoundError:
                    pass
                else:
                    version = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
                    if self._version != version:
                        self._data = _parse(_read(path, info))
                        self._version = version
                    return self._data
            self._version = self._data = None
            return dict(ok=True, summary=None, items={})

    def image(self, key):
        if not IMAGE_ID.fullmatch(key):
            return None
        item = self.load()['items'].get(key)
        if item is None:
            return None
        path = self.root / 'thumbs' / (key[3:] + '.jpg')
        try:
            _check(path.parent, directory=True)
            raw = _read(path, _check(path))
        except (OSError, ValueError):
            return None
        if (raw.startswith(b'\xff\xd8') and raw.endswith(b'\xff\xd9')
                and hashlib.sha256(raw).hexdigest() == item['thumb_sha256']):
            return raw
        return None
