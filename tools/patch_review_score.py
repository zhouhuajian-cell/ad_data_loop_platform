"""Patch only the two classifier readouts in the tracked review bundle."""
from pathlib import Path
import hashlib, sys

def build(src, out):
    raw=src.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="6f7f63cd401ec3aac3b72db1f36935bcef1f26d064059ad7eb78a8860a6a4512"
    text=raw.decode()
    for old,new in [('o((100*l.fine_score).toFixed(1))+"%"+o(l.fine_score<.7?" 待复核":"")','o(reviewConfidence(l,1))'),
                    ('o(Math.round(l.fine_score*100))+"%"','o(reviewConfidence(l,0))')]:
        assert text.count(old)==1
        text=text.replace(old,new)
    helper="""function reviewConfidence(hit,digits){
      const v=hit.fine_conf??hit.fine_score;
      if(hit.face_group==="back"||!Number.isFinite(v)||v<0||v>1)return "—";
      return (v*100).toFixed(digits)+"%"+(digits&&v<.7?" 待复核":"");
    }
    """
    out.write_bytes((helper+text).encode())

if __name__=="__main__":
    build(*map(Path,sys.argv[1:]))
