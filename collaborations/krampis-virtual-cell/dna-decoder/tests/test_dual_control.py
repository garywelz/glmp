"""Tests for the dual-control AND definition (2026-12 AND test).

Run from the dna-decoder folder:
    python3 -m unittest discover -s tests -v

Python 3.8 compatible (the Jetson runs 3.8).
"""

import json
import os
import sys
import unittest

DECODER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, DECODER_DIR)

import glmp_logic_parser as P  # noqa: E402


def site(motif_id, start, stop, pvalue, qvalue=1.0, strand="+"):
    s = P.BindingSite(motif_id, "", "test_window", start, stop, strand,
                      10.0, pvalue, qvalue, "N" * (stop - start + 1))
    s.organism = "ecoli_k12"
    return s


def classify(sites, relationships):
    has_not, has_and = P._topology_gate_flags(relationships)
    label, _types, _note = P._derive_topology_class_label(
        relationships, has_not, has_and)
    return has_not, has_and, label


class DualControlTests(unittest.TestCase):

    def test_spacing_rule_never_pairs_repressor_with_activator(self):
        crp = site("CRP_CAP", 100, 121, 1e-6)
        laci = site("LacI_lacO", 130, 150, 1e-9)
        rels = P.apply_grammar_rules([crp, laci])
        self.assertEqual([r.logic_type for r in rels], ["NOT"])
        self.assertEqual(classify([crp, laci], rels)[2], "I/II")

    def test_dual_control_adds_and_and_gives_class_ii(self):
        crp = site("CRP_CAP", 100, 121, 1e-6)
        laci = site("LacI_lacO", 130, 150, 1e-9)
        rels = P.apply_grammar_rules([crp, laci])
        rels2 = P.add_dual_control_gates([crp, laci], rels)
        types = sorted(r.logic_type for r in rels2)
        self.assertEqual(types, ["AND", "NOT"])
        dual = [r for r in rels2 if r.rule_applied == "dual_control_same_promoter"]
        self.assertEqual(len(dual), 1)
        self.assertIs(dual[0].site_a, crp)
        self.assertIs(dual[0].site_b, laci)
        has_not, has_and, label = classify([crp, laci], rels2)
        self.assertTrue(has_not and has_and)
        self.assertEqual(label, "II")
        # the input list is left unchanged
        self.assertEqual(len(rels), 1)

    def test_distance_limit(self):
        crp = site("CRP_CAP", 100, 121, 1e-6)
        far = site("LacI_lacO", 300, 320, 1e-9)   # centres 199.5 bp apart
        rels = P.add_dual_control_gates([crp, far], P.apply_grammar_rules([crp, far]))
        self.assertFalse(any(r.logic_type == "AND" for r in rels))
        rels = P.add_dual_control_gates([crp, far], [], max_bp=200)
        self.assertEqual(sum(r.logic_type == "AND" for r in rels), 1)

    def test_weak_partners_do_not_count(self):
        weak_crp = site("CRP_CAP", 100, 121, 5e-4)        # above CRP lock 1e-4
        laci = site("LacI_lacO", 130, 150, 1e-9)
        self.assertEqual(P.add_dual_control_gates([weak_crp, laci], []), [])
        crp = site("CRP_CAP", 100, 121, 1e-6)
        weak_laci = site("LacI_lacO", 130, 150, 1e-4)     # above LacI lock 1e-5
        self.assertEqual(P.add_dual_control_gates([crp, weak_laci], []), [])

    def test_min_p_floor_sensitivity_option(self):
        crp = site("CRP_CAP", 100, 121, 1e-6)
        trpr = site("TrpR_trpO", 130, 141, 0.01)          # passes TrpR's p<=0.05
        self.assertEqual(len(P.add_dual_control_gates([crp, trpr], [])), 1)
        self.assertEqual(P.add_dual_control_gates([crp, trpr], [], min_p=1e-4), [])

    def test_lone_activator_gives_no_and(self):
        crp = site("CRP_CAP", 100, 121, 1e-6)
        self.assertEqual(P.add_dual_control_gates([crp], []), [])

    def test_two_repressors_give_no_and(self):
        a = site("LacI_lacO", 100, 120, 1e-9)
        b = site("LexA_SOS_box", 130, 145, 1e-6)
        self.assertEqual(P.add_dual_control_gates([a, b], []), [])


class Jul8LacReplayTests(unittest.TestCase):
    """Replay the committed Jul 8 lac decode's sites under both definitions."""

    PATH = os.path.join(DECODER_DIR, "results", "ecoli_lac_operon_logic_20260708.json")

    def _sites(self):
        with open(self.PATH, encoding="utf-8") as f:
            data = json.load(f)
        out = []
        for d in data["binding_sites"]:
            s = P.BindingSite(d["motif_id"], d.get("motif_alt") or "", "lac",
                              d["start"], d["stop"], d["strand"], d["score"],
                              d["pvalue"], d["qvalue"], d.get("matched_seq") or "")
            s.organism = "ecoli_k12"
            out.append(s)
        out.sort(key=lambda s: s.start)
        return data, out

    @unittest.skipUnless(os.path.exists(PATH), "Jul 8 lac decode not present")
    def test_spacing_reproduces_jul8_label(self):
        data, sites = self._sites()
        rels = P.apply_grammar_rules(sites)
        self.assertEqual(classify(sites, rels)[2], data["dna_topology_class"])
        self.assertEqual(data["dna_topology_class"], "I/II")

    @unittest.skipUnless(os.path.exists(PATH), "Jul 8 lac decode not present")
    def test_dual_control_on_jul8_lac_sites(self):
        _data, sites = self._sites()
        rels = P.add_dual_control_gates(sites, P.apply_grammar_rules(sites))
        dual = [r for r in rels if r.rule_applied == "dual_control_same_promoter"]
        self.assertGreaterEqual(len(dual), 1)
        self.assertTrue(all(r.site_a.motif_id == "CRP_CAP" for r in dual))
        self.assertEqual(classify(sites, rels)[2], "II")


if __name__ == "__main__":
    unittest.main()
