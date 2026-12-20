CREATE TABLE shadow_clip(
 id text PRIMARY KEY, project text NOT NULL, name text, video text,
 start_time double precision, end_time double precision, frames integer,
 status text, tags jsonb, active boolean NOT NULL, source_hash text
);
CREATE INDEX shadow_clip_listing ON shadow_clip(project,id) WHERE active;
CREATE INDEX shadow_clip_status ON shadow_clip(project,status,id) WHERE active;
CREATE INDEX shadow_clip_name_search ON shadow_clip USING gin(name gin_trgm_ops);
CREATE INDEX shadow_clip_video_search ON shadow_clip USING gin(video gin_trgm_ops);
CREATE TABLE shadow_facet(
 id text NOT NULL, project text NOT NULL, dimension text NOT NULL, label text NOT NULL,
 PRIMARY KEY(id,dimension,label)
);
CREATE INDEX shadow_facet_filter ON shadow_facet(project,dimension,label,id);
CREATE FUNCTION shadow_project_row() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r jsonb;
BEGIN
 IF TG_OP = 'DELETE' THEN
  r=OLD.payload;
  IF OLD.table_name='clips' THEN DELETE FROM shadow_clip WHERE id=r->>'id'; END IF;
  IF OLD.table_name='facet' THEN DELETE FROM shadow_facet WHERE id=r->>'id' AND dimension=r->>'dim' AND label=r->>'val'; END IF;
  RETURN OLD;
 END IF;
 r=NEW.payload;
 IF NEW.table_name='clips' THEN
  INSERT INTO shadow_clip VALUES(r->>'id',r->>'project',r->>'name',r->>'video',(r->>'start')::float8,(r->>'end')::float8,(r->>'n')::int,r->>'status',(r->>'tags')::jsonb,(r->>'active')::int<>0,r->>'src_hash')
  ON CONFLICT(id) DO UPDATE SET project=excluded.project,name=excluded.name,video=excluded.video,start_time=excluded.start_time,end_time=excluded.end_time,frames=excluded.frames,status=excluded.status,tags=excluded.tags,active=excluded.active,source_hash=excluded.source_hash;
 ELSIF NEW.table_name='facet' THEN
  INSERT INTO shadow_facet VALUES(r->>'id',r->>'project',r->>'dim',r->>'val') ON CONFLICT(id,dimension,label) DO UPDATE SET project=excluded.project;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER shadow_project AFTER INSERT OR UPDATE OR DELETE ON mirror_rows FOR EACH ROW EXECUTE FUNCTION shadow_project_row();
INSERT INTO shadow_clip SELECT payload->>'id',payload->>'project',payload->>'name',payload->>'video',(payload->>'start')::float8,(payload->>'end')::float8,(payload->>'n')::int,payload->>'status',(payload->>'tags')::jsonb,(payload->>'active')::int<>0,payload->>'src_hash' FROM mirror_rows WHERE table_name='clips';
INSERT INTO shadow_facet SELECT payload->>'id',payload->>'project',payload->>'dim',payload->>'val' FROM mirror_rows WHERE table_name='facet';
ANALYZE shadow_clip;
ANALYZE shadow_facet;
