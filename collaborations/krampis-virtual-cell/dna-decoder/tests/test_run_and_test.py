"""Tests for scripts/run_and_test.py with stand-in fimo and fasta-shuffle-letters.

The stand-in fimo makes its --oc folder with a single-level mkdir, as the real one
does, so a missing parent folder fails here the way it failed on the Jetson
(2026-12-21 first run).

Run from the dna-decoder folder:
    python3 -m unittest discover -s tests -v
Python 3.8 compatible.
"""

import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

DECODER_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DECODER_DIR / "scripts"))

FAKE_FIMO = '''#!{py}
import os, sys
a = sys.argv[1:]
oc = a[a.index("--oc") + 1]
motif, seq = a[-2], a[-1]
os.mkdir(oc)                      # single level, like FIMO's --oc
rows = ["motif_id\\tmotif_alt_id\\tsequence_name\\tstart\\tstop\\tstrand\\tscore\\tp-value\\tq-value\\tmatched_sequence"]
real = "shuf" not in seq and "random" not in seq
if "crp_cap" in motif:
    rows.append("CRP_CAP\\tCRP\\ts\\t100\\t121\\t+\\t15\\t1e-06\\t0.01\\tA")
if "laci_lacO" in motif and real:
    rows.append("LacI_lacO\\tLacI\\ts\\t130\\t150\\t+\\t20\\t1e-09\\t1e-06\\tA")
open(os.path.join(oc, "fimo.tsv"), "w").write("\\n".join(rows) + "\\n")
'''

FAKE_SHUFFLE = '''#!{py}
import sys
seq = "".join(l.strip() for l in open(sys.argv[-1]) if not l.startswith(">"))
print(">shuffled")
print(seq[::-1])
'''


def write_exec(path, text):
    path.write_text(text.format(py=sys.executable), encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


class RunAndTestHarness(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        bindir = self.tmp / "bin"
        bindir.mkdir()
        write_exec(bindir / "fimo", FAKE_FIMO)
        write_exec(bindir / "fasta-shuffle-letters", FAKE_SHUFFLE)
        self.old_env = os.environ.get("FIMO_BIN")
        os.environ["FIMO_BIN"] = str(bindir / "fimo")

        import run_and_test as R
        self.R = R
        self.saved = (R.validate_sequence_against_manifest, R.resolve_path)
        R.validate_sequence_against_manifest = lambda m, p, **k: {}
        R.resolve_path = lambda key: Path(key)

        seq = self.tmp / "w.fa"
        seq.write_text(">w\n" + "ACGT" * 100 + "\n", encoding="utf-8")
        self.man = self.tmp / "man"
        self.man.mkdir()
        (self.man / "ecoli_lac_operon.yaml").write_text(
            "circuit_id: ecoli_lac_operon\norganism: ecoli_k12\n"
            "sequence_file: %s\nglmp_biological_class: II\n" % seq, encoding="utf-8")
        (self.man / "ecoli_lambda_switch.yaml").write_text(
            "circuit_id: ecoli_lambda_switch\norganism: phage_lambda\n"
            "sequence_file: %s\nglmp_biological_class: III\n" % seq, encoding="utf-8")

    def tearDown(self):
        self.R.validate_sequence_against_manifest, self.R.resolve_path = self.saved
        if self.old_env is None:
            os.environ.pop("FIMO_BIN", None)
        else:
            os.environ["FIMO_BIN"] = self.old_env
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def test_scan_creates_missing_parent_folder(self):
        fa = self.tmp / "w.fa"
        hits = self.R.scan(fa, "lab", self.tmp / "out" / "fimo")
        self.assertEqual(len(hits), 4)
        self.assertTrue(all(Path(h).exists() for h in hits))

    def test_full_run_includes_every_manifest(self):
        out = self.tmp / "out"
        argv = sys.argv
        sys.argv = ["run_and_test.py", "--manifests-dir", str(self.man), "--out-dir", str(out)]
        try:
            self.R.main()
        finally:
            sys.argv = argv
        summary = json.loads((out / "and_test_summary.json").read_text(encoding="utf-8"))
        ids = sorted(w["circuit_id"] for w in summary["windows"])
        self.assertEqual(ids, ["ecoli_lac_operon", "ecoli_lambda_switch"])
        for w in summary["windows"]:
            self.assertIsNone(w["error"])
            self.assertEqual(w["results"]["spacing"]["dna_topology_class"], "I/II")
            self.assertEqual(w["results"]["dual"]["dna_topology_class"], "II")
        self.assertEqual(summary["controls"]["shuffled"]["dual"]["with_and"], 0)
        self.assertEqual(summary["controls"]["shuffled"]["dual"]["total"], 20)
        self.assertEqual(summary["controls"]["random"]["dual"]["total"], 20)

    def test_refuses_existing_output_folder(self):
        out = self.tmp / "exists"
        out.mkdir()
        argv = sys.argv
        sys.argv = ["run_and_test.py", "--manifests-dir", str(self.man), "--out-dir", str(out)]
        try:
            with self.assertRaises(SystemExit):
                self.R.main()
        finally:
            sys.argv = argv


if __name__ == "__main__":
    unittest.main()
