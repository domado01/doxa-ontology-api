"""Built-in parser using python-pptx / python-docx.

Lets the API work end-to-end before DoXA is wired up, and serves as a
local reference for the normalized `ParsedDocument` shape.
"""

from __future__ import annotations

import io

from docx import Document as DocxDocument
from docx.document import Document as _DocxDocumentCls
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pptx import Presentation

from .models import (
    DocElement,
    DocSection,
    DocType,
    ElementType,
    ParsedDocument,
    TableData,
)


def parse_bytes(content: bytes, *, doc_id: str, filename: str) -> ParsedDocument:
    lower = filename.lower()
    if lower.endswith(".pptx"):
        return _parse_pptx(content, doc_id=doc_id, filename=filename)
    if lower.endswith(".docx"):
        return _parse_docx(content, doc_id=doc_id, filename=filename)
    raise ValueError(f"Unsupported file type for fallback parser: {filename!r}")


# --------------------------------------------------------------------------- #
# PPTX
# --------------------------------------------------------------------------- #
def _parse_pptx(content: bytes, *, doc_id: str, filename: str) -> ParsedDocument:
    prs = Presentation(io.BytesIO(content))
    sections: list[DocSection] = []

    for slide_idx, slide in enumerate(prs.slides, start=1):
        title_shape = slide.shapes.title
        slide_title = ""
        if title_shape is not None and title_shape.has_text_frame:
            slide_title = title_shape.text.strip()

        section = DocSection(
            title=slide_title or f"Slide {slide_idx}",
            level=1,
            order=slide_idx - 1,
            page=slide_idx,
        )

        order = 0
        for shape in slide.shapes:
            if shape.has_table:
                rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
                n_cols = max((len(r) for r in rows), default=0)
                section.elements.append(
                    DocElement(
                        type=ElementType.table,
                        order=order,
                        table=TableData(rows=rows, n_rows=len(rows), n_cols=n_cols),
                    )
                )
                order += 1
            elif shape.has_text_frame:
                if title_shape is not None and shape is title_shape:
                    continue  # already captured as the section title
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if not text:
                        continue
                    etype = (
                        ElementType.list_item
                        if (para.level or 0) > 0
                        else ElementType.paragraph
                    )
                    section.elements.append(
                        DocElement(type=etype, text=text, order=order, level=para.level)
                    )
                    order += 1

        sections.append(section)

    title = sections[0].title if sections else filename
    return ParsedDocument(
        doc_id=doc_id,
        source_filename=filename,
        doc_type=DocType.pptx,
        title=title,
        metadata={"slide_count": len(sections)},
        sections=sections,
    )


# --------------------------------------------------------------------------- #
# DOCX
# --------------------------------------------------------------------------- #
def _iter_block_items(document: _DocxDocumentCls):
    """Yield Paragraph and Table objects in document order."""
    body = document.element.body
    for child in body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, document)
        elif isinstance(child, CT_Tbl):
            yield Table(child, document)


def _parse_docx(content: bytes, *, doc_id: str, filename: str) -> ParsedDocument:
    document = DocxDocument(io.BytesIO(content))
    sections: list[DocSection] = []
    current: DocSection | None = None
    order = 0

    def ensure_section() -> DocSection:
        nonlocal current, order
        if current is None:
            current = DocSection(title="", level=1, order=len(sections))
            sections.append(current)
            order = 0
        return current

    for block in _iter_block_items(document):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            style = (block.style.name or "") if block.style else ""

            if style.startswith("Heading") or style == "Title":
                level = 1
                if style.startswith("Heading"):
                    try:
                        level = int(style.split()[-1])
                    except ValueError:
                        level = 1
                current = DocSection(title=text, level=level, order=len(sections))
                sections.append(current)
                order = 0
                continue

            if not text:
                continue
            section = ensure_section()
            etype = (
                ElementType.list_item
                if style.startswith("List")
                else ElementType.paragraph
            )
            section.elements.append(
                DocElement(type=etype, text=text, order=order)
            )
            order += 1
        else:  # Table
            section = ensure_section()
            rows = [[cell.text for cell in row.cells] for row in block.rows]
            n_cols = max((len(r) for r in rows), default=0)
            section.elements.append(
                DocElement(
                    type=ElementType.table,
                    order=order,
                    table=TableData(rows=rows, n_rows=len(rows), n_cols=n_cols),
                )
            )
            order += 1

    if not sections:
        sections.append(DocSection(title="", level=1, order=0))

    core = document.core_properties
    metadata = {
        k: v
        for k, v in {
            "author": core.author,
            "created": core.created.isoformat() if core.created else None,
            "modified": core.modified.isoformat() if core.modified else None,
        }.items()
        if v
    }
    title = core.title or (sections[0].title if sections else "") or filename

    return ParsedDocument(
        doc_id=doc_id,
        source_filename=filename,
        doc_type=DocType.docx,
        title=title,
        metadata=metadata,
        sections=sections,
    )
