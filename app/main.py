"""FastAPI app: upload a PPTX/DOCX, get back an RDF/OWL ontology."""

from __future__ import annotations

import uuid

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response

from . import fallback_parser, parser
from .config import get_settings
from .doxa_client import DoxaClient, DoxaError
from .models import ParsedDocument
from .ontology import FORMAT_MAP, OntologyBuilder, serialize

app = FastAPI(
    title="DoXA Ontology API",
    version="0.1.0",
    description="Parse unstructured MS Office documents (PPTX/DOCX) into an RDF/OWL ontology.",
)

_ALLOWED_EXT = (".pptx", ".docx")


def _builder() -> OntologyBuilder:
    s = get_settings()
    return OntologyBuilder(s.ontology_base_uri, s.ontology_namespace)


async def _parse_to_document(
    content: bytes, filename: str, engine: str
) -> ParsedDocument:
    settings = get_settings()
    doc_id = uuid.uuid4().hex
    mode = engine if engine != "auto" else settings.doxa_mode

    if mode == "fallback":
        return fallback_parser.parse_bytes(content, doc_id=doc_id, filename=filename)

    client = DoxaClient(settings)
    raw = await client.parse(content, filename)
    return parser.normalize_doxa(raw, doc_id=doc_id, source_filename=filename)


def _validate_upload(file: UploadFile) -> None:
    name = (file.filename or "").lower()
    if not name.endswith(_ALLOWED_EXT):
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Allowed: {', '.join(_ALLOWED_EXT)}",
        )


@app.get("/")
def root() -> dict:
    settings = get_settings()
    return {
        "service": "DoXA Ontology API",
        "version": app.version,
        "doxa_mode": settings.doxa_mode,
        "supported_inputs": list(_ALLOWED_EXT),
        "supported_formats": sorted(FORMAT_MAP),
        "endpoints": {
            "POST /parse": "Upload a document, get ontology + stats as JSON.",
            "POST /parse/download": "Upload a document, download the serialized ontology file.",
        },
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/parse")
async def parse_document(
    file: UploadFile = File(...),
    format: str = Query("turtle", description="Output RDF serialization."),
    engine: str = Query("auto", description="auto | fallback | rest | sdk"),
) -> JSONResponse:
    _validate_upload(file)
    if format.strip().lower() not in FORMAT_MAP:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {format!r}")

    content = await file.read()
    try:
        doc = await _parse_to_document(content, file.filename, engine)
    except DoxaError as exc:
        raise HTTPException(status_code=502, detail=f"DoXA error: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    graph = _builder().build(doc)
    text, media_type, _ = serialize(graph, format)

    return JSONResponse(
        {
            "doc_id": doc.doc_id,
            "source_filename": doc.source_filename,
            "doc_type": doc.doc_type.value,
            "title": doc.title,
            "engine": engine if engine != "auto" else get_settings().doxa_mode,
            "format": format.strip().lower(),
            "media_type": media_type,
            "stats": {
                "sections": len(doc.sections),
                "elements": doc.n_elements,
                "triples": len(graph),
            },
            "ontology": text,
        }
    )


@app.post("/parse/download")
async def parse_document_download(
    file: UploadFile = File(...),
    format: str = Query("turtle", description="Output RDF serialization."),
    engine: str = Query("auto", description="auto | fallback | rest | sdk"),
) -> Response:
    _validate_upload(file)
    content = await file.read()
    try:
        doc = await _parse_to_document(content, file.filename, engine)
    except DoxaError as exc:
        raise HTTPException(status_code=502, detail=f"DoXA error: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    graph = _builder().build(doc)
    try:
        text, media_type, ext = serialize(graph, format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return Response(
        content=text,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{doc.doc_id}.{ext}"'
        },
    )
