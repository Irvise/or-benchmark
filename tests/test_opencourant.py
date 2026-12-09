"""Tests for the OpenCourant-side helpers (frame selection)."""
import os
import sys
import tempfile
import unittest

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BENCH, "opencourant"))

import run as oc_run  # noqa: E402


class FrameTimeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, body):
        path = os.path.join(self.tmp.name, "frame.vtk")
        with open(path, "w") as f:
            f.write(body)
        return path

    def test_reads_time_field(self):
        path = self.write(
            "# vtk DataFile Version 3.0\nvtk output\nASCII\n"
            "DATASET UNSTRUCTURED_GRID\nFIELD FieldData 1\n"
            "TIME 1 1 double\n0.0012\nPOINTS 0 float\n")
        self.assertAlmostEqual(oc_run.vtk_time(path), 0.0012)

    def test_missing_time_returns_none(self):
        path = self.write(
            "# vtk DataFile Version 3.0\nvtk output\nASCII\n"
            "DATASET UNSTRUCTURED_GRID\nPOINTS 0 float\n")
        self.assertIsNone(oc_run.vtk_time(path))


if __name__ == "__main__":
    unittest.main()
