#!/usr/bin/env python3
"""Ekstrak teks dan tabel dari dokumen menjadi Markdown."""
import argparse, csv, subprocess, sys, tempfile
from pathlib import Path


def table(rows):
    rows = [["" if c is None else str(c).replace("\n", " ").replace("|", "/") for c in r] for r in rows]
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return ""
    n = max(map(len, rows))
    rows = [r + [""] * (n - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * n]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def docx_(p):
    from docx import Document
    from docx.table import Table
    out = []
    for block in Document(p).iter_inner_content():
        if isinstance(block, Table):
            out.append(table([[c.text for c in r.cells] for r in block.rows]))
        elif block.text.strip():
            style = block.style.name if block.style is not None else ""
            level = style.split()[-1] if style.startswith("Heading") else ""
            prefix = "#" * int(level) + " " if level.isdigit() else ("- " if style.startswith("List") else "")
            out.append(prefix + block.text)
    return "\n\n".join(out)


def pptx_(p):
    from pptx import Presentation
    out = []

    def walk(shapes):
        for s in shapes:
            if s.shape_type == 6:  # grup
                walk(s.shapes)
            elif s.has_text_frame and s.text_frame.text.strip():
                out.append(s.text_frame.text)
            elif getattr(s, "has_table", False) and s.has_table:
                out.append(table([[c.text for c in r.cells] for r in s.table.rows]))
            elif getattr(s, "has_chart", False) and s.has_chart:
                for plot in s.chart.plots:
                    cats = list(plot.categories)
                    for series in plot.series:
                        out.append(f"Grafik {series.name}:\n" + table([["Kategori", "Nilai"], *zip(cats, series.values)]))

    for i, slide in enumerate(Presentation(p).slides, 1):
        out.append(f"## Slide {i}")
        walk(slide.shapes)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            note = slide.notes_slide.notes_text_frame.text.strip()
            if note:
                out.append("Catatan: " + note)
    return "\n\n".join(out)


def pdf_(p):
    import pdfplumber
    out, empty = [], []
    with pdfplumber.open(p) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            if len(text.strip()) < 20:
                empty.append(i)
            out.append(f"## Halaman {i}\n\n{text}")
            out += [table(t) for t in page.extract_tables()]
    if empty:
        print(f"PERINGATAN: halaman tanpa teks (mungkin scan/gambar): {empty}. Lihat sebagai gambar.", file=sys.stderr)
    return "\n\n".join(out)


def xlsx_(p):
    from openpyxl import load_workbook
    wb = load_workbook(p, data_only=True, read_only=True)
    return "\n\n".join(f"## {ws.title}\n\n" + table(ws.iter_rows(values_only=True)) for ws in wb.worksheets)


def extract(path):
    ext = path.suffix.lower()
    handlers = {".docx": docx_, ".pptx": pptx_, ".pdf": pdf_, ".xlsx": xlsx_, ".xlsm": xlsx_}
    if ext in handlers:
        return handlers[ext](path)
    if ext in {".txt", ".md", ".json"}:
        return path.read_text(encoding="utf-8", errors="replace")
    if ext in {".csv", ".tsv"}:
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as f:
            return table(list(csv.reader(f, delimiter="\t" if ext == ".tsv" else ",")))
    target = {".doc": "docx", ".odt": "docx", ".rtf": "docx", ".html": "docx", ".htm": "docx",
              ".ppt": "pptx", ".odp": "pptx", ".xls": "xlsx", ".ods": "xlsx"}.get(ext)
    if not target:
        raise ValueError(f"format {ext} tidak didukung script ini")
    with tempfile.TemporaryDirectory() as tmp:
        fmt = "docx:MS Word 2007 XML" if target == "docx" else target
        infilter = ["--infilter=HTML (StarWriter)"] if ext in {".html", ".htm"} else []
        subprocess.run(["soffice", "--headless", *infilter, "--convert-to", fmt, "--outdir", tmp, str(path.resolve())],
                       check=True, capture_output=True, timeout=180)
        return extract(next(Path(tmp).glob(f"*.{target}")))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    result = "\n\n".join(f"# Sumber: {f.name}\n\n{extract(f)}" for f in a.files)
    if a.out:
        a.out.write_text(result, encoding="utf-8")
        print(f"{a.out} ({len(result)} karakter)")
    else:
        print(result)
