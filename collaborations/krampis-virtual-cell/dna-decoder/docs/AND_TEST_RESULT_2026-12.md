# AND test: result (December 2026)

Read against `docs/AND_TEST_PREREGISTRATION_2026-12.md` (PR 43, amended in PR 44).
Written by Claude Code on 2026-12-21 for Gary's review. Not reviewed by a biologist.

## Short answer

Under the pre-registered reading rules, **the test does not show that dual control reads AND
from sequence with the current four-PWM motif set.** The shuffled-window control failed for
the primary setting (12.9% against a limit of 5%), so by rule 1 every AND it found, lac's
included, is reported as not distinguishable from chance co-occurrence.

The stricter sensitivity setting (`dual_minp`, both partners p ≤ 1e-4) passed its controls
(1.8% shuffled, 0% random) and kept AND in exactly one window, lac, where RegulonDB supports
both partners. By rule 4 the primary result stands; the `dual_minp` result is reported as a
finding that suggests a next, separately pre-registered test, not as a confirmation.

## The run

- Jetson, `scripts/run_and_test.py` at `04d34e7` (PR 44 merged), 12 tests passing.
- Output: `results/and_test_20261221_run2/and_test_summary.json` on the Jetson, run at
  2026-12-21T18:00:12Z, about 6 min 40 s. (`results/` is ignored by git, so the summary file
  itself is not in this repository.)
- 17 windows, 4 PWMs on every window (`crp_cap`, `laci_lacO`, `trpr_motif`, `lexA_sos`),
  FIMO `--thresh 0.01`, 170 dinucleotide-shuffled controls, 20 random sequences.
- The first attempt the same day (`results/and_test_20261221/`) produced no decodes because
  FIMO could not create a nested output folder. Cursor confirmed that cause with a probe
  before the second run (nested `--oc`: exit 1, "Couldn't create output directory";
  parent present: exit 0). Recorded in the pre-registration's Amendments.

## Results by window

| Window | `spacing` | `dual` | `dual_minp` |
|---|---|---|---|
| lac | I/II, 0 AND | II, 9 pairs | **II, 3 pairs** |
| ara | I/II, 0 | II, 17 pairs | I/II, 0 |
| flhDC | I/II, 0 | II, 15 pairs | I/II, 0 |
| anaerobic respiration | I/II, 0 | II, 10 pairs | I/II, 0 |
| other 13 (incl. trp, SOS-LexA, SOS-RecA, DNA damage checkpoint, lambda switch) | I/II, 0 | I/II, 0 | I/II, 0 |

Pair counts overstate distinct sites: a site that FIMO reports on both strands is paired
twice (for example LacI at 367143–367163 in lac).

## Controls

| Setting | Shuffled windows with AND | Random sequences with AND |
|---|---|---|
| `spacing` | 0 of 170 (0%) | 0 of 20 |
| `dual` | **22 of 170 (12.9%)** | 0 of 20 |
| `dual_minp` | 3 of 170 (1.8%) | 0 of 20 |

The shuffled AND hits under `dual` come from 15 of the 17 windows' shuffles, so they are not
one odd window. Random sequences with genome-wide base composition gave none, while
shuffles that keep each promoter window's own AT-rich composition gave many. That points to
the AT-rich TrpR and LexA motifs matching chance sequence in AT-rich promoter DNA. Their
registered thresholds are the parser's 0.05 default, but FIMO is run with `--thresh 0.01`,
so in practice they are kept at p ≤ 0.01: still a hundred times looser than CRP's 1e-4.

## Predictions

| # | Prediction under `dual` | Outcome |
|---|---|---|
| P1 | lac: at least one AND, class II | Holds as a call (9 pairs). By rule 1, not distinguishable from chance under `dual` |
| P2 | trp, SOS-LexA, SOS-RecA, DNA damage checkpoint: no AND | Holds (trp is not a fair test; see pre-registration §4) |
| P3 | flhDC: no AND | **Fails** (15 pairs) |
| P4 | the other 11: no AND | **Fails** for ara (17 pairs) and anaerobic respiration (10 pairs); holds for 9 |
| P5 | controls ≤ 5% | **Fails** for shuffled windows (12.9%); holds for random (0%) |

## RegulonDB check (v14.5, `TF-RISet.tsv`)

Sites were matched by sequence identity as the pre-registration requires, using the
`matched_seq` of the same CRP and LacI hits in the 2026-07-08 decode files. The decoder's
windows do not all use RegulonDB's genome coordinates (the 2026-08-20 cross-check recorded
offsets of 636 to 820 bp for lac; flhDC's CRP site is 657 bp off; ara's window matches
exactly), so coordinates alone would mislead.

| Window | Activator hit | Repressor partners in the run | RegulonDB | Reading |
|---|---|---|---|---|
| lac | CRP 367071–367092 = RegulonDB CRP activator at lacZp1 (Confirmed) | LacI 367051–367071 = LacI at lacZp1 (Strong); LacI 367143–367163 = LacI at lacZp1 (Confirmed); also chance TrpR and LexA hits under `dual` | CRP activator and LacI repressor both at lacZp1 | **Supported** (the `dual_minp` pairs) |
| ara | CRP 70158–70179 = RegulonDB CRP activator at araBp (Confirmed) | TrpR and LexA only | Repressors at araBp: AraC only | **Unsupported**: real CRP site, chance partners. The real partner, AraC, has no PWM in this set |
| flhDC | CRP 1979113–1979134 = RegulonDB CRP activator at flhDp (Strong); CRP 1978201–1978222 matches no RegulonDB CRP site | TrpR and LexA only | Repressors at flhDp include RcsAB, LrhA, HdfR, FliZ, MatA, YjjQ; not TrpR or LexA | **Unsupported**: one real CRP site, chance partners |
| anaerobic respiration | CRP 1400196–1400217; no RegulonDB CRP site within 2 kb of that coordinate | TrpR and LexA only | No CRP site nearby | **Unsupported**. Not matched by sequence: CRP was not scanned on this window in July, so its `matched_seq` is not in a committed file |

## What this means

1. **The July result is reproduced.** Under the original spacing rule no window has an AND,
   in real DNA or in controls.
2. **Dual control as defined is not specific with this motif set.** The failure comes from
   the repressor side: the CRP hits in ara and flhDC are real CRP sites, but their partners
   are chance TrpR and LexA hits.
3. **With strict thresholds on both partners, dual control finds the one AND the motif set
   can support.** Only LacI and CRP have strict, locked thresholds, so `dual_minp` can in
   practice only pair CRP with LacI, and lac is the only window with both. That makes the lac
   call partly circular: the LacI PWM was built from lac's own three operators, although lac's
   CRP site was held out of the CRP PWM's training.
4. **The limit is motif coverage.** ara's real repressor partner is AraC and flhDC's are
   RcsAB, LrhA and others; none has a PWM here. Reading AND beyond lac needs repressor PWMs
   with locked, strict thresholds (glmp issue 27 proposes an AraC PWM), and a new
   pre-registration before any rerun.

## What this does not show

As in the pre-registration §8: a dual-control AND describes promoter architecture read from
sequence. It does not show expression, inducer or cAMP state, DNA looping or cooperative
binding. Every biological reading here needs review by a qualified biologist before the paper
treats it as more than provisional.
