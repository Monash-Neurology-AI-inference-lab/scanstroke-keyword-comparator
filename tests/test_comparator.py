"""Behaviour tests on SYNTHETIC notes only. No patient text belongs in this repository."""
import pytest

from keyword_comparator import KeywordComparator


@pytest.fixture(scope="module")
def kc():
    return KeywordComparator()


POSITIVE = [
    ("L facial droop and slurred speech onset 1400", {"S1", "S2"}),
    ("nil chest pain c/o L arm weakness since 0800", {"S4"}),
    ("(L) arm weakness and heaviness, resolved now", {"S4"}),
    ("slurred speech now resolved", {"S2"}),
    ("L) sided weakness, dragging L leg", {"S4_S5", "S5"}),
    ("difficulty speaking, word finding difficulties", {"S3"}),
    ("fall at home, unsteady on feet, leaning to the R", {"S9"}),
    ("L sided neglect, R gaze preference", {"S7"}),
    ("pain free, R arm weakness", {"S4"}),
    ("functional decline, unsteady gait", {"S9"}),
    ("RUL weakness 4/5", {"S4"}),
    ("weakness to left arm and leg", {"S4_S5"}),
    ("?L hemiparesis", {"S4_S5"}),
    ("pt cannot speak, R sided facial droop", {"S1", "S3"}),
    ("loss of peripheral vision L eye", {"S6"}),
    ("R homonymous hemianopia", {"S6"}),
    ("dyspraxia noted by family", {"S8"}),
    ("expressive dysphasia since 1000", {"S3"}),
    ("dysarthric, ataxic gait", {"S2", "S9"}),
    ("nil headache, has slurred speech", {"S2"}),
    ("nil LOC p/w R leg weakness", {"S5"}),
    # Pass 1 keeps long-standing deficits; Pass 2 (mimic) removes them, so the
    # keyword flag keeps them too and records the HISTORICAL modifier.
    ("Hx CVA with residual L arm weakness. Presents with abdo pain.", {"S4"}),
]

NEGATIVE = [
    "nil facial droop, nil slurred speech, nil arm weakness",
    "Chest pain. Denies weakness, slurred speech or facial droop.",
    "No facial droop, slurred speech, arm or leg weakness",
    "FAST -ve. Dizzy.",
    "FAST +ve, BSL 5.6",                 # shorthand, not a Pass 1 symptom word
    "arm drift -ve",
    "nil c/o weakness or slurred speech",
    "b/l arm weakness",
    "facial droop: nil. speech normal",
    "bilateral leg weakness 3/7",
    "weakness both legs, unable to walk",
    "generalised weakness, lethargy",
    "difficulty speaking in full sentences, SOB",
    "mother had stroke with facial droop",
    "self neglect, unkempt",
    "blurred vision, headache",          # outside Pass 1
    "numbness L arm, pins and needles",  # outside Pass 1 (sensory)
    "dizzy, vertigo, vomiting x3",       # outside Pass 1
    "",
    None,
]


@pytest.mark.parametrize("note,expected", POSITIVE)
def test_positive(kc, note, expected):
    r = kc.classify(note)
    assert r.keyword_flag == 1, r.matches
    assert set(r.categories) == expected, r.matches


@pytest.mark.parametrize("note", NEGATIVE)
def test_negative(kc, note):
    r = kc.classify(note)
    assert r.keyword_flag == 0, r.matches


def test_historical_is_recorded_not_excluding(kc):
    r = kc.classify("Hx CVA with residual L arm weakness. Presents with abdo pain.")
    assert "HISTORICAL" in r.matches[0].modifiers and r.matches[0].counted


def test_deterministic(kc):
    notes = [n for n, _ in POSITIVE] + [n for n in NEGATIVE if n]
    a = [kc.classify(n).matches_json() for n in notes]
    b = [kc.classify(n).matches_json() for n in notes]
    assert a == b


def test_rule_set_is_default_plus_documented_changes(kc):
    assert kc.n_removed == len(kc.context_spec["remove"])
    assert kc.n_added == len(kc.context_spec["add"])
