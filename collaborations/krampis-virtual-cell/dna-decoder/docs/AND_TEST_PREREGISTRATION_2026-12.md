# AND test: pre-registration (December 2026)

**Status:** written 2026-12-21, before any run. Nothing in this file may change after the
run starts; a change before the run is added as a dated amendment at the end.

**Decision record:** Gary chose to run this test before drafting the first GLMP decoder
paper (2026-12-21) and chose the dual-control definition (2026-12-21). The result goes into
section 6 of that paper whichever way it comes out.

## 1. Question

Can the decoder report an AND gate from E. coli DNA sequence under one definition of AND
stated in advance, and how often does that definition fire on sequence with no regulatory
meaning?

## 2. Why a new definition is needed

In parser v0.2.5 any pair of sites that includes a repressor is labelled NOT before
spacing is checked (`apply_grammar_rules`, rule 1). AND is only possible between two
non-repressor sites 15 to 50 bp apart. CRP is the only activator PWM, so AND cannot appear
by construction: the zero AND gates reported on 2026-07-08 are partly a property of the
rule, not only of the DNA. The paper will say so.

## 3. Definitions

| Setting | Definition | Role |
|---|---|---|
| `spacing` | Original rule: two identified non-repressor regulators with centres 15 to 50 bp apart | Baseline |
| `dual` | **Dual control.** A confident activator site and a confident repressor site with centres at most 120 bp apart form one AND, read as *activator AND NOT repressor*. The NOT already recorded for the pair is kept | **Primary** |
| `dual_minp` | As `dual`, but both partners must also have FIMO p ≤ 1e-4 | Sensitivity only |

"Confident" means the decoder's existing locked thresholds, unchanged:
CRP_CAP p ≤ 1e-4, LacI_lacO p ≤ 1e-5, TrpR_trpO p ≤ 0.05, LexA_SOS_box p ≤ 0.05
(`custom_pwm_registry.yaml`; TrpR and LexA use the default custom-PWM cutoff).
The sensitivity setting exists because TrpR's and LexA's cutoff is loose, so chance hits
could pair with a real CRP site. It is reported beside the primary result and does not
replace it.

The 120 bp limit is meant as "the same promoter region": roughly from 100 bp upstream of a
start site to 20 bp downstream. It is a stipulation, not a measured value, and is fixed here.

## 4. Inputs and fixed parameters

- **Windows:** the 17 completed E. coli manifests decoded on 2026-07-08 (Jetson
  `queue/completed/`), with their existing sequence files. No re-anchoring is applied.
  Known limits carried into the reading: the trp window does not reach the real TrpR sites
  at trpLp, and 5 of 9 batch circuits are anchored on transcription-factor autoregulatory
  promoters rather than the regulated operon (glmp issue 26).
- **Motifs:** the same four bacterial PWMs on every window and control: `crp_cap.meme`,
  `laci_lacO.meme`, `trpr_motif.meme`, `lexA_sos.meme`. JASPAR off. (On 2026-07-08 most
  windows were scanned with only the PWMs their manifest listed; CRP was scanned on three.)
- **Scan:** FIMO `--thresh 0.01`, as in `run_batch.run_fimo`.
- **Parser settings per window:** q-value, repressor q-value and max-sites taken from each
  manifest, as in `run_batch.run_parser` (defaults 0.05, 1.0, 50).
- **Script:** `scripts/run_and_test.py`. It writes only to a new folder
  `results/and_test_YYYYMMDD/` and refuses to overwrite one.

## 5. Negative controls

- **Shuffled windows:** 10 dinucleotide-preserving shuffles of each window
  (`fasta-shuffle-letters -kmer 2`, seeds 1 to 10), each scanned and decoded on its own.
- **Random sequences:** 20 sequences of 1,000 bp with E. coli base composition, seed 42.
- **Measure:** the share of control sequences with at least one dual-control AND.

## 6. Predictions (written before the run)

These are Claude's predictions from the 2026-07-08 decode files, for Gary to review in this pull request.
They are not a biologist's.

| # | Circuit or set | Prediction under `dual` |
|---|---|---|
| P1 | lac | At least one AND (CRP AND NOT LacI); class II. Near-certain: on 2026-07-08 the CRP hit sits 20.5 bp and 71.5 bp from the two confident LacI hits. P1 alone says little; the information is in P2 to P5 |
| P2 | trp, SOS-LexA, SOS-RecA, DNA damage checkpoint | No AND. Any AND here needs a confident CRP site within 120 bp of a repressor site. trp is not a fair test (window) |
| P3 | flhDC | No AND. None of the three repressor PWMs is a known flhDC regulator, so a hit would be chance |
| P4 | The other 11 circuits (scanned with all four PWMs for the first time) | No AND |
| P5 | Controls | AND on at most 5% of shuffled windows and at most 5% of random sequences |

## 7. How the result will be read

1. **Controls first.** If P5 fails, dual control is not specific enough with this motif set,
   and any AND in a real window, lac's included, is reported as not distinguishable from
   chance co-occurrence.
2. **Each AND in a real window is checked against RegulonDB v14.5.0** (`TF-RISet.tsv`),
   matching sites by sequence identity as in the 2026-08-20 cross-check. An AND counts as
   supported when RegulonDB lists both the activator and the repressor binding at that
   promoter with Confirmed or Strong evidence. Otherwise it counts as unsupported.
3. **Predictions P2 to P4 that fail** are reported as found, with the RegulonDB reading.
4. **If the sensitivity setting differs from the primary,** both are reported and the
   primary stands.
5. **All outcomes are reported,** including a lac AND that turns out unsupported.

## 8. What this test does not show

A dual-control AND is a statement about promoter architecture read from sequence. It does
not show expression, inducer or cAMP state, DNA looping, or cooperative binding. Every
biological reading of the result still needs review by a qualified biologist before the
paper treats it as more than provisional.

## Amendments

**2026-12-21, after a failed first run and before any result.** The first run on the
Jetson (12:43 to 12:44 ET) produced no decodes: every FIMO call failed, and the script
stopped at the first random control. No summary was written and no AND was seen. Two
faults in `scripts/run_and_test.py`, not in the definitions, are fixed:

1. The script gave FIMO an output folder (`--oc`) inside a `fimo/` folder it never made.
   A stand-in FIMO that makes only one folder level reproduces the Jetson's failure
   pattern exactly (every window fails, then a hard stop at `random_ecoli_1`). The real
   FIMO's message was cut off in the log, so this is the likely cause, not a confirmed
   one. The script now makes the folder first, and an error now shows the end of FIMO's
   own message.
2. The script kept only manifests whose organism is `ecoli_k12`, so it found 16, not the
   17 named in section 4. `ecoli_lambda_switch` (organism `phage_lambda`) was left out.
   All completed manifests now run, each with its own manifest organism. Section 4's
   "17 completed E. coli manifests" means these 17, one of which is the lambda switch.

The partial folder `results/and_test_20261221/` (control sequences only) is left in place
as the record of that attempt; the second run writes to a new folder. Definitions,
parameters, controls and predictions are unchanged.
