# ScanStroke keyword comparator

**Status: DRAFT, not frozen.** Nothing here is final until `FREEZE.json` exists and its hash is recorded in the study pre-registration.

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

1. Settle the open decisions below and have the term list reviewed.
2. Run `python scripts/freeze.py`. This writes `FREEZE.json` with a SHA-256 for each defining file and one combined hash.
3. Commit, tag the commit, and record the combined hash and the commit in the pre-registration.
4. `python scripts/freeze.py --check` fails if any frozen file has changed since.

## Open decisions before freezing

1. **Check against the verbatim Pass 1 prompt.** The list was drafted from the S1 to S9 wording in study plan v0.7, not from the prompt itself.
2. **Independent clinical review.** The draft was prepared with AI assistance. A stroke neurologist and a triage nurse, not the pipeline's developer, should review and sign off the term list, and should not see ScanStroke output while doing so.
3. **"FAST +ve" / "FAST positive".** Counted as keyword-positive by default (`include_fast_positive` in `config.yaml`). It is shorthand for face, arm or speech findings, not a symptom word.
4. **Historical mentions count.** "Hx CVA with residual L arm weakness" is keyword-positive, with the historical modifier recorded.
5. **Negation scope.** ConText default: to the end of the sentence or a terminating term. `max_scope` in `config.yaml` can limit it to a number of tokens.
6. **Single-word terms.** "droop" and "unsteady" count by themselves. Arm or leg weakness counts without a stated side unless described as bilateral or generalised.
7. **Vision.** Visual field loss, hemianopia and blind spots only; "blurred vision" and unqualified "loss of vision" do not count.

## Licence

Apache License 2.0 (see `LICENSE`).

## References

- Chapman WW, Bridewell W, Hanbury P, Cooper GF, Buchanan BG. A simple algorithm for identifying negated findings and diseases in discharge summaries. J Biomed Inform. 2001;34(5):301-310.
- Harkema H, Dowling JN, Thornblade T, Chapman WW. ConText: an algorithm for determining negation, experiencer, and temporal status from clinical reports. J Biomed Inform. 2009;42(5):839-851.
- Eyre H, Chapman AB, Peterson KS, et al. Launching into clinical space with medspaCy: a new clinical text processing toolkit in Python. AMIA Annu Symp Proc. 2021.
