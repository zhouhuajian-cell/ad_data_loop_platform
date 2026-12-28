"""Country routing for RC10M. ISO membership, calibration and asset availability are separate."""
import json
import os
import re
import math
from functools import lru_cache
from pathlib import Path

ISO = Path('/usr/share/iso-codes/json/iso_3166-1.json')
DASHBOARD = Path(__file__).resolve().parents[1] / 'dashboard'
RULES = DASHBOARD/'static/tsr-loop/countries.json'
REVIEWS = Path('/data/avsynth/state/task_reviews')


@lru_cache(maxsize=1)
def countries():
    return {x['alpha_2']:x['name'] for x in json.loads(ISO.read_text(encoding='utf8'))['3166-1']}


def rules():
    return json.loads(RULES.read_text(encoding='utf8'))


def normalize(value):
    raw = str(value or '').strip()
    if not re.fullmatch('[A-Za-z]{2}',raw) or raw.upper() not in countries():
        raise ValueError('请选择有效的 ISO 两位国家代码')
    return raw.upper()


def path_codes(value, config):
    by_name = {name.casefold():code for code,name in countries().items()}
    by_name.update({name.casefold():normalize(code) for name,code in config.get('aliases',{}).items()})
    parts = re.split(r'[/\\]+',str(value))
    found = set()
    for i,part in enumerate(parts):
        prev = parts[i-1].lower() if i else ''
        if part.casefold() in by_name:
            found.add(by_name[part.casefold()])
        elif part.upper() in countries() and (part.isupper() or
                prev in ('europe','asia','africa','oceania','america','overseas','country','countries')):
            found.add(part.upper())
    return found


def choose(code, root, config):
    found = path_codes(root,config)
    if len(found)>1:
        raise ValueError('路径含多个国家，请选择单个国家的数据目录')
    if code.upper()=='AUTO':
        if not found:raise ValueError('无法从路径确定国家，请手选')
        return found.pop()
    cc=normalize(code)
    if found and cc not in found:
        raise ValueError('路径国家与手选国家不一致')
    return cc


def threshold(country, config):
    cut = float(config['thresholds'].get(country,config['generic']))
    if not math.isfinite(cut) or not .01 <= cut <= .99:
        raise ValueError('国家阈值配置错误')
    return cut


def country_folder(library, code):
    country=normalize(code)
    root=Path(library).resolve(strict=True)
    candidates=[d for d in root.iterdir() if d.is_dir() and not any(x in d.name for x in ('备份','废弃','停用')) and
        re.fullmatch(country+r'(?:_[\u3400-\u9fff][^/]*)?',d.name,re.I|re.ASCII)]
    exact=[d for d in candidates if d.name==country]
    found=exact or candidates
    if len(found)!=1:
        raise ValueError('无本国素材或目录不唯一，请核对国家素材库')
    if found[0].is_symlink() or found[0].resolve().parent!=root:
        raise ValueError('国家素材目录无效')
    return found[0]


def assets(library,code):
    from batch_replace import tsr_mod
    from tsr_shape_guard import allowed_material,asset_geometry
    folder=country_folder(library,code)
    table={}
    for f in sorted(folder.iterdir()):
        if f.is_symlink() or not f.is_file() or f.suffix.lower()!='.png':
            continue
        key=tsr_mod.normalize_class_name(f.stem)
        try:
            if allowed_material(str(f)) and asset_geometry(str(f))[0]:
                table.setdefault(key,str(f))
        except (ValueError,OSError):
            continue
    if not table:raise ValueError('本国无可用单牌透明素材，仅支持检测')
    return table


def capability(code):
    try:
        library=json.loads((DASHBOARD/'config.json').read_text(encoding='utf8')).get('tsr_library') or '/data/tsr_library_v2'
        table=assets(library,code)
        return dict(available=True,count=len(table),classes=list(table))
    except Exception as exc:
        return dict(available=False,count=0,classes=[],reason=str(exc)[:160])


def check_review(record):
    key=record['task']
    if not re.fullmatch('[a-f0-9]{10}',key):raise ValueError('无效检测任务')
    path=REVIEWS/('tsr_rc10m_'+key+'.json')
    required = record.get('review_required',False) or record['country'] not in rules()['existing']
    reviews=json.loads(path.read_bytes()) if path.is_file() else {}
    r=reviews.get(record['stem'],{})
    if r.get('status')=='issue':
        raise ValueError('已驳回的候选帧不可仿真')
    if required and (r.get('status')!='approved' or
                     r.get('note')!=record['country']+':'+record['sha']):
        raise ValueError('新国家候选需先人工确认原图和标牌框')
