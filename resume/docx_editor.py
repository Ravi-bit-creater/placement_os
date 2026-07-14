"""
docx_editor.py
--------------
Applies approved edit-wizard suggestions directly to the ORIGINAL uploaded
.docx file, preserving its formatting (fonts, styles, layout) instead of
generating a brand-new plain document.

Strategy:
  - Walk every paragraph in the original document.
  - If a paragraph's combined run text contains the "original" snippet for an
    edit, replace it in-place by rewriting the first run's text (which keeps
    that run's font/bold/italic/size) and clearing any trailing runs in the
    same paragraph so nothing is duplicated.
  - Edits that have no literal match anywhere in the document (this can
    happen for "section-level" suggestions, which describe a section as a
    whole rather than quoting one exact line) are appended at the end of the
    document as a clearly labeled "Additional Notes" section, styled to match
    the document's existing body text.
"""

from docx import Document
from pathlib import Path
from typing import List, Dict


def _paragraph_text(paragraph) -> str:
    return "".join(run.text for run in paragraph.runs)


def _replace_in_paragraph(paragraph, original: str, final: str) -> bool:
    """
    Replace `original` substring with `final` inside a paragraph, preserving
    the formatting of the paragraph's first run.
    Returns True if a replacement happened.
    """
    full_text = _paragraph_text(paragraph)
    if not original or original not in full_text:
        return False

    if not paragraph.runs:
        return False

    new_text = full_text.replace(original, final)

    # Keep the first run's formatting, write the full new text into it,
    # and blank out any subsequent runs in that paragraph so we don't get
    # duplicated / stray fragments.
    first_run = paragraph.runs[0]
    first_run.text = new_text
    for run in paragraph.runs[1:]:
        run.text = ""

    return True


def _replace_in_tables(doc, original: str, final: str) -> bool:
    """Some resumes are laid out with tables (e.g. two-column templates).
    Check table cell paragraphs too."""
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    if _replace_in_paragraph(paragraph, original, final):
                        return True
    return False


def apply_edits_to_docx(original_path: Path, edits: List[Dict[str, str]], output_path: Path) -> Dict[str, list]:
    """
    edits: [{ "original": "...", "final": "..." }, ...]

    Applies each edit to the first paragraph (body or table cell) where a
    literal match is found. Edits with no literal match are appended as a
    labeled addendum at the end of the document.

    Returns a summary dict: {"applied": [...], "unmatched": [...]}
    """
    doc = Document(str(original_path))
    applied, unmatched = [], []

    for edit in edits:
        original = (edit.get("original") or "").strip()
        final = (edit.get("final") or "").strip()
        if not final:
            continue

        matched = False

        # Try main body paragraphs first
        for paragraph in doc.paragraphs:
            if _replace_in_paragraph(paragraph, original, final):
                matched = True
                break

        # Fall back to table cells (two-column / templated resumes)
        if not matched:
            matched = _replace_in_tables(doc, original, final)

        if matched:
            applied.append(original)
        else:
            unmatched.append(edit)

    # Anything that didn't literally match gets appended as a clearly
    # labeled addendum, using the document's existing body style so it
    # doesn't look visually out of place.
    if unmatched:
        base_style = doc.paragraphs[-1].style if doc.paragraphs else None

        doc.add_paragraph("")  # spacer
        heading = doc.add_paragraph("Additional Notes")
        if heading.runs:
            heading.runs[0].bold = True

        for edit in unmatched:
            final_text = (edit.get("final") or "").strip()
            if final_text:
                doc.add_paragraph(final_text, style=base_style)

    doc.save(str(output_path))
    return {
        "applied": applied,
        "unmatched": [e.get("original", "") for e in unmatched],
    }