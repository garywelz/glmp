#!/usr/bin/env python3
"""
2026-12 AND test: decode every completed circuit, plus negative controls,
with one uniform set of bacterial PWMs, under three AND settings:

  spacing        the original 15-50 bp rule (baseline)
  dual           dual-control AND, locked per-motif thresholds (primary)
  dual_minp      dual-control AND with both partners also at p <= 1e-4 (sensitivity)

Pre-registration: docs/AND_TEST_PREREGISTRATION_2026-12.md. Read it before running.

What it touches:
  - reads manifests (default queue/completed/) and their existing sequence files;
    a missing sequence is reported as an error row, never fetched
  - writes only under a new output folder (default results/and_test_YYYYMMDD/);
    refuses to run if that folder already exists
  - no Firestore, no GCS, no change to results/*_logic_*.json or to the queue

Python 3.8 compatible (Jetson).

Usage (on the Jetson, from the dna-decoder folder):
  python3.8 scripts/run_and_test.py --dry-run
  python3.8 scripts/run_and_test.py
"""

import argparse
import json
import random
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
DECODER_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from run_batch import QUEUE, _fimo_bin, resolve_path  # noqa: E402
from sequence_guard import load_fasta, validate_sequence_against_manifest  # noqa: E402

PARSER = DECODER_DIR / "glmp_logic_parser.py"

# One uniform motif set for every window and every control (pre-registered).
UNIFORM_PWMS = [
    "motifs/crp_cap.meme",
    "motifs/laci_lacO.meme",
    "motifs/trpr_motif.meme",
    "motifs/lexA_sos.meme",
]
FIMO_SCAN_THRESH = "0.01"           # same raw scan threshold as run_batch.run_fimo

SETTINGS = [
    ("spacing", ["--and-definition", "spacing"]),
    ("dual", ["--and-definition", "dual_control"]),
    ("dual_minp", ["--and-definition", "dual_control", "--dual-control-min-p", "1e-4"]),
]

SHUFFLES_PER_WINDOW = 10            # dinucleotide shuffles per real window
SHUFFLE_SEEDS = list(range(1, SHUFFLES_PER_WINDOW + 1))
RANDOM_N = 20
RANDOM_LENGTH = 1000
RANDOM_SEED = 42
ECOLI_BG = {"A": 0.247, "C": 0.252, "G": 0.252, "T": 0.249}   # as build_crp_pwm.py


def write_fasta(path, name, seq):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(">" + name + "\n")
        for i in range(0, len(seq), 60):
            f.write(seq[i:i + 60] + "\n")


def shuffle_bin():
    """MEME's fasta-shuffle-letters, next to the fimo binary in use."""
    fimo = _fimo_bin()
    sibling = Path(fimo).parent / "fasta-shuffle-letters"
    if sibling.exists():
        return str(sibling)
    found = shutil.which("fasta-shuffle-letters")
    if found:
        return found
    raise FileNotFoundError(
        "fasta-shuffle-letters not found next to fimo or on PATH; the "
        "pre-registered control needs it, so the run stops here."
    )


def dinucleotide_shuffle(seq_fasta, seed, out_fasta, name):
    cmd = [shuffle_bin(), "-kmer", "2", "-seed", str(seed), "-copies", "1",
           str(seq_fasta)]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         universal_newlines=True)
    if res.returncode != 0:
        raise RuntimeError("fasta-shuffle-letters failed: " + res.stderr[:300])
    seq = "".join(l.strip() for l in res.stdout.splitlines() if not l.startswith(">"))
    write_fasta(out_fasta, name, seq)
    return seq


def random_sequences():
    rng = random.Random(RANDOM_SEED)
    bases = "ACGT"
    weights = [ECOLI_BG[b] for b in bases]
    return [("random_ecoli_%d" % (i + 1), "".join(rng.choices(bases, weights=weights, k=RANDOM_LENGTH)))
            for i in range(RANDOM_N)]


def scan(seq_fasta, label, fimo_dir):
    # Make the parent folder: FIMO's --oc may not create missing parent folders.
    fimo_dir.mkdir(parents=True, exist_ok=True)
    hits = []
    for pwm in UNIFORM_PWMS:
        pwm_path = DECODER_DIR / pwm
        if not pwm_path.exists():
            raise FileNotFoundError("Uniform PWM missing: %s" % pwm_path)
        oc = fimo_dir / ("%s_%s" % (label, pwm_path.stem))
        cmd = [_fimo_bin(), "--thresh", FIMO_SCAN_THRESH, "--oc", str(oc),
               str(pwm_path), str(seq_fasta)]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True)
        if res.returncode != 0:
            raise RuntimeError("FIMO failed for %s / %s (exit %d); last stderr lines: %s"
                               % (label, pwm, res.returncode, res.stderr[-600:]))
        hits.append(str(oc / "fimo.tsv"))
    return hits


def decode(hits, label, out_dir, manifest_path=None, manifest=None):
    manifest = manifest or {}
    organism = manifest.get("organism", "ecoli_k12")
    results = {}
    for setting, extra in SETTINGS:
        out_json = out_dir / "decodes" / ("%s__%s.json" % (label, setting))
        out_json.parent.mkdir(parents=True, exist_ok=True)
        cmd = [sys.executable, str(PARSER), "--hits"] + hits + [
            "--circuit", label,
            "--organism", organism,
            "--output", str(out_json),
            "--qvalue-threshold", str(manifest.get("qvalue_threshold", 0.05)),
            "--repressor-qvalue-threshold", str(manifest.get("repressor_qvalue_threshold", 1.0)),
            "--max-sites", str(manifest.get("max_sites", 50)),
        ] + extra
        if manifest_path is not None:
            cmd += ["--manifest", str(manifest_path)]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             universal_newlines=True)
        if res.returncode != 0:
            raise RuntimeError("Parser failed (%s, %s): %s" % (label, setting, res.stderr[:300]))
        with open(out_json, encoding="utf-8") as f:
            data = json.load(f)
        dual = [r for r in data.get("relationships", [])
                if r.get("rule_applied") == "dual_control_same_promoter"]
        results[setting] = {
            "dna_topology_class": data.get("dna_topology_class"),
            "has_and_gate": data.get("logic_summary", {}).get("has_and_gate"),
            "dual_control_and_gates": len(dual),
            "dual_control_pairs": [
                {"activator": r["site_a"], "activator_pos": r["site_a_pos"],
                 "repressor": r["site_b"], "repressor_pos": r["site_b_pos"],
                 "distance_bp": r["distance_bp"]}
                for r in dual
            ],
        }
    return results


def main():
    ap = argparse.ArgumentParser(description="2026-12 AND test (see docs/AND_TEST_PREREGISTRATION_2026-12.md)")
    ap.add_argument("--manifests-dir", default=str(QUEUE / "completed"))
    ap.add_argument("--out-dir", default=None,
                    help="New folder for all outputs (default results/and_test_YYYYMMDD)")
    ap.add_argument("--dry-run", action="store_true",
                    help="List what would run; write nothing")
    args = ap.parse_args()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    out_dir = Path(args.out_dir) if args.out_dir else DECODER_DIR / "results" / ("and_test_" + stamp)
    # All completed manifests, as pre-registered (17 on 2026-12-21, including the
    # lambda switch, whose manifest organism is phage_lambda). Each is decoded
    # with its own manifest organism.
    manifests = sorted(Path(args.manifests_dir).glob("*.yaml"))

    print("AND test — %d completed manifests in %s" % (len(manifests), args.manifests_dir))
    print("Uniform PWMs: " + ", ".join(UNIFORM_PWMS))
    print("Settings: " + ", ".join(s for s, _ in SETTINGS))
    print("Controls: %d dinucleotide shuffles per window, %d random %d bp sequences (seed %d)"
          % (SHUFFLES_PER_WINDOW, RANDOM_N, RANDOM_LENGTH, RANDOM_SEED))
    print("Output folder: %s" % out_dir)
    if args.dry_run:
        for m in manifests:
            org = (yaml.safe_load(m.read_text(encoding="utf-8")) or {}).get("organism", "ecoli_k12")
            print("  would decode %s (%s)" % (m.stem, org))
        print("DRY RUN — nothing written.")
        return
    if out_dir.exists():
        sys.exit("Output folder already exists, refusing to overwrite: %s" % out_dir)
    shuffle_bin()                     # fail early if the control tool is missing
    out_dir.mkdir(parents=True)
    fimo_dir = out_dir / "fimo"
    seq_dir = out_dir / "control_sequences"

    windows, shuffled, randoms = [], [], []

    for mpath in manifests:
        manifest = yaml.safe_load(mpath.read_text(encoding="utf-8"))
        cid = manifest["circuit_id"]
        row = {"circuit_id": cid, "glmp_biological_class": manifest.get("glmp_biological_class"),
               "error": None}
        try:
            seq_file = resolve_path(manifest["sequence_file"])
            if not seq_file.exists():
                raise FileNotFoundError("sequence file missing (not fetched): %s" % seq_file)
            validate_sequence_against_manifest(manifest, seq_file)
            row["window_bp"] = len(load_fasta(seq_file)[1])
            row["results"] = decode(scan(seq_file, cid, fimo_dir), cid, out_dir, mpath, manifest)
            for seed in SHUFFLE_SEEDS:
                name = "%s__shuf%02d" % (cid, seed)
                fa = seq_dir / (name + ".fa")
                dinucleotide_shuffle(seq_file, seed, fa, name)
                shuffled.append({"control": name, "source": cid,
                                 "results": decode(scan(fa, name, fimo_dir), name, out_dir,
                                                   manifest=manifest)})
        except Exception as exc:  # recorded, never hidden
            row["error"] = str(exc)
        windows.append(row)
        print("  %-40s %s" % (cid, row["error"] or
              " ".join("%s=%s/%d" % (s, row["results"][s]["dna_topology_class"],
                                     row["results"][s]["dual_control_and_gates"])
                       for s, _ in SETTINGS)))

    for name, seq in random_sequences():
        fa = seq_dir / (name + ".fa")
        write_fasta(fa, name, seq)
        randoms.append({"control": name, "results": decode(scan(fa, name, fimo_dir), name, out_dir,
                                                           manifest={"organism": "ecoli_k12"})})

    def rate(rows, setting):
        n = len(rows)
        k = sum(1 for r in rows if r["results"][setting]["dual_control_and_gates"] > 0
                or (setting == "spacing" and r["results"][setting]["has_and_gate"]))
        return {"with_and": k, "total": n, "rate": (k / n) if n else None}

    summary = {
        "test": "GLMP AND test 2026-12",
        "preregistration": "docs/AND_TEST_PREREGISTRATION_2026-12.md",
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "uniform_pwms": UNIFORM_PWMS,
        "settings": [s for s, _ in SETTINGS],
        "windows": windows,
        "controls": {
            "shuffled": {s: rate(shuffled, s) for s, _ in SETTINGS},
            "random": {s: rate(randoms, s) for s, _ in SETTINGS},
            "shuffled_with_and": [r["control"] for r in shuffled
                                  if r["results"]["dual"]["dual_control_and_gates"] > 0],
            "random_with_and": [r["control"] for r in randoms
                                if r["results"]["dual"]["dual_control_and_gates"] > 0],
        },
    }
    (out_dir / "and_test_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Controls (dual): shuffled %s, random %s" % (
        summary["controls"]["shuffled"]["dual"], summary["controls"]["random"]["dual"]))
    print("Summary: %s" % (out_dir / "and_test_summary.json"))


if __name__ == "__main__":
    main()
