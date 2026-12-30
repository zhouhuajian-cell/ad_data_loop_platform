import collections
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import country_reuse as cr


class TestCountryReuse(unittest.TestCase):
    def test_cursor_survives_live_backfill(self):
        rows=[dict(id=f'{n:064x}',payload={'frame_paths':[str(n)]}) for n in range(77)]
        seen=[];cursor=''
        class Model:
            def texts(self, labels):
                return [np.ones(1152)]
        plan={'branches':[{'targets':['person']}]}
        for round_id in range(100):
            base=cr.unpack_cursor(cursor)[1]
            data=[r for r in rows if r['id']>base][:cr.WINDOW+1]
            with patch.object(cr,'order',side_effect=lambda g,*a: sorted(range(len(g)),reverse=round_id%2==0)):
                chunk,next_=cr.clip_page(data,cursor,3,lambda v:v,plan,Model(),collections.Counter())
            seen.extend(r["id"] for r in chunk)
            if not next_[-1]:break
            self.assertLess(cursor,next_[-1])
            self.assertLessEqual(len(next_[-1]),160)
            cursor=next_[-1]
        self.assertEqual(sorted(seen),[r["id"] for r in rows])

    def test_complete_fallback(self):
        with patch.object(cr,'lookup',side_effect=sqlite3.OperationalError('unavailable')):
            self.assertEqual(cr.order([['1'],['2']],lambda:None,{}),[0,1])
        self.assertFalse(cr.eligible('/mnt/Data_Platform/old.jpg'))
        self.assertFalse(cr.eligible('/mnt/logs_new/../other'))
        self.assertFalse(cr.eligible('/mnt/logs_new_backup/x'))

    def test_stale_vector_is_not_used(self):
        with tempfile.TemporaryDirectory() as t, patch.object(cr,'ROOT',Path(t)):
            p='/mnt/logs_new/vehicle/Europe/AT/session/img.jpg'
            with sqlite3.connect(Path(t)/'AT.sqlite') as db:
                db.executescript('create table meta(k,v); create table frames(path,stamp,vector);')
                db.execute('insert into meta values("model",?)',(cr.VERSION,))
                db.execute('insert into frames values(?,?,?)',(p,'1:1',np.eye(1,1152,dtype='<f2').tobytes()))
            db.close()
            real_stat=os.stat
            def fake(path,*a,**kw):
                if str(path)==p:return type('St',(),{'st_size':1,'st_mtime_ns':clock})()
                return real_stat(path,*a,**kw)
            with patch('os.stat',side_effect=fake):
                clock=1
                self.assertIn(p,cr.lookup([p]))
                clock=2
                self.assertEqual(cr.lookup([p]),{})

    def test_matching_and_unindexed_survive(self):
        data=[['p0'],['p1'],['p2']]
        with patch.object(cr,'lookup',return_value={'p2':np.ones(1152)}):
            stats={}
            self.assertEqual(cr.order(data,lambda:np.ones(1152),stats),[2,0,1])
            self.assertEqual(stats['country_vectors'],1)
            self.assertEqual(cr.order(data,lambda:np.ones(16),{}),[0,1,2])
