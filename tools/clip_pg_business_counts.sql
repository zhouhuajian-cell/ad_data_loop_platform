BEGIN;
LOCK TABLE mirror_rows IN SHARE MODE;
CREATE TABLE business_label_counts(scope text NOT NULL,project text NOT NULL,dimension text NOT NULL,label text NOT NULL,shard smallint NOT NULL,amount bigint NOT NULL CHECK(amount>=0),PRIMARY KEY(scope,project,dimension,label,shard));
CREATE TABLE business_coverage_counts(scope text NOT NULL,project text NOT NULL,dimension text NOT NULL,shard smallint NOT NULL,amount bigint NOT NULL CHECK(amount>=0),PRIMARY KEY(scope,project,dimension,shard));
CREATE TABLE business_facet_members(id text NOT NULL,scope text NOT NULL,project text NOT NULL,dimension text NOT NULL,refs integer NOT NULL CHECK(refs>=0),PRIMARY KEY(id,scope,project,dimension)) PARTITION BY HASH(id);
DO $$ DECLARE i integer; BEGIN FOR i IN 0..15 LOOP EXECUTE format('CREATE TABLE business_facet_members_p%s PARTITION OF business_facet_members FOR VALUES WITH (MODULUS 16,REMAINDER %s)',i,i); END LOOP; END $$;
CREATE FUNCTION business_lock_id() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE uid text;
BEGIN
 IF TG_OP='UPDATE' AND OLD.id<>NEW.id THEN RAISE EXCEPTION 'row identifier change must be represented as delete and insert'; END IF;
 IF TG_OP='DELETE' THEN uid=OLD.id; ELSE uid=NEW.id; END IF;
 PERFORM pg_advisory_xact_lock(1702,(hashtextextended(uid,0)&63)::integer);
 PERFORM pg_advisory_xact_lock(hashtextextended(uid,1701));
 IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW;
END $$;
CREATE TRIGGER a_business_clip_lock BEFORE INSERT OR UPDATE OR DELETE ON business_clip FOR EACH ROW EXECUTE FUNCTION business_lock_id();
CREATE TRIGGER a_business_facet_lock BEFORE INSERT OR UPDATE OR DELETE ON business_facet FOR EACH ROW EXECUTE FUNCTION business_lock_id();
CREATE FUNCTION business_facet_delta(f business_facet,delta integer) RETURNS void LANGUAGE plpgsql AS $$
DECLARE bucket smallint; refs_now integer;
BEGIN
 bucket=(hashtextextended(f.id,0) & 63)::smallint;
 IF delta=1 THEN
  INSERT INTO business_label_counts VALUES(f.scope,f.project,f.dimension,f.label,bucket,1)
  ON CONFLICT(scope,project,dimension,label,shard) DO UPDATE SET amount=business_label_counts.amount+1;
  INSERT INTO business_facet_members VALUES(f.id,f.scope,f.project,f.dimension,1)
  ON CONFLICT(id,scope,project,dimension) DO UPDATE SET refs=business_facet_members.refs+1 RETURNING refs INTO refs_now;
  IF refs_now=1 THEN
   INSERT INTO business_coverage_counts VALUES(f.scope,f.project,f.dimension,bucket,1)
   ON CONFLICT(scope,project,dimension,shard) DO UPDATE SET amount=business_coverage_counts.amount+1;
  END IF;
 ELSE
  UPDATE business_label_counts SET amount=amount-1 WHERE scope=f.scope AND project=f.project AND dimension=f.dimension AND label=f.label AND shard=bucket AND amount>0;
  IF NOT FOUND THEN RAISE EXCEPTION 'label count missing'; END IF;
  UPDATE business_facet_members SET refs=refs-1 WHERE id=f.id AND scope=f.scope AND project=f.project AND dimension=f.dimension AND refs>0 RETURNING refs INTO refs_now;
  IF NOT FOUND THEN RAISE EXCEPTION 'facet membership missing'; END IF;
  IF refs_now=0 THEN
   DELETE FROM business_facet_members WHERE id=f.id AND scope=f.scope AND project=f.project AND dimension=f.dimension;
   UPDATE business_coverage_counts SET amount=amount-1 WHERE scope=f.scope AND project=f.project AND dimension=f.dimension AND shard=bucket AND amount>0;
   IF NOT FOUND THEN RAISE EXCEPTION 'coverage count missing'; END IF;
  END IF;
 END IF;
END $$;
CREATE FUNCTION business_facet_count_hook() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='UPDATE' AND OLD IS NOT DISTINCT FROM NEW THEN RETURN NEW; END IF;
 IF TG_OP<>'INSERT' AND NOT EXISTS(SELECT 1 FROM business_clip c WHERE c.id=OLD.id AND c.project=OLD.project AND NOT c.active) THEN PERFORM business_facet_delta(OLD,-1); END IF;
 IF TG_OP<>'DELETE' AND NOT EXISTS(SELECT 1 FROM business_clip c WHERE c.id=NEW.id AND c.project=NEW.project AND NOT c.active) THEN PERFORM business_facet_delta(NEW,1); END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW;
END $$;
CREATE FUNCTION business_clip_count_hook() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE f business_facet; old_disabled boolean; new_disabled boolean; uid text;
BEGIN
 IF TG_OP='UPDATE' AND OLD.active=NEW.active AND OLD.project=NEW.project THEN RETURN NEW; END IF;
 IF TG_OP='DELETE' THEN uid=OLD.id; ELSE uid=NEW.id; END IF;
 FOR f IN SELECT * FROM business_facet WHERE id=uid ORDER BY scope,project,dimension,label LOOP
  old_disabled=CASE WHEN TG_OP='INSERT' THEN false ELSE (OLD.project=f.project AND NOT OLD.active) END;
  new_disabled=CASE WHEN TG_OP='DELETE' THEN false ELSE (NEW.project=f.project AND NOT NEW.active) END;
  IF old_disabled<>new_disabled THEN
   IF new_disabled THEN PERFORM business_facet_delta(f,-1); ELSE PERFORM business_facet_delta(f,1); END IF;
  END IF;
 END LOOP;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW;
END $$;
INSERT INTO business_label_counts SELECT f.scope,f.project,f.dimension,f.label,(hashtextextended(f.id,0)&63)::smallint,count(*) FROM business_facet f WHERE NOT EXISTS(SELECT 1 FROM business_clip c WHERE c.id=f.id AND c.project=f.project AND NOT c.active) GROUP BY 1,2,3,4,5;
INSERT INTO business_facet_members SELECT f.id,f.scope,f.project,f.dimension,count(*) FROM business_facet f WHERE NOT EXISTS(SELECT 1 FROM business_clip c WHERE c.id=f.id AND c.project=f.project AND NOT c.active) GROUP BY 1,2,3,4;
INSERT INTO business_coverage_counts SELECT scope,project,dimension,(hashtextextended(id,0)&63)::smallint,count(*) FROM business_facet_members GROUP BY 1,2,3,4;
CREATE TRIGGER business_facet_count AFTER INSERT OR UPDATE OR DELETE ON business_facet FOR EACH ROW EXECUTE FUNCTION business_facet_count_hook();
CREATE TRIGGER business_clip_count AFTER INSERT OR UPDATE OR DELETE ON business_clip FOR EACH ROW EXECUTE FUNCTION business_clip_count_hook();
COMMIT;
