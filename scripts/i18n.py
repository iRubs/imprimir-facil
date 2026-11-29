#!/usr/bin/env python3
"""Extrae textos gettext y de widgets; compila un catálogo inicial sin msgfmt."""

import ast
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compile_mo(messages: dict[str, str], destination: Path):
    messages = dict(sorted(messages.items()))
    originals = [s.encode() for s in messages]
    translations = [s.encode() for s in messages.values()]
    count = len(messages)
    offset = 28 + 16 * count
    original_blob = b"\0".join(originals) + b"\0"
    translation_offset = offset + len(original_blob)
    data = struct.pack("<7I", 0x950412DE, 0, count, 28, 28 + count * 8, 0, 0)
    for texts, start in [(originals, offset), (translations, translation_offset)]:
        for item in texts:
            data += struct.pack("<2I", len(item), start)
            start += len(item) + 1
    data += original_blob + b"\0".join(translations) + b"\0"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)


def main():
    strings = set()
    for file in (ROOT / "src").rglob("*.py"):
        tree = ast.parse(file.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else getattr(node.func, "attr", "")
            )
            index = 1 if name == "add_field" else 0
            if (
                name in {"_", "label", "button", "check", "UserError", "add_field"}
                and len(node.args) > index
            ):
                value = node.args[index]
                if (
                    isinstance(value, ast.Constant)
                    and isinstance(value.value, str)
                    and value.value
                ):
                    strings.add(value.value)
    header = 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n\n'
    (ROOT / "po/imprimirfacil.pot").write_text(
        header
        + "\n\n".join(
            f'msgid {json.dumps(s, ensure_ascii=False)}\nmsgstr ""'
            for s in sorted(strings)
        )
        + "\n"
    )
    english = json.loads((ROOT / "po/en.json").read_text())
    english[""] = (
        "Content-Type: text/plain; charset=UTF-8\nLanguage: en\nPlural-Forms: nplurals=2; plural=(n != 1);\n"
    )
    compile_mo(english, ROOT / "data/locale/en/LC_MESSAGES/imprimirfacil.mo")


if __name__ == "__main__":
    main()
