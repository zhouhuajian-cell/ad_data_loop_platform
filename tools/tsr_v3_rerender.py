from tsr_gain_render import *
from tsr_v3_rim import panel
import os
def main():
    root=Path.cwd()
    cv2.setNumThreads(1)
    (root/"rim").mkdir()
    os.chdir(root/"rim")
    out=Path.cwd()/"frames";out.mkdir()
    counts=Counter()
    with open("result.jsonl","x") as stream:
        for line in (root/"result.jsonl").open():
            row=json.loads(line)
            p=Path(row["original"])
            a=Path(row["template"])
            assert digest(p.read_bytes())==row["sha"] and digest(a.read_bytes())==row["asset_sha"]
            im=cv2.imread(str(p))
            candidate=panel(im,cv2.imread(str(a),-1),row["box"],row["sha"])
            if candidate is None:
                row["weather"]["method"]="weather_only"
            else:
                image,fields=candidate
                path=out/(row["idx"]+".jpg")
                assert cv2.imwrite(str(path),image,[cv2.IMWRITE_JPEG_QUALITY,95])
                row.update(path=str(path),weather=fields,output_sha=digest(path.read_bytes()),renderer="v3.1-rim")
            counts[row["weather"]["method"]]+=1
            print(json.dumps(row,allow_nan=False),file=stream)
    print(counts,flush=True)
    with locked():print(audit(Path("result.jsonl"),Path("qc.jsonl"),"0",6))
if __name__=="__main__":main()
