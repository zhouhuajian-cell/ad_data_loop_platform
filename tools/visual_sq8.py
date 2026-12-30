"""SQ8-v2 storage. The SigLIP embedding identity is independent of the persisted format."""
import hashlib,sqlite3,time
from pathlib import Path
import numpy as np
import functools

REV="sq8-20261231-01"
PIN="51f835c31cc0dd7afacc3378cde6340540967f207c7bc0c02f3638c25555d14c"
D=1152
FMT="sq8-faiss-minrange-v2"
MODEL='siglip-so400m-384@9fdffc58afc957d1a03a25b10dba0329ab15c2a3:rgb-normalized-f16-v1'
class Codec:
    def __init__(self,raw):
        if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("unverified SQ8 calibration")
        self.raw=raw
        self.base,self.span=np.frombuffer(raw,dtype='<f4').reshape(2,D)
        if not np.isfinite(self.base+self.span).all() or not (self.span>0).all():raise ValueError("range")
    def pack(self,x):
        x=np.asarray(x,dtype=np.float32)
        if x.shape[-1]!=D or not np.isfinite(x).all():raise ValueError("bad features")
        norms=np.linalg.norm(x,axis=-1,keepdims=True)
        if np.any(abs(norms-1)>.01):raise ValueError("unnormalized features")
        return np.clip(((x/norms-self.base)/self.span)*255,0,255).astype('u1')
    def unpack(self,codes):
        x=self.base+(np.asarray(codes,dtype=np.float32)+.5)*(self.span/255)
        length=np.linalg.norm(x,axis=-1,keepdims=True)
        if np.any(abs(length-1)>.05):raise ValueError("out-of-range SQ8 vector")
        return x/length
    def encode(self,b):
        if len(b)!=2*D:raise ValueError('raw vector length')
        x=np.frombuffer(b,dtype='<f2').astype('f')
        q=self.pack(x)
        try:
            if float(x@self.unpack(q))/float(np.linalg.norm(x))>=.995:return q.tobytes()
        except ValueError:pass
        # SQ8 symmetric per row for out-of-domain inputs; normalization cancels the scale.
        alt=np.rint(x*(127./np.abs(x).max())).clip(-127,127).astype('i1')
        if float(x@alt)/float(np.linalg.norm(x)*np.linalg.norm(alt.astype('f')))<.995:
            raise ValueError('insufficient quantization fidelity')
        return b'S'+alt.tobytes()
    def decode(self,b):
        if len(b)==D+1 and b[:1]==b'S':
            x=np.frombuffer(b[1:],'i1').astype('f')
            if not np.any(abs(x)==127):raise ValueError('symmetric code corrupt')
            return (x/np.linalg.norm(x)).astype('<f2').tobytes()
        if len(b)!=D:raise ValueError('code length')
        return self.unpack(np.frombuffer(b,dtype='u1')).astype('<f2').tobytes()

@functools.lru_cache(2)
def codec(raw):return Codec(raw)
def get(db):
    meta=dict(db.execute('select k,v from meta'))
    if meta.get('model')!=MODEL:raise ValueError('encoder mismatch')
    if 'codec' not in meta:return None
    if meta.get('codec')!=FMT or meta.get('version')!=REV:raise ValueError('unsupported store')
    return codec(meta['calibration'])

def init(db,root):
    db.executescript("""pragma journal_mode=WAL;
    pragma synchronous=NORMAL;
    create table if not exists meta(k text primary key,v text);
    create table if not exists frames(id integer primary key,path text unique,segment text,pos integer,road text,stamp text,sha text,vector SQ8V2 check(vector is null or (typeof(vector)='blob' and (length(vector)=1152 or (length(vector)=1153 and substr(vector,1,1)=x'53')) and sha is not null and stamp is not null)),attempts integer default 0,retry integer default 0,error text);
    create index if not exists timeline on frames(segment,pos);
    create index if not exists backlog on frames(retry,id) where vector is null;
    create index if not exists hashed on frames(sha);
    create table if not exists origins(job text,frame integer,primary key(job,frame)) without rowid;
    create table if not exists offsets(job text primary key,offset integer);
    create table if not exists keep(sha text,reason text,primary key(sha,reason)) without rowid;
    create table if not exists fp16(sha text primary key,vector blob not null check(length(vector)=2304),origin text not null,checksum text not null);
    """)
    if not db.execute("select 1 from meta where k='model'").fetchone():
        raw=(Path(root)/'versions'/REV/'sq8.cal').read_bytes()
        codec(raw)
        with db:
            db.executemany('insert into meta values (?,?)',[('model',MODEL),('codec',FMT),('version',REV),('calibration',raw)])
    if get(db) is None:raise ValueError('v1 is read-only for v2 writers')

def opening(path,write,root):
    opts={} if write else {'detect_types':sqlite3.PARSE_DECLTYPES}
    db=sqlite3.connect(path.as_uri()+('?mode=rwc' if write else '?mode=ro'),timeout=10,**opts)
    try:
        db.execute('pragma temp_store=memory')
        if write:init(db,root)
        c=get(db)
        if c and not write:sqlite3.register_converter("SQ8V2",c.decode)
        return db
    except Exception:
        db.close();raise

def retain(db,h,raw,source):
    if len(raw)!=2*D:raise ValueError('cannot retain quantized data as original')
    db.execute('insert or ignore into fp16 values (?,?,?,?)',(h,raw,source,hashlib.sha256(raw).hexdigest()))
def training_vector(db,h):
    row=db.execute('select vector,checksum from fp16 where sha=?',(h,)).fetchone()
    if not row or hashlib.sha256(row[0]).hexdigest()!=row[1]:raise ValueError('missing or corrupt original')
    return row[0]
