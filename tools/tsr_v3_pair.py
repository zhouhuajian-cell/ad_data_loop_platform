"""Paired V2/V3 material comparison on identical source and target keys."""
from tsr_gain_render import *
from tsr_v3_weather import weather
import sys
V2=Path("/data/avsynth/experiments/tsr-gain-20261230")


def run():
    assert Path.cwd().resolve()==Path.cwd() and Path.cwd().stat().st_dev==V2.stat().st_dev
    assert digest(Path(sim.__file__).read_bytes())=="eb1ff4fd47d478e5b5ee1d4f9937c2b9c9ffc0b7e62dd5162736d6066f645261"
    cv2.setNumThreads(1)
    dest=Path.cwd()/"frames";dest.mkdir()
    with open("result.jsonl","x") as out:
        for prefix,folder in (("A",V2),("B",V2/"extra")):
            for line in (folder/"result.jsonl").read_text().splitlines():
                row=json.loads(line)
                key=prefix+str(row["idx"])
                source=Path(row["original"]);asset=Path(row["template"])
                assert source.resolve()==source and RUN in source.parents and asset.resolve()==asset and LIB in asset.parents
                raw=source.read_bytes()
                assert digest(raw)==row["sha"] and digest(asset.read_bytes())==row["asset_sha"]
                orig=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
                old,err=sim.clean_2d_render(orig,row["src_box"],"circle",cv2.imread(str(asset),-1))
                if old is None:raise ValueError(err)
                img,box,mask,*_=old
                assert box==row["box"]
                assert digest(cv2.imencode(".jpg",img,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes())==row["output_sha"]
                result,meta=weather(orig,img,mask,box,row["sha"])
                assert np.array_equal(result[mask==0],img[mask==0])
                f=dest/(key+".jpg")
                assert cv2.imwrite(str(f),result,[cv2.IMWRITE_JPEG_QUALITY,95])
                row.update(idx=key,v2_path=row["path"],v2_sha=row["output_sha"],renderer="v3-weather-1",
                           path=str(f),output_sha=digest(f.read_bytes()),weather=meta)
                print(json.dumps(row,allow_nan=False),file=out)
    print("rendered",len(list(dest.iterdir())),flush=True)
    with locked():print(audit(Path("result.jsonl"),Path("qc.jsonl"),device="0",batch=6),flush=True)

if __name__=="__main__":run()
