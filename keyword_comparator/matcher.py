"""Term matching plus ConText negation for ED triage notes.

Design
------
1. Term matching: the regular expressions in terms.yaml (Pass 1 symptoms S1-S9
   and synonyms) are applied to the raw note, case-insensitively.
2. Context: each match is passed to medspaCy's ConText component, using the
   default medspaCy rule set with the documented changes in context_rules.yaml.
3. Decision: a note is keyword-positive if at least one match is not modified
   by an excluding context category (config.yaml).

The module is deterministic: no model weights, no randomness, no network.
"""
from __future__ import annotations

import json
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator

import yaml

HERE = Path(__file__).resolve().parent
TERMS_FILE = HERE / "terms.yaml"
CONTEXT_FILE = HERE / "context_rules.yaml"
CONFIG_FILE = HERE / "config.yaml"


@dataclass
class Match:
    category: str
    text: str
    start: int
    end: int
    modifiers: list[str] = field(default_factory=list)
    counted: bool = True


@dataclass
class NoteResult:
    keyword_flag: int
    categories: list[str]            # categories with at least one counted match
    n_matches: int                   # all term matches, counted or not
    n_counted: int
    matches: list[Match]

    def matches_json(self) -> str:
        return json.dumps(
            [
                {"category": m.category, "text": m.text, "start": m.start,
                 "end": m.end, "modifiers": m.modifiers, "counted": m.counted}
                for m in self.matches
            ],
            ensure_ascii=False,
        )


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def compile_terms(terms: dict, include_fast_positive: bool) -> list[tuple[str, re.Pattern]]:
    macros = terms.get("macros", {})

    def expand(pattern: str) -> str:
        # macros may refer to other macros; expand until stable
        for _ in range(5):
            before = pattern
            for name, value in macros.items():
                pattern = pattern.replace(f"%{name}%", value)
            if pattern == before:
                break
        if "%" in re.sub(r"\\%", "", pattern) and re.search(r"%[A-Z_]+%", pattern):
            raise ValueError(f"Unexpanded macro in pattern: {pattern}")
        return pattern

    compiled = []
    for category, spec in terms["categories"].items():
        if category == "FAST_POS" and not include_fast_positive:
            continue
        for raw in spec["patterns"]:
            compiled.append((category, re.compile(expand(raw), re.IGNORECASE)))
    return compiled


class KeywordComparator:
    def __init__(self, terms_file: Path = TERMS_FILE, context_file: Path = CONTEXT_FILE,
                 config_file: Path = CONFIG_FILE):
        self.terms = _load_yaml(terms_file)
        self.context_spec = _load_yaml(context_file)
        self.config = _load_yaml(config_file)
        self.excluding = set(self.config["excluding_modifiers"])
        self.patterns = compile_terms(self.terms, bool(self.config.get("include_fast_positive", True)))
        self.categories = [c for c in self.terms["categories"]
                           if c != "FAST_POS" or self.config.get("include_fast_positive", True)]
        self.nlp = self._build_nlp()

    # ------------------------------------------------------------------ nlp
    def _build_nlp(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import os
            try:  # PyRuSH logs every sentence at DEBUG through loguru
                from loguru import logger as _loguru
                _loguru.disable("PyRuSH")
            except Exception:  # pragma: no cover
                pass
            import medspacy
            from medspacy.context import ConText, ConTextRule

            nlp = medspacy.load(enable=["medspacy_pyrush"])

            default_path = os.path.join(os.path.dirname(medspacy.__file__), "..",
                                        "resources", "en", "context_rules.json")
            with open(default_path, "r", encoding="utf-8") as fh:
                default_rules = json.load(fh)["context_rules"]

            removals = {(r["literal"].lower(), r["direction"].upper())
                        for r in self.context_spec.get("remove", [])}
            found = set()
            kept = []
            for r in default_rules:
                key = (r["literal"].lower(), r["direction"].upper())
                if key in removals:
                    found.add(key)
                    continue
                kept.append(r)
            missing = removals - found
            if missing:
                raise RuntimeError(
                    f"Rules listed for removal were not found in the medspaCy default set: {sorted(missing)}. "
                    "The pinned medspaCy version has probably changed.")
            self.n_default_rules = len(default_rules)
            self.n_removed = len(found)

            rules = [ConTextRule.from_dict(r) for r in kept]
            for r in self.context_spec.get("add", []):
                r = dict(r)
                rules.append(ConTextRule(
                    literal=r["literal"], category=r["category"], direction=r["direction"],
                    pattern=r.get("pattern"), max_scope=r.get("max_scope"),
                    allowed_types=set(r["allowed_types"]) if r.get("allowed_types") else None,
                ))
            self.n_added = len(self.context_spec.get("add", []))

            context = ConText(nlp, rules=None, max_scope=self.config.get("max_scope"),
                              prune_on_target_overlap=True)
            context.add(rules)
            self._context = context
        return nlp

    # ------------------------------------------------------------- matching
    def _raw_matches(self, text: str) -> list[tuple[int, int, str]]:
        hits = []
        for category, pattern in self.patterns:
            for m in pattern.finditer(text):
                if m.end() > m.start():
                    hits.append((m.start(), m.end(), category))
        return hits

    def classify(self, text: str | None) -> NoteResult:
        if text is None or not str(text).strip():
            return NoteResult(0, [], 0, 0, [])
        text = str(text)
        hits = self._raw_matches(text)
        if not hits:
            return NoteResult(0, [], 0, 0, [])

        from spacy.tokens import Span
        from spacy.util import filter_spans

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            doc = self.nlp(text)
            spans = []
            for start, end, category in hits:
                span = doc.char_span(start, end, label=category, alignment_mode="expand")
                if span is not None:
                    spans.append(span)
            # longest match wins where matches overlap; ties go to the earlier pattern
            spans = filter_spans(spans)
            doc.ents = spans
            doc = self._context(doc)

        matches = []
        for ent in doc.ents:
            mods = sorted({m.category for m in ent._.modifiers})
            counted = not (set(mods) & self.excluding)
            matches.append(Match(ent.label_, ent.text, ent.start_char, ent.end_char, mods, counted))
        counted_cats = sorted({m.category for m in matches if m.counted},
                              key=self.categories.index)
        n_counted = sum(m.counted for m in matches)
        return NoteResult(int(n_counted > 0), counted_cats, len(matches), n_counted, matches)

    def classify_many(self, texts: Iterable[str | None]) -> Iterator[NoteResult]:
        for t in texts:
            yield self.classify(t)
