# ScanStroke keyword comparator

**Status: FROZEN, version 1.0.0** (2026-12-11). Combined SHA-256 `53badef33c402e4724e1c6c5aea06c35f058d292320436c5844d9dceec8a8887` (see `FREEZE.json`). No changes to the frozen files are allowed; `python scripts/freeze.py --check` confirms a copy matches.

A rule-based baseline for the ScanStroke Monash study. It reads a free-text ED triage note and says whether the note mentions any of the nine focal stroke symptoms that ScanStroke's Pass 1 looks for. The study uses it to ask whether the language-model pipeline adds anything beyond keyword extraction from the same notes.

This repository contains code and a term list only. **It must never contain triage notes, extracts or outputs.**

## Design

| Step | What it does | Source |
|---|---|---|
| 1. Term matching | Regular expressions for symptoms S1 to S9 and their synonyms, abbreviations and triage shorthand | `keyword_comparator/terms.yaml` |
| 2. Negation and context | The ConText algorithm as implemented in medspaCy, using medspaCy's default rule set with a short, listed set of changes | `keyword_comparator/context_rules.yaml` |
| 3. Decision | A note is keyword-positive if at least one term match is not negated, not about a family member, and (for limb weakness) not bilateral | `keyword_comparator/config.yaml` |

There is no model, no randomness and no network access. The same input always gives the same output.

### Scope of the term list

Only the nine Pass 1 symptoms, so the comparison isolates the method and not the definition of a stroke symptom:

- S1 facial droop or asymmetry
- S2 dysarthria or slurred speech
- S3 dysphasia or aphasia
- S4 unilateral arm weakness
- S5 unilateral leg weakness
- S6 hemianopia, visual field loss or a blind spot
- S7 visual or tactile neglect
- S8 apraxia
- S9 ataxia, unsteady gait or gait disturbance

Not included, because Pass 1 does not include them: numbness and other isolated sensory symptoms, dizziness, vertigo, headache, double vision, confusion and non-specific visual loss.

### Negation and context

The base is the default ConText rule set shipped with the pinned medspaCy release (102 rules). The changes are:

- **Removed (5):** `resolved`, `now resolved` and `no longer present`, because Pass 1 does not exclude a symptom that has resolved; `decline`, which at triage usually means functional decline; and `free`, because "pain free" after a symptom would negate the symptom.
- **Added (15):** Australian triage shorthand the default set lacks (`nil`, `nil c/o`, `no obvious`, `-ve`, `w/o`, postfix `: nil`), terms that end a negation's scope (`c/o`, `p/w`, `complains of`, `has`, `reports`), and a bilateral or generalised qualifier that stops limb weakness counting as unilateral.

Historical, hypothetical and uncertain mentions are recorded but still count. Pass 1 does not exclude on onset or timing, and ScanStroke handles long-standing deficits at Pass 2, which the keyword flag deliberately does not imitate.

## Use

```bash
pip install -r requirements.txt

python -m keyword_comparator run \
    --input notes.csv --output keyword_flags.csv \
    --id-col presentation_id --text-col triage_note
```

The run stops if an identifier is repeated. An empty note is keyword-negative.

Output columns: the identifier, `keyword_flag` (0 or 1), `categories`, one 0/1 column per category, `n_matches` and `n_counted`. Add `--spans` to also write the matched text and context modifiers of every term; that file quotes the note and must be handled as identifiable.

A run manifest (`*.manifest.json`) records the SHA-256 of every file that defines the comparator, the input and output file hashes, package versions and counts.

To score the flag against a reference label, for example on the pilot set:

```bash
python -m keyword_comparator evaluate --pred keyword_flags.csv --labels labels.csv --label-col label
```

Tests use synthetic notes only:

```bash
python -m pytest
```

## Freezing

1. Run `python scripts/freeze.py`. This writes `FREEZE.json` with a SHA-256 for each defining file and one combined hash.
2. Commit, tag the commit, and record the combined hash and the commit in the pre-registration.
3. `python scripts/freeze.py --check` fails if any frozen file has changed since.

## Design choices

These are settled and are part of what is frozen.

1. **Source of the term list.** The terms are the nine Pass 1 symptoms as worded in study plan v0.7, plus synonyms, abbreviations and triage shorthand.
2. **Stroke-screen shorthand is not a term.** "FAST +ve" and "FAST positive" do not count: they are not symptom words and are not in the ScanStroke prompts.
3. **Historical mentions count.** "Hx CVA with residual L arm weakness" is keyword-positive, with the historical modifier recorded.
4. **Negation scope.** ConText default: to the end of the sentence or a terminating term.
5. **Single-word terms.** "droop" and "unsteady" count by themselves. Arm or leg weakness counts without a stated side unless described as bilateral or generalised.
6. **Vision.** Visual field loss, hemianopia and blind spots only; "blurred vision" and unqualified "loss of vision" do not count.

## Known limitations

A synthetic test of 30 invented triage notes (15 strokes of different syndromes, 15 non-strokes) is in `synthetic_test/`, with the notes, the output and a summary. The notes were written without reference to the term list. The comparator flagged 9 of 15 strokes and 6 of 15 non-strokes. The failure modes were accepted and the rules were left unchanged:

- **Plain-language descriptions** with no listed term are missed ("R arm and leg not moving", "talking nonsense", "cant see things on R side").
- **Negation scope** can swallow a real finding: in "Not moving L arm, L leg weak", "Not" negates "L leg weak".
- **Symptoms outside Pass 1** (isolated sensory loss, coma, dizziness, double vision) are not flagged, by design.
- **Mimics and old deficits** that mention a Pass 1 symptom are flagged, by design: the comparator imitates Pass 1 and negation only, not ScanStroke's mimic or baseline passes.

Thirty invented notes are not an accuracy estimate.

## Licence

Apache License 2.0 (see `LICENSE`).

## References

- Chapman WW, Bridewell W, Hanbury P, Cooper GF, Buchanan BG. A simple algorithm for identifying negated findings and diseases in discharge summaries. J Biomed Inform. 2001;34(5):301-310.
- Harkema H, Dowling JN, Thornblade T, Chapman WW. ConText: an algorithm for determining negation, experiencer, and temporal status from clinical reports. J Biomed Inform. 2009;42(5):839-851.
- Eyre H, Chapman AB, Peterson KS, et al. Launching into clinical space with medspaCy: a new clinical text processing toolkit in Python. AMIA Annu Symp Proc. 2021.
