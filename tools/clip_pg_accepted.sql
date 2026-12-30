-- Canonical SQLite accepted_facet = verified UNION weak/none with live, aligned evidence.
-- Install after the business projection and before enabling aggregate triggers.
BEGIN;
CREATE TABLE business_support (
    id text, kind text, project text NOT NULL, dimension text, label text, src text,
    PRIMARY KEY(id,kind,dimension,label)
);
CREATE TABLE business_context(id text PRIMARY KEY, src text);
INSERT INTO business_support
 SELECT payload->>'id',table_name,payload->>'project',payload->>'dim',payload->>'val',payload->>'src'
 FROM mirror_rows WHERE table_name IN ('weak_facet','none_facet');
INSERT INTO business_context
 SELECT payload->>'id',payload->>'source_hash' FROM mirror_rows
 WHERE table_name='evidence_records' AND payload->>'context' IS NOT NULL;
CREATE VIEW business_accepted_source AS
 SELECT id,project,dimension,label FROM business_facet WHERE scope='verified_facet'
 UNION
 SELECT w.id,w.project,w.dimension,w.label FROM business_support w
 JOIN business_clip c ON c.id=w.id AND c.active AND c.source_hash=w.src
 JOIN business_context e ON e.id=w.id AND e.src=w.src;
INSERT INTO business_facet(id,scope,project,dimension,label)
 SELECT id,'accepted_facet',project,dimension,label FROM business_accepted_source;

CREATE FUNCTION refresh_business_accepted() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE t text; r jsonb; uid text;
BEGIN
 IF TG_OP='DELETE' THEN t=OLD.table_name; ELSE t=NEW.table_name; END IF;
 IF t NOT IN ('clips','evidence_records','weak_facet','none_facet','verified_facet') THEN RETURN NULL; END IF;
 IF TG_OP='DELETE' THEN r=OLD.payload; ELSE r=NEW.payload; END IF;
 uid=r->>'id';
 IF t='evidence_records' THEN
   IF TG_OP='DELETE' OR r->>'context' IS NULL THEN
     DELETE FROM business_context WHERE id=uid;
   ELSE
     INSERT INTO business_context VALUES(uid,r->>'source_hash')
     ON CONFLICT(id) DO UPDATE SET src=excluded.src;
   END IF;
 ELSIF t IN ('weak_facet','none_facet') THEN
   IF TG_OP='DELETE' THEN
     DELETE FROM business_support WHERE id=uid AND kind=t AND dimension=r->>'dim' AND label=r->>'val';
   ELSE
     INSERT INTO business_support VALUES(uid,t,r->>'project',r->>'dim',r->>'val',r->>'src')
     ON CONFLICT(id,kind,dimension,label) DO UPDATE SET project=excluded.project,src=excluded.src;
   END IF;
 END IF;
 IF t IN ('clips','evidence_records') AND NOT EXISTS(SELECT 1 FROM business_support WHERE id=uid) THEN RETURN NULL; END IF;
 -- Recompute the affected ID only, including overlaps between verified and weak labels.
 DELETE FROM business_facet f WHERE f.id=uid AND f.scope='accepted_facet'
 AND NOT EXISTS(SELECT FROM business_accepted_source a WHERE a.id=uid AND a.dimension=f.dimension
                AND a.label=f.label AND a.project=f.project);
 INSERT INTO business_facet(id,scope,project,dimension,label)
 SELECT id,'accepted_facet',project,dimension,label FROM business_accepted_source WHERE id=uid
 ON CONFLICT(id,scope,dimension,label) DO NOTHING;
 RETURN NULL;
END $$;
-- AFTER triggers run alphabetically. Apply business_project first.
CREATE TRIGGER z_refresh_accepted AFTER INSERT OR DELETE OR UPDATE ON mirror_rows
 FOR EACH ROW EXECUTE FUNCTION refresh_business_accepted();
COMMIT;
ANALYZE business_facet;
