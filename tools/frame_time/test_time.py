import sys,struct,json,unittest,tempfile,os,subprocess,itertools,sqlite3
from unittest.mock import patch
from pathlib import Path
from PIL import Image
import frame_time as ft
sys.path.insert(0,sys.argv.pop(1))
ft.bind_engine(Path(sys.path[0])/'frame_screen.py')
import frame_screen as screen
import source_frames


class Sampling(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir="/opt/ad_mining/workspace")
        self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name)
        self.src=self.base/"source"
        self.src.mkdir()
        screen.ROOT=self.base/"state"
        screen.ROOT.mkdir()

    def test_boundaries(self):
        for unit,n,step in [("s",3600,3600),("min",30,1800),("h",1,3600),("frame",3600,0)]:
            self.assertEqual(ft.validate(dict(unit=unit,value=n)),step*ft.NS)
        for value in [0,-1,1.2,"30",True]:
            with self.assertRaises(ValueError):ft.validate(dict(unit="min",value=value))
        self.assertEqual(list(ft.select([(0,"a"),(1799,"b"),(1801,"c"),(3600,"d"),(9000,"e")],1800)),list("acde"))

    def test_stills(self):
        for t in (0,10,1799,1800,3599,3600,5400):
            Image.new("RGB",(48,32)).save(self.src/f"{1781500000+t}.000.jpg")
        cfg=dict(directories=[str(self.src)],interval=dict(unit="min",value=30))
        imgs=list(ft.inputs(screen,cfg))
        self.assertEqual([int(Path(p).stem.split(".")[0])-1781500000 for p in imgs],[0,1800,3600,5400])
        cfg["interval"]=dict(unit="h",value=1)
        self.assertEqual(list(ft.inputs(screen,cfg)),imgs[::2])
        Image.new("RGB",(48,32)).save(self.src/"frame001.jpg")
        with self.assertRaises(ValueError):list(ft.inputs(screen,cfg))
        self.assertEqual(ft.timestamp("001_1781500000123_1_0.jpg"),1781500000123000000)

    def test_vin_segments(self):
        def write(name,values):
            with open(self.src/name,"wb") as f:
                f.write(b"\x05\x13\0\0")
                for i,t in enumerate(values):
                    head=bytearray(284)
                    struct.pack_into("<II",head,0,326,276)
                    head[24:34]=b"VIN/F_H264"
                    f.write(head+struct.pack("<I",6)+b"x"*6+struct.pack("<IQQQQ",32,i,(1700000000+t)*ft.NS,0,1))
        write("B.vin",[0,27,1700])
        write("A.vin",[1750,1800,3500,3600,5400])
        for n,expected in [(30,[0,1,3,4]),(60,[0,3])]:
            cfg=dict(directories=[str(self.src)],interval=dict(unit="min",value=n))
            refs=list(ft.inputs(screen,cfg))
            self.assertEqual([int(r.split("/")[-2]) for r in refs],expected)
            self.assertIn("B.vin",refs[0])
            self.assertTrue(all("A.vin" in r for r in refs[1:]))

    def test_video(self):
        for name in ("a","b"):
            subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=blue:size=48x32:rate=2","-frames:v","7",str(self.src/(name+".mp4"))],check=True)
        cfg=dict(directories=[str(self.src)],interval=dict(unit="s",value=2))
        refs=list(ft.inputs(screen,cfg))
        self.assertEqual([int(r.split("/")[-2]) for r in refs],[0,4,1,5])
        self.assertTrue(all(source_frames.read_bytes(r) for r in refs))

    def test_variable_rate(self):
        path=self.src/"test.mp4"
        path.touch()
        with patch.object(ft,"video_clock",return_value=[(i*ft.NS,1) for i in [0,28,1799,1800,2000,3599,3600]]):
            result=list(ft.media([str(path)],2,source_frames.reader(),1800*ft.NS))
            self.assertEqual([int(r.split("/")[-2]) for r in result],[0,3,6])

    def test_extracted_2m(self):
        for size in (2,8):
            root=self.src/f"Vin_device_{size}M"/"cam_st_x2f_front"
            for part in (1,2):
                folder=root/f"run_{part}"
                folder.mkdir(parents=True)
                for t in (0,5,1800):
                    stamp=1780000000000+((part-1)*3600+t)*1000
                    Image.new("RGB",(48,32)).save(folder/f"25_{stamp}_13_14.jpg")
        cfg=dict(directories=[str(self.src)],interval=dict(unit="min",value=30))
        samples=list(ft.inputs(screen,cfg))
        self.assertEqual(len(samples),4)
        self.assertEqual(cfg["source_files"],6)
        self.assertTrue(all("Vin_device_2M" in x for x in samples))
        self.assertEqual([ft.timestamp(p) for p in samples],[(1780000000+1800*i)*ft.NS for i in range(4)])

    def test_project(self):
        data=[(str(t),json.dumps(dict(video_source=dict(video_path="v",timestamp=t)))) for t in (3599,0,2,1800,3600)]
        self.assertEqual(list(ft.project_times(data,1800*ft.NS)),["0","1800","3600"])

    def test_submit_and_worker(self):
        for j in (0,1799,1800,3599,3600):
            Image.new("RGB",(48,32)).save(self.src/f"{1781500000+j}.jpg")
        body=dict(action="search",mode="object",directory=str(self.src),labels=["水马"],stride=1,per_second=False)
        for unit,value,n in (("min",30,3),("h",1,2),("s",1800,3),("frame",3600,1)):
            spec=dict(unit=unit,value=value)
            with patch.object(subprocess,"Popen") as launcher:
                launcher.return_value.pid=1234
                job=ft.submit(screen,dict(body,interval=spec))
                self.assertEqual(launcher.call_count,1)
            folder=screen.job(job["id"])
            cfg=screen.load(folder/"config.json")
            self.assertEqual(cfg["interval"],spec)
            def check(key,action):
                self.assertEqual(len(list(itertools.islice(screen.inputs(cfg),0,None,cfg["stride"]))),n)
            old=os.getcwd()
            try:
                os.chdir(folder)
                with patch.object(screen,"worker",side_effect=check),patch.object(screen,"inputs",screen.inputs),patch.object(screen,"ScanHistory",screen.ScanHistory,create=True):
                    ft.run(screen.__file__,job["id"],"search")
            finally:
                os.chdir(old)

if __name__=="__main__":unittest.main()
