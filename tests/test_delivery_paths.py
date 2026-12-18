import posixpath
import unittest
from unittest.mock import patch
from tools.delivery_paths import resolve_delivery_path


class DeliveryPathsTests(unittest.TestCase):
    def test_paths_resolve_only_to_actual_mounted_share(self):
        mounts = [{"path": "/mnt/Data_Platform", "source": "//192.168.20.206/Data_Platform"},
                  {"path": "/mnt/to_label_new", "source": "//192.168.20.206/to_label_new"}]
        with patch("tools.delivery_paths.os.path.realpath", side_effect=posixpath.normpath), patch("tools.delivery_paths.os.sep", "/"):
            self.assertEqual(resolve_delivery_path(r"W:\folder", mounts), "/mnt/Data_Platform/folder")
            self.assertEqual(resolve_delivery_path(r"\\192.168.20.206\to_label_new\deliver", mounts), "/mnt/to_label_new/deliver")
            self.assertEqual(resolve_delivery_path("/data/delivery/test", mounts), "/data/delivery/test")
            for path in (r"\\192.168.20.88\Data_Platform\x", r"V:\x", r"X:\x", "/mnt/missing/share", r"W:\..\escape"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    resolve_delivery_path(path, mounts)


if __name__ == "__main__":
    unittest.main()
