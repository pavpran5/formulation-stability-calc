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
  ethoxylated surfactants specifically. Still open.
- FIXED: the same pattern also incorrectly excluded the tail carbon adjacent
  to a plain alcohol -OH, treating it like an ether oxygen. Confirmed on
  cetyl alcohol: molW-lipoW gave 31.03 before the fix (wrong — one extra
  CH2 counted as hydrophilic), 17.007 after (correct — matches the real OH
  group weight). Fix: tightened to require the oxygen be bonded to two
  carbons specifically (true ether), not just any degree-2 oxygen:
  `[CH2,CH3;!$([CH2,CH3][OX2;$([OX2]([#6])[#6])])]`. Verified no regression
  on true ethers (CCOCC still gives 30.0).
- OPEN QUESTION from the fix above, not yet checked: a sulfate ester's
  connecting oxygen (e.g. SLS's -O-S(=O)(=O)[O-]) is bonded to one carbon
  and one sulfur, not two carbons — so it no longer counts as "ether" under
  the tightened pattern. The tail carbon next to it, previously excluded,
  is now included in tail count. Need to re-verify SLS's griffin/davies
  numbers and the existing pytest test (which asserted 40.48) against this
  new behavior — and decide if including that carbon is actually correct
  (arguably yes, it's genuinely tail) or needs its own carve-out.
- Also worth checking: `davies_test_groups.json`'s `ch2_ch3_tail` entry has
  its own separate copy of this SMARTS string, not automatically synced
  with descriptors.py. If only descriptors.py was updated, the two tail
  patterns are now out of sync and Griffin/Davies could disagree on tail
  boundaries for the same molecule.

## Davies (in progress)
- Starting with only 6 well-corroborated groups (sulfate, free carboxylic
  acid, sodium carboxylate, free hydroxyl, ether, CH2/CH3 tail). Real Davies
  method covers more groups (esters, PEG repeat unit, amines, aromatics,
  fluorinated groups, etc.) — table needs expanding over time. Friend may be
  providing better group data.
- Tertiary amine (+9.4) and potassium carboxylate (+21.1) values found during
  sourcing were less independently corroborated than the other 6 — treat with
  extra caution if/when added.
- FIXED (previously confirmed via testing on lauric acid, CCCCCCCCCCCC(=O)O):
  `[OX2H]` (free hydroxyl) was double-matching the -OH already caught by the
  carboxylic acid pattern, giving 5.78 instead of the correct ~3.88. Updated
  to `[OX2H;!$([OX2H][CX3]=[OX1])]`, which excludes carbonyl-adjacent
  oxygens. Verified: lauric acid now gives 3.875; SLS unchanged at 40.475
  (no free hydroxyl, no regression); ethanol still correctly gets +1.9
  (genuine free hydroxyl, fix doesn't overcorrect).
- Ether pattern can similarly overlap with ester linkages.

## Multi-component ingredients & blends
- FIXED: `inci_split()` now handles two kinds of splitting. INCI strings with
  " (and) " separators (e.g. Natrineo CR8's "Cetearyl/Cetearyl
  Polypropanediol-8 Phosphate (and) Cetearyl Alcohol") are split into
  components, each resolved separately. SMILES strings with "." separators
  (PubChem's notation for disconnected molecules) are split further, so each
  fragment gets its own structure_summary. Before this, Cetearyl Alcohol
  resolved to `CCCCCCCCCCCCCCCCCCO.CCCCCCCCCCCCCCCCO` and was summed as one
  512.9 g/mol molecule with two hydroxyls — now correctly reported as
  stearyl alcohol (270.5) and cetyl alcohol (242.4), one -OH each.
- OPEN: output labeling. Multi-fragment results appear as flat entries in the
  returned list with nothing tying them back to the original ingredient name
  they came from. With 2+ components each splitting into fragments, it will
  be unclear which summary belongs to which input ingredient.
- OPEN: blend ratios / weighted averaging. A blend like Cetearyl Alcohol is
  ONE ingredient to a formulator, so they need ONE blended HLB — but that
  requires the mixing ratio (commercial cetearyl alcohol is roughly 70:30
  stearyl:cetyl). PubChem's SMILES says which molecules are present, never in
  what proportion, and ratios vary by manufacturer for the same INCI name.
  The math is trivial (weighted average by %, as described in the original
  project notes); the blocker is purely data sourcing.
  Plan: let the user supply ratios at input time. Later, if/when Croda
  provides internal data, store ratios in a separate SQLite table alongside
  their other internal specs. NOT building a curated ratio table by hand.
- OPEN: proprietary components will never resolve via PubChem (e.g. the
  Cetearyl/Cetearyl Polypropanediol-8 Phosphate half of Natrineo CR8).
  Currently returns a `{"name": ..., "status": "not found"}` placeholder,
  which works. Worth adding a manual-entry path so a user can supply a SMILES
  for these directly — the `source` column in compounds.db already supports
  tagging these as "manual" vs "pubchem".
- OPEN: the splitter only recognizes the exact separator " (and) ". Real INCI
  strings may use variations (different spacing, "AND" capitalized, etc.)
  that would silently fail to split.

## INCI-to-SMILES cache (inci_lookup.py / compounds.db)
- Cache is currently nearly empty — only contains names looked up manually so
  far. The bulk pre-population step (loading ~15,000-30,000 real INCI names
  from CosIng, the EU's free official database, via throttled PubChem calls
  at <5 req/sec) is scoped but NOT built. Until then, effectively every
  lookup hits PubChem live.
- Failed lookups are not cached. A name PubChem can't resolve will be
  re-queried every single time it's requested, forever. Planned fix: store a
  sentinel value (e.g. "NOT_FOUND") in the smiles column so repeat misses are
  served from cache, requiring a three-way check (never-checked vs.
  confirmed-missing vs. real hit) in `inci_to_smiles()`.
- No pytest coverage for inci_lookup.py at all — the newest and most complex
  module (SQLite + network calls) is the only untested piece. Needs a design
  decision first: should tests hit live PubChem (slow, fragile, network-
  dependent) or only test the SQLite half in isolation?
- No rate-limit error handling. PubChem allows ~5 requests/second; exceeding
  it returns HTTP 429 and that individual request would fail. Not a crash
  risk for the app as a whole, but a batch job without throttling would hit
  this immediately.

## Code structure
- `pipeline()` and `structure_summary()` each contain their own separate copy
  of the same classify-then-route-to-griffin-or-davies logic. Not broken, but
  duplicated — a change to that routing (e.g. adding pH awareness) would need
  to be made in two files, and it'd be easy to update one and forget the
  other. Planned fix: extract it into a shared function in hlb.py that both
  call.
- `smiles_input()` is a poor name for what is really a classifier function.
  Renaming it means updating call sites in pipeline.py, main.py,
  structure_summary.py, and test_classifier.py. Deferred as batch cleanup.

## Reference data (oil_hlb.json, surfactant_hlb.json)
- UPDATE: told the underlying data from this source was poorly compiled.
  Plan changed accordingly — compute-from-structure (griffin_hlb/davies_hlb)
  is now the primary path; these JSONs are a fallback and validation check
  only, not the main lookup. Not being worked on right now.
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