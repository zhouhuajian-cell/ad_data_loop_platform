import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

from tools import tsr_country as country
from tools import tsr_rc4_heads as heads


class HeadTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cache = self.root/"cache"
        self.cache.mkdir()
        self.tax = self.root/"taxonomy.json"
        self.tax.write_bytes(country.DEFAULT.read_bytes())
        self.classes = country.taxonomy(self.tax)
        self.labels = sorted(self.classes, key=lambda k: self.classes[k]["id"])
        # Two labels from one source image, two countries and a validation-only class.
        self.data = dict(X=np.eye(7, heads.DIM, dtype=np.float16),
                         cc=["AT", "AT", "ID", "AT", "AT", "BR", "AT"],
                         code=["OTHER", "max_speed", "non_speed", "Other",
                               "max_speed", "non_speed", self.labels[3]],
                         split=["train"]*3+["val"]*4,
                         sha=[f"{i:064x}" for i in (1, 1, 2, 3, 3, 4, 5)],
                         group=["g1", "g1", "g2", "g3", "g3", "g4", "g5"])

    def write(self, **overrides):
        files = {}
        for n, s in enumerate((slice(0, 4), slice(4, None))):
            p = self.cache/f"batch-{n:05d}.npz"
            np.savez(p, **{k: v[s] for k, v in self.data.items()})
            files[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
        item = dict(version="tsr-gt-rc4-1", complete=True, rows=7, backbones=["sig", "dino"],
                    files=files, done=5, frames=5)
        item.update(overrides)
        (self.cache/"cache.json").write_text(json.dumps(item))

    def test_cache_integrity(self):
        for override in (dict(complete=False), dict(limited=True), dict(rows=8), dict(done=4),
                         dict(files={"../batch-00000.npz": "0"*64})):
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.write(**override)
                heads.load_cache(self.cache, self.labels)
        self.write()
        (self.cache/"batch-00001.npz").write_bytes(b"drift")
        with self.assertRaisesRegex(ValueError, "drift"):
            heads.load_cache(self.cache, self.labels)

    def test_provenance_and_features(self):
        for key, value in (("group", "g2"), ("sha", self.data["sha"][0]), ("code", "invalid"),
                           ("split", "test"), ("cc", "XX"), ("X", np.nan), ("X", 0)):
            before = self.data[key][-1].copy() if key == "X" else self.data[key][-1]
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.data[key][-1] = value
                self.write()
                heads.load_cache(self.cache, self.labels)
            self.data[key][-1] = before

    def test_all_classes_and_confidence(self):
        m = torch.zeros(35, 35, dtype=torch.long)
        h = torch.zeros_like(m)
        m[0, 0], m[0, 1], m[1, 0], m[2, 2] = 1, 2, 1, 1
        h[0, 0], h[1, 0] = 1, 1
        result = heads.report(self.labels, torch.tensor([1, 1]+[0]*33), m, h)
        self.assertEqual((result["val_samples"], result["top1"]), (5, .4))
        self.assertEqual((result["hi_conf_coverage"], result["hi_conf_precision"]), (.4, .5))
        self.assertEqual(result["unsupported_val_samples"], 1)
        self.assertEqual(len(result["per_class"]), 35)
        other = result["per_class"]["Other"]
        self.assertEqual((other["precision"], other["recall"]), (.5, 1/3))
        self.assertEqual(result["per_class"][self.labels[2]]["high_recall"], 0)
        self.assertIsNone(result["per_class"][self.labels[3]]["recall"])

    def train(self, out):
        def local(path):
            path = Path(path).resolve(strict=True)
            path.relative_to(self.root)
            return path
        self.write()
        with patch.object(heads, "local_root", local), patch.object(heads, "EPOCHS", 2), \
                patch.object(heads, "ADAPT_EPOCHS", 1), patch.object(heads, "BATCH", 2):
            return heads.train(self.cache, self.tax, out)

    def test_train_and_reload_without_validation_leakage(self):
        threads = torch.get_num_threads()
        deterministic = torch.are_deterministic_algorithms_enabled()
        self.addCleanup(torch.set_num_threads, threads)
        self.addCleanup(torch.use_deterministic_algorithms, deterministic)
        self.addCleanup(torch.set_rng_state, torch.get_rng_state())
        out = self.root/"heads"
        result = self.train(out)
        self.assertEqual(result, json.loads((out/"report.json").read_bytes()))
        self.assertEqual((result["review_only"], result["released"]), (True, False))
        self.assertEqual(result["global"]["metrics"]["val_samples"], 4)
        self.assertEqual(result["global"]["train_samples"], 3)
        self.assertIn("ID", result["missing_validation"])
        self.assertIsNone(result["countries"]["ID"]["metrics"]["top1"])
        self.assertFalse(result["countries"]["BR"]["adapted"])
        self.assertEqual(set(result["countries"]), set(heads.COUNTRIES))
        at = result["countries"]["AT"]
        self.assertEqual(at["metrics"]["unsupported_val_samples"], 1)
        mock = SimpleNamespace(check_scope=lambda _: None, root=out, classes=self.classes,
                               data=dict(backbones=result["backbones"], routes={
                                   "AT": dict(head=dict(file="AT/head_v1.pt", sha256=at["sha256"]))}))
        a, b, proto, temp, labels = country.FineHeads(mock, None).load("AT")
        self.assertEqual(labels, self.labels)
        self.assertEqual(temp, heads.TEMP)
        x, y, cc, mask, _ = heads.load_cache(self.cache, labels)
        rows = torch.where((cc == 0) & ~mask)[0]
        counts = torch.bincount(y[(cc == 0) & mask], minlength=35)
        stats = heads.evaluate((a, b, proto), x, y, rows, labels, counts)
        self.assertEqual(stats, at["metrics"])
        with self.assertRaises(FileExistsError):
            self.train(out)
        self.data["code"][3:] = ["Other"]*4
        self.data["X"][3:] *= -1
        other = self.root/"repeat"
        self.train(other)
        for name in ("global", "AT", "ID", "BR"):
            first, second = [torch.load(root/name/"head_v1.pt", map_location="cpu", weights_only=True)
                             for root in (out, other)]
            self.assertTrue(torch.equal(first["protos"], second["protos"]))
            for model in ("m1", "m2"):
                for key, tensor in first[model].items():
                    self.assertTrue(torch.equal(tensor, second[model][key]), (name, model, key))
            if name == "global":
                common = first
            elif name == "AT":
                # non_speed is available globally but missing at AT.
                for key in ("cls.weight", "skip.bias"):
                    self.assertTrue(torch.equal(first["m1"][key][2], common["m1"][key][2]))
                self.assertTrue(torch.equal(first["m2"]["w"][2], common["m2"]["w"][2]))
                self.assertTrue(torch.equal(first["protos"][2], common["protos"][2]))


if __name__ == "__main__":
    unittest.main()
