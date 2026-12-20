BEGIN;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
LOCK TABLE mirror_rows IN SHARE MODE;
CREATE TABLE business_clip(
 id text NOT NULL,project text NOT NULL,name text,video text,start_time double precision,end_time double precision,
 frames integer,status text,tags jsonb,active boolean NOT NULL,source_hash text,PRIMARY KEY(id)
) PARTITION BY HASH(id);
CREATE TABLE business_facet(
 id text NOT NULL,scope text NOT NULL,project text NOT NULL,dimension text NOT NULL,label text NOT NULL,
 PRIMARY KEY(id,scope,dimension,label)
) PARTITION BY HASH(id);
DO $$ DECLARE i integer; BEGIN
 FOR i IN 0..15 LOOP
  EXECUTE format('CREATE TABLE business_clip_p%s PARTITION OF business_clip FOR VALUES WITH (MODULUS 16,REMAINDER %s)',i,i);
  EXECUTE format('CREATE TABLE business_facet_p%s PARTITION OF business_facet FOR VALUES WITH (MODULUS 16,REMAINDER %s)',i,i);
 END LOOP;
END $$;
CREATE INDEX business_clip_listing ON business_clip(project,id) WHERE active;
CREATE INDEX business_clip_status ON business_clip(project,status,id) WHERE active;
CREATE INDEX business_clip_name_search ON business_clip USING gin(name gin_trgm_ops);
CREATE INDEX business_clip_video_search ON business_clip USING gin(video gin_trgm_ops);
CREATE INDEX business_facet_filter ON business_facet(scope,project,dimension,label,id);
CREATE FUNCTION business_project_row() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r jsonb; t text;
BEGIN
 IF TG_OP='DELETE' THEN r=OLD.payload; t=OLD.table_name; ELSE r=NEW.payload; t=NEW.table_name; END IF;
 IF t='clips' THEN
  IF TG_OP='DELETE' THEN DELETE FROM business_clip WHERE id=r->>'id'; RETURN OLD; END IF;
  INSERT INTO business_clip VALUES(r->>'id',r->>'project',r->>'name',r->>'video',(r->>'start')::float8,(r->>'end')::float8,(r->>'n')::int,r->>'status',(r->>'tags')::jsonb,(r->>'active')::int<>0,r->>'src_hash')
  ON CONFLICT(id) DO UPDATE SET project=excluded.project,name=excluded.name,video=excluded.video,start_time=excluded.start_time,end_time=excluded.end_time,frames=excluded.frames,status=excluded.status,tags=excluded.tags,active=excluded.active,source_hash=excluded.source_hash;
 ELSIF t IN ('facet','verified_facet','review_facet') THEN
  IF TG_OP='DELETE' THEN DELETE FROM business_facet WHERE id=r->>'id' AND scope=t AND dimension=r->>'dim' AND label=r->>'val'; RETURN OLD; END IF;
  INSERT INTO business_facet VALUES(r->>'id',t,r->>'project',r->>'dim',r->>'val')
  ON CONFLICT(id,scope,dimension,label) DO UPDATE SET project=excluded.project;
 END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER business_project AFTER INSERT OR UPDATE OR DELETE ON mirror_rows FOR EACH ROW EXECUTE FUNCTION business_project_row();
INSERT INTO business_clip SELECT payload->>'id',payload->>'project',payload->>'name',payload->>'video',(payload->>'start')::float8,(payload->>'end')::float8,(payload->>'n')::int,payload->>'status',(payload->>'tags')::jsonb,(payload->>'active')::int<>0,payload->>'src_hash' FROM mirror_rows WHERE table_name='clips';
INSERT INTO business_facet SELECT payload->>'id',table_name,payload->>'project',payload->>'dim',payload->>'val' FROM mirror_rows WHERE table_name IN ('facet','verified_facet','review_facet');
COMMIT;
ANALYZE business_clip;
ANALYZE business_facet;
