"""PostgreSQL 16 Global TSR Asset & Delivery Ledger (schema: tsr_global).

Reuses the production PostgreSQL 16 instance (port 55439, isolated schema `tsr_global`)
to track multi-country 34+1 Country Packs, global deduplicated sample pools
(real / sim / pure_other), and delivery ledgers.
"""
import argparse
import json
import sys
import time
from pathlib import Path

SITE = "/opt/ue5_synth/.venvs/clip_shadow/lib/python3.8/site-packages"
DSN = "host=/data/avsynth/state/clip_flow_shadow/socket port=55439 user=postgres dbname=postgres connect_timeout=5"


def _connect():
    if SITE not in sys.path:
        sys.path.append(SITE)
    import psycopg
    return psycopg.connect(DSN, autocommit=True)


SCHEMA_SQL = """
CREATE SCHEMA IF NOT EXISTS tsr_global;

CREATE TABLE IF NOT EXISTS tsr_global.region_registry (
    code             TEXT PRIMARY KEY,
    name_zh          TEXT NOT NULL,
    sign_standard    TEXT NOT NULL,
    sample_countries TEXT[] NOT NULL DEFAULT '{}',
    head_path        TEXT,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tsr_global.country_pack (
    country          TEXT PRIMARY KEY,
    region           TEXT NOT NULL,
    version          TEXT NOT NULL,
    taxonomy_version TEXT NOT NULL,
    quota_per_class  INTEGER NOT NULL DEFAULT 100,
    sim_engine       TEXT NOT NULL,
    spec_json        JSONB NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS tsr_global.sample_pool (
    id               BIGSERIAL PRIMARY KEY,
    country          TEXT NOT NULL,
    sha256           TEXT NOT NULL,
    path             TEXT NOT NULL,
    source_kind      TEXT NOT NULL,   -- 'real' | 'sim' | 'pure_other'
    primary_label    TEXT NOT NULL,
    all_labels       TEXT[] NOT NULL,
    score            DOUBLE PRECISION NOT NULL DEFAULT 0,
    width            INTEGER,
    height           INTEGER,
    job_id           TEXT,
    used_for_sim     BOOLEAN NOT NULL DEFAULT FALSE,
    delivered_batch  TEXT,
    boxes_json       JSONB,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (country, sha256)
);

CREATE INDEX IF NOT EXISTS idx_tsr_sample_country_label
    ON tsr_global.sample_pool (country, primary_label, source_kind);
CREATE INDEX IF NOT EXISTS idx_tsr_sample_other_avail
    ON tsr_global.sample_pool (country, source_kind, used_for_sim)
    WHERE source_kind = 'pure_other';

CREATE TABLE IF NOT EXISTS tsr_global.delivery_ledger (
    batch_id         TEXT PRIMARY KEY,
    country          TEXT NOT NULL,
    delivery_dir     TEXT NOT NULL,
    sim_engine       TEXT NOT NULL,
    total_classes    INTEGER NOT NULL,
    full_100_classes INTEGER NOT NULL,
    total_real       INTEGER NOT NULL,
    total_sim        INTEGER NOT NULL,
    total_delivered  INTEGER NOT NULL,
    report_json      JSONB NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def init_schema():
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
    print("PG16 schema tsr_global initialized OK.", flush=True)


def sync_regions(regions_path):
    data = json.loads(Path(regions_path).read_text(encoding="utf-8"))
    rows = data.get("regions") or []
    with _connect() as conn:
        with conn.cursor() as cur:
            for r in rows:
                cur.execute(
                    """
                    INSERT INTO tsr_global.region_registry (code, name_zh, sign_standard, sample_countries, updated_at)
                    VALUES (%s, %s, %s, %s, NOW())
                    ON CONFLICT (code) DO UPDATE SET
                        name_zh = EXCLUDED.name_zh,
                        sign_standard = EXCLUDED.sign_standard,
                        sample_countries = EXCLUDED.sample_countries,
                        updated_at = NOW()
                    """,
                    (r["code"], r["name_zh"], r["sign_standard"], r.get("sample_countries") or []),
                )
    print(f"Synced {len(rows)} global regions -> PG16 tsr_global.region_registry.", flush=True)


def sync_country_pack(spec_path):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    spec.setdefault("country",spec.get("country_code"))
    spec.setdefault("region",spec.get("region_code"))
    spec.setdefault("version",spec.get("pack_version","1.0.0"))
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tsr_global.country_pack
                    (country, region, version, taxonomy_version, quota_per_class, sim_engine, spec_json, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, NOW())
                ON CONFLICT (country) DO UPDATE SET
                    region = EXCLUDED.region,
                    version = EXCLUDED.version,
                    taxonomy_version = EXCLUDED.taxonomy_version,
                    quota_per_class = EXCLUDED.quota_per_class,
                    sim_engine = EXCLUDED.sim_engine,
                    spec_json = EXCLUDED.spec_json,
                    updated_at = NOW()
                """,
                (
                    spec["country"],
                    spec["region"],
                    spec.get("version", "1.0.0"),
                    spec.get("taxonomy_version", "tsr-taxonomy-1.0.0"),
                    int(spec.get("quota_per_class", 100)),
                    spec.get("sim_engine", "tsr-sim-2.0.0"),
                    json.dumps(spec, ensure_ascii=False),
                ),
            )
    active=spec.get("active_classes",0)
    count=len(active) if isinstance(active,list) else int(active)
    print(f"Synced country_pack {spec['country']} ({count} classes) -> PG16.", flush=True)


def ingest_frame_screen_job(country, job_id, is_sim=False):
    job_dir = Path("/data/avsynth/state/frame_screen") / job_id
    rows = json.loads((job_dir / "rows.json").read_text(encoding="utf-8"))
    records = []
    for r in rows:
        hits = r.get("hits") or []
        if not hits:
            continue
        from tsr_country import canonical, country as resolve_country
        if any(resolve_country(r["path"],h.get("country") or country)!=country for h in hits):
            raise ValueError("跨国标牌禁止混入样本池")
        labels = sorted({canonical(h["label"]) for h in hits if h.get("label")})
        if not labels:
            continue
        if labels == ["Other"]:
            kind = "pure_other"
            primary = "Other"
        else:
            kind = "sim" if is_sim else "real"
            non_other = [h for h in hits if canonical(h.get("label")) != "Other"]
            primary = non_other[0]["label"] if non_other else labels[0]
        records.append((
            country,
            r["sha256"],
            r["path"],
            kind,
            primary,
            labels,
            float(r.get("score") or 0.0),
            int(r.get("width") or 1920),
            int(r.get("height") or 1080),
            job_id,
            json.dumps(hits, ensure_ascii=False),
        ))
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO tsr_global.sample_pool
                    (country, sha256, path, source_kind, primary_label, all_labels, score, width, height, job_id, boxes_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (country, sha256) DO UPDATE SET
                    source_kind = EXCLUDED.source_kind,
                    primary_label = EXCLUDED.primary_label,
                    all_labels = EXCLUDED.all_labels,
                    score = EXCLUDED.score,
                    boxes_json = EXCLUDED.boxes_json
                """,
                records,
            )
    print(f"Ingested {len(records)} samples from job {job_id} ({'sim' if is_sim else 'real/other'}) -> PG16.", flush=True)


def record_delivery(country, report_path):
    rep = json.loads(Path(report_path).read_text(encoding="utf-8"))
    batch_id = f"{country}_{time.strftime('%Y%m%d_%H%M%S')}_{rep.get('sim_job_id','')[:6]}"
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO tsr_global.delivery_ledger
                    (batch_id, country, delivery_dir, sim_engine, total_classes, full_100_classes,
                     total_real, total_sim, total_delivered, report_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (batch_id) DO NOTHING
                """,
                (
                    batch_id,
                    country,
                    rep.get("delivery_dir", ""),
                    rep.get("version", rep.get("engine", "tsr-sim-2.0.0")),
                    len(rep.get("per_class") or {}),
                    int(rep.get("full_100_classes", 0)),
                    int(rep.get("total_real", 0)),
                    int(rep.get("total_sim", 0)),
                    int(rep.get("total_delivered", 0)),
                    json.dumps(rep, ensure_ascii=False),
                ),
            )
    print(f"Recorded delivery batch {batch_id} -> PG16.", flush=True)


def print_summary(country):
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT source_kind, COUNT(*)
                FROM tsr_global.sample_pool
                WHERE country = %s
                GROUP BY source_kind
                ORDER BY source_kind
                """,
                (country,),
            )
            by_kind = dict(cur.fetchall())
            cur.execute(
                """
                SELECT primary_label,
                       COUNT(*) FILTER (WHERE source_kind = 'real') AS real_n,
                       COUNT(*) FILTER (WHERE source_kind = 'sim')  AS sim_n
                FROM tsr_global.sample_pool
                WHERE country = %s AND source_kind IN ('real', 'sim')
                GROUP BY primary_label
                ORDER BY primary_label
                """,
                (country,),
            )
            rows = cur.fetchall()
            cur.execute("SELECT COUNT(*) FROM tsr_global.delivery_ledger WHERE country = %s", (country,))
            n_deliv = cur.fetchone()[0]
    full = sum(1 for _, r, s in rows if r + s >= 100)
    print(f"PG16 Summary [{country}]: by_kind={by_kind} | classes_with_data={len(rows)} | full_100={full} | delivery_batches={n_deliv}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p_reg = sub.add_parser("sync-regions"); p_reg.add_argument("regions")
    p_sync = sub.add_parser("sync-country"); p_sync.add_argument("spec")
    p_ing = sub.add_parser("ingest-job"); p_ing.add_argument("country"); p_ing.add_argument("job_id"); p_ing.add_argument("--sim", action="store_true")
    p_del = sub.add_parser("record-delivery"); p_del.add_argument("country"); p_del.add_argument("report")
    p_sum = sub.add_parser("summary"); p_sum.add_argument("country")
    args = ap.parse_args()
    if args.cmd == "init":
        init_schema()
    elif args.cmd == "sync-regions":
        sync_regions(args.regions)
    elif args.cmd == "sync-country":
        sync_country_pack(args.spec)
    elif args.cmd == "ingest-job":
        ingest_frame_screen_job(args.country, args.job_id, is_sim=args.sim)
    elif args.cmd == "record-delivery":
        record_delivery(args.country, args.report)
    elif args.cmd == "summary":
        print_summary(args.country)
