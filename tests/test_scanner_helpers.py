import unittest
from pathlib import Path

from nukemcp.platform.base import executable_product, version_from_text


class ScannerHelperTests(unittest.TestCase):
    def test_version_hint(self):
        self.assertEqual(version_from_text("C:/Program Files/Nuke17.1v1/Nuke.exe"), "17.1v1")
        self.assertEqual(version_from_text("/opt/Nuke15.2/Nuke"), "15.2")

    def test_product_detection(self):
        self.assertEqual(executable_product(Path("NukeX.exe")), "NukeX")
        self.assertEqual(executable_product(Path("NukeStudio")), "Nuke Studio")
        self.assertEqual(executable_product(Path("Nuke.exe")), "Nuke")


if __name__ == "__main__":
    unittest.main()
