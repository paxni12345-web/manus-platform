"""Fill only missing i18n catalog keys using a pluggable translator callable."""

from __future__ import annotations

import argparse
import copy
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

Translator = Callable[[str, str, str], str]
_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\b[^}]*\}")


@dataclass(frozen=True, slots=True)
class TranslateReport:
    """Summary of selective machine translation for one locale catalog."""

    locale: str
    added_keys: tuple[str, ...]
    skipped_existing: int
    skipped_reviewed: bool


def extract_placeholders(text: str) -> tuple[str, ...]:
    """Return sorted ICU/format placeholder names found in `text`."""
    return tuple(sorted(set(_PLACEHOLDER_RE.findall(text))))


def _validate_placeholders(source: str, translated: str, key_path: str) -> None:
    expected = extract_placeholders(source)
    actual = extract_placeholders(translated)
    if expected != actual:
        raise ValueError(
            f"Placeholder mismatch for {key_path}: expected {expected}, got {actual}"
        )


def _count_leaf_strings(node: Mapping[str, Any]) -> int:
    total = 0
    for val in node.values():
        if isinstance(val, Mapping):
            total += _count_leaf_strings(val)
        else:
            total += 1
    return total


def _merge_missing(
    ref_node: Mapping[str, Any],
    tgt_node: dict[str, Any],
    *,
    prefix: str,
    target_locale: str,
    translator: Translator,
    added: list[str],
    skipped: list[int],
) -> None:
    for key, val in ref_node.items():
        key_str = str(key)
        full_key = f"{prefix}.{key_str}" if prefix else key_str
        if isinstance(val, Mapping):
            existing_sub = tgt_node.get(key_str)
            if isinstance(existing_sub, dict):
                sub_dict = existing_sub
            elif key_str not in tgt_node:
                sub_dict = {}
                tgt_node[key_str] = sub_dict
            else:
                skipped[0] += 1
                continue
            _merge_missing(
                val,
                sub_dict,
                prefix=full_key,
                target_locale=target_locale,
                translator=translator,
                added=added,
                skipped=skipped,
            )
        else:
            if key_str in tgt_node:
                skipped[0] += 1
                continue
            src_text = str(val)
            translated = translator(src_text, target_locale, full_key)
            _validate_placeholders(src_text, translated, full_key)
            tgt_node[key_str] = translated
            added.append(full_key)


def fill_missing_translations(
    reference: Mapping[str, Any],
    target: Mapping[str, Any],
    *,
    target_locale: str,
    translator: Translator,
    reviewed: bool = False,
) -> tuple[dict[str, Any], TranslateReport]:
    """Fill only missing catalog keys without overwriting existing or reviewed keys."""
    merged = copy.deepcopy(dict(target))
    if reviewed:
        return merged, TranslateReport(
            locale=target_locale,
            added_keys=(),
            skipped_existing=_count_leaf_strings(merged),
            skipped_reviewed=True,
        )

    added: list[str] = []
    skipped = [0]
    _merge_missing(
        reference,
        merged,
        prefix="",
        target_locale=target_locale,
        translator=translator,
        added=added,
        skipped=skipped,
    )
    return merged, TranslateReport(
        locale=target_locale,
        added_keys=tuple(added),
        skipped_existing=skipped[0],
        skipped_reviewed=False,
    )


def _load_mapping(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    raw = path.read_text(encoding="utf-8")
    if path.suffix in {".yaml", ".yml"}:
        loaded = yaml.safe_load(raw) or {}
    else:
        loaded = json.loads(raw or "{}")
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected mapping in catalog file: {path}")
    return loaded


def _dump_mapping(path: Path, data: dict[str, Any]) -> None:
    if path.suffix in {".yaml", ".yml"}:
        content = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    else:
        content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def sync_catalog_file(
    ref_path: Path,
    target_path: Path,
    *,
    target_locale: str,
    translator: Translator,
    reviewed: bool = False,
    dry_run: bool = False,
) -> TranslateReport:
    """Load `ref_path` and `target_path`, fill missing keys, and optionally write."""
    ref_data = _load_mapping(ref_path)
    tgt_data = _load_mapping(target_path)
    merged, report = fill_missing_translations(
        ref_data,
        tgt_data,
        target_locale=target_locale,
        translator=translator,
        reviewed=reviewed,
    )
    if not dry_run and not reviewed and report.added_keys:
        _dump_mapping(target_path, merged)
    return report


def default_translator(text: str, target_locale: str, _key_path: str) -> str:
    """Offline fallback translator preserving placeholders for draft catalogs."""
    return f"[{target_locale}] {text}"


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for filling missing translation keys without overwriting."""
    parser = argparse.ArgumentParser(description="Fill missing i18n keys only")
    parser.add_argument("--ref", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--locale", required=True)
    parser.add_argument("--reviewed", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    report = sync_catalog_file(
        args.ref,
        args.target,
        target_locale=args.locale,
        translator=default_translator,
        reviewed=args.reviewed,
        dry_run=args.dry_run,
    )
    print(
        f"locale={report.locale} added={len(report.added_keys)} "
        f"skipped_existing={report.skipped_existing} reviewed={report.skipped_reviewed}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
