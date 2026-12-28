import json
import unittest
from unittest.mock import patch

from tools import centers_acceptance as qa


BASE = "http://127.0.0.1:18762"
HEALTH = dict(ok=True, sandbox=True, demo=True)


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        connection = patch.object(qa.http.client, "HTTPConnection")
        self.connect = connection.start()
        self.addCleanup(connection.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def test_no_connection_for_ambiguous_or_remote_addresses(self):
        for base in ("http://localhost:18762", BASE + "@example.org", BASE + "/api",
                     BASE + "?x", BASE + "#x", BASE + "\n", "https://127.0.0.1:80",
                     "http://127.0.0.1:65536", "http://192.0.2.1:18762"):
            with self.subTest(base=base), self.assertRaises(ValueError):
                qa.run(base)
        self.connect.assert_not_called()

    def test_health_fails_closed(self):
        for data in ({}, dict(HEALTH, ok=False), dict(HEALTH, demo=1),
                     dict(HEALTH, sandbox="true"), dict(HEALTH, demo=False)):
            self.response.read.return_value = json.dumps(data).encode()
            with self.assertRaises(ValueError):
                qa.run(BASE)
        for request in self.conn.request.call_args_list:
            self.assertEqual(request.args[:2], ("GET", "/api/centers/health"))

    def test_recheck_before_post(self):
        self.response.read.side_effect = [json.dumps(d).encode() for d in
                                          (HEALTH, dict(HEALTH, sandbox=False))]
        with self.assertRaises(ValueError):
            qa.run(BASE)
        self.assertEqual([c.args[0] for c in self.conn.request.call_args_list], ["GET", "GET"])

    def test_redirects_never_followed(self):
        for status in (301, 302, 303, 307, 308):
            self.response.status = status
            with self.assertRaisesRegex(ValueError, str(status)):
                qa.run(BASE)
        self.assertEqual(self.connect.call_count, 5)
        self.response.read.assert_not_called()

    def test_conflict_requires_chinese_reason_and_409(self):
        self.response.read.return_value = b'{"ok":false,"error":"oops"}'
        for status in (400, 409, 500):
            self.response.status = status
            with self.assertRaises(ValueError):
                qa.Demo(BASE).request("requirements", error=(409,))

    def test_demo_flow_and_corrupted_history(self):
        for corrupt in (False, True):
            records = {}
            snapshots = {}

            def serve(method, url, payload, headers):
                parts = url.removeprefix("/api/centers/").split("/")
                body = json.loads(payload) if payload else {}
                status = 200
                if parts == ["health"]:
                    result = HEALTH
                elif len(parts) == 1 and not body:
                    result = dict(ok=True, items=list(records.values()))
                elif len(parts) == 1:
                    req = body["requirement"]
                    key = req["demand_id"]
                    items = [dict(id=i, decision="pending", selected=False, included=False,
                                  origin="synthetic" if i.startswith("sim") else "real",
                                  review_id="qa", image_sha256=i)
                             for i in qa.GOOD + ["unreadable", "sim-blocked"]]
                    result = records.setdefault(key, dict(
                        id=key, ok=True, requirement=req, items=items, version=1,
                        manifest_id=None, manifests=[], quota={}, approved_count=0, selected_count=0))
                    if result["requirement"] != req:
                        status = 409
                else:
                    result = records[parts[1]]
                    action = parts[-1]
                    ids = body.get("ids", [])
                    if len(parts) == 4:
                        if action not in {m["manifest_id"] for m in result["manifests"]}:
                            status = 404
                        else:
                            result = snapshots[action]
                            if corrupt and len(snapshots) == 2 and action == "m1":
                                result["items"][0]["review_id"] = "changed"
                    elif body:
                        if body["version"] != result["version"]:
                            status = 409
                        elif (action == "freeze" and not result["approved_count"]
                              or set(ids) & {"unknown", "other-country"}
                              or action == "review" and set(ids) - set(qa.GOOD)):
                            status = 400
                        elif action == "select":
                            for row in result["items"]:
                                row["selected"] = row["id"] in ids
                            result["selected_count"] = len(ids)
                        elif action == "review":
                            for row in result["items"]:
                                if row["id"] in ids:
                                    row["decision"] = body["decision"]
                                    row["included"] = (body["decision"] == "approved"
                                                       and row["id"] not in ("real-copy", "sim-2"))
                            gap = int(body["decision"] == "withdrawn")
                            result.update(approved_count=6-gap, quota=dict(
                                real=3-gap, synthetic=1, gap=gap, real_needed=gap, synthetic_remaining=0))
                        else:
                            self.assertEqual(action, "freeze")
                            mid = "m1" if result["approved_count"] == 6 else "m2"
                            if mid not in snapshots:
                                result["manifest_id"] = mid
                                result["manifests"].append(dict(manifest_id=mid))
                                snapshots[mid] = dict(ok=True, manifest_id=mid, training_eligible=False,
                                                      quota=result["quota"], requirement=result["requirement"],
                                                      items=[dict(i) for i in result["items"] if i["included"]])
                        if status == 200:
                            result["version"] += 1
                self.response.status = status
                if status >= 400:
                    result = dict(ok=False, error="拒绝")
                self.response.read.return_value = json.dumps(result).encode()

            self.conn.request.side_effect = serve
            if corrupt:
                with self.assertRaisesRegex(ValueError, "历史快照"):
                    qa.run(BASE)
            else:
                self.assertEqual(qa.run(BASE), tuple(records))
