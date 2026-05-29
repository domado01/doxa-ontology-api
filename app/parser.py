"""Normalize DoXA's raw output into a `ParsedDocument`.

DoXA's exact JSON schema is defined by the in-house SDK. This module makes
a tolerant best-effort mapping and documents the assumed shape below. When
you wire up the real DoXA, adjust the field names here to match.

Assumed DoXA shape (adjust as needed)::

    {
      "doc_type": "pptx" | "docx",
      "title": "...",
      "metadata": { "author": "...", ... },
      "sections": [
        {
          "title": "...",
          "level": 1,
          "page": 1,
          "elements": [
            {"type": "heading|paragraph|list_item|table|image",
             "text": "...",
             "level": 2,
             "table": {"rows": [["a","b"], ["c","d"]]}}
          ]
        }
      ]
    }
"""

from __future__ import annotations

from typing import Any

from .models import (
    DocElement,
    DocSection,
    DocType,
    ElementType,
    ParsedDocument,
    TableData,
)

_ELEMENT_ALIASES = {
    "heading": ElementType.heading,
    "title": ElementType.heading,
    "paragraph": ElementType.paragraph,
    "text": ElementType.paragraph,
    "list_item": ElementType.list_item,
    "list": ElementType.list_item,
    "bullet": ElementType.list_item,
    "table": ElementType.table,
    "image": ElementType.image,
    "figure": ElementType.image,
}


def _coerce_element_type(raw: str | None) -> ElementType:
    return _ELEMENT_ALIASES.get((raw or "").strip().lower(), ElementType.paragraph)


def _coerce_table(raw: Any) -> TableData | None:
    if not raw:
        return None
    rows = raw.get("rows") if isinstance(raw, dict) else raw
    if not isinstance(rows, list):
        return None
    norm_rows = [[str(c) for c in row] for row in rows if isinstance(row, list)]
    n_cols = max((len(r) for r in norm_rows), default=0)
    return TableData(rows=norm_rows, n_rows=len(norm_rows), n_cols=n_cols)


def _coerce_doc_type(raw: str | None) -> DocType:
    value = (raw or "").strip().lower()
    if value in ("pptx", "ppt", "powerpoint"):
        return DocType.pptx
    if value in ("docx", "doc", "word"):
        return DocType.docx
    return DocType.unknown


def normalize_doxa(raw: dict, *, doc_id: str, source_filename: str) -> ParsedDocument:
    sections: list[DocSection] = []
    for s_idx, raw_section in enumerate(raw.get("sections", []) or []):
        elements: list[DocElement] = []
        for e_idx, raw_el in enumerate(raw_section.get("elements", []) or []):
            etype = _coerce_element_type(raw_el.get("type"))
            elements.append(
                DocElement(
                    type=etype,
                    text=str(raw_el.get("text", "") or ""),
                    order=e_idx,
                    level=raw_el.get("level"),
                    table=_coerce_table(raw_el.get("table")) if etype == ElementType.table else None,
                    extra={k: v for k, v in raw_el.items()
                           if k not in {"type", "text", "level", "table"}},
                )
            )
        sections.append(
            DocSection(
                title=str(raw_section.get("title", "") or ""),
                level=int(raw_section.get("level", 1) or 1),
                order=s_idx,
                page=raw_section.get("page"),
                elements=elements,
            )
        )

    return ParsedDocument(
        doc_id=doc_id,
        source_filename=source_filename,
        doc_type=_coerce_doc_type(raw.get("doc_type")),
        title=str(raw.get("title", "") or ""),
        metadata=dict(raw.get("metadata", {}) or {}),
        sections=sections,
    )
