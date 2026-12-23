"""Delete one completed task's generated files; never accept a source path."""
import json
import os
import re
import shutil
from pathlib import Path


# HARD RED LINE: source mounts are read-only. File deletion is allowed only
# below platform-generated output roots, never below a source path such as /mnt.
_GENERATED_OUTPUT_ROOTS = (Path('/data/render_hybrid'), Path('/data/render/manual_task_records'), Path('/tmp'))


def _assert_generated_delete_path(path, allowed_roots=_GENERATED_OUTPUT_ROOTS):
    """Refuse any filesystem deletion outside explicitly generated outputs."""
    candidate = Path(path).resolve()
    for root in allowed_roots:
        base = Path(root).resolve()
        try:
            inside = os.path.commonpath([str(candidate), str(base)]) == str(base)
        except ValueError:
            inside = False
        if inside:
            return
    raise ValueError('红线：源数据只读，只允许删除平台生成产物，拒绝删除: ' + str(path))


def _audit(job, ok, msg):
    """DEL-AUDIT: 记录每次删除尝试，便于排查用户报错。"""
    try:
        import time
        with open('/data/avsynth/state/task_delete.log', 'a', encoding='utf-8') as f:
            f.write('%s\t%s\t%s\t%s\n' % (
                time.strftime('%Y-%m-%d %H:%M:%S'), job, 'OK' if ok else 'FAIL', msg[:200]))
    except Exception:
        pass


def _delete_screen(key):
    """Remove only files owned by a frame-screen job, never paths from rows."""
    import fcntl
    import frame_screen as screen

    folder = screen.job(key)
    root = screen.ROOT
    if (root.resolve() != root.absolute() or folder.is_symlink()
            or folder.resolve().parent != root.resolve() or not folder.is_dir()):
        raise ValueError("清洗任务不存在或路径异常")
    allowed = {"status.json", "config.json", "rows.json", "approved.json",
               "excluded.json", "worker.log", "stop", "pause", "review.lock",
               "resume.sqlite3", "resume.next", "resume.next-journal"}
    _assert_generated_delete_path(folder, (Path("/data/avsynth/state/frame_screen"), Path("/tmp")))
    if (folder / "status.json").is_symlink() or not (folder / "status.json").is_file():
        raise ValueError("清洗任务记录异常")
    if (folder / "review.lock").is_symlink():
        raise ValueError("清洗任务锁异常")
    with (folder / "review.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("任务正在复核或下载，请稍后再试")
        files = list(folder.iterdir())
        if any(p.name not in allowed or p.is_symlink() or not p.is_file() for p in files):
            raise ValueError("清洗目录含异常文件，已取消删除")
        record = screen.status(folder)
        if record.get("id") != key or record.get("config", {}).get("mode") not in ("image", "object"):
            raise ValueError("清洗任务身份校验失败")
        if record["state"] not in {"stopped","failed","review","empty","ready","delivered"}:
            raise ValueError("运行、排队或交付校验中的任务不能删除，请先停止")
        for p in sorted(files, key=lambda p:p.name == "status.json"):
            p.unlink()
        folder.rmdir()
    return {"ok": True, "deleted": [key]}


def delete_task(job, tsr_root='/data/render/tsr_v3_10'):
    if re.fullmatch("[0-9a-f]{32}", job or ""):
        try:
            result = _delete_screen(job)
        except Exception as exc:
            _audit(job, False, str(exc))
            raise
        _audit(job, True, "frame screen records")
        return result
    if (job or '').startswith('CLEAN_'):
        from mining_bridge import delete_clean_pool
        result = delete_clean_pool(job)
        if not result.get('ok'):
            raise ValueError(result.get('error') or '删除清洗池失败')
        return {'ok': True, 'deleted': [job]}
    if re.fullmatch(r'gnd_\d+_[0-9a-f]{6}', job or ''):
        record = Path('/data/render/manual_task_records') / (job + '.json')
        try:
            meta = json.loads(record.read_text(encoding='utf8'))
        except FileNotFoundError:
            meta = {}
        if meta.get('kind') == 'gnd' and meta.get('channel') in ('dispatch', 'project', 'run'):
            if meta.get('state') not in ('done', 'failed'):
                raise ValueError('任务仍在运行，请结束后再删除')
            out = Path('/data/render_hybrid') / job
            if meta.get('output_job') != job or out.is_symlink():
                raise ValueError('任务产出路径无效')
            deleted = []
            if out.is_dir():
                _assert_generated_delete_path(out, (Path('/data/render_hybrid'),))
                shutil.rmtree(out)
                deleted.append(str(out))
            _assert_generated_delete_path(record, (Path('/data/render/manual_task_records'),))
            record.unlink()
            return {'ok': True, 'deleted': deleted + [str(record)]}
    # MANUAL-RECORD-DEL: 单帧手工任务（tsr_/obj_ 记录），只清记录文件
    if re.fullmatch(r'(?:tsr|obj)_\d+_[0-9a-f]{6}', (job or '').strip()):
        rec = Path('/data/render/manual_task_records') / (job.strip() + '.json')
        if rec.is_file():
            try:
                meta = json.loads(rec.read_text(encoding='utf8'))
            except (OSError, ValueError):
                meta = {}
            if meta.get('state') not in ('done', 'failed'):
                _audit(job, False, '手工任务仍在运行')
                raise ValueError('任务仍在运行，请结束后再删除')
            _assert_generated_delete_path(rec, (Path('/data/render/manual_task_records'),))
            rec.unlink()
            _audit(job, True, '删除 1 项')
            return {'ok': True, 'deleted': [str(rec)]}
    raw = (job or '').strip()
    # DEL-FIX: 容忍前端传入 walk_ 前缀（TSR 目录名带前缀）
    job = re.sub(r'^walk_', '', raw)
    if not re.fullmatch(r'(?:[A-Za-z][A-Za-z0-9]*_\d{8}(?:_\d{6})?(?:_[A-Za-z0-9]+)?|[0-9a-f]{10}|obj3d_[0-9a-f]{10})', job):
        if re.fullmatch(r'task_[0-9a-f]{16}', job):
            msg = '这是数据批次链接不是任务；请删除对应的 objtask_/gndtask_ 任务'
        elif raw and raw == job:
            msg = '任务编号无效（示例：objtask_20261201_132402_9e7251 / TH_20261126_192324_fa904e）'
        else:
            msg = '任务编号无效：%s' % raw[:60]
        _audit(raw, False, msg)
        raise ValueError(msg)
    roots = [Path('/data/render_hybrid'), Path(tsr_root)]
    candidates = []
    for root in roots:
        for name in (job, 'walk_' + job):
            p = root / name
            if p.exists():
                if p.is_symlink() or p.resolve().parent != root.resolve():
                    _audit(raw, False, '不允许删除链接或源数据目录')
                    raise ValueError('不允许删除链接或源数据目录')
                candidates.append(p)
    for p in candidates:
        for name in ('task.json', 'summary.json'):
            try:
                meta = json.loads((p/name).read_text(encoding='utf8'))
            except (OSError, ValueError): continue
            pid = int(meta.get('pid') or 0)
            if pid:
                try:
                    stat = Path('/proc/%d/stat' % pid).read_text()
                    cmd = Path('/proc/%d/cmdline' % pid).read_bytes()
                    if stat.split(') ', 1)[1][0] != 'Z' and (str(p).encode() in cmd or job.encode() in cmd):
                        _audit(raw, False, '任务仍在运行 pid=%d' % pid)
                        raise ValueError('任务仍在运行（pid %d），请结束后再删除' % pid)
                except OSError: pass
    files = [Path('/tmp') / ('prescreen_' + job + '.json'),
             Path('/tmp') / ('prescreen_prog_' + job + '.json'),
             Path('/tmp') / ('prescreen_thumbs_' + job)]
    for root in roots[1:]:
        files.extend(root / ('walk_' + job + suffix) for suffix in ('_progress.json', '.log', '_config.json'))
    deleted=[]
    for p in candidates + files:
        if not p.exists(): continue
        if p.is_symlink(): raise ValueError('不允许删除链接')
        allowed = list(roots) if p in candidates else [Path('/tmp'), tsr_root]
        _assert_generated_delete_path(p, allowed)
        if p.is_dir(): shutil.rmtree(p)
        else: p.unlink()
        deleted.append(str(p))
    if not deleted:
        # DEL-IDEMPOTENT: 目录本身已不存在 = 之前删过，按成功处理（幂等）
        if not candidates:
            _audit(raw, True, '已删除（幂等）')
            return {'ok': True, 'deleted': [], 'idempotent': True,
                    'note': '该任务已不存在（可能已删除）'}
        _audit(raw, False, '未找到产出')
        raise ValueError('服务器未找到该任务产出；记录未删除')
    _audit(raw, True, '删除 %d 项' % len(deleted))
    return {'ok':True, 'deleted':deleted}
