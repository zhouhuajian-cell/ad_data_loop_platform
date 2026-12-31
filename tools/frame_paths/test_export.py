import sys,unittest,tempfile,json,io,zipfile,csv
from pathlib import Path
sys.path.extend(['/opt/ue5_synth/dashboard','/opt/ue5_synth/tools'])
from frame_paths_export import export

class PathLists(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        (self.d/'config.json').write_text('{"mode":"object"}')
        def row(name,labels,path):
            return dict(sha256=name*64,hits=[dict(label=k) for k in labels],path=path)
        self.rows=[row('a',['高速','高速','城市道路'],'/mnt/logs_new/ES/1.jpg'),
                   row('b',['非城市道路'],'/mnt/logs_new/ES/2.jpg'),
                   row('c',['高速'],'/mnt/logs_new/ES/3.jpg'),
                   row('d',['高速'],'/mnt/logs_new/ES/4.vin/.ad-ref-v1/version/82/ref.jpg')]
        (self.d/'rows.json').write_text(json.dumps(self.rows))
        (self.d/'excluded.json').write_text(json.dumps(['c'*64]))

    def unpack(self,*args):
        z=zipfile.ZipFile(io.BytesIO(export(self.d,*args)))
        return {k:z.read(k).decode('utf-8-sig').splitlines() for k in z.namelist()}

    def test_all(self):
        z=self.unpack()
        self.assertEqual(len(z),4)
        self.assertEqual(z["按分类/高速.txt"],[r"S:\ES\1.jpg",r"S:\ES\4.vin"])
        csv_rows=list(csv.reader(z["原始路径汇总.csv"]))
        self.assertEqual(len(csv_rows),5)
        self.assertIn('82',[r[4] for r in csv_rows])

    def test_selected(self):
        self.assertEqual(len(self.unpack('',["a"*64])),3)
        self.assertEqual(len(self.unpack('高速',["a"*64])),2)
        with self.assertRaises(ValueError):self.unpack("高速",["b"*64])
        with self.assertRaises(ValueError):self.unpack("",["c"*64])
        with self.assertRaises(ValueError):self.unpack("",[])
        self.assertFalse((self.d/"approved.json").exists())
    def test_filter(self):
        self.assertEqual(len(self.unpack("非城市道路")["按分类/非城市道路.txt"]),1)
        with self.assertRaises(ValueError):self.unpack("不存在")

if __name__=="__main__":unittest.main()
