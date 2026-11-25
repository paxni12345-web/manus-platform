"""Pure-Python Thai NLP utilities (normalization, segmentation, RTGS, NER, etc.).

Callers: packages/thai/forms, packages/tools/ext2/thai, and tests.
Constraints: Pure Python + stdlib only; rank-2 library.
"""

from __future__ import annotations

from packages.thai.nlp.collation import thai_sort_key, thai_sorted
from packages.thai.nlp.line_breaks import wrap_thai_lines
from packages.thai.nlp.mixed_script import format_mixed_script
from packages.thai.nlp.ner import EntitySpan, extract_entities
from packages.thai.nlp.normalize import normalize_thai, thai_to_arabic_digits
from packages.thai.nlp.ocr_postprocess import postprocess_thai_ocr
from packages.thai.nlp.register import RegisterLevel, classify_register
from packages.thai.nlp.register_convert import convert_register
from packages.thai.nlp.romanize import romanize_rtgs
from packages.thai.nlp.royal_vocab import RoyalIssue, check_royal_vocab
from packages.thai.nlp.segment import segment_words
from packages.thai.nlp.spellcheck import SpellingSuggestion, check_spelling
from packages.thai.nlp.title_handler import ParsedTitle, parse_thai_title

__all__ = [
    "EntitySpan",
    "ParsedTitle",
    "RegisterLevel",
    "RoyalIssue",
    "SpellingSuggestion",
    "check_royal_vocab",
    "check_spelling",
    "classify_register",
    "convert_register",
    "extract_entities",
    "format_mixed_script",
    "normalize_thai",
    "parse_thai_title",
    "postprocess_thai_ocr",
    "romanize_rtgs",
    "segment_words",
    "thai_sort_key",
    "thai_sorted",
    "thai_to_arabic_digits",
    "wrap_thai_lines",
]
