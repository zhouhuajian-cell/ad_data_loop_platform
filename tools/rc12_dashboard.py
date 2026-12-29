"""Generate a self-contained TSR comparison on the verified C: drive."""
import argparse
from base64 import b64encode
from collections import Counter
import ctypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import quote
import zipfile

from PIL import Image


def check(condition, message):
    if not condition:
        raise ValueError(message)


def local(path, new=False):
    path = Path(path).absolute()
    check(os.name == 'nt' and path.drive.lower() == 'c:' and
          ctypes.windll.kernel32.GetDriveTypeW(path.anchor) == 3 and
          '..' not in path.parts and ':' not in str(path)[2:], '仅允许本机 C 盘')
    for p in reversed((path, *path.parents)):
        if new and p == path:
            reserved = os.path.isreserved(p) if hasattr(os.path, 'isreserved') else p.is_reserved()
            check(not os.path.lexists(p) and not reserved, '输出路径已存在或无效')
        else:
            check(not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                  '禁止使用链接或挂载点')
    check(path.resolve() == path, '路径发生重定向')
    return path


def load(path):
    return json.loads(local(path).read_bytes())


def index(rows):
    result = {}
    for row in rows:
        key = row['frame_id']
        check(re.fullmatch('[a-f0-9]{64}', key) and key not in result, '帧号无效或重复')
        result[key] = row
    return result


def classification(detection, semantic):
    for side in ('source', 'render'):
        matched = detection[side + '_matched']
        check(type(matched) is bool, '匹配状态缺失')
        for attr in ('score', 'iou'):
            metric = detection[side + '_' + attr]
            check((not matched and metric is None) or
                  (type(metric) in (int, float) and 0 <= metric <= 1), '检测指标越界')
    for side in ('original', 'rendered'):
        readout = semantic[side]
        check({'kind', 'value', 'unit', 'confidence'} <= readout.keys(), '语义字段缺失')
    decision = semantic['decision']
    check(decision in ('consistent', 'changed_value', 'uncertain', 'conflict'), '未知语义决策')
    if not detection['source_matched'] or not detection['render_matched'] or decision == 'conflict':
        return 'reject'
    return decision


def image(path, digest, width, height, box):
    data = local(path).read_bytes()
    check(sha256(data).hexdigest() == digest, '图像摘要不符 ' + path.name)
    with Image.open(BytesIO(data)) as im:
        check(im.format == 'JPEG' and im.size == (width, height), '图像尺寸或格式不符')
        im.verify()
    x1, y1, x2, y2 = box
    check(0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height, '目标框越界')
    return 'data:image/jpeg;base64,' + b64encode(data).decode('ascii')


def pair(row, source, rendered, version):
    fid = row['frame_id']
    obj = version['synthetic']
    check(row['source_sha256'] == fid and obj['source_bbox'] == row['source_parent']['box'],
          '原目标或原图不一致')
    result = dict(frame_id=fid, page=row['page'], material=obj['class'],
                  render_sha256=version['render_sha256'], neighbors=len(row['neighbors']),
                  source_box=obj['source_bbox'], render_box=obj['bbox'])
    for side, folder, digest in [('source', source, fid), ('render', rendered, version['render_sha256'])]:
        result[side] = image(folder / (fid + '.jpg'), digest, row['width'], row['height'],
                             result[side + '_box'])
    return result


def collect(root,semantic_file=None):
    private = root / 'rc11-private'
    delivery = root / 'platform' / '数据交付'
    reviewed = delivery / 'RO-890de4a3-语义复核'
    source = delivery / 'RO-890de4a3-P2-原标回流' / 'images'
    summary = load(reviewed / 'summary.json')
    package = summary['review']['package']
    p1 = summary['review']['source']
    check(all(re.fullmatch('[a-f0-9]{64}', v) for v in (package, p1)), '包标识无效')
    evidence = local(private / 'truth/final/evidence.jsonl')
    frames = index(json.loads(line) for line in evidence.read_bytes().splitlines())
    selected = {key for key, row in frames.items() if row['alternate'] is not None}
    det = index(load(private / 'rc12/detection.json')['rows'])
    sem = index(load(local(semantic_file) if semantic_file else private / 'rc12/semantics.json')['rows'])
    check(len(frames) == summary['p1'] and len(selected) == summary['review']['selected'] == 30
          and selected == set(det) == set(sem), '专项帧集合不匹配')
    rows = []
    for fid in sorted(selected, key=lambda key: frames[key]['page']):
        row = frames[fid]
        version = row['alternate']
        check(row['scene']['review_group'] == 'selected' and
              version['render_sha256'] == det[fid]['render_sha256'] == sem[fid]['render_sha256'],
              '专项图版本不匹配 ' + fid)
        status = classification(det[fid], sem[fid])
        item = pair(row, source, reviewed / package, version)
        item.update(status=status, model=det[fid]['model'], changed=not version['same_pixels'])
        for side in ('source', 'render'):
            for attr in ('matched', 'score', 'iou'):
                key = side + '_' + attr
                item[key] = det[fid][key]
        for key in ('decision', 'original', 'rendered', 'reason'):
            item[key] = sem[fid][key]
        rows.append(item)

    case, = (r for r in frames.values() if r['page'] == 86)
    check(case['frame_id'] == '16be65eb27927ee7fcd175b09250dd4713a22b5d4ced38a0c71105d788d48fb9'
          and case['render_sha256'] == '775a088c81e472560558c788295a8a245f95120d54ed8cf5ceac92489007dd35'
          and case['frame_id'] not in selected, 'P1 反例版本不符')
    example = pair(case, source, delivery / 'RO-890de4a3-P1' / p1, case)
    example['score'] = case['synthetic']['rc10m_check']['confidence']
    return dict(rows=rows, example=example, total=len(frames), reviewed=summary['review']['reviewed'],
                attempts=summary['trial']['attempts'], trials=summary['trial']['trials'])


def build(root, output, archive,semantic_file=None):
    root = local(root)
    output = local(output, new=True)
    archive = local(archive)
    check(output.suffix.lower() == '.html' and archive.suffix.lower() == '.zip'
          and zipfile.is_zipfile(archive), '请提供 HTML 新路径和有效 ZIP')
    data = collect(root,semantic_file)
    data['zip'] = quote(os.path.relpath(archive, output.parent).replace(chr(92), '/'), safe='/')
    data['zip_bytes'] = archive.stat().st_size
    template = local(Path(__file__).with_suffix('.html')).read_text(encoding='utf-8')
    marker = '__REPORT_JSON__'
    check(template.count(marker) == 1, '模板占位符异常')
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    before, after = template.split(marker)
    with output.open('x', encoding='utf-8') as stream:
        stream.writelines([before, payload.replace('<', r'\u003c'), after])
    return Counter(item['status'] for item in data['rows'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('root', 'output', 'archive'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--semantic-file',type=Path)
    print(dict(build(**vars(parser.parse_args()))))
