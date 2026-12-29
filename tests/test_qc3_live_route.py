from copy import deepcopy
import unittest
from unittest.mock import Mock, call

from tools.render_selected import square_counts, supplement_squares


def square(index=0):
    return dict(scene_shape="square", bbox=[index, 0, 20, 20],
                square_qc=dict(decision="review_missing", semantic="unverified", defects=[]),
                rc10m_check=dict(matched=True, unavailable=False))


def record(index=0):
    return dict(object_index=index, status="unchecked", reason="no_matching_detection",
                pixel_check=dict(passed=True))


def hit(**changes):
    return dict(dict(unavailable=False, matched=True, confidence=.75, iou=.50,
                     mode="crop", class_id=0), **changes)


class LiveRouteTest(unittest.TestCase):
    def run_batch(self, objects, records, client, routes, checked, hits, digest="sha"):
        before = deepcopy((objects, records))
        counts = square_counts()
        counts.update(total=8, original_pass=1, qc3_checked=1, qc3_hold=1)
        expected = counts.copy()
        expected["qc3_checked"] += checked
        expected["qc3_hits"] += hits
        expected["qc3_unavailable"] += len(routes) - checked
        for route in routes.values():
            expected["qc3_" + route] += 1

        supplement_squares(objects, records, counts, client, "frame.jpg", digest)
        self.assertEqual(counts, expected)
        self.assertEqual(counts["qc3_checked"] + counts["qc3_unavailable"],
                         sum(counts["qc3_" + r] for r in ("candidate", "hold", "exception")))
        self.assertEqual(records, before[1])
        for i, obj in enumerate(objects):
            actual = obj.copy()
            if i in routes:
                result = actual.pop("qc3_check")
                self.assertEqual(result["route"], routes[i])
                self.assertIs(result["review_only"], True)
            self.assertEqual(actual, before[0][i])

    def test_mixed_batch_with_reordered_records(self):
        objects = [square(i) for i in range(10)]
        records = [record(i) for i in range(9)]
        objects[1]["square_qc"]["decision"] = "original_pass"
        records[1].update(status="passed", reason="OK")
        objects[2]["scene_shape"] = "circle"
        records[3]["pixel_check"]["passed"] = False
        records[4].pop("pixel_check")
        records[5]["reason"] = "other"
        records[6]["pixel_check"]["passed"] = 1
        records[7]["status"] = "failed"
        objects[8]["square_qc"]["decision"] = "review_located"
        client = Mock()
        client.check.side_effect = [hit(), dict(unavailable=False, matched=False)]
        self.run_batch(objects, records[::-1], client, {0: "candidate", 8: "hold"}, 2, 1)
        self.assertEqual(client.check.call_args_list,
                         [call("frame.jpg", "sha", square(i)["bbox"]) for i in (0, 8)])
        self.assertEqual(objects[0]["qc3_check"], dict(hit(), model="QC3", cut=.75,
                                                     route="candidate", review_only=True))
        self.assertIs(objects[8]["qc3_check"]["matched"], False)

    def test_defects_and_conflicts(self):
        for hints, rc, cls, route in [
            (dict(decision="review_defect", defects=["blur"]), {}, 0, "hold"),
            (dict(semantic="conflict"), {}, 0, "exception"),
            ({}, dict(matched=False), 0, "exception"),
            ({}, dict(unavailable=True), 0, "exception"),
            ({}, {}, 2, "exception"),
            ({}, {}, 5, "exception"),
            (dict(decision="review_located"), {}, 6, "candidate"),
        ]:
            with self.subTest(hints=hints, rc=rc, cls=cls):
                obj = square()
                obj["square_qc"].update(hints)
                obj["rc10m_check"].update(rc)
                client = Mock()
                client.check.return_value = hit(class_id=cls, mode="full")
                self.run_batch([obj], [record()], client, {0: route}, 1, 1)

    def test_unavailable_or_invalid_evidence_does_not_stop_next_object(self):
        for evidence in (dict(unavailable=True), RuntimeError(), hit(confidence=.749),
                         hit(iou=.499), hit(iou=True), hit(confidence=True), hit(matched=1), hit(class_id=True), hit(mode="other")):
            with self.subTest(evidence=evidence):
                client = Mock()
                client.check.side_effect = [evidence, hit()]
                objects = [square(), square(1)]
                self.run_batch(objects, [record(), record(1)], client,
                               {0: "exception", 1: "candidate"}, 1, 1)
                result = objects[0]["qc3_check"]
                self.assertIs(result["unavailable"], True)
                self.assertIs(result["matched"], False)

    def test_missing_client_or_digest(self):
        self.run_batch([square()], [record()], None, {0: "exception"}, 0, 0)
        client = Mock()
        self.run_batch([square()], [record()], client, {0: "exception"}, 0, 0, digest=None)
        client.check.assert_not_called()
