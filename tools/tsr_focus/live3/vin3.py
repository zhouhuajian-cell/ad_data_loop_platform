from stage3 import *
def apply():
 render=T/'render_selected.py'
 assert sha(render)=='02cbb206bb2959935b46337ecae7c9305a9ffe2eedbb564905ed01d62de0f34b'
 copy(render,W/'before-render_selected.py')
 s=render.read_text()
 s=s.replace('        if not p or not os.path.isfile(p):','''        vin_ref=is_loop(stem) and str(p).startswith("/mnt/logs_new/") and ".vin/.ad-ref-v1/" in str(p).lower()
        if not p or (not vin_ref and not os.path.isfile(p)):''')
 s=s.replace('                with open(p, "rb") as image:\n                    raw = image.read()','''                if vin_ref:
                    import source_frames
                    from pathlib import Path as RefPath
                    container=RefPath(source_frames.reader().source_path(p))
                    if (not container.is_absolute() or container.resolve(strict=True)!=container
                            or not str(container).startswith("/mnt/logs_new/") or container.suffix.lower()!=".vin"):
                        raise ValueError("invalid VIN container")
                    raw=source_frames.read_bytes(p)
                else:
                    with open(p, "rb") as image:
                        raw = image.read()''')
 assert 'raw=source_frames.read_bytes(p)' in s
 compile(s,'render.py','exec')
 (W/'render.py').write_text(s)
 f=W/'bridge.py'
 s=f.read_text()
 a=s.index('    if not p.is_absolute()');b=s.index('    if hashlib.sha256(raw)',a)
 s=s[:a]+'''    import source_frames
    if not p.is_absolute() or p.suffix.lower() not in loop.EXT or ".." in p.parts:
        raise ValueError("invalid frame path")
    if source_frames.is_reference(p):
        container=Path(source_frames.reader().source_path(str(p)))
        if (not str(container).startswith("/mnt/logs_new/") or container.suffix.lower()!=".vin"
                or container.resolve(strict=True)!=container):
            raise ValueError("invalid VIN container")
    elif p.resolve(strict=True)!=p:
        raise ValueError("linked frame path")
    raw=source_frames.read_bytes(str(p))
'''+s[b:]
 compile(s,'bridge.py','exec')
 f.write_text(s)
 print(sha(f),sha(W/'render.py'))
if __name__=='__main__':apply()
