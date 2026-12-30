"""Apply the same list-only response to the pinned server and the source checkout."""
from pathlib import Path
import sys


def patch(path):
    text = path.read_text(encoding="utf8")
    def replace(old,new):
        nonlocal text
        if text.count(old)!=1:
            raise ValueError(old)
        text=text.replace(old,new)
    anchor="            items.append(item)\n        statuses = dict("
    replace(anchor,'''            items.append(item)
        # Page contents and active-job polling remain authoritative. The closed
        # picker never consumes aggregate quality, facets or evidence history.
        if q.get("view") == "cards"'''+(' and scene is None' if 'def _browse_uncached(q,scene=None)' in text else '')+''':
            active = {}
            for state in ("queued", "running"):
                active[state] = bool(c.execute(
                    "SELECT 1 FROM evidence_queue e CROSS JOIN clips c ON c.id=e.id "
                    "WHERE e.state=? AND c.project=? AND c.active=1 LIMIT 1",
                    (state,project)).fetchone())
            return dict(ok=True, view="cards", project=project, projects=projects,
                        total=total, page=page, page_size=CLIP_PAGE_SIZE, items=items,
                        scope=scope, jobs=active, syncing=bool(_sync and _sync.poll() is None),
                        sync_error=bool(_sync and _sync.poll() not in (None,0)))
        statuses = dict(''')
    replace('                    coverage[key] = c.execute("SELECT count(DISTINCT id) FROM "+table + predicate,params).fetchone()[0]', '''                    if q.get("view")!="options":
                        coverage[key] = c.execute("SELECT count(DISTINCT id) FROM "+table + predicate,params).fetchone()[0]
            if q.get("view")=="options":
                return dict(ok=True,project=project,dimensions=dimensions,scope=scope)''')
    compile(text,str(path),"exec")
    return text


if __name__=="__main__":
    Path(sys.argv[2]).write_bytes(patch(Path(sys.argv[1])).encode())
