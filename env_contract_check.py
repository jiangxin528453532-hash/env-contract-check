#!/usr/bin/env python3
"""Validate key contracts between dotenv templates and local settings, offline."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys

VERSION = "0.1.0"
ASSIGNMENT = re.compile(r"(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=(.*)\Z")


class ContractError(Exception):
    """Input is invalid; the message never contains raw input or file paths."""


def parse_value(raw: str, line_no: int) -> bool:
    """Return whether the literal value is empty. No interpolation or execution."""
    value = raw.lstrip(" \t")
    if not value:
        return True
    if value[0] in ("'", '"'):
        quote = value[0]
        escaped = False
        end = None
        for i in range(1, len(value)):
            ch = value[i]
            if escaped:
                escaped = False
            elif ch == "\\" and quote == '"':
                escaped = True
            elif ch == quote:
                end = i
                break
        if end is None:
            raise ContractError(f"line {line_no}: incomplete quoted value (multiline unsupported)")
        tail = value[end + 1:].strip(" \t")
        if tail and not tail.startswith("#"):
            raise ContractError(f"line {line_no}: unexpected text after quoted value")
        return end == 1
    # A leading # after assignment whitespace is an inline comment; a literal
    # hash immediately after = is allowed, like any other unquoted character.
    if raw[:1] in (" ", "\t") and value.startswith("#"):
        return True
    value = re.split(r"[ \t]+#", value, maxsplit=1)[0].rstrip(" \t")
    return not value


def parse_env(path: Path) -> dict[str, bool]:
    """Parse supported dotenv assignments into key -> literal-empty flag."""
    entries: dict[str, bool] = {}
    try:
        with path.open("r", encoding="utf-8-sig", newline=None) as stream:
            for line_no, raw in enumerate(stream, 1):
                line = raw.rstrip("\n")
                if "\x00" in line:
                    raise ContractError(f"line {line_no}: NUL character")
                line = line.strip(" \t")
                if not line or line.startswith("#"):
                    continue
                match = ASSIGNMENT.fullmatch(line)
                if not match:
                    raise ContractError(f"line {line_no}: invalid assignment")
                key, value = match.groups()
                if key in entries:
                    raise ContractError(f"line {line_no}: duplicate assignment")
                entries[key] = parse_value(value, line_no)
    except (OSError, UnicodeError):
        raise ContractError("could not read UTF-8 input") from None
    return entries


@dataclass(frozen=True)
class Comparison:
    missing: tuple[str, ...]
    extra: tuple[str, ...]
    empty: tuple[str, ...]


def compare(template: dict[str, bool], actual: dict[str, bool]) -> Comparison:
    return Comparison(
        tuple(sorted(template.keys() - actual.keys())),
        tuple(sorted(actual.keys() - template.keys())),
        tuple(sorted(key for key in template.keys() & actual.keys() if actual[key])),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare dotenv key contracts locally; never print values.",
    )
    parser.add_argument("template", type=Path, help="dotenv template (e.g. .env.example)")
    parser.add_argument("actual", type=Path, help="local dotenv file (e.g. .env)")
    parser.add_argument("--ignore-extra", action="store_true", help="extra local keys do not fail validation")
    parser.add_argument("--require-nonempty", action="store_true", help="literal empty template keys fail validation")
    parser.add_argument("--show-keys", action="store_true",
                        help="show names of differing keys; default reports counts only")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    parsed = []
    for kind, path in (("template", args.template), ("actual", args.actual)):
        try:
            parsed.append(parse_env(path))
        except ContractError as exc:
            print(f"env-contract-check: {kind}: {exc}", file=sys.stderr)
            return 2
    template, actual = parsed
    result = compare(template, actual)
    print(f"template={len(template)} actual={len(actual)} "
          f"missing={len(result.missing)} extra={len(result.extra)} empty={len(result.empty)}")
    if args.show_keys:
        for category, keys in (("missing", result.missing), ("extra", result.extra), ("empty", result.empty)):
            for key in keys:
                print(f"{category}: {key}")
    different = bool(result.missing or (result.extra and not args.ignore_extra)
                     or (result.empty and args.require_nonempty))
    print("FAIL" if different else "PASS")
    return int(different)


if __name__ == "__main__":
    raise SystemExit(main())
