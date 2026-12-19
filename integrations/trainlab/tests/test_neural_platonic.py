import importlib.util
import unittest

from trainlab.neural_platonic import (
    _permutation_factory, _relabel_neighbors, calibrated_cka, dark_memory_evidence, local_neighborhood_alignment,
)


class PlatonicDarkMemoryTests(unittest.TestCase):
    def _rows(self, n=12):
        return [{"id":str(i),"group":f"doc-{i//2}",
                 "reference":[float(i),float(i%3),float((i*i)%7)],
                 "candidate":[float(i),float(i%3),float((i*i)%7),1.0]}
                for i in range(n)]

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional extra not installed")
    def test_calibrated_cka_detects_paired_geometry_and_is_reproducible(self):
        rows=self._rows()
        a=calibrated_cka(rows,required_ids=[str(i) for i in range(12)],
                         permutations=99,seed=7)
        b=calibrated_cka(rows,required_ids=[str(i) for i in range(12)],
                         permutations=99,seed=7)
        self.assertEqual(a,b)
        self.assertGreater(a["linear_cka"],0.99)
        self.assertEqual(a["permutations"],99)
        self.assertEqual(a["scientific_qualification"],"NOT_QUALIFIED")

    @unittest.skipUnless(importlib.util.find_spec("torch"), "PyTorch optional extra not installed")
    def test_local_neighborhood_alignment(self):
        rows=self._rows()
        r=local_neighborhood_alignment(rows,required_ids=[str(i) for i in range(12)],
                                       k=3,permutations=99,seed=2)
        self.assertGreater(r["mean_jaccard_overlap"],0.99)
        self.assertEqual(r["status"],"TESTED")

    def test_dark_memory_requires_controls_for_causal_and_functional_levels(self):
        controls={k:True for k in ("capture_parity","sham_parity",
            "wrong_source_rejected","no_evidence_rejected","unrelated_record_preserved")}
        row={"id":"x","controls":controls,**{k:True for k in (
            "trace_retained","diagnostic_recoverable","native_address_correct",
            "causal_correct_source","functional_correct")}}
        r=dark_memory_evidence([row],required_ids=["x"])
        self.assertEqual(r["counts"]["trace_retained"],1)
        self.assertEqual(r["counts"]["functional_correct"],1)
        row["controls"]["wrong_source_rejected"]=False
        r=dark_memory_evidence([row],required_ids=["x"])
        self.assertEqual(r["counts"]["trace_retained"],1)
        self.assertEqual(r["counts"]["causal_correct_source"],0)
        self.assertEqual(r["counts"]["functional_correct"],0)

    def test_missing_controls_are_inconclusive(self):
        r=dark_memory_evidence([{"id":"x"}],required_ids=["x"])
        self.assertEqual(r["status"],"INCONCLUSIVE")
        self.assertIsNone(r["rates"]["trace_retained"])

    def test_neighbor_permutation_relabels_endpoints(self):
        self.assertEqual(_relabel_neighbors([{1}, {0}, {3}, {2}], [1, 2, 3, 0]),
                         [{3}, {2}, {1}, {0}])

    def test_blocked_permutation_moves_whole_groups_within_strata(self):
        rows=self._rows()
        for i,row in enumerate(rows):
            row["stratum"]=str(i//6)
        shuffle=_permutation_factory(rows,7,True)
        orders=[shuffle() for _ in range(20)]
        self.assertTrue(any(o!=list(range(12)) for o in orders))
        for o in orders:
            self.assertEqual(sorted(o),list(range(12)))
            for i in range(0,12,2):
                self.assertEqual(o[i]+1,o[i+1])
                self.assertEqual(o[i]//6,i//6)
        for i,row in enumerate(rows):
            row["stratum"]=str(i)
        with self.assertRaises(ValueError):
            _permutation_factory(rows,7,True)

    def test_invalid_panel_and_permutation_bounds_rejected(self):
        with self.assertRaises(ValueError):
            calibrated_cka(self._rows(),required_ids=[str(i) for i in range(12)],permutations=10)
        with self.assertRaises(ValueError):
            local_neighborhood_alignment(self._rows(),required_ids=["missing"])


if __name__ == "__main__":
    unittest.main()
