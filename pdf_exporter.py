"""
Generador de informes PDF profesionales para los análisis y reportes ROS del Agente AML.
"""

import datetime
import re
from typing import List, Optional

from fpdf import FPDF


def _clean_text(text: str) -> str:
    """Normaliza caracteres Unicode/Markdown para fuentes estándar de PDF (Latin-1)."""
    if not text:
        return ""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2026": "...",
        "\u00a0": " ",
        "\t": "    ",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "ignore").decode("latin-1")


def _strip_md_inline(text: str) -> str:
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    return _clean_text(text).strip()


def _fit_text(pdf: FPDF, text: str, max_width: float) -> str:
    """Recorta texto para que quepa en max_width sin desbordar la celda."""
    if max_width <= 4:
        return ""
    if pdf.get_string_width(text) <= max_width - 2:
        return text
    ellipsis = "..."
    avail = max_width - 2 - pdf.get_string_width(ellipsis)
    if avail <= 0:
        return ""
    out = []
    w = 0.0
    for ch in text:
        cw = pdf.get_string_width(ch)
        if w + cw > avail:
            break
        out.append(ch)
        w += cw
    return "".join(out) + ellipsis


def _safe_multicell(
    pdf: FPDF,
    text: str,
    h: float = 5.4,
    indent: float = 0.0,
    border: int = 0,
    fill: bool = False,
):
    """Escribe un bloque de texto reiniciando siempre X y calculando ancho explícito."""
    x = pdf.l_margin + indent
    width = max(20.0, pdf.w - pdf.r_margin - x)
    pdf.set_x(x)
    pdf.multi_cell(
        w=width,
        h=h,
        text=text or " ",
        border=border,
        fill=fill,
        new_x="LMARGIN",
        new_y="NEXT",
        wrapmode="CHAR",
    )


class AMLReportPDF(FPDF):
    def __init__(self, report_title: str = "INFORME DE ANALISIS AML / CFT"):
        super().__init__()
        self.report_title = _clean_text(report_title)
        self.generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def header(self):
        self.set_fill_color(15, 23, 42)
        self.rect(0, 0, 210, 24, "F")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 13)
        self.set_xy(12, 6)
        self.cell(
            186,
            6,
            _fit_text(self, self.report_title, 186),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(148, 163, 184)
        self.set_x(12)
        self.cell(
            186,
            5,
            f"Agente AML (Modo Solo Lectura)  |  Fecha: {self.generated_at}  |  CONFIDENCIAL - USO INTERNO",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_text_color(30, 41, 59)
        self.set_y(28)
        self.set_x(self.l_margin)

    def footer(self):
        self.set_y(-14)
        self.set_draw_color(203, 213, 225)
        self.line(12, self.get_y(), 198, self.get_y())
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.set_x(12)
        self.cell(
            186,
            8,
            f"Documento confidencial de cumplimiento AML/CFT  -  Pagina {self.page_no()}/{{nb}}",
            align="C",
        )


def _render_table(pdf: FPDF, table_lines: List[str]):
    rows = []
    for line in table_lines:
        stripped = line.strip().strip("|")
        cells = [_strip_md_inline(c) for c in stripped.split("|")]
        if all(re.fullmatch(r"[:\-\s]*", c) for c in cells):
            continue
        rows.append(cells)

    if not rows:
        return

    num_cols = max(len(r) for r in rows)
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    col_w = usable_w / max(num_cols, 1)
    font_size = 7.5 if num_cols <= 6 else 6.5

    pdf.ln(2)
    for idx, row in enumerate(rows):
        is_header = idx == 0
        if is_header:
            pdf.set_fill_color(30, 41, 59)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", font_size)
        else:
            fill = idx % 2 == 0
            pdf.set_fill_color(241, 245, 249) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.set_text_color(30, 41, 59)
            pdf.set_font("Helvetica", "", font_size)

        padded = row + [""] * (num_cols - len(row))
        row_h = 6.5

        if pdf.get_y() + row_h > 275:
            pdf.add_page()

        x_start = pdf.l_margin
        y_start = pdf.get_y()
        for c_idx, cell_txt in enumerate(padded):
            pdf.set_xy(x_start + c_idx * col_w, y_start)
            fitted = _fit_text(pdf, cell_txt, col_w)
            pdf.cell(col_w, row_h, fitted, border=1, fill=True)
        pdf.set_xy(x_start, y_start + row_h)

    pdf.set_x(pdf.l_margin)
    pdf.ln(3)


def generate_aml_pdf(
    markdown_content: str,
    title: str = "INFORME DE CUMPLIMIENTO AML / CFT",
    tools_used: Optional[List[str]] = None,
) -> bytes:
    """Convierte un informe Markdown del Agente AML en bytes de un archivo PDF."""
    pdf = AMLReportPDF(report_title=title)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_left_margin(12)
    pdf.set_right_margin(12)
    pdf.add_page()

    if tools_used:
        pdf.set_fill_color(241, 245, 249)
        pdf.set_draw_color(203, 213, 225)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_text_color(51, 65, 85)
        tools_str = _clean_text(", ".join(tools_used))
        _safe_multicell(
            pdf,
            f"Trazabilidad de Auditoria (Herramientas consultadas): {tools_str}",
            h=5.5,
            border=1,
            fill=True,
        )
        pdf.ln(3)

    lines = markdown_content.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if stripped.startswith("|") and "|" in stripped[1:]:
            table_block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_block.append(lines[i])
                i += 1
            _render_table(pdf, table_block)
            continue

        if not stripped:
            pdf.ln(2.5)
            i += 1
            continue

        if stripped.startswith("### "):
            pdf.set_font("Helvetica", "B", 11)
            pdf.set_text_color(3, 105, 161)
            _safe_multicell(pdf, _strip_md_inline(stripped[4:]), h=6)
            pdf.ln(1)
        elif stripped.startswith("## "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 12.5)
            pdf.set_text_color(15, 23, 42)
            _safe_multicell(pdf, _strip_md_inline(stripped[3:]), h=7)
            pdf.set_draw_color(56, 189, 248)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(2)
        elif stripped.startswith("# "):
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 14)
            pdf.set_text_color(15, 23, 42)
            _safe_multicell(pdf, _strip_md_inline(stripped[2:]), h=8)
            pdf.ln(2)
        elif stripped.startswith(("- ", "* ")):
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 41, 59)
            _safe_multicell(pdf, f"- {_strip_md_inline(stripped[2:])}", h=5.2, indent=4)
        elif re.match(r"^\d+\.\s+", stripped):
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 41, 59)
            _safe_multicell(pdf, _strip_md_inline(stripped), h=5.2, indent=4)
        elif stripped.startswith("---"):
            pdf.set_draw_color(203, 213, 225)
            pdf.line(pdf.l_margin, pdf.get_y() + 2, pdf.w - pdf.r_margin, pdf.get_y() + 2)
            pdf.ln(5)
        else:
            pdf.set_font("Helvetica", "", 9.5)
            pdf.set_text_color(30, 41, 59)
            _safe_multicell(pdf, _strip_md_inline(stripped), h=5.4)

        i += 1

    return bytes(pdf.output())
