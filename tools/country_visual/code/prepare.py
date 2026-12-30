from pathlib import Path
import os,sys,shutil,hashlib,json
here=Path(__file__).resolve().parent
live=Path('/opt/ue5_synth')
D=Path('/opt/ue5_releases/country-visual-20261230')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def patch(path,edits):
 s=path.read_bytes().decode().replace('\r\n','\n')
 for a,b in edits:
  assert s.count(a)==1,(str(path),a,s.count(a))
  s=s.replace(a,b)
 compile(s,str(path),'exec')
 path.write_text(s)
def main():
 panel=live/'dashboard/scene_panel.json'
 frame=live/'tools/frame_cached_worker.py'
 assert sha(panel)=='7f80576d692047afd0ee863c1de4e67cf15124e41d53f6c50be38dfb32643ab1'
 assert sha(frame)=='92a39a2b7ce0163f098ad2f77d5b05dec684bb9d27970cd40fce841433f40aff'
 cfg=json.loads(panel.read_bytes())
 D.mkdir()
 shutil.copyfile(panel,D/'previous.json')
 shutil.copy2(frame,D/'frame_cached_worker.old')
 shutil.copy2(frame,D/frame.name)
 dest=D/'scene'
 shutil.copytree(cfg['release'],dest)
 sdk=dest/'tools'
 for k,v in cfg['files'].items():assert sha(sdk/k)==v,k
 shutil.copy2(here/'router_v1.py',sdk/'country_reuse.py')
 patch(D/frame.name,[
 ('        class CachedMatcher(matcher):','''        import country_reuse as country
        history=getattr(screen,"ScanHistory",None)
        original_filter=getattr(history,"filter",None)
        roots=cfg.get("source_roots") or [cfg.get("source_root","")]
        use_index=bool(original_filter and not cfg.get("tsr_route") and not cfg.get("scene_condition")
                       and not cfg.get("project") and all(country.eligible(p) for p in roots)
                       and status.get("created",0)>Path(country.__file__).stat().st_mtime)
        active=[]
        def indexed_filter(self,paths,stop):
            if active:
                status["country_index"]="siglip-v1"
                paths=country.ordered_frames(paths,active[0],status)
            return original_filter(self,paths,stop)
        class CachedMatcher(matcher):'''),
 ('                super().__init__(*a,**kw)','                super().__init__(*a,**kw)\n                if use_index:active.append(self)'),
 ('            screen.Matcher=CachedMatcher','            screen.Matcher=CachedMatcher\n            if use_index:history.filter=indexed_filter'),
 ('            screen.Matcher=matcher','            screen.Matcher=matcher\n            if use_index:history.filter=original_filter')])
 patch(sdk/'scene_jobs.py',[
 ('    job=uuid.uuid4().hex','''    if path and mode=="indexed" and all(str(p).startswith("/mnt/logs_new/") for p in sources):
        spec["country_index"]=1
    job=uuid.uuid4().hex'''),
 ('        if spec.get("goal"):', '        if spec.get("country_index"):request["country_index"]=1\n        if spec.get("goal"):')])
 patch(sdk/'scene_search.py',[
 ('"fill","queued_mining"}:', '"fill","queued_mining","country_index"}:'),
 ('    source=(root/"clips.db").resolve()', '''    country_mode=mode=="indexed" and body.get("queued_mining") and body.get("country_index")==1
    if country_mode:
        if __package__:from . import country_reuse as country
        else:import country_reuse as country
    source=(root/"clips.db").resolve()'''),
 ('        rows=list(_read(db,project,cursor,scan_limit))','''        if country_mode:
            rows=list(_read(db,project,country.unpack_cursor(cursor)[1],country.WINDOW))
        else:
            rows=list(_read(db,project,cursor,scan_limit))'''),
 ('            for r in rows[:scan_limit]:','            for r in (rows[:country.WINDOW] if country_mode else rows[:scan_limit]):'),
 ('    has_more=len(rows)>scan_limit','''    if country_mode:
        rows,country_next=country.clip_page(rows,cursor,scan_limit,mining._unpack,plan,ground,counts)
    has_more=len(rows)>scan_limit'''),
 ('        next_id=last_id','        next_id=last_id\n    if country_mode and consumed:next_id=country_next[consumed-1]')])
 patch(sdk/'scene_source.py',[
 ('DRIVES={"V":','DRIVES={"S":"logs_new","V":'),
 ('        items=image_clip_records(pictures[0].parent,pictures)','''        items=image_clip_records(pictures[0].parent,pictures)
        if not items and str(pictures[0]).startswith("/mnt/logs_new/"):
            from country_reuse import camera_clips
            items=camera_clips(pictures,image_clip_records)''')])
 cfg['release']=str(dest)
 for name in ('scene_jobs.py','scene_search.py','scene_source.py','country_reuse.py'):
  cfg['files'][name]=sha(sdk/name)
 (D/'candidate.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2))
 print('ready')
if __name__=='__main__':main()
