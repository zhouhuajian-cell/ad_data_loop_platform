from lookup import *
from catalog import *
sample=pg("select id from inventory.reconciled where status='matched' group by id having count(distinct family)>=2 limit 1")
assert len(resolve(sample)[0]['references'])>=2
p='/mnt/logs_new/018_LYNK01-001/overseas/Europe/AT/a.vin/.ad-ref-v1/2-3/42/'
assert identity(p+'clip.jpg')==identity(p+'tsr.jpg')
assert identity(p+'clip.jpg')!=identity(p.replace('/42/','/43/')+'clip.jpg')
try:identity('/mnt/logs_new/../logs/sample');raise AssertionError()
except ValueError:pass
assert int(pg("select count(*) from inventory.reconciled where status='drift'"))==0
assert not pg('show listen_addresses')
a=pg('select count(*) from inventory.frames')
pg('BEGIN;DELETE FROM inventory.frames WHERE false;ROLLBACK;')
assert a==pg('select count(*) from inventory.frames')
print('OK',a)
