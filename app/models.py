"""Normalized, engine-agnostic document model.

Both the DoXA adapter and the fallback parser produce a `ParsedDocument`,
which the ontology builder then turns into RDF. Keeping a single internal
shape means the rest of the pipeline does not care which parser ran.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class DocType(str, Enum):
    pptx = "pptx"
    docx = "docx"
    unknown = "unknown"


class ElementType(str, Enum):
    heading = "heading"
    paragraph = "paragraph"
    list_item = "list_item"
    table = "table"
    image = "image"


class TableData(BaseModel):
    rows: list[list[str]] = Field(default_factory=list)
    n_rows: int = 0
    n_cols: int = 0


class DocElement(BaseModel):
    type: ElementType
    text: str = ""
    order: int = 0
    level: Optional[int] = None
    table: Optional[TableData] = None
    extra: dict[str, Any] = Field(default_factory=dict)


class DocSection(BaseModel):
    title: str = ""
    level: int = 1
    order: int = 0
    page: Optional[int] = None  # slide number (pptx) or logical page (docx)
    elements: list[DocElement] = Field(default_factory=list)


class ParsedDocument(BaseModel):
    doc_id: str
    source_filename: str
    doc_type: DocType = DocType.unknown
    title: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    sections: list[DocSection] = Field(default_factory=list)

    @property
    def n_elements(self) -> int:
        return sum(len(s.elements) for s in self.sections)
