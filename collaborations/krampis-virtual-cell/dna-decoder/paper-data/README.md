# Data for the DNA decoder paper

Files behind *Toward a Decoder for DNA Regulatory Logic: First Results and Limitations* (Zenodo, concept DOI 10.5281/zenodo.25505848), copied unchanged from the decoder computer (an NVIDIA Jetson) on December 24, 2026. Each file's SHA-256 was checked against the original.

- `manifests/`: the 17 circuit manifests used for the July 8, 2026 decodes and the December 21, 2026 AND test. Each gives the window's accession, coordinates, strand, transcription start, matrices and thresholds.
- `sequences/`: the 17 promoter windows those manifests name, one FASTA file each. Sixteen are from E. coli K-12 (NC_000913.3 or U00096.3); `ecoli_lambda_switch.fa` is phage lambda DNA (J02459.1). Each manifest's `sequence_sha256` is the SHA-256 of its window's sequence letters in upper case, without the FASTA header or line breaks (`scripts/sequence_guard.py`), so it differs from the file's own hash.
- `and_test_20261221_run2/and_test_summary.json`: the summary of the pre-registered AND test (see `docs/AND_TEST_PREREGISTRATION_2026-12.md` and `docs/AND_TEST_RESULT_2026-12.md`). The run's per-window FIMO output and shuffled controls, about 384 MB, are not included.

Known issue: `ecoli_dna_damage_checkpoint` and `ecoli_sos_lexa` currently use the same window (NC_000913.3:4256087-4257287), so their results count once.

The working copies the decoder reads stay in `queue/completed/` and `sequences/`, which this repository ignores on purpose.

Window coordinates, transcription starts and evidence labels in these manifests and FASTA headers come from RegulonDB 14.5; see `../REGULONDB_NOTICE.md`.
