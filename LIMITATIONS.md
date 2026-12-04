# Known Limitations & Future Work

Running list of simplifications, gaps, and unresolved questions.
Not urgent — documented here so they aren't forgotten, and revisited post-MVP.

**Current scope:** one endpoint, `POST /summary`. It takes a JSON list of 1 to 20 ingredients, each an INCI name or a CAS number with an optional blend weight, and returns a structure summary for every structure, a result per ingredient, one blended HLB, and lists of what blocked the blend. A React page in `frontend/` calls it. The oil-compatibility score is parked in `backend/v2/`.

## Output scope
- OPEN: an HLB is computed for any ingredient that resolves to a structure, whether or not it is an emulsifier. Aspirin gets an "HLB Score", but the number only means something for surfactants and emulsifiers. Plan: add a short caveat or label to the output. A real check against a list of known emulsifiers would need data work.
- MINOR: "not found" entries use the key `name`, while summaries use `source_ingredient`. Align them eventually so a consumer only checks one key. The page works around it with `item.source_ingredient ?? item.name`.
- MINOR: summary values are rounded for display (HLB to 1 decimal), and the blend uses those rounded HLBs. The effect is at most 0.05 per ingredient.

## Classifier (classifier.py)
- Routes purely on formal charge (`[!+0]`). Molecules stored in a neutral/
  protonated form (e.g. a fatty acid soap as -COOH instead of -COO⁻) are
  classified as non-ionic even though they behave ionically in solution.
  CONFIRMED via testing: lauric acid as `CCCCCCCCCCCC(=O)O` (neutral) routes
  to griffin; the identical molecule written as `CCCCCCCCCCCC(=O)[O-]`
  (deprotonated) correctly routes to davies.
- Deeper issue underneath: which form is "correct" depends on formulation pH
  relative to the molecule's pKa (lauric acid, pKa ~4.9, is meaningfully
  ionized at typical cosmetic pH). Static formal-charge checking on one input
  string can never capture this — see "pH / pKa awareness" below.

## Griffin (hlb.py / descriptors.py)
- PARTLY RESOLVED: neutral fatty-alcohol ethoxylates (R of 8+ carbons) now use
  Griffin's E/5 rule instead of `lipoW()`, so the undercount below no longer
  affects them. It still applies to every other molecule.
- OPEN: `lipoW()` uses `[CH2,CH3;!$([CH2,CH3][OX2;$([OX2]([#6])[#6])])]`, which
  excludes carbons bonded to a true ether oxygen (an oxygen bonded to two
  carbons) from the lipophilic tail mass. That correctly excludes PEG backbone
  carbons, but it also excludes the *last* tail carbon bonded to the
  connecting ether oxygen (e.g. in a lauryl-PEG structure), which is
  arguably still tail. Small (~1 atom) undercount of tail mass in ethoxylated
  surfactants. Telling a PEG repeat unit apart from the tail's last carbon
  needs a different approach (match a whole repeat unit and exclude only
  those atoms), not another tweak to this pattern.
- FIXED: the pattern used to exclude the tail carbon next to a plain alcohol
  -OH, treating it like an ether. On cetyl alcohol, molW-lipoW gave 31.03
  (wrong) before the fix and 17.007 after (matches the real OH group weight).
  True ethers are still handled (CCOCC still gives 30.0).
- FIXED: the tail pattern now matches in both places. `ch2_ch3_tail` in
  `davies_test_groups.json` used an older, simpler pattern, so Griffin and
  Davies disagreed on what counts as tail. Intended side effect: the carbon
  next to a sulfate ester's connecting oxygen (bonded to one carbon and one
  sulfur) now counts as tail. SLS's Davies HLB moved from 40.475 to 40.0, the
  two tests asserting SLS values were updated to 40.0, and the cetearyl
  alcohol + SLS 70/30 blend moved from 12.8 to 12.6. The pattern still lives
  in two places (the JSON and `descriptors.py`), so change both together.

## Davies (hlb.py / davies_test_groups.json)
- Starter table of 6 groups (sulfate, carboxylic acid, sodium carboxylate,
  free hydroxyl, ether, CH2/CH3 tail). The real method covers many more
  (esters, PEG repeat unit, amines, aromatics, fluorinated groups, etc.). The
  file is still named `davies_test_groups.json` from when it was a starter
  table. A friend may provide better group data.
- Tertiary amine (+9.4) and potassium carboxylate (+21.1) were less
  independently corroborated than the other values found during sourcing.
  Treat them with extra caution if they are added.
- FIXED: the free hydroxyl pattern double-matched the -OH already caught by
  the carboxylic acid pattern (lauric acid gave 5.78 instead of 3.875).
  Pattern is now `[OX2H;!$([OX2H][CX3]=[OX1])]`.
- PARTLY RESOLVED: neutral polyol and PEG esters of fatty acids (acid of 8+
  carbons) now use Griffin's ester rule, HLB = 20 * (1 - fatty acid MW / MW),
  and their ester oxygen is no longer listed as "ether". The alcohol side
  (everything reached from the ester oxygen without crossing any ester
  carbonyl) must be only C/H/O, have no hydrocarbon run of 8+ carbons, and
  carry a free -OH or an O-CH2-CH2-O unit. Wax esters, oils (triglycerides),
  ceramides and amino-acid esters keep the old method. Known gaps: phenolic
  alcohol sides (quercetin, gallates) qualify, and hydroxy-acid or diacid
  ester chains count as hydrophilic. Still open for the Davies path and for
  other esters (aspirin below is unchanged).
- OPEN: the ethoxylate rule counts only the oxyethylene units and ignores any
  other polar group in the same molecule. These rules live in `griffin_hlb`,
  so the parked v2 scores change for these surfactants too.
- OPEN, confirmed: the ether pattern also matches ester oxygens. Aspirin (an
  ester plus a carboxylic acid) lists "ether" and no ester, and the ester
  oxygen is scored with the ether value. Candidate fix: exclude carbonyl-
  attached oxygens from the ether pattern
  (`[OX2;!$([OX2][CX3]=[OX1])]([#6])[#6]`), but that removes the ester's
  contribution until an ester entry with a sourced group number exists.
  Tabled until the group table is expanded.

## Multi-component ingredients & blends (inci_lookup.py)
- FIXED: `summarize_ingredient()` splits each resolved SMILES on "." so
  every molecule gets its own summary. Cetearyl
  Alcohol used to be summed as one 512.9 g/mol molecule with two hydroxyls;
  it now shows stearyl alcohol (270.5) and cetyl alcohol (242.4), one -OH each.
- FIXED: single-atom pieces ([Na+], etc.) are dropped before summarizing.
  Without that, SLS got a bogus extra entry (weight 23, HLB 7) that would
  also have dragged any blend toward 7. Side effect: the counterion's mass
  is left out, so molecular weights for salts are for the organic ion only
  (SLS shows 265.4, not 288.4).
- FIXED: every summary carries `source_ingredient`, so results stay tied to
  the INCI name they came from.
- FIXED: blend ratios. Each ingredient carries its own `blend`, treated as a
  relative weight (they don't need to sum to 100). Inside one ingredient,
  its molecules are collapsed to one HLB and one effective molecular weight
  (total mass / total moles). Ingredients are then blended by mole fraction.
  Mole fraction was chosen over the more commonly cited weight-fraction
  average because molecular weights were already available. The weight-
  fraction version is a one-line swap if preferred.
- OPEN: equal split inside one named ingredient. When a name resolves to
  several molecules (cetearyl alcohol = stearyl + cetyl), PubChem doesn't say
  in what proportion, and ratios vary by manufacturer. The code assumes equal
  shares. The same CAS number (67762-27-0) appears on both 50/50 and 30/70
  products, so the collapsed HLB is an approximation. A user-supplied inner
  ratio would fix it. NOT building a curated ratio table by hand.
- OPEN: if any ingredient is unresolved, `blended_hlb` is `None` and
  `missing` lists it; with two or more ingredients, one with no blend makes it
  `None` and `missing_blend` lists it. This is deliberate, so a number is never
  built from only part of a product. The other summaries are still returned.
  For Natrineo CR8, the phosphate ester (its main component) has no public
  structure, so no blended HLB is possible until someone supplies a verified
  structure.
- OPEN: manual entry for unresolved ingredients is not built. It needs to
  save a SMILES with source "manual", and it must overwrite an existing
  NOT_FOUND row (`name_key` is the primary key and saves use INSERT OR
  IGNORE, so a plain save is silently skipped).
- RESOLVED: ratio names no longer have to match label names. Each ingredient
  carries its own blend, so there is nothing to match.
- RESOLVED: there is no splitter any more. An INCI value containing "(and)"
  (any case or spacing) is rejected with a 422 asking for one ingredient per
  component.
- RESOLVED: CAS entries now resolve. `cas_to_smiles` checks the `cas` column
  (non-NA rows that agree on one SMILES), then `lookup_misses`, then PubChem,
  accepting a PubChem answer only if the CAS is in its synonym list. Needs
  `migrate_cas.py --apply` first; on an unmigrated database CAS lookups fail.

## INCI-to-SMILES cache (inci_lookup.py / compounds.db)
- Populated in batches from the CosIng ingredient list by `populate_cache.py`,
  throttled to about 4 requests per second, skipping names already cached.
  Per the 2026-12-01 migration report, `compounds` has 30,294 rows (6,250
  pubchem, 24,044 NA, so ~21% resolved). The CosIng CSV has 30,609 rows (read-
  only diagnostic, 2026-11-25), not ~100k (the reference numbers start at
  100000), so the cache is about 99% complete.
- The low resolution rate is expected (a similar published effort got ~25%).
  Botanical extracts, polymers, and blends have no single structure, so
  retrying doesn't help.
- The cache and the CosIng CSV (`backend/local_cache.csv`) are gitignored. A
  fresh clone starts with an empty cache, and first lookups hit PubChem live.
- FIXED: failed lookups are cached, with a three-way check (never tried /
  confirmed missing / real hit) in `inci_to_smiles()`. CosIng names that fail
  are stored in `compounds` as "NOT_FOUND"; typed names that fail go to
  `lookup_misses`. Names are matched by `normalize_name`, so case and spacing
  no longer matter.
- OPEN: any PubChem error (busy server, network down) is treated as "not
  found" for that request. It isn't cached, so it's retried next time, but
  the user sees "not found" for an ingredient that was merely unreachable.
  There is no retry or backoff. The batch job just moves on.
- OPEN: NOT_FOUND entries (and `lookup_misses` rows) are permanent until removed by hand. Saves use INSERT OR IGNORE, so nothing overwrites them.
- FIXED: the blend code is tested in `tests/test_inci_lookup.py` (16 tests;
  120 in the whole suite). Those tests swap the name-to-structure lookup for a
  small fake table. The cache and PubChem code (`cache_lookup`,
  `save_to_cache`, `pubchem_lookup`, the NOT_FOUND and `lookup_misses` logic)
  is tested in `tests/test_cache.py` against a temporary database and a fake
  PubChem, so no test touches `backend/compounds.db` or the network.
- RESOLVED: ratio-name matching (`.lower()` vs `normalize_name`) is gone;
  blends are attached to each ingredient.
- RESOLVED: the exact " (and) " split is gone; "(and)" in an INCI value is
  rejected instead.
- OPEN: `lookup_misses` has no size cap and is never cleaned up.
- OPEN: `compounds_old` (the pre-migration table) should be dropped once the
  migration has been in use for a while.
- OPEN: `cid` and `inchikey` are NULL on every row that existed before
  `migrate_cas.py`; only rows added by a CAS lookup (source `pubchem_cas`)
  have them. Backfilling them needs PubChem calls and is out of scope.
- OPEN: an INCI name and the CAS number of the same substance still create two
  rows (for example `ethanol` and `cas:64-17-5`). Deduplicating by `inchikey`
  is future work.
- OPEN: CAS values come from two places. A row with `cas` set and a source
  other than `pubchem_cas` got its CAS from the CosIng CSV (via
  `migrate_cas.py`); a `pubchem_cas` row got it from PubChem. So the origin can
  be derived from the existing columns. CAS registry data may carry licensing
  limits if shown in a UI, so keep the `source` tag on every row.
- OPEN: a CAS lookup makes two PubChem requests (search, then synonyms) and the
  request path has no throttle; only `populate_cache.py` sleeps between calls.

## Code structure
- The classify-then-pick-Griffin-or-Davies routing now lives in
  `structure_summary.py` (active) and `v2/pipeline.py` (parked). Consolidate
  when v2 comes back.
- `smiles_input()` is a poor name for a classifier. Renaming it to
  `classify` touches `structure_summary.py`, `tests/test_classifier.py`, and
  `v2/pipeline.py`. Deferred.
- File paths such as `backend/compounds.db` and `backend/davies_test_groups.json`
  are relative to the project root, so the server, tests, and scripts must
  be run from there.

## Frontend (frontend/)
- The page needs both servers running: the backend on port 8000 and
  `npm run dev` on port 5173. The API address (`http://127.0.0.1:8000`) is
  hardcoded in `App.jsx`.
- The backend's CORS setting allows only `http://localhost:5173` and GET. The
  page must be opened at `localhost`, not `127.0.0.1`. If Vite moves to
  another port because 5173 is taken, the requests are blocked, and the page
  shows the same "couldn't reach the calculator" message it shows when the
  backend is down. Any deployed address needs adding to that list.
- The ratios text is parsed in two places. The backend regex does the real
  work. `parseRatios` in `App.jsx` only drives the "70% of the blend" labels.
  If the two patterns drift apart, the labels could disagree with the
  calculation.
- The page loads Hanken Grotesk from Google Fonts. Offline it falls back to
  the system font. Results are shown to 1 decimal.
- No frontend tests, no retry on a failed request, and only dev servers. There
  is no production build or hosting.
- PARKED: `frontend/src/MoleculeScene.jsx` renders cholesterol in 3D (28 atoms,
  31 bonds, from RDKit coordinates in `frontend/src/data/cholesterol.json`,
  generated once, so static). The page doesn't use it. Rotation, element
  colors, and the zoom transitions between screens aren't built.

## v2 (parked): oil compatibility score (backend/v2/)
- `score.py`, `pipeline.py`, `oil_hlb.json`, and `surfactant_hlb.json` live in
  `backend/v2/`. The `/score` and `/hlb` endpoints were removed. Tests
  `test_hlb.py` (hlb_gap) and `test_pipeline.py` still run against v2.
- This is the surfactant-vs-oil compatibility score. It stays parked until
  formulation-level work begins.
- Scoring formula: `F_CPP`, `F_elasticity`, `F_Hansen` (or `exp(-kR_a)`),
  `F_φ`, `F_DLVO`, and `F_process` are all stubbed at `1.0`. For each, we
  need to find out how much it matters, where real input data would come
  from, and how a user would provide it.
- `α = 0.0604` and `β = 2.098` were least-squares fit to the board's discrete
  HLB-gap→score table, not taken from literature. Needs recalibration
  against real formulation data.
- Reference data comes from hlbcalc.com/materials, a compiled secondary
  source that was not verified against the primary ICI Atlas booklet, and it
  was reported to be poorly compiled. Naming doesn't follow INCI convention
  (botanicals with Latin/common order reversed, "Beeswax" instead of "Cera
  Alba"), and a few non-cosmetic solvents are included. Not reliable as an
  INCI-keyed lookup without reconciliation.
- Croda internal data integration for required HLB is blocked until post-MVP
  data access is granted. Plan: an offline batch job, not a live per-request
  lookup.

## pH / pKa awareness (not started)
- RDKit has no built-in pKa calculation. pKa isn't derivable from structure
  alone. It needs experimental data, a quantum-chemistry calculation (e.g.
  MOPAC), or a dedicated ML model (e.g. MolGpKa).
- The classifier has no concept of pH. A more realistic version would take
  formulation pH as an input, compare it to the molecule's pKa, and route to
  davies/griffin based on the ionization state at that pH, not the as-written
  SMILES.
- Practical path: a small static reference table of pKa values for common
  ionizable groups (carboxylic acids ~4-5, sulfate esters always ionized,
  amines ~9-10) rather than computing pKa live. A separate future module,
  not a quick patch.

## Predictive modeling (future phase)
- Goal: given a client's emollient and its properties, rank candidate
  emulsifiers and give a probability of success.
- The blocker is labeled data. One search found no public dataset of a few
  thousand cosmetic emulsion formulations with stability outcomes. The
  closest are small pharmaceutical or industrial sets, and a nutrition-
  emulsion meta-analysis (~1,500 samples from 19 studies) whose features
  don't transfer.
- Possible sources: supplements of screening-style papers (they record
  failures; ~13% of the nutrition meta-analysis was unstable), patents
  (examples skew toward successes), and our own lab data.
- Risks: inconsistent definitions of "stable" across sources, success bias,
  and the fact that only ~20-35% of ingredient names resolve to structures
  (rows will be lost). Calibrated probabilities are unrealistic on small,
  mixed data. Rankings are the realistic output.
- First step is a go/no-go check: define the stability label and row format,
  then count usable labeled rows after structure resolution. The v2 score
  stays as the baseline to beat. `ROADMAP.md` is not written yet.