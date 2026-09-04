# Known Limitations & Future Work

Running list of simplifications, gaps, and unresolved questions in the v1 build.
Not urgent — documented here so they aren't forgotten, and revisited post-MVP.

## Scoring formula
- `F_CPP`, `F_elasticity`, `F_Hansen` (or `exp(-kR_a)`), `F_φ`, `F_DLVO`, `F_process`
  are all stubbed at `1.0`. Need to investigate: how much each actually matters,
  where real input data would come from, and how a user would provide it.
- `α = 0.0604`, `β = 2.098` were least-squares fit to the board's discrete
  HLB-gap→score table, not from external literature. Needs recalibration
  against real formulation data eventually.

## Classifier (classifier.py)
- Routes purely on formal charge (`[!+0]`). Molecules stored in a neutral/
  protonated form (e.g. a fatty acid soap as -COOH instead of -COO⁻) will be
  misclassified as non-ionic even though they behave ionically in solution.
  CONFIRMED via testing: lauric acid as `CCCCCCCCCCCC(=O)O` (neutral) routes
  to griffin; the identical molecule written as `CCCCCCCCCCCC(=O)[O-]`
  (deprotonated) correctly routes to davies. Same real molecule, different
  result, purely from how the SMILES is written.
- Deeper issue underneath the above: which form is "correct" for a given
  molecule actually depends on formulation pH relative to the molecule's
  pKa (e.g. lauric acid, pKa ~4.9, is meaningfully ionized at typical
  cosmetic pH). Static formal-charge checking on a single input string can
  never capture this — a real fix would need pH as an input, not just SMILES.

## Griffin (hlb.py / descriptors.py)
- `lipoW()` uses `[CH2,CH3;!$([CH2,CH3][OX2])]` to exclude PEG/ether-adjacent
  carbons from the lipophilic tail mass. This correctly excludes true PEG
  backbone carbons, but also excludes the *last* tail carbon directly bonded
  to the connecting ether oxygen (e.g. in a lauryl-PEG structure) — that
  carbon is arguably still "tail," not PEG, but the current pattern can't
  distinguish the two. Small (~1 atom) undercount of hydrophilic mass in
  ethoxylated surfactants specifically.

## Davies (in progress)
- Starting with only 6 well-corroborated groups (sulfate, free carboxylic
  acid, sodium carboxylate, free hydroxyl, ether, CH2/CH3 tail). Real Davies
  method covers more groups (esters, PEG repeat unit, amines, aromatics,
  fluorinated groups, etc.) — table needs expanding over time.
- Tertiary amine (+9.4) and potassium carboxylate (+21.1) values found during
  sourcing were less independently corroborated than the other 6 — treat with
  extra caution if/when added.
- CONFIRMED via testing (lauric acid, CCCCCCCCCCCC(=O)O): `[OX2H]` (free
  hydroxyl) double-matches the -OH already caught by the carboxylic acid
  pattern. Got 5.78 instead of the expected ~3.88 — the extra +1.9 is the
  spurious hydroxyl match. Fix: tighten hydroxyl pattern to exclude
  carbonyl-adjacent oxygens, e.g. `[OX2H;!$([OX2H][CX3]=[OX1])]`.
  Affects any molecule with a free carboxylic acid group.
- Ether pattern can similarly overlap with ester linkages.

## Reference data (oil_hlb.json, surfactant_hlb.json)
- Sourced from hlbcalc.com/materials (a compiled secondary source), not
  verified against a physical/primary ICI Atlas booklet directly.
- Naming is inconsistent with real INCI convention: many botanical oils have
  Latin/common name order reversed (e.g. "Argan (Argania Spinosa) Kernel Oil"
  vs. correct INCI "Argania Spinosa (Argan) Kernel Oil"). A few names are
  plain common names with no INCI relationship at all (e.g. "Beeswax" should
  be "Cera Alba"). A handful of non-cosmetic solvents (kerosene, benzene,
  toluene, etc.) are included and should probably be filtered out or flagged.
- These files are not yet reliable as a direct INCI-keyed lookup — reconciling
  names against the real INCI dictionary is still an open task.

## pH / pKa awareness (not started)
- RDKit has no built-in pKa calculation — unlike molecular weight or
  substructure matching, pKa isn't derivable from structure alone; it
  requires either real experimental data, a quantum-chemistry calculation
  (e.g. MOPAC), or a dedicated ML model (e.g. MolGpKa), none of which are
  part of RDKit itself.
- Classifier currently has no concept of pH at all — it only looks at the
  static formal charge in the input SMILES (see classifier.py limitation
  above). A more realistic classifier would take formulation pH as a second
  input, compare it to the molecule's pKa, and route to davies/griffin
  based on the ionization state at that pH — not the as-written SMILES.
- Practical path forward, consistent with how other unknown structural
  properties were handled (required-HLB, Davies group values): a small
  static reference table of pKa values for common ionizable groups
  (carboxylic acids ~4-5, sulfate esters ~strongly acidic/always ionized,
  amines ~9-10), rather than computing pKa live. Bigger scope than a single
  SMARTS fix — treat as its own future module, not a quick patch.

## Required-HLB-of-oil (tier 3)
- Croda internal data integration is blocked until post-MVP data access is
  granted. Plan: offline batch job, not a live per-request lookup.