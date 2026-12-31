import unittest
from unittest.mock import patch

from tools import tsr_rc5_plateau as gate


class PlateauTest(unittest.TestCase):
    def setUp(self):
        self.rows = [{"epoch": str(i), gate.P: "0.75000", gate.R: "0.66000"} for i in range(1, 11)]

    def test_small_increases(self):
        for j in (8, 9):
            for key in (gate.P, gate.R):
                self.rows[j][key] = str(gate.Decimal(self.rows[j-1][key])+gate.Decimal(".00499"))
        self.assertTrue(gate.decision(self.rows)["stop"])

    def test_each_delta_is_required(self):
        for j in (8, 9):
            for key in (gate.P, gate.R):
                for inc in (".005", ".01"):
                    rows = [r.copy() for r in self.rows]
                    rows[j][key] = str(gate.Decimal(rows[j-1][key])+gate.Decimal(inc))
                    self.assertFalse(gate.decision(rows)["stop"])

    def test_flat_or_regressing(self):
        self.rows[-1][gate.P] = ".73"
        self.assertTrue(gate.decision(self.rows)["stop"])

    def test_invalid_metric(self):
        for v in ("NaN", "Infinity", "-1", "1.1"):
            self.rows[-1][gate.R] = v
            with self.assertRaises(RuntimeError):
                gate.decision(self.rows)

    def test_incomplete_or_duplicate(self):
        for rows in (self.rows[:-1], self.rows+self.rows[-1:], self.rows[1:]+self.rows[-1:]):
            with self.assertRaises(RuntimeError):
                gate.decision(rows)

    def test_continue_never_swaps(self):
        self.rows[-1][gate.R] = ".665"
        with patch.object(gate,"frozen"), patch.object(gate,"live"), patch.object(gate.time,"sleep"), \
             patch.object(gate.Path,"exists",return_value=True), patch.object(gate,"history",return_value=self.rows), \
             patch.object(gate,"write") as save, patch.object(gate,"swap") as swap:
            gate.run("watch")
            swap.assert_not_called()
            self.assertFalse(save.call_args.args[1]["stop"])

    def test_checkpoint_failure_never_swaps(self):
        with patch.object(gate,"frozen"), patch.object(gate,"live"), patch.object(gate.time,"sleep"), \
             patch.object(gate.Path,"exists",return_value=True), patch.object(gate,"history",return_value=self.rows), \
             patch.object(gate,"read",return_value=dict(epoch=11,steps=63694,batches=637000,oom=False)), \
             patch.object(gate,"validate",side_effect=RuntimeError("partial checkpoint")), \
             patch.object(gate,"swap") as swap:
            with self.assertRaisesRegex(RuntimeError,"partial checkpoint"):
                gate.run("watch")
            swap.assert_not_called()


if __name__ == "__main__":
    unittest.main()
