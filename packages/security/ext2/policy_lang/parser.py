"""Line-and-column-aware parser for the readable E37 policy DSL."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from packages.contracts.security_ext2 import PolicyAction
from packages.security.ext2.policy_lang.ast import (
    AndExpr,
    BoolExpr,
    CallExpr,
    Expr,
    NotExpr,
    OrExpr,
    PolicyProgram,
    PolicyRule,
    ScalarValue,
)
from packages.security.ext2.policy_lang.stdlib import STDLIB_FUNCTIONS

_TOKEN_SPEC: Final[list[tuple[str, str]]] = [
    ("STRING", r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''),
    ("NUMBER", r"-?\d+(?:\.\d+)?"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("COMMA", r","),
    ("COLON", r":"),
    ("IDENT", r"[A-Za-z_*][A-Za-z0-9_.*-]*"),
    ("WS", r"[ \t]+"),
    ("MISMATCH", r"."),
]
_TOKEN_RE: Final[re.Pattern[str]] = re.compile(
    "|".join(f"(?P<{name}>{pattern})" for name, pattern in _TOKEN_SPEC)
)


class PolicySyntaxError(ValueError):
    """Syntax error with 1-based line and column coordinates."""

    def __init__(self, message: str, *, line: int, column: int) -> None:
        self.line = line
        self.column = column
        self.message = message
        super().__init__(f"Line {line}, column {column}: {message}")


@dataclass(frozen=True)
class _Token:
    kind: str
    value: str
    line: int
    column: int


def _tokenize_line(text: str, line_no: int) -> list[_Token]:
    tokens: list[_Token] = []
    for m in _TOKEN_RE.finditer(text):
        kind = m.lastgroup or "MISMATCH"
        val = m.group()
        col = m.start() + 1
        if kind == "WS":
            continue
        if kind == "MISMATCH":
            raise PolicySyntaxError(
                f"Unexpected character '{val}'", line=line_no, column=col
            )
        tokens.append(_Token(kind=kind, value=val, line=line_no, column=col))
    return tokens


class _ExprParser:
    def __init__(self, tokens: list[_Token], line_no: int) -> None:
        self.tokens = tokens
        self.pos = 0
        self.line_no = line_no

    def peek(self) -> _Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def advance(self) -> _Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse_or(self) -> Expr:
        left = self.parse_and()
        while (tok := self.peek()) is not None and tok.value == "or":
            self.advance()
            right = self.parse_and()
            left = OrExpr(left=left, right=right)
        return left

    def parse_and(self) -> Expr:
        left = self.parse_not()
        while (tok := self.peek()) is not None and tok.value == "and":
            self.advance()
            right = self.parse_not()
            left = AndExpr(left=left, right=right)
        return left

    def parse_not(self) -> Expr:
        tok = self.peek()
        if tok is not None and tok.value == "not":
            self.advance()
            return NotExpr(operand=self.parse_not())
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        tok = self.peek()
        if tok is None:
            raise PolicySyntaxError(
                "Unexpected end of expression", line=self.line_no, column=1
            )
        if tok.kind == "LPAREN":
            self.advance()
            expr = self.parse_or()
            close = self.peek()
            if close is None or close.kind != "RPAREN":
                col = close.column if close else tok.column
                raise PolicySyntaxError("Expected ')'", line=self.line_no, column=col)
            self.advance()
            return expr
        if tok.kind == "IDENT" and tok.value in ("true", "false"):
            self.advance()
            return BoolExpr(value=tok.value == "true")
        if tok.kind == "IDENT":
            self.advance()
            if tok.value not in STDLIB_FUNCTIONS:
                raise PolicySyntaxError(
                    f"Unknown predicate '{tok.value}'",
                    line=self.line_no,
                    column=tok.column,
                )
            lp = self.peek()
            if lp is None or lp.kind != "LPAREN":
                raise PolicySyntaxError(
                    f"Expected '(' after '{tok.value}'",
                    line=self.line_no,
                    column=tok.column,
                )
            self.advance()
            args: list[ScalarValue] = []
            while (nxt := self.peek()) is not None and nxt.kind != "RPAREN":
                args.append(self._parse_scalar())
                comma = self.peek()
                if comma is not None and comma.kind == "COMMA":
                    self.advance()
                elif comma is not None and comma.kind != "RPAREN":
                    raise PolicySyntaxError(
                        f"Expected ',' or ')', got '{comma.value}'",
                        line=self.line_no,
                        column=comma.column,
                    )
            rp = self.peek()
            if rp is None or rp.kind != "RPAREN":
                raise PolicySyntaxError(
                    "Unclosed function call ')'", line=self.line_no, column=tok.column
                )
            self.advance()
            return CallExpr(name=tok.value, args=tuple(args))
        raise PolicySyntaxError(
            f"Unexpected token '{tok.value}' in condition",
            line=self.line_no,
            column=tok.column,
        )

    def _parse_scalar(self) -> ScalarValue:
        tok = self.peek()
        if tok is None:
            raise PolicySyntaxError(
                "Expected argument value", line=self.line_no, column=1
            )
        self.advance()
        if tok.kind == "STRING":
            return bytes(tok.value[1:-1], "utf-8").decode("unicode_escape")
        if tok.kind == "NUMBER":
            return float(tok.value) if "." in tok.value else int(tok.value)
        if tok.kind == "IDENT" and tok.value in ("true", "false"):
            return tok.value == "true"
        raise PolicySyntaxError(
            f"Invalid argument literal '{tok.value}'",
            line=self.line_no,
            column=tok.column,
        )


def parse_policy(source: str) -> PolicyProgram:
    """Parse DSL source text into a PolicyProgram AST."""
    rules: list[PolicyRule] = []
    default_action = PolicyAction.ask
    seen_default = False

    for line_no, raw_line in enumerate(source.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        tokens = _tokenize_line(raw_line, line_no)
        if not tokens:
            continue

        if tokens[0].value == "default":
            if seen_default:
                raise PolicySyntaxError(
                    "Duplicate 'default' directive",
                    line=line_no,
                    column=tokens[0].column,
                )
            if len(tokens) != 2 or tokens[1].value not in ("allow", "ask", "deny"):
                col = tokens[1].column if len(tokens) > 1 else tokens[0].column
                raise PolicySyntaxError(
                    "Expected 'default allow|ask|deny'", line=line_no, column=col
                )
            default_action = PolicyAction(tokens[1].value)
            seen_default = True
            continue

        idx = 0
        rule_id = f"rule_{len(rules) + 1}"
        if tokens[0].value == "rule":
            if len(tokens) < 3 or tokens[2].kind != "COLON":
                raise PolicySyntaxError(
                    "Expected 'rule <id>:'", line=line_no, column=tokens[0].column
                )
            rule_id = tokens[1].value
            idx = 3

        if idx >= len(tokens) or tokens[idx].value not in ("allow", "ask", "deny"):
            col = tokens[idx].column if idx < len(tokens) else 1
            raise PolicySyntaxError(
                "Expected action 'allow', 'ask', or 'deny'", line=line_no, column=col
            )
        action = PolicyAction(tokens[idx].value)
        idx += 1

        if idx >= len(tokens) or tokens[idx].value != "tool":
            col = tokens[idx].column if idx < len(tokens) else tokens[-1].column
            raise PolicySyntaxError("Expected keyword 'tool'", line=line_no, column=col)
        idx += 1

        if idx >= len(tokens):
            raise PolicySyntaxError(
                "Expected tool pattern", line=line_no, column=tokens[-1].column
            )
        tool_pattern = tokens[idx].value
        idx += 1

        reason = ""
        if (
            len(tokens) - idx >= 2
            and tokens[-2].value == "reason"
            and tokens[-1].kind == "STRING"
        ):
            reason = tokens[-1].value[1:-1]
            expr_tokens = tokens[idx:-2]
        else:
            expr_tokens = tokens[idx:]

        condition: Expr | None = None
        if expr_tokens:
            if expr_tokens[0].value != "when":
                raise PolicySyntaxError(
                    f"Expected 'when' or 'reason', got '{expr_tokens[0].value}'",
                    line=line_no,
                    column=expr_tokens[0].column,
                )
            if len(expr_tokens) < 2:
                raise PolicySyntaxError(
                    "Expected condition after 'when'",
                    line=line_no,
                    column=expr_tokens[0].column,
                )
            ep = _ExprParser(expr_tokens[1:], line_no)
            condition = ep.parse_or()
            if ep.pos < len(ep.tokens):
                extra = ep.tokens[ep.pos]
                raise PolicySyntaxError(
                    f"Unexpected trailing token '{extra.value}'",
                    line=line_no,
                    column=extra.column,
                )

        rules.append(
            PolicyRule(
                id=rule_id,
                action=action,
                tool_pattern=tool_pattern,
                condition=condition,
                reason=reason,
                line=line_no,
            )
        )

    return PolicyProgram(rules=tuple(rules), default_action=default_action)
