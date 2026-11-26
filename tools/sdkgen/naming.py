"""Language-aware identifier naming and reserved-word escaping."""

from __future__ import annotations

import re
from typing import Literal

SUPPORTED_LANGUAGES: tuple[str, ...] = (
    "python",
    "ts",
    "go",
    "rust",
    "java",
    "kotlin",
    "swift",
    "csharp",
    "php",
    "ruby",
)

_LANG_ALIASES: dict[str, str] = {
    "py": "python",
    "typescript": "ts",
    "golang": "go",
    "rs": "rust",
    "kt": "kotlin",
    "cs": "csharp",
    "dotnet": "csharp",
    "c#": "csharp",
    "rb": "ruby",
}

_COMMON = frozenset(
    "abstract as async await break case catch class const continue default do else "
    "enum export extends false final finally for from function if implements import in "
    "interface is let match module namespace new null override package private "
    "protected public return self static struct super switch this throw true try type "
    "typeof use var void while with yield".split()
)

_EXTRA: dict[str, str] = {
    "python": "and assert def del elif except global lambda none not or pass raise",
    "ts": "any boolean debugger delete instanceof never number string symbol undefined",
    "go": "chan defer fallthrough func go goto map range select",
    "rust": "crate dyn fn impl loop mod move mut pub ref trait unsafe where",
    "java": "boolean byte char double float goto instanceof int long native short "
    "synchronized throws transient volatile",
    "kotlin": "by companion data fun init internal object open out sealed val when",
    "swift": "associatedtype deinit extension fileprivate func guard init inout "
    "internal nil open operator protocol rethrows subscript typealias where",
    "csharp": "base bool byte char checked decimal delegate double event explicit "
    "fixed float foreach internal lock long object operator out params readonly ref "
    "sbyte sealed short sizeof stackalloc string uint ulong unchecked unsafe ushort "
    "using virtual",
    "php": "array callable clone declare echo empty enddeclare endfor endforeach endif "
    "endswitch endwhile eval exit fn global goto include instanceof isset list print "
    "require trait unset xor",
    "ruby": "alias and begin def defined end ensure module next nil not or redo rescue "
    "retry then undef unless until when",
}

RESERVED_WORDS: dict[str, frozenset[str]] = {
    lang: _COMMON | frozenset(words.split()) for lang, words in _EXTRA.items()
}


def normalize_lang(lang: str) -> str:
    """Normalize a language name or alias to its canonical sdkgen identifier."""
    key = lang.strip().lower()
    canonical = _LANG_ALIASES.get(key, key)
    if canonical not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported SDK language: {lang!r}")
    return canonical


def _split_words(name: str) -> list[str]:
    s = re.sub(r"[^a-zA-Z0-9]+", " ", name).strip()
    if not s:
        return ["item"]
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    return [w.lower() for w in s.split() if w] or ["item"]


def to_snake_case(name: str) -> str:
    """Convert an arbitrary identifier into snake_case."""
    result = "_".join(_split_words(name))
    return f"_{result}" if result[0].isdigit() else result


def to_camel_case(name: str) -> str:
    """Convert an arbitrary identifier into camelCase."""
    words = _split_words(name)
    result = f"{words[0]}{''.join(w.capitalize() for w in words[1:])}"
    return f"_{result}" if result[0].isdigit() else result


def to_pascal_case(name: str) -> str:
    """Convert an arbitrary identifier into PascalCase."""
    result = "".join(w.capitalize() for w in _split_words(name))
    return f"_{result}" if result[0].isdigit() else result


def safe_identifier(
    name: str,
    lang: str,
    *,
    style: Literal["snake", "camel", "pascal"] = "snake",
) -> str:
    """Convert name to target case and escape if it collides with reserved words."""
    canonical = normalize_lang(lang)
    if style == "snake":
        ident = to_snake_case(name)
    elif style == "camel":
        ident = to_camel_case(name)
    else:
        ident = to_pascal_case(name)

    if ident.lower() in RESERVED_WORDS[canonical]:
        if canonical == "rust":
            return f"r#{ident}"
        if canonical in {"swift", "kotlin"}:
            return f"`{ident}`"
        return f"{ident}_"
    return ident


def format_field_name(name: str, lang: str) -> str:
    """Format a model field name according to target language conventions."""
    canonical = normalize_lang(lang)
    if canonical in {"python", "rust", "ruby"}:
        return safe_identifier(name, canonical, style="snake")
    if canonical in {"go", "csharp"}:
        return safe_identifier(name, canonical, style="pascal")
    return safe_identifier(name, canonical, style="camel")


def format_method_name(name: str, lang: str) -> str:
    """Format a resource method name according to target language conventions."""
    canonical = normalize_lang(lang)
    if canonical in {"python", "rust", "ruby"}:
        return safe_identifier(name, canonical, style="snake")
    if canonical in {"go", "csharp"}:
        return safe_identifier(name, canonical, style="pascal")
    return safe_identifier(name, canonical, style="camel")


def format_type_name(name: str, lang: str) -> str:
    """Format a model/enum/union type name as a reserved-word-safe PascalCase name."""
    return safe_identifier(name, normalize_lang(lang), style="pascal")
