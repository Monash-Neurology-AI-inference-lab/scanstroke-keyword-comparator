# Synthetic test

Thirty invented triage notes: 15 strokes covering different syndromes and 15 non-strokes, including mimics and notes that mention a stroke symptom only to rule it out. **No patient data.** The notes were written in ordinary triage style without reference to the term list, and the rules were not changed after the test.

- `synthetic_notes.csv`: identifier, true label (`stroke`), scenario and note.
- `keyword_flags.csv`: comparator output, with matched terms and context modifiers.
- `keyword_flags.manifest.json`: file hashes, package versions and counts for the run.

Reproduce with:

```bash
python -m keyword_comparator run --input synthetic_test/synthetic_notes.csv \
    --output synthetic_test/keyword_flags.csv --spans
```

## Result

| | Keyword-positive | Keyword-negative |
|---|---|---|
| Stroke (15) | 9 | 6 |
| Non-stroke (15) | 6 | 9 |

Sensitivity 9/15 and specificity 9/15. Thirty invented notes are not an accuracy estimate; the test is here to show the failure modes.

## Strokes not flagged (6)

| Note | Syndrome | Reason |
|---|---|---|
| S01 | Left MCA, total anterior | Plain wording: "not talking, R arm and leg not moving" contains no listed term |
| S05 | Receptive aphasia | Plain wording: "talking nonsense, words not making sense" |
| S07 | PCA, hemianopia | "cant see things on R side" is not matched |
| S11 | Intracerebral haemorrhage | Negation scope: in "Not moving L arm, L leg weak", "Not" negates "L leg weak" |
| S04 | Thalamic, pure sensory | Outside Pass 1 (numbness only) |
| S10 | Basilar occlusion | Outside Pass 1 (coma, dizziness, double vision) |

## Non-strokes flagged (6)

Each contains a Pass 1 symptom with a non-stroke cause. The comparator imitates Pass 1 and negation only, so these are expected.

| Note | Scenario | Term matched |
|---|---|---|
| N02 | Hypoglycaemia | slurring |
| N03 | Bell's palsy | facial droop |
| N04 | Seizure with Todd's paresis | arm weak |
| N07 | Alcohol intoxication | slurred, unsteady |
| N08 | Hip fracture, old stroke deficit | L sided weakness (historical) |
| N12 | Cervical radiculopathy | weakness of grip |
