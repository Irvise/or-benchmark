"""Unit tests for tools/compare.py.

Run with:  python3 -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest

import numpy as np

BENCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BENCH, "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import compare  # noqa: E402
import helpers  # noqa: E402


class ComparatorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name):
        return os.path.join(self.tmp.name, name)

    def test_kelvin_shear_convention(self):
        """Manta stores shear as sqrt(2)*sigma_xy; the comparator must undo it."""
        shear = 100.0
        oc = np.diag([0.0, 0.0, 0.0]).reshape(9)
        oc[1] = oc[3] = shear / np.sqrt(2.0)   # row-major sigma_xy
        # Manta 6-component storage: [xx, yy, zz, xy, xz, yz] in Kelvin form
        manta = np.zeros((1, 6))
        manta[0, 3] = shear
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS, helpers.TET, [oc])
        helpers.write_npz(npz, manta)
        result = compare.compare(vtk, npz)
        self.assertEqual(result["status"] if "status" in result else "ok", "ok")
        self.assertTrue(np.isfinite(result["von_mises"]["median_rel"]))
        self.assertLess(result["von_mises"]["median_rel"], 1e-12)

    def test_normal_stress_only(self):
        oc = np.diag([10.0, 20.0, 30.0]).reshape(9)
        manta = np.zeros((1, 6))
        manta[0, :3] = [10.0, 20.0, 30.0]
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS, helpers.TET, [oc])
        helpers.write_npz(npz, manta)
        result = compare.compare(vtk, npz)
        self.assertLess(result["trace"]["median_rel"], 1e-12)
        self.assertLess(result["von_mises"]["median_rel"], 1e-12)

    def test_pk1_is_converted_to_cauchy(self):
        """F = diag(1,1,0.5), P = diag(-10,-10,-63.46) -> sigma_zz = P_zz."""
        # 9-component Manta tensors are Voigt: [xx, yy, zz, xy, xz, yz, yx, zx, zy]
        F = np.array([1.0, 1.0, 0.5, 0, 0, 0, 0, 0, 0])
        P = np.array([-10.0, -10.0, -63.46, 0, 0, 0, 0, 0, 0])
        expected = np.diag([-20.0, -20.0, -63.46]).reshape(9)  # OC is row-major
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS, helpers.TET, [expected])
        helpers.write_npz(npz, P, deformation_gradient=F)
        result = compare.compare(vtk, npz)
        self.assertEqual(result["measure"], "cauchy (from PK1)")
        self.assertLess(result["von_mises"]["median_rel"], 1e-12)

    def test_missing_tensors_is_reported(self):
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk_without_tensors(vtk, helpers.POINTS, helpers.TET)
        helpers.write_npz(npz, np.zeros((1, 6)))
        self.assertEqual(compare.compare(vtk, npz)["status"], "no-oc-stress")

    def test_non_positive_jacobian_is_excluded(self):
        F = np.array([1.0, 1.0, 0.0, 0, 0, 0, 0, 0, 0])   # J = 0 (Voigt)
        P = np.zeros(9)
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS, helpers.TET, [np.zeros(9)])
        helpers.write_npz(npz, P, deformation_gradient=F)
        self.assertEqual(compare.compare(vtk, npz)["status"], "no-valid-cells")

    def test_cell_count_mismatch_is_flagged(self):
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS,
                                 helpers.TET + [[0, 1, 2, 3]],
                                 [np.zeros(9), np.zeros(9)])
        helpers.write_npz(npz, np.zeros((3, 6)))
        result = compare.compare(vtk, npz)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["n_cells"], 2)
        self.assertEqual(result["cell_counts"], {"oc": 2, "manta": 3})

    def test_unsupported_manta_shape(self):
        vtk, npz = self.path("oc.vtk"), self.path("m.npz")
        helpers.write_legacy_vtk(vtk, helpers.POINTS, helpers.TET, [np.zeros(9)])
        helpers.write_npz(npz, np.zeros((1, 4)))
        self.assertTrue(compare.compare(vtk, npz)["status"].startswith("unsupported"))


if __name__ == "__main__":
    unittest.main()
