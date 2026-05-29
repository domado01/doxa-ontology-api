"""Turn a `ParsedDocument` into an RDF/OWL graph with rdflib.

The vocabulary is small and structural: it captures the document tree
(Document -> Section -> Element, plus Table -> Row -> Cell) so the result
can be queried with SPARQL or merged into a larger knowledge graph.
"""

from __future__ import annotations

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

from .models import DocElement, ElementType, ParsedDocument

# rdflib serialization format -> (rdflib name, media type, file extension)
FORMAT_MAP: dict[str, tuple[str, str, str]] = {
    "turtle": ("turtle", "text/turtle", "ttl"),
    "ttl": ("turtle", "text/turtle", "ttl"),
    "xml": ("pretty-xml", "application/rdf+xml", "rdf"),
    "rdfxml": ("pretty-xml", "application/rdf+xml", "rdf"),
    "json-ld": ("json-ld", "application/ld+json", "jsonld"),
    "jsonld": ("json-ld", "application/ld+json", "jsonld"),
    "nt": ("nt", "application/n-triples", "nt"),
    "n3": ("n3", "text/n3", "n3"),
}

_ELEMENT_CLASS = {
    ElementType.heading: "Heading",
    ElementType.paragraph: "Paragraph",
    ElementType.list_item: "ListItem",
    ElementType.table: "Table",
    ElementType.image: "Image",
}


class OntologyBuilder:
    def __init__(self, base_uri: str, namespace: str):
        self.base = base_uri if base_uri.endswith("/") else base_uri + "/"
        self.DOXA = Namespace(namespace)

    # ----- public ------------------------------------------------------- #
    def build(self, doc: ParsedDocument) -> Graph:
        g = Graph()
        g.bind("doxa", self.DOXA)
        g.bind("dcterms", DCTERMS)
        g.bind("owl", OWL)
        self._declare_vocabulary(g)

        doc_uri = self._res(f"document/{doc.doc_id}")
        g.add((doc_uri, RDF.type, self.DOXA.Document))
        g.add((doc_uri, RDF.type, OWL.NamedIndividual))
        if doc.title:
            g.add((doc_uri, DCTERMS.title, Literal(doc.title)))
        g.add((doc_uri, self.DOXA.sourceFilename, Literal(doc.source_filename)))
        g.add((doc_uri, self.DOXA.docType, Literal(doc.doc_type.value)))
        for key, value in doc.metadata.items():
            if value is None:
                continue
            g.add((doc_uri, self.DOXA[f"meta_{key}"], Literal(value)))

        for s_idx, section in enumerate(doc.sections):
            sec_uri = self._res(f"document/{doc.doc_id}/section/{s_idx}")
            g.add((sec_uri, RDF.type, self.DOXA.Section))
            g.add((sec_uri, RDF.type, OWL.NamedIndividual))
            g.add((doc_uri, self.DOXA.hasSection, sec_uri))
            g.add((sec_uri, self.DOXA.partOf, doc_uri))
            g.add((sec_uri, self.DOXA.order, Literal(section.order, datatype=XSD.integer)))
            g.add((sec_uri, self.DOXA.level, Literal(section.level, datatype=XSD.integer)))
            if section.title:
                g.add((sec_uri, DCTERMS.title, Literal(section.title)))
            if section.page is not None:
                g.add((sec_uri, self.DOXA.pageNumber, Literal(section.page, datatype=XSD.integer)))

            for e_idx, element in enumerate(section.elements):
                self._add_element(g, doc.doc_id, s_idx, e_idx, sec_uri, element)

        return g

    # ----- internals ---------------------------------------------------- #
    def _add_element(self, g: Graph, doc_id: str, s_idx: int, e_idx: int,
                     sec_uri: URIRef, element: DocElement) -> None:
        el_uri = self._res(f"document/{doc_id}/section/{s_idx}/element/{e_idx}")
        cls = _ELEMENT_CLASS.get(element.type, "Element")
        g.add((el_uri, RDF.type, self.DOXA[cls]))
        g.add((el_uri, RDF.type, OWL.NamedIndividual))
        g.add((sec_uri, self.DOXA.hasElement, el_uri))
        g.add((el_uri, self.DOXA.partOf, sec_uri))
        g.add((el_uri, self.DOXA.order, Literal(element.order, datatype=XSD.integer)))
        if element.text:
            g.add((el_uri, self.DOXA.text, Literal(element.text)))
        if element.level is not None:
            g.add((el_uri, self.DOXA.level, Literal(element.level, datatype=XSD.integer)))

        if element.type == ElementType.table and element.table is not None:
            g.add((el_uri, self.DOXA.rowCount, Literal(element.table.n_rows, datatype=XSD.integer)))
            g.add((el_uri, self.DOXA.colCount, Literal(element.table.n_cols, datatype=XSD.integer)))
            for r_idx, row in enumerate(element.table.rows):
                row_uri = self._res(
                    f"document/{doc_id}/section/{s_idx}/element/{e_idx}/row/{r_idx}"
                )
                g.add((row_uri, RDF.type, self.DOXA.TableRow))
                g.add((el_uri, self.DOXA.hasRow, row_uri))
                g.add((row_uri, self.DOXA.rowIndex, Literal(r_idx, datatype=XSD.integer)))
                for c_idx, value in enumerate(row):
                    cell_uri = self._res(
                        f"document/{doc_id}/section/{s_idx}/element/{e_idx}/row/{r_idx}/cell/{c_idx}"
                    )
                    g.add((cell_uri, RDF.type, self.DOXA.TableCell))
                    g.add((row_uri, self.DOXA.hasCell, cell_uri))
                    g.add((cell_uri, self.DOXA.colIndex, Literal(c_idx, datatype=XSD.integer)))
                    g.add((cell_uri, self.DOXA.cellValue, Literal(value)))

    def _res(self, path: str) -> URIRef:
        return URIRef(self.base + path)

    def _declare_vocabulary(self, g: Graph) -> None:
        ont = URIRef(str(self.DOXA).rstrip("#"))
        g.add((ont, RDF.type, OWL.Ontology))
        g.add((ont, RDFS.label, Literal("DoXA document ontology")))

        classes = {
            "Document": "A parsed source document.",
            "Section": "A logical section (a slide in PPTX, a heading block in DOCX).",
            "Element": "Base class for content elements.",
            "Heading": "A heading/title text element.",
            "Paragraph": "A paragraph of body text.",
            "ListItem": "A bullet or list item.",
            "Table": "A table element.",
            "TableRow": "A row within a table.",
            "TableCell": "A cell within a table row.",
            "Image": "An image or figure element.",
        }
        for name, comment in classes.items():
            uri = self.DOXA[name]
            g.add((uri, RDF.type, OWL.Class))
            g.add((uri, RDFS.label, Literal(name)))
            g.add((uri, RDFS.comment, Literal(comment)))
        for sub in ("Heading", "Paragraph", "ListItem", "Table", "Image"):
            g.add((self.DOXA[sub], RDFS.subClassOf, self.DOXA.Element))

        object_props = ["hasSection", "hasElement", "hasRow", "hasCell", "partOf"]
        datatype_props = [
            "sourceFilename", "docType", "title", "text", "order", "level",
            "pageNumber", "rowCount", "colCount", "rowIndex", "colIndex", "cellValue",
        ]
        for name in object_props:
            g.add((self.DOXA[name], RDF.type, OWL.ObjectProperty))
        for name in datatype_props:
            g.add((self.DOXA[name], RDF.type, OWL.DatatypeProperty))


def serialize(graph: Graph, fmt: str) -> tuple[str, str, str]:
    """Return (serialized_text, media_type, file_extension)."""
    key = fmt.strip().lower()
    if key not in FORMAT_MAP:
        raise ValueError(
            f"Unsupported format {fmt!r}. Choose one of: {', '.join(sorted(FORMAT_MAP))}"
        )
    rdflib_name, media_type, ext = FORMAT_MAP[key]
    text = graph.serialize(format=rdflib_name)
    return text, media_type, ext
