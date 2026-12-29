"""One-shot, current-thread-only context usage estimate. Only parse counters and never return or persist chat text."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
from uuid import UUID

PERCENT = 90
HEADER = re.compile(rb'^\s*\{\s*"timestamp"\s*:\s*"[^"]+"\s*,\s*(?:"ordinal"\s*:\s*\d+\s*,\s*)?"type"\s*:\s*"event_msg"\s*,\s*"payload"\s*:\s*\{\s*"type"\s*:\s*"token_count"\s*[,}]')


def locate(root, thread, now=None):
    if not re.fullmatch(r'[0-9A-Fa-f-]{36}', thread):
        return None
    try:
        identifier = UUID(thread)
        day = (datetime.fromtimestamp((identifier.int>>80)/1000, timezone.utc)
               if identifier.version==7 else now or datetime.now(timezone.utc))
    except (ValueError,OverflowError,OSError):
        return None
    root = root.resolve()
    if os.name=='nt' and root.drive.upper()!='C:':
        return None
    for offset in (0,-1,1):
        folder = root/(day+timedelta(days=offset)).strftime('%Y/%m/%d')
        if folder.resolve()!=folder or not folder.is_dir():
            continue
        matches = [p for p in folder.glob('rollout-*-'+str(identifier)+'.jsonl')
                   if p.is_file() and p.resolve()==p and not p.is_symlink()]
        if len(matches)==1:
            return matches[0]
        if len(matches)>1:
            return None
    return None


def from_event(line):
    if len(line)>65536 or not HEADER.match(line[:220]):
        return None
    try:
        event = json.loads(line)
        payload = event['payload']
        if event['type']!='event_msg' or payload['type']!='token_count':
            return None
        info = payload['info']
        used = info['last_token_usage']['total_tokens']
        capacity = info['model_context_window']
        when = event['timestamp']
        if type(used) is not int or type(capacity) is not int or used<1 or capacity<1:
            return None
        dt = datetime.fromisoformat(when.replace('Z','+00:00'))
        if dt.tzinfo is None:
            return None
    except (ValueError,TypeError,KeyError,AttributeError):
        return None
    return dict(available=True,used=used,window=capacity,percent=round(100*used/capacity,3),
                observed_utc=dt.astimezone(timezone.utc).isoformat(),
                handoff_due=(used*100>PERCENT*capacity),threshold=PERCENT)


def latest(path):
    # Work backwards in bounded blocks. Do not parse any non-counter record.
    with path.open('rb') as handle:
        pos = handle.seek(0,os.SEEK_END)
        limit = max(0,pos-32*1024*1024)
        carry = b''
        while pos>limit:
            length = min(131072,pos-limit)
            pos -= length
            handle.seek(pos)
            lines = (handle.read(length)+carry).split(b'\n')
            carry = b'' if pos==0 else lines.pop(0)[:65537]
            for line in reversed(lines):
                result = from_event(line)
                if result:
                    return result
    return None


def read():
    try:
        root = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'sessions'
        path = locate(root,os.environ.get('CODEX_THREAD_ID',''))
        if path:
            observation = latest(path)
            if observation:
                return observation
    except OSError:
        pass
    return dict(available=False,handoff_due=None,threshold=PERCENT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--warn-only',action='store_true')
    args = parser.parse_args()
    result = read()
    if not args.warn_only or result['handoff_due'] or not result['available']:
        print(json.dumps(result,ensure_ascii=True))


if __name__=='__main__':
    main()
