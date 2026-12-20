"""Read-only replay of event candidates against timestamped production clips."""
import json,sqlite3,sys,time,zlib
import clip_flow as flow
import clip_traffic_rules as traffic


def main(sample,output):
    items=json.load(open(sample,encoding='utf8'))['clips']
    results=[]
    with flow.db() as c:
        for item in items:
            row=c.execute('select evidence from evidence_records where id=? and source_hash=?',
                          (item['id'],item['src_hash'])).fetchone()
            if not row:continue
            detection=json.loads(zlib.decompress(row[0]))['detection']
            source=flow.source(c,item['id'])
            flow.validate_source_revision(source)
            try:
                timestamps=flow.frame_times(source,item.get('project'))
                if any(t is None for t in timestamps):timestamps=None
            except (ValueError,sqlite3.Error):
                timestamps=None
            start=time.monotonic()
            try:
                counts,metric,_=traffic.traffic_features(detection)
                out=traffic.queue_congestion(detection,counts,metric)+traffic.overtaking(detection,timestamps)
                results.append(dict(id=item['id'],timestamps_available=bool(timestamps),events=out,
                                    seconds=round(time.monotonic()-start,2)))
            except Exception as exc:
                results.append(dict(id=item['id'],error=str(exc)))
            print(item['id'][:12],len(results[-1].get('events',[])),flush=True)
    with open(output,'w',encoding='utf8') as f:json.dump(results,f,ensure_ascii=False,indent=2)
    print('completed',len(results),'errors',sum('error' in x for x in results),flush=True)


if __name__=='__main__':main(*sys.argv[1:])
