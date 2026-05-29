"""Generate sample PPTX/DOCX in-memory, run the full pipeline, print RDF."""
import io

from docx import Document as Docx
from pptx import Presentation
from pptx.util import Inches

from app import fallback_parser
from app.ontology import OntologyBuilder, serialize


def make_pptx() -> bytes:
    prs = Presentation()
    layout = prs.slide_layouts[1]  # title + content
    slide = prs.slides.add_slide(layout)
    slide.shapes.title.text = "Quarterly Report"
    body = slide.placeholders[1].text_frame
    body.text = "Revenue grew 20%"
    body.add_paragraph().text = "Costs stable"
    # second slide with a table
    slide2 = prs.slides.add_slide(prs.slide_layouts[5])
    slide2.shapes.title.text = "Numbers"
    tbl = slide2.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    tbl.cell(0, 0).text = "Q1"
    tbl.cell(0, 1).text = "Q2"
    tbl.cell(1, 0).text = "100"
    tbl.cell(1, 1).text = "120"
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def make_docx() -> bytes:
    doc = Docx()
    doc.add_heading("Project Plan", level=1)
    doc.add_paragraph("This document describes the plan.")
    doc.add_heading("Tasks", level=2)
    doc.add_paragraph("Design", style="List Bullet")
    doc.add_paragraph("Build", style="List Bullet")
    t = doc.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "Phase"
    t.cell(0, 1).text = "Owner"
    t.cell(1, 0).text = "Design"
    t.cell(1, 1).text = "Alice"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def run(name: str, content: bytes, filename: str) -> None:
    b = OntologyBuilder("http://example.org/doxa/", "http://example.org/doxa/ontology#")
    parsed = fallback_parser.parse_bytes(content, doc_id="testdoc", filename=filename)
    g = b.build(parsed)
    print(f"\n===== {name} =====")
    print(f"sections={len(parsed.sections)} elements={parsed.n_elements} triples={len(g)}")
    ttl, media, ext = serialize(g, "turtle")
    print(ttl[:900])
    # also confirm json-ld and xml serialize without error
    for fmt in ("json-ld", "xml", "nt"):
        serialize(g, fmt)
    print(f"[ok] json-ld / xml / nt serialized cleanly")


if __name__ == "__main__":
    run("PPTX", make_pptx(), "deck.pptx")
    run("DOCX", make_docx(), "report.docx")
    print("\nALL OK")
