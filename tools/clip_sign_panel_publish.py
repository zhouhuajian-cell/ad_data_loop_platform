"""Publish a reviewed panel-only correction, preserving every other dimension."""
import argparse
import json
import time
import zlib
from pathlib import Path

import clip_flow as flow
import clip_evidence as evidence
from clip_sign_panels import POLICY, novel_tracks
from perception_pipeline import RELEASE


def publish(uid, review):
    """Apply only spatially observed sign tracks from the exact evidence revision."""
    with flow.db() as c:
        source=flow.source(c,uid)
        flow.validate_source_revision(source)
        flow.validate_evidence_source(c,uid,source["frame_paths"])
    with flow.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT e.*,c.project,c.tags FROM evidence_records e JOIN clips c USING(id) WHERE e.id=? AND c.active=1 AND e.source_hash=c.src_hash",(uid,)).fetchone()
        if not row or flow.evidence_revision(row)!=review["revision"]:
            raise ValueError("source evidence revision changed")
        queue=c.execute("SELECT state,context_state FROM evidence_queue WHERE id=?",(uid,)).fetchone()
        if not queue or tuple(queue)!=("done","done"):
            raise ValueError("clip review is not complete")
        stored=json.loads(zlib.decompress(row["evidence"]));summary=stored["summary"]
        context=json.loads(zlib.decompress(row["context"]))
        if "traffic_sign" in summary.get("manual",{}):
            raise ValueError("manual sign decision requires explicit review")
        tracks=novel_tracks(summary,review["tracks"])
        if not tracks:return dict(added_tracks=0)
        for values in tracks.values():
            for track in values:
                if track.get("policy")!=POLICY or track.get("source")!="vision_panel_fusion":raise ValueError("invalid panel evidence policy")
                for index,box in zip(track["frames"],track["boxes"]):
                    frame=stored["detection"]["frames"][index]
                    if evidence.frame_version(frame["path"])!=frame["source_version"] or not (0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1):
                        raise ValueError("invalid frame evidence")
        confirmed=json.loads(row["confirmed"]);pending=json.loads(row["pending"])
        previous_labels=list(confirmed.get("traffic_sign",[]))
        confirmed["traffic_sign"]=sorted((set(previous_labels)-{"无交通标志"})|set(tracks))
        summary["confirmed"]["traffic_sign"]=confirmed["traffic_sign"]
        for label,values in tracks.items():summary["proof"].setdefault("traffic_sign",{}).setdefault(label,[]).extend(values)
        context.setdefault("verified",{})["traffic_sign"]=confirmed["traffic_sign"]
        context.setdefault("proof",{}).setdefault("traffic_sign",{})["panel_fusion"]=dict(policy=POLICY,release=RELEASE,tracks=tracks)
        context.setdefault("no_label",{}).pop("traffic_sign",None)
        context.setdefault("weak_tags",{})["traffic_sign"]=sorted(set(context.get("weak_tags",{}).get("traffic_sign",[]))-set(confirmed["traffic_sign"]))
        if "traffic_sign" in pending:pending["traffic_sign"]=sorted(set(pending["traffic_sign"])-set(confirmed["traffic_sign"]))
        context.setdefault("quality",{})["traffic_sign"]=evidence.quality(json.loads(row["tags"]),confirmed,summary,context)["traffic_sign"]
        now=time.time();flow.archive_evidence(c,uid)
        c.execute("UPDATE evidence_records SET confirmed=?,pending=?,evidence=?,context=?,updated=? WHERE id=?",
                  (json.dumps(confirmed,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),flow.pack(stored),flow.pack(context),now,uid))
        for table in ("verified_facet","facet"):
            c.execute(f"DELETE FROM {table} WHERE id=? AND dim='traffic_sign'",(uid,))
            c.executemany(f"INSERT OR IGNORE INTO {table} VALUES(?,?,'traffic_sign',?)",[(uid,row["project"],label) for label in confirmed["traffic_sign"]])
        # Some installed canonical triggers only index nine historical dimensions.
        c.executemany("INSERT OR IGNORE INTO facet VALUES(?,?,?,?)",[(uid,row["project"],dim,label) for dim,values in confirmed.items() for label in values])
        c.execute("DELETE FROM review_facet WHERE id=? AND dim='traffic_sign' AND val='无交通标志'",(uid,))
        c.executemany("INSERT OR IGNORE INTO review_facet VALUES(?,?,'traffic_sign',?)",[(uid,row["project"],label) for label in confirmed["traffic_sign"]])
        c.execute("DELETE FROM none_facet WHERE id=? AND dim='traffic_sign'",(uid,))
        for label in confirmed["traffic_sign"]:
            c.execute("DELETE FROM weak_facet WHERE id=? AND dim='traffic_sign' AND val=?",(uid,label))
            c.execute("INSERT INTO label_dict VALUES('traffic_sign',?,'verified',?,?) ON CONFLICT(dim,label) DO UPDATE SET source='verified',last_seen=excluded.last_seen",(label,now,now))
        final=c.execute("SELECT tags FROM clip_final_tags WHERE id=?",(uid,)).fetchone()
        if not final:raise ValueError("missing canonical tag record")
        tags=json.loads(final[0]);sign=tags["traffic_sign"]
        sign.update(labels=sorted(set(confirmed["traffic_sign"])|set(context["weak_tags"]["traffic_sign"])),verified=confirmed["traffic_sign"],weak=context["weak_tags"]["traffic_sign"],observed=pending.get("traffic_sign",[]),status="verified",no_label=None,policy=POLICY)
        c.execute("UPDATE clip_final_tags SET tags=?,updated=? WHERE id=?",(json.dumps(tags,ensure_ascii=False),now,uid))
        flow.publish_verified(c,uid,row["project"],confirmed)
        flow.refresh_quality(c,uid)
        new_revision=flow.evidence_revision(c.execute("SELECT * FROM evidence_records WHERE id=?",(uid,)).fetchone())
        c.execute("INSERT OR IGNORE INTO clip_tag_versions VALUES(?,?,?,?,?)",(uid,review["revision"],row["source_hash"],row["tags"],now))
        c.execute("UPDATE clip_refresh SET new_revision=? WHERE id=? AND new_revision=?",(new_revision,uid,review["revision"]))
        return dict(uid=uid,previous=previous_labels,labels=confirmed["traffic_sign"],added_tracks=sum(len(v) for v in tracks.values()),revision=new_revision)


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("review",type=Path,nargs='+');args=parser.parse_args()
    for path in args.review:
        print(json.dumps(publish(path.stem,json.loads(path.read_text(encoding='utf8'))),ensure_ascii=False),flush=True)
