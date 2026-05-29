# DoXA Ontology API

Parse unstructured MS Office documents (**PPTX**, **DOCX**) into an
**RDF/OWL ontology** and serve it over a **FastAPI** web API.

```
upload (.pptx/.docx)
      │
      ▼
 DoXA adapter ──► raw structure ─┐
 (rest / sdk)                    │
                                 ├─► ParsedDocument ─► OntologyBuilder ─► RDF graph ─► .ttl / .rdf / .jsonld
 fallback parser ───────────────┘
 (python-pptx / python-docx)
```

## Layout

| File | Purpose |
|------|---------|
| `app/main.py` | FastAPI app and HTTP endpoints |
| `app/config.py` | Settings (DoXA mode, IRIs) via env / `.env` |
| `app/doxa_client.py` | **DoXA integration point** — wire your SDK/REST here |
| `app/parser.py` | Normalize DoXA's raw output into `ParsedDocument` |
| `app/fallback_parser.py` | Built-in PPTX/DOCX parser (works without DoXA) |
| `app/ontology.py` | `ParsedDocument` → rdflib `Graph` + serialization |
| `app/models.py` | Engine-agnostic document model |

## Setup

```powershell
cd doxa-ontology-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive Swagger UI.

## Usage

```powershell
# Get ontology (Turtle) + stats as JSON
curl.exe -F "file=@deck.pptx" "http://127.0.0.1:8000/parse?format=turtle"

# Download as an RDF/XML file
curl.exe -F "file=@report.docx" "http://127.0.0.1:8000/parse/download?format=xml" -o report.rdf
```

`format`: `turtle` (default), `xml`, `json-ld`, `nt`, `n3`.

## Wiring up DoXA

The fallback parser runs by default so you can test immediately. To use the
real DoXA, set `DOXA_MODE` in `.env` and edit `app/doxa_client.py`:

- **`DOXA_MODE=rest`** — set `DOXA_BASE_URL` / `DOXA_API_KEY`, then adjust the
  endpoint path, file field name, and auth header in `DoxaClient._parse_rest`.
- **`DOXA_MODE=sdk`** — fill in `DoxaClient._parse_sdk` with your SDK call.

Either way, return DoXA's raw dict; align field names in
`app/parser.py::normalize_doxa` with DoXA's actual schema (documented at the
top of that file).

## Ontology vocabulary

Namespace: `http://example.org/doxa/ontology#` (`doxa:`)

Classes: `Document`, `Section`, `Element` (`Heading`, `Paragraph`, `ListItem`,
`Table`, `Image`), `TableRow`, `TableCell`.

Key properties: `hasSection`, `hasElement`, `hasRow`, `hasCell`, `partOf`,
`text`, `title` (dcterms), `order`, `level`, `pageNumber`, `cellValue`.
