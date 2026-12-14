"""Small read-only XLSX reader for the pinned Nature source-data workbooks."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any


MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CELL_RE = re.compile(r"([A-Z]+)([0-9]+)")


def _column_index(reference: str) -> int:
    match = CELL_RE.fullmatch(reference)
    if match is None:
        raise ValueError(f"invalid XLSX cell reference {reference!r}")
    value = 0
    for character in match.group(1):
        value = 26 * value + ord(character) - ord("A") + 1
    return value - 1


def _text(node: ET.Element) -> str:
    return "".join(child.text or "" for child in node.iter(f"{{{MAIN_NS}}}t"))


def _value(cell: ET.Element, shared: list[str]) -> Any:
    cell_type = cell.attrib.get("t")
    if cell_type == "inlineStr":
        inline = cell.find(f"{{{MAIN_NS}}}is")
        return None if inline is None else _text(inline)
    raw_node = cell.find(f"{{{MAIN_NS}}}v")
    if raw_node is None or raw_node.text is None:
        return None
    raw = raw_node.text
    if cell_type == "s":
        return shared[int(raw)]
    if cell_type in {"str", "e"}:
        return raw
    if cell_type == "b":
        return raw == "1"
    number = float(raw)
    return int(number) if number.is_integer() else number


def read_workbook(path: Path) -> dict[str, list[tuple[Any, ...]]]:
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [_text(item) for item in root.findall(f"{{{MAIN_NS}}}si")]

        rel_root = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        relationships = {
            item.attrib["Id"]: item.attrib["Target"]
            for item in rel_root.findall(f"{{{PKG_REL_NS}}}Relationship")
        }
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        result: dict[str, list[tuple[Any, ...]]] = {}
        for sheet in workbook.findall(f".//{{{MAIN_NS}}}sheet"):
            name = sheet.attrib["name"]
            target = relationships[sheet.attrib[f"{{{REL_NS}}}id"]]
            member = "xl/" + target.lstrip("/")
            sheet_root = ET.fromstring(archive.read(member))
            rows: list[dict[int, Any]] = []
            width = 0
            for row in sheet_root.findall(f".//{{{MAIN_NS}}}row"):
                values: dict[int, Any] = {}
                for cell in row.findall(f"{{{MAIN_NS}}}c"):
                    index = _column_index(cell.attrib["r"])
                    values[index] = _value(cell, shared)
                    width = max(width, index + 1)
                rows.append(values)
            result[name] = [
                tuple(values.get(index) for index in range(width)) for values in rows
            ]
        return result
