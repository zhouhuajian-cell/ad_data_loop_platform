"""Local SQLite frame queue. Use one Queue per worker thread, opened after fork."""
import json
import math
import secrets
import sqlite3
import time
from contextlib import contextmanager


def _encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))


def _positive_int(value):
    if type(value) is not int or value < 1:
        raise ValueError("expected a positive integer")


def _deadline(now, seconds):
    if isinstance(seconds, bool) or seconds <= 0 or not math.isfinite(seconds):
        raise ValueError("invalid lease")
    return now + seconds


class Queue:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.executescript("""
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=NORMAL;
                CREATE TABLE IF NOT EXISTS jobs(
                    job TEXT PRIMARY KEY, stopped INTEGER DEFAULT 0,
                    size INTEGER NOT NULL, n INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS items(
                    job TEXT NOT NULL, fid TEXT NOT NULL, seq INTEGER NOT NULL,
                    frame TEXT NOT NULL, state TEXT DEFAULT 'pending',
                    token TEXT UNIQUE, owner TEXT, expires REAL,
                    failures TEXT DEFAULT '[]', result TEXT,
                    PRIMARY KEY(job,fid), UNIQUE(job,seq));
                CREATE INDEX IF NOT EXISTS ready ON items(job,state,seq);
                CREATE INDEX IF NOT EXISTS expiry ON items(job,state,expires);
            """)
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    @contextmanager
    def _write(self):
        # Acquire the writer lock before sampling the clock or testing a token.
        self.db.execute("BEGIN IMMEDIATE")
        with self.db:
            yield self.db

    def enqueue(self, job_id, frames, batch_size=100):
        """Append unique frames atomically. The first call fixes batch size."""
        _positive_int(batch_size)
        rows = [(f["frame_id"], _encode(f)) for f in frames]
        with self._write() as db:
            db.execute("INSERT OR IGNORE INTO jobs(job,size) VALUES (?,?)",
                       (job_id, batch_size))
            start = n = db.execute("SELECT n FROM jobs WHERE job=?", (job_id,)).fetchone()[0]
            for fid, payload in rows:
                old = db.execute("SELECT frame FROM items WHERE job=? AND fid=?",
                                 (job_id, fid)).fetchone()
                if old:
                    if old[0] != payload:
                        raise ValueError("conflicting frame: " + fid)
                    continue
                db.execute("INSERT INTO items(job,fid,seq,frame) VALUES (?,?,?,?)",
                           (job_id, fid, n, payload))
                n += 1
            db.execute("UPDATE jobs SET n=? WHERE job=?", (n, job_id))
            return n - start

    def claim(self, job_id, owner, lease_seconds=900):
        with self._write() as db:
            job = db.execute("SELECT size FROM jobs WHERE job=? AND stopped=0",
                             (job_id,)).fetchone()
            if not job:
                return None
            now = time.time()
            row = db.execute("""SELECT seq,frame FROM items WHERE job=?
                AND state='running' AND expires<=? ORDER BY expires LIMIT 1""",
                             (job_id, now)).fetchone()
            if not row:
                row = db.execute("""SELECT seq,frame FROM items WHERE job=?
                    AND state='pending' ORDER BY seq LIMIT 1""", (job_id,)).fetchone()
            if not row:
                return None
            token = secrets.token_hex(32)
            db.execute("""UPDATE items SET state='running',token=?,owner=?,expires=?
                WHERE job=? AND seq=?""",
                       (token, owner, _deadline(now, lease_seconds), job_id, row["seq"]))
        return dict(frame=json.loads(row["frame"]), token=token,
                    batch_id=row["seq"] // job["size"] + 1)

    def renew(self, job_id, token, lease_seconds=900):
        with self._write() as db:
            now = time.time()
            return db.execute("""UPDATE items SET expires=?
                WHERE job=? AND token=? AND expires>?""",
                              (_deadline(now, lease_seconds), job_id, token, now)).rowcount == 1

    def finish(self, job_id, token, result):
        """Store the controller's JSON object unchanged, independent of QC status."""
        if not isinstance(result, dict):
            raise TypeError("result must be a JSON object")
        payload = _encode(result)
        with self._write() as db:
            return db.execute("""UPDATE items SET state='done',result=?,token=NULL,
                owner=NULL,expires=NULL WHERE job=? AND token=? AND expires>?""",
                              (payload, job_id, token, time.time())).rowcount == 1

    def fail(self, job_id, token, reason, max_tries=3):
        """Return whether this failure was accepted. Only explicit failures count."""
        _positive_int(max_tries)
        with self._write() as db:
            row = db.execute("""SELECT fid,failures FROM items
                WHERE job=? AND token=? AND expires>?""",
                             (job_id, token, time.time())).fetchone()
            if not row:
                return False
            attempts = json.loads(row["failures"])
            attempts.append(dict(status="failed", reason=str(reason)))
            terminal = len(attempts) >= max_tries
            result = dict(frame_id=row["fid"], status="failed",
                          reason=str(reason), attempts=attempts)
            db.execute("""UPDATE items SET state=?,failures=?,result=?,token=NULL,
                owner=NULL,expires=NULL WHERE job=? AND token=?""",
                       ("failed" if terminal else "pending", _encode(attempts),
                        _encode(result) if terminal else None, job_id, token))
            return True

    def stop(self, job_id):
        with self._write() as db:
            db.execute("UPDATE jobs SET stopped=1 WHERE job=?", (job_id,))

    def resume(self, job_id):
        with self._write() as db:
            db.execute("UPDATE jobs SET stopped=0 WHERE job=?", (job_id,))

    def stats(self, job_id):
        counts = dict(pending=0, running=0, done=0, failed=0)
        for state, count in self.db.execute("""SELECT CASE WHEN expires<=?
                THEN 'pending' ELSE state END AS effective, count(*)
                FROM items WHERE job=? GROUP BY effective""", (time.time(), job_id)):
            counts[state] = count
        return counts

    def results(self, job_id):
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT result FROM items WHERE job=? AND result IS NOT NULL ORDER BY seq",
            (job_id,))]
