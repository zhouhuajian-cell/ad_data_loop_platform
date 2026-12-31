from pathlib import Path
import hashlib,json,shutil,sys
P=Path('/opt/ue5_synth')
T=P/'tools'
W=Path('/opt/ue5_releases/semantic35-rc3-1231')
R=W.parent/'semantic35-rc2-1231'
E=Path('/data/avsynth/experiments/tsr-focus-1231')
A=E/'audit3'
D=Path('/data/avsynth/state/frame_screen')
DB='fine35-2.sqlite3'
RO='3511ea6c2dee49b592447f3f630197f4'
ID='9d89d0fb01454e9b8d1410a982de99b8'
AT='1f4c8401b82b42e691cc183e8aaab991'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(p,d):
 if d.exists():assert sha(p)==sha(d)
 else:shutil.copy2(p,d)
def stage():
 assert W==Path.cwd()
 assert sha(T/'run_fine35_rc16.py')=='6adc622973be5adb517437261c19fe1c75316433b298a1720d683a2369ee8d9b'
 assert sha(T/'tsr_sim_bridge.py')=='6906e6cab8ed117284fd10f221095cc28388143c99a48626ff65b188ebcc9d41'
 assert sha(A/'semantic35-rc3.npz')=='50ef832c21e5a98961419485bd5ebf8dc5eccc900ad5e3cb4eb8886c46ff0a4d'
 manifest=json.loads((R/'manifest.json').read_bytes())
 for n,v in manifest.items():
  assert sha(R/n)==v
  copy(R/n,W/n)
 for n in ['rc3_infer.py','semantic35-rc3.npz']:
  copy(A/n,W/n)
 for n in ['rc3_infer.py','semantic35-rc3.npz','rc3_live.py']:manifest[n]=sha(W/n)
 (W/'manifest.json').write_text(json.dumps(manifest,indent=2))
 for k in (RO,ID):
  (W/k).mkdir(exist_ok=True)
  for n in [DB,'approved.json','rows.json','status.json']:
   copy(D/k/n,W/('before-'+k+'-'+n))
 for f in [T/'run_fine35_rc16.py',T/'tsr_sim_bridge.py',P/'configs/tsr_sem_live.json']:copy(f,W/('before-'+f.name))
 s=(T/'run_fine35_rc16.py').read_text()
 s=s.replace('if version == "semantic35-1.0.0-rc.2":\n        import release_head\n        return release_head.apply(im,boxes,eng,result)','if version.startswith("semantic35-1.0.0-rc.3"):\n        import rc3_live\n        return rc3_live.apply(im,boxes,eng,result)')
 a=s.index('    if engine == "rc16" and mode == "lite":',s.index('def publish('));b=s.index('    fingerprint',a)
 s=s[:a]+'''    if engine == "rc16":
        location="/opt/ue5_releases/semantic35-rc3-1231"
        if location not in sys.path:sys.path.insert(0,location)
        import rc3_live
        rc3_live.validate()
        version=rc3_live.version(mode)
'''+s[b:]
 s=s.replace('        with ExitStack() as stack:', '''        if engine=="rc16":
            db.execute("CREATE TABLE IF NOT EXISTS aux(id TEXT PRIMARY KEY,x BLOB,v BLOB)")
        with ExitStack() as stack:''')
 s=s.replace('                    db.execute("INSERT INTO predictions', '''                    if engine=="rc16":
                        result,X,tiles=result
                        rc3_live.store(db,token,result,X,tiles)
                    db.execute("INSERT INTO predictions''')
 s=s.replace('        progress = dict(completed=True,','''        recovered=0
        if engine=="rc16":
            recovered=rc3_live.finish(db,rows)
            binding["weights_digest"]=hashlib.sha256((rc3_live.ROOT/"manifest.json").read_bytes()).hexdigest()
        progress = dict(completed=True,recovered=recovered,''')
 s=s.replace('        if db.execute("PRAGMA quick_check")','        if engine=="rc16":db.execute("VACUUM")\n        if db.execute("PRAGMA quick_check")')
 a=s.index('        except InferenceError:');b=s.index('class InferenceError',a)
 s=s[:a]+'''        except InferenceError:
            # Keep a retriable checkpoint instead of publishing a different classifier.
            raise


'''+s[b:]
 assert s.count('rc3_live.store(')==1 and 'rc3_live.finish(' in s
 compile(s,'candidate.py','exec');Path('candidate.py').write_text(s)
 s=(T/'tsr_sim_bridge.py').read_text().replace('FINE = {','FINE = {"semantic35-1.0.0-rc.3","semantic35-1.0.0-rc.3-full","semantic35-1.0.0-rc.2",').replace('requires complete RC16 v2 overlay','requires completed supported TSR classification')
 Path('bridge.py').write_text(s)
 cfg=json.loads((P/'configs/tsr_sem_live.json').read_bytes())
 cfg.update(classification_version='semantic35-1.0.0-rc.3',full_classification_version='semantic35-1.0.0-rc.3-full',manifest=str(W/'manifest.json'),verified_at='2026-12-31')
 Path('config.json').write_text(json.dumps(cfg,indent=2,ensure_ascii=False))
if __name__=='__main__':stage()
