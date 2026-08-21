from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "docx" / "ClimaSense_Documentacion_Tecnica_Operativa.docx"
DIAGRAMS = ROOT / "output" / "diagramas" / "png"

NAVY = "0B2545"
BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
MUTED = "5B6B7A"
LIGHT_BLUE = "E8EEF5"
LIGHT_GRAY = "F2F4F7"
CALLOUT = "F4F6F9"
CAUTION = "FFF4D6"
RED_FILL = "FFE8E8"
WHITE = "FFFFFF"

TABLE_WIDTH_DXA = 9360
TABLE_INDENT_DXA = 120
CELL_MARGINS_DXA = {"top": 80, "bottom": 80, "start": 120, "end": 120}


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def set_font(run, name="Calibri", size=None, color=None, bold=None, italic=None):
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    if size is not None:
        run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = rgb(color)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_style_font(style, name="Calibri", size=11, color=NAVY, bold=None, italic=None):
    style.font.name = name
    style.font.size = Pt(size)
    style.font.color.rgb = rgb(color)
    if bold is not None:
        style.font.bold = bold
    if italic is not None:
        style.font.italic = italic
    rpr = style._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)


def set_cell_shading(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, margins=CELL_MARGINS_DXA):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.find(qn("w:tcMar"))
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in margins.items():
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_width(cell, width_dxa: int):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(width_dxa))
    tc_w.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_inches: Sequence[float] | None = None):
    table.autofit = False
    tbl = table._tbl
    tbl_pr = tbl.tblPr
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.insert(0, tbl_w)
    tbl_w.set(qn("w:w"), str(TABLE_WIDTH_DXA))
    tbl_w.set(qn("w:type"), "dxa")

    tbl_ind = tbl_pr.find(qn("w:tblInd"))
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), str(TABLE_INDENT_DXA))
    tbl_ind.set(qn("w:type"), "dxa")

    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tbl_pr.append(layout)
    layout.set(qn("w:type"), "fixed")

    if widths_inches is None:
        widths_dxa = [TABLE_WIDTH_DXA // len(table.columns)] * len(table.columns)
        widths_dxa[-1] += TABLE_WIDTH_DXA - sum(widths_dxa)
    else:
        widths_dxa = [int(round(value * 1440)) for value in widths_inches]
        widths_dxa[-1] += TABLE_WIDTH_DXA - sum(widths_dxa)

    grid = tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)

    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            set_cell_width(cell, widths_dxa[idx])
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_before = Pt(0)
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.paragraph_format.line_spacing = 1.1

    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "4")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "CBD5E0")
    return widths_dxa


def set_paragraph_border(paragraph, color=BLUE, size="8", space="4", side="bottom"):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    border = p_bdr.find(qn(f"w:{side}"))
    if border is None:
        border = OxmlElement(f"w:{side}")
        p_bdr.append(border)
    border.set(qn("w:val"), "single")
    border.set(qn("w:sz"), size)
    border.set(qn("w:space"), space)
    border.set(qn("w:color"), color)


def set_paragraph_shading(paragraph, fill):
    p_pr = paragraph._p.get_or_add_pPr()
    shd = p_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        p_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def add_page_field(paragraph):
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)
    set_font(run, size=9, color=MUTED)


def add_numbering_definition(doc, kind: str) -> int:
    numbering = doc.part.numbering_part.element
    abstract_ids = [int(node.get(qn("w:abstractNumId"))) for node in numbering.findall(qn("w:abstractNum"))]
    num_ids = [int(node.get(qn("w:numId"))) for node in numbering.findall(qn("w:num"))]
    abstract_id = max(abstract_ids or [0]) + 1
    num_id = max(num_ids or [0]) + 1

    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), str(abstract_id))
    multi = OxmlElement("w:multiLevelType")
    multi.set(qn("w:val"), "singleLevel")
    abstract.append(multi)
    lvl = OxmlElement("w:lvl")
    lvl.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:start")
    start.set(qn("w:val"), "1")
    lvl.append(start)
    num_fmt = OxmlElement("w:numFmt")
    num_fmt.set(qn("w:val"), "bullet" if kind == "bullet" else "decimal")
    lvl.append(num_fmt)
    lvl_text = OxmlElement("w:lvlText")
    lvl_text.set(qn("w:val"), "•" if kind == "bullet" else "%1.")
    lvl.append(lvl_text)
    lvl_jc = OxmlElement("w:lvlJc")
    lvl_jc.set(qn("w:val"), "left")
    lvl.append(lvl_jc)
    p_pr = OxmlElement("w:pPr")
    tabs = OxmlElement("w:tabs")
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "num")
    tab.set(qn("w:pos"), "540")
    tabs.append(tab)
    p_pr.append(tabs)
    ind = OxmlElement("w:ind")
    ind.set(qn("w:left"), "540")
    ind.set(qn("w:hanging"), "270")
    p_pr.append(ind)
    lvl.append(p_pr)
    if kind == "bullet":
        r_pr = OxmlElement("w:rPr")
        r_fonts = OxmlElement("w:rFonts")
        r_fonts.set(qn("w:ascii"), "Symbol")
        r_fonts.set(qn("w:hAnsi"), "Symbol")
        r_pr.append(r_fonts)
        lvl.append(r_pr)
    abstract.append(lvl)
    numbering.append(abstract)

    num = OxmlElement("w:num")
    num.set(qn("w:numId"), str(num_id))
    abstract_ref = OxmlElement("w:abstractNumId")
    abstract_ref.set(qn("w:val"), str(abstract_id))
    num.append(abstract_ref)
    numbering.append(num)
    return num_id


def apply_numbering(paragraph, num_id: int):
    p_pr = paragraph._p.get_or_add_pPr()
    num_pr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    num_id_node = OxmlElement("w:numId")
    num_id_node.set(qn("w:val"), str(num_id))
    num_pr.append(ilvl)
    num_pr.append(num_id_node)
    p_pr.append(num_pr)


def set_image_alt(inline_shape, title: str, description: str):
    doc_pr = inline_shape._inline.docPr
    doc_pr.set("title", title)
    doc_pr.set("descr", description)


def configure_document(doc: Document):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    set_style_font(normal, size=11, color=NAVY)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for name, size, color, before, after in [
        ("Heading 1", 16, BLUE, 18, 10),
        ("Heading 2", 13, BLUE, 14, 7),
        ("Heading 3", 12, DARK_BLUE, 10, 5),
    ]:
        style = doc.styles[name]
        set_style_font(style, size=size, color=color, bold=True)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.15
        style.paragraph_format.keep_with_next = True

    for list_name in ("List Bullet", "List Number"):
        style = doc.styles[list_name]
        set_style_font(style, size=11, color=NAVY)
        style.paragraph_format.left_indent = Inches(0.375)
        style.paragraph_format.first_line_indent = Inches(-0.188)
        style.paragraph_format.space_after = Pt(4)
        style.paragraph_format.line_spacing = 1.25

    for style_name, size, color in [("Caption", 9, MUTED), ("Subtitle", 14, MUTED)]:
        style = doc.styles[style_name]
        set_style_font(style, size=size, color=color, italic=style_name == "Caption")

    code = doc.styles.add_style("CS Code", 1)
    set_style_font(code, name="Courier New", size=9, color=NAVY)
    code.paragraph_format.left_indent = Inches(0.12)
    code.paragraph_format.right_indent = Inches(0.12)
    code.paragraph_format.space_before = Pt(3)
    code.paragraph_format.space_after = Pt(5)
    code.paragraph_format.line_spacing = 1.05

    header = section.header
    ht = header.add_table(rows=1, cols=2, width=Inches(6.5))
    set_table_geometry(ht, [4.35, 2.15])
    left = ht.cell(0, 0).paragraphs[0]
    left.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = left.add_run("ClimaSense · Documentación técnica y operativa")
    set_font(r, size=8.5, color=MUTED, bold=True)
    right = ht.cell(0, 1).paragraphs[0]
    right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = right.add_run("MVP · Guatemala")
    set_font(r, size=8.5, color=MUTED)
    for cell in ht.row_cells(0):
        set_cell_shading(cell, WHITE)
    hp = header.add_paragraph()
    hp.paragraph_format.space_before = Pt(0)
    hp.paragraph_format.space_after = Pt(0)
    set_paragraph_border(hp, color="CBD5E0", size="4", space="1")

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.space_after = Pt(0)
    r = fp.add_run("Versión 1.0 · 20 de agosto de 2026 · Página ")
    set_font(r, size=9, color=MUTED)
    add_page_field(fp)

    doc.core_properties.title = "ClimaSense — Documentación técnica, funcional y operativa"
    doc.core_properties.subject = "Manual técnico, despliegue Docker/VPS, operación y trazabilidad del MVP"
    doc.core_properties.author = "ClimaSense"
    doc.core_properties.keywords = "ClimaSense, Docker, VPS, LSTM, IRC, API, operación"


def add_para(doc, text: str = "", *, bold_prefix: str | None = None, italic=False, color=NAVY, align=None, after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.25
    if align is not None:
        p.alignment = align
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        set_font(r, size=11, color=color, bold=True)
        r = p.add_run(text[len(bold_prefix):])
        set_font(r, size=11, color=color, italic=italic)
    else:
        r = p.add_run(text)
        set_font(r, size=11, color=color, italic=italic)
    return p


def add_bullet(doc, text: str, num_id: int):
    p = doc.add_paragraph()
    apply_numbering(p, num_id)
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(text)
    set_font(r, size=11, color=NAVY)
    return p


def add_numbered(doc, text: str, num_id: int):
    return add_bullet(doc, text, num_id)


def add_code(doc, text: str):
    p = doc.add_paragraph(style="CS Code")
    set_paragraph_shading(p, LIGHT_GRAY)
    r = p.add_run(text)
    set_font(r, name="Courier New", size=9, color=NAVY)
    return p


def add_callout(doc, label: str, text: str, fill=CALLOUT):
    table = doc.add_table(rows=1, cols=1)
    set_table_geometry(table, [6.5])
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(label + " ")
    set_font(r, size=10.5, color=NAVY, bold=True)
    r = p.add_run(text)
    set_font(r, size=10.5, color=NAVY)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_table(doc, headers: Sequence[str], rows: Iterable[Sequence[str]], widths: Sequence[float] | None = None):
    rows = list(rows)
    table = doc.add_table(rows=1, cols=len(headers))
    set_table_geometry(table, widths)
    for idx, text in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, LIGHT_BLUE)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(text))
        set_font(r, size=9.5, color=NAVY, bold=True)
        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)
    for row in rows:
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            p = cells[idx].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run(str(text))
            set_font(r, size=9.2, color=NAVY)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_figure(doc, filename: str, title: str, alt: str, source: str):
    path = DIAGRAMS / filename
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_together = True
    p.paragraph_format.keep_with_next = True
    shape = p.add_run().add_picture(str(path), width=Inches(6.18))
    set_image_alt(shape, title, alt)
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(0)
    cap.paragraph_format.space_after = Pt(8)
    cap.paragraph_format.keep_with_next = True
    r = cap.add_run(title + ". ")
    set_font(r, size=9, color=MUTED, italic=True, bold=True)
    r = cap.add_run(source)
    set_font(r, size=9, color=MUTED, italic=True)


def add_heading(doc, text: str, level=1):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.keep_with_next = True
    return p


def add_cover(doc: Document):
    for _ in range(4):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run("MANUAL TÉCNICO · FUNCIONAL · OPERATIVO")
    set_font(r, size=11, color=BLUE, bold=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run("ClimaSense")
    set_font(r, size=32, color=NAVY, bold=True)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(26)
    r = p.add_run("Documentación técnica, funcional y operativa")
    set_font(r, size=17, color=DARK_BLUE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(42)
    r = p.add_run("MVP de predicción climática y alertas para cinco departamentos de Guatemala")
    set_font(r, size=11.5, color=MUTED, italic=True)

    metadata = doc.add_table(rows=4, cols=2)
    set_table_geometry(metadata, [1.55, 4.95])
    rows = [
        ("Versión", "1.0"),
        ("Fecha", "20 de agosto de 2026"),
        ("Estado", "Operativo como MVP; LSTM y funcionalidades institucionales avanzadas pendientes de cierre"),
        ("Destino", "Desarrollo local con Docker y despliegue final en VPS Linux"),
    ]
    for i, (label, value) in enumerate(rows):
        set_cell_shading(metadata.cell(i, 0), LIGHT_BLUE)
        p = metadata.cell(i, 0).paragraphs[0]
        r = p.add_run(label)
        set_font(r, size=9.5, color=NAVY, bold=True)
        p = metadata.cell(i, 1).paragraphs[0]
        r = p.add_run(value)
        set_font(r, size=9.5, color=NAVY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(50)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run("Documento generado a partir del código, la configuración, las pruebas y la propuesta académica del repositorio.")
    set_font(r, size=9, color=MUTED, italic=True)
    doc.add_page_break()


def add_content(doc: Document):
    bullet_id = add_numbering_definition(doc, "bullet")
    number_id = add_numbering_definition(doc, "decimal")

    add_heading(doc, "Control documental", 1)
    add_table(doc, ["Elemento", "Detalle"], [
        ("Propósito", "Consolidar en un único documento la guía de uso, arquitectura, datos, ML, API, Docker, VPS, operación, seguridad y trazabilidad del MVP."),
        ("Fuente de verdad", "El comportamiento ejecutable está determinado por el repositorio; la propuesta PDF define objetivos académicos y alcance esperado."),
        ("Criterio de estado", "Implementado = disponible y probado; Parcial = existe una base funcional pero falta cierre o integración; Pendiente = no está implementado."),
        ("Alcance técnico", "Cinco departamentos: Guatemala, Sacatepéquez, Escuintla, Quetzaltenango y Alta Verapaz."),
    ], [1.55, 4.95])
    add_callout(doc, "Importante:", "el servicio ML activo en el entorno documentado usa baseline-persistence porque el directorio models no contiene un artefacto LSTM validado. El pipeline de entrenamiento sí está implementado.", CAUTION)

    add_heading(doc, "Resumen ejecutivo", 1)
    add_para(doc, "ClimaSense es un MVP de baja escala para consultar condiciones meteorológicas, generar predicciones multi-horizonte y clasificar un Índice de Riesgo Climático (IRC) por zona. Está compuesto por servicios Docker separados para frontend, API, ingesta, worker, inferencia ML, PostgreSQL/TimescaleDB/PostGIS y Redis Streams.")
    add_para(doc, "El sistema probado obtiene observaciones actuales de Open-Meteo, conserva históricos horarios de Open-Meteo Archive, valida la calidad de los datos y ejecuta ciclos de predicción. El dashboard muestra mapa, estado actual, IRC, seis horizontes de pronóstico y alertas. La operación está orientada a una VPS Linux económica y no debe declararse como alta disponibilidad multi-nodo.")
    add_heading(doc, "Cómo leer este documento", 2)
    for item in [
        "La sección 2 es la guía rápida para quien utiliza el dashboard.",
        "Las secciones 3 a 7 describen arquitectura, datos, ML y contratos técnicos.",
        "Las secciones 8 a 11 permiten ejecutar, desplegar y operar el sistema.",
        "La sección 12 reúne evidencias de prueba y la sección 13 evita confundir la propuesta con el alcance ejecutable.",
    ]:
        add_bullet(doc, item, bullet_id)

    add_heading(doc, "1. Alcance y estado real", 1)
    add_para(doc, "El MVP cubre la consulta por departamento, la persistencia temporal y geoespacial, el cálculo de IRC, la generación de alertas y la exposición de datos mediante API. La propuesta original contempla capacidades adicionales —panel institucional, notificaciones, WebSocket, API keys y alta disponibilidad— que no deben presentarse como entregadas.")
    add_table(doc, ["Capacidad", "Estado", "Evidencia actual"], [
        ("Dashboard con mapa, estado actual, IRC y seis horizontes", "Implementado", "frontend/src/main.tsx; polling de 60 s."),
        ("Ingesta actual y carga histórica", "Implementado", "Open-Meteo actual y Archive; NASA/OpenWeather opcionales."),
        ("Calidad de datos", "Implementado", "Rangos físicos, flags y elegibilidad para entrenamiento."),
        ("IDW por coordenada", "Implementado", "Endpoint /api/zones/:department/interpolated."),
        ("LSTM multi-horizonte", "Parcial", "Pipeline y arquitectura implementados; artefacto no activo."),
        ("Calibración IRC", "Parcial", "Scripts implementados; faltan eventos confirmados."),
        ("Notificaciones Web Push/SMTP", "Pendiente", "Redis Streams disponible; canales externos no integrados."),
        ("Panel institucional y roles", "Pendiente", "Login bootstrap disponible; middleware/panel pendientes."),
        ("Alta disponibilidad y observabilidad centralizada", "Pendiente", "Compose mononodo; sin réplicas ni failover automático."),
    ], [2.35, 1.0, 3.15])

    add_heading(doc, "2. Guía de usuario", 1)
    add_heading(doc, "2.1 Acceso y pantalla principal", 2)
    add_para(doc, "Abra la URL publicada por Nginx. En entorno local, la dirección habitual es http://localhost; en la VPS debe utilizarse el dominio configurado y HTTPS una vez instalado el terminador TLS. El dashboard consulta la API y actualiza la información aproximadamente cada 60 segundos.")
    for item in [
        "Seleccione un departamento en el mapa o en el selector de zona.",
        "Revise la tarjeta de condición actual: temperatura, precipitación, humedad, viento, presión, nubosidad y UV.",
        "Consulte el IRC y su nivel: green, yellow, orange o red.",
        "Revise los seis horizontes disponibles: 1, 6, 12, 24, 48 y 72 horas.",
        "Use Actualizar datos para solicitar una lectura inmediata cuando necesite confirmar el estado.",
    ]:
        add_bullet(doc, item, bullet_id)
    add_callout(doc, "Interpretación:", "una alerta es una señal de apoyo a la decisión. Debe contrastarse con fuentes oficiales y contexto local; el color no sustituye un protocolo institucional.", CAUTION)
    add_heading(doc, "2.2 Niveles del IRC", 2)
    add_table(doc, ["Score", "Nivel", "Lectura operativa"], [
        ("< 0.25", "green", "Sin riesgo elevado según los umbrales configurados."),
        ("0.25 – < 0.50", "yellow", "Vigilancia y revisión de la tendencia."),
        ("0.50 – < 0.75", "orange", "Atención prioritaria; revisar la fuente y las próximas horas."),
        ("≥ 0.75", "red", "Riesgo alto; activar el protocolo que corresponda."),
    ], [1.2, 1.25, 4.05])
    add_heading(doc, "2.3 Limitaciones visibles para usuarios", 2)
    for item in [
        "El frontend no presenta todavía gráficos históricos ni una visualización de bandas de incertidumbre, aunque la API puede devolver límites de confianza.",
        "La interfaz no administra suscripciones, roles ni canales de notificación externos.",
        "La predicción activa puede ser baseline-persistence hasta que se instale y valide un artefacto LSTM.",
    ]:
        add_bullet(doc, item, bullet_id)

    add_heading(doc, "3. Arquitectura del sistema", 1)
    add_para(doc, "La arquitectura separa las responsabilidades para permitir operación en una sola VPS y una futura evolución independiente de API, ingesta, worker y ML. PostgreSQL y Redis permanecen en la red interna de Docker; solo Nginx publica tráfico al exterior.")
    add_figure(doc, "01-arquitectura-sistema.png", "Figura 1. Arquitectura del MVP", "Diagrama de arquitectura: navegador, Nginx, frontend, API, ingestion, worker, servicio ML, PostgreSQL, Redis y proveedores meteorológicos.", "Diagrama derivado de docker-compose.yml y docs/03-arquitectura.md.")
    add_table(doc, ["Servicio", "Tecnología", "Responsabilidad"], [
        ("edge", "Nginx 1.27 Alpine", "Expone HTTP y enruta /api; entrega el frontend."),
        ("frontend", "React, TypeScript, Vite, Leaflet", "Dashboard PWA, mapa, selección de zona y predicciones."),
        ("api", "Node.js, Express, TypeScript", "Resumen, zonas, predicciones, alertas, calidad, IDW, métricas y login."),
        ("ingestion", "Python", "Consulta proveedores, normaliza, valida y persiste observaciones."),
        ("worker", "Python", "Coordina predicción, IRC, persistencia y publicación de alertas."),
        ("ml", "FastAPI + NumPy", "Carga LSTM validado o ejecuta baseline-persistence."),
        ("training", "TensorFlow, pandas, statsmodels, scikit-learn", "Perfil offline para históricos, STL, entrenamiento y calibración."),
        ("postgres", "PostgreSQL 16 + TimescaleDB + PostGIS", "Persistencia relacional, temporal y geoespacial."),
        ("redis", "Redis 7", "Redis Streams para alertas no verdes."),
    ], [1.2, 2.0, 3.3])

    add_heading(doc, "4. Flujo operativo y modelo de datos", 1)
    add_para(doc, "Por defecto el ciclo de ingesta y predicción se repite cada 900 segundos. La observación se valida antes de considerarse elegible; las rechazadas se conservan para auditoría y no deben entrar al entrenamiento ni a la selección del worker.")
    add_figure(doc, "02-flujo-operativo.png", "Figura 2. Flujo operativo", "Flujo desde proveedor meteorológico hasta calidad, PostgreSQL, worker, ML, IRC, alertas, API, dashboard y Redis.", "Diagrama derivado de los servicios de ingesta/worker y el runbook operativo.")
    add_figure(doc, "03-modelo-datos.png", "Figura 3. Modelo de datos lógico", "Relaciones entre zonas, estaciones, observaciones, predicciones, alertas, configuración IRC, eventos y evaluaciones.", "Diagrama derivado de db/init/001_schema.sql y db/migrations/003_scientific_quality.sql.")
    add_heading(doc, "4.1 Entidades principales", 2)
    add_table(doc, ["Entidad", "Contenido y uso"], [
        ("zones", "Departamentos, centro geográfico, geometría y estado activo."),
        ("stations", "Puntos de observación asociados a una zona y una fuente."),
        ("observations", "Serie temporal con siete variables, payload original y calidad."),
        ("predictions", "Pronósticos por zona, emisión, horizonte, variables y versión de modelo."),
        ("alerts", "Clasificación IRC, score, texto, vigencia y dedupe_key."),
        ("alert_config", "Pesos, umbrales y metadatos de calibración por zona."),
        ("risk_events", "Eventos confirmados usados como base de calibración y evaluación."),
        ("alert_evaluations", "Cruce entre alertas y eventos para medir coincidencia y lead time."),
    ], [1.65, 4.85])

    add_heading(doc, "5. Datos, calidad e ingesta", 1)
    add_heading(doc, "5.1 Fuentes", 2)
    add_table(doc, ["Fuente", "Uso", "Estado"], [
        ("Open-Meteo Forecast", "Observación actual por centro de departamento.", "Activo por defecto."),
        ("Open-Meteo Archive", "Histórico horario para entrenamiento y análisis.", "Implementado; 2021–2025 cargado en el entorno validado."),
        ("NASA POWER", "Observación complementaria.", "Adaptador implementado; desactivado por defecto."),
        ("OpenWeatherMap", "Observación complementaria.", "Requiere API key; desactivado por defecto."),
        ("INSIVUMEH", "Fuente institucional prevista.", "No integrada; requiere acceso y contrato de datos."),
    ], [1.75, 3.3, 1.45])
    add_heading(doc, "5.2 Contrato de observación", 2)
    add_table(doc, ["Campo", "Unidad / regla"], [
        ("temperature_c", "°C"),
        ("precipitation_mm", "mm"),
        ("humidity_pct", "%"),
        ("wind_kmh", "km/h"),
        ("pressure_hpa", "hPa"),
        ("cloud_pct", "%"),
        ("uv_index", "Índice UV"),
        ("Metadatos", "observed_at, source_payload, quality_status, quality_flags, is_training_eligible"),
    ], [2.25, 4.25])
    add_heading(doc, "5.3 Rangos físicos y decisiones de calidad", 2)
    add_table(doc, ["Variable", "Mínimo", "Máximo"], [
        ("temperature_c", "-50", "60"),
        ("precipitation_mm", "0", "500"),
        ("humidity_pct", "0", "100"),
        ("wind_kmh", "0", "250"),
        ("pressure_hpa", "500", "1100"),
        ("cloud_pct", "0", "100"),
        ("uv_index", "0", "20"),
    ], [3.7, 1.4, 1.4])
    for item in [
        "Timestamp inválido, dato no numérico o valor fuera de rango: quality_status = rejected e is_training_eligible = false.",
        "Valor ausente: quality_status = flagged; se conserva la observación y el preprocesamiento puede imputar.",
        "Los rechazos no se eliminan: source_payload y flags permiten auditoría.",
        "El endpoint /api/data-quality expone estado por fuente y conteos de calidad.",
    ]:
        add_bullet(doc, item, bullet_id)
    add_heading(doc, "5.4 Carga histórica", 2)
    add_para(doc, "La carga histórica solicita bloques de hasta 31 días, recorre las cinco zonas, transforma radiación a una estimación UV acotada, valida filas y realiza inserción o actualización.")
    add_code(doc, "make historical START=2021-01-01 END=2025-12-31")
    add_code(doc, "make export-data OUTPUT=data/observations.csv")

    add_heading(doc, "6. Metodología científica y aprendizaje automático", 1)
    add_figure(doc, "04-pipeline-ml.png", "Figura 4. Pipeline científico y ML", "Pipeline de histórico horario, calidad temporal, STL robusto, Min-Max, ventanas de 168 horas, LSTM, métricas y servicio ML.", "Diagrama derivado de services/ml-training/science.py y train.py.")
    add_heading(doc, "6.1 Preprocesamiento", 2)
    for item in [
        "Conversión de timestamps a UTC, ordenamiento y deduplicación por promedio.",
        "Remuestreo a grilla horaria, interpolación temporal y relleno posterior/anterior.",
        "STL robusto con periodo 24 para detectar residuales extremos.",
        "Reemplazo de anomalías por tendencia + estacionalidad + residuo central.",
        "Registro del conteo de anomalías por variable en metadata.json.",
    ]:
        add_bullet(doc, item, bullet_id)
    add_heading(doc, "6.2 LSTM y artefactos", 2)
    add_table(doc, ["Parámetro", "Valor"], [
        ("Entrada", "168 horas × 7 variables"),
        ("Horizontes", "1, 6, 12, 24, 48 y 72 horas"),
        ("Arquitectura", "LSTM 128 unidades, Dropout 0.2, Dense y Reshape"),
        ("Optimización", "Adam, learning rate 0.001; pérdida MSE"),
        ("Validación", "División temporal aproximada 80/20; EarlyStopping paciencia 5"),
        ("Métricas", "MAE, RMSE, R² y MAPE por variable y horizonte"),
        ("Artefactos", "models/climasense.keras, metadata.json y metrics.json"),
    ], [2.0, 4.5])
    add_code(doc, "make train EPOCHS=30 BATCH_SIZE=32")
    add_callout(doc, "Estado ML:", "el pipeline está implementado, pero models está vacío en el entorno documentado. ML opera con baseline-persistence y el worker envía sequence: [] durante el ciclo actual. Antes de activar un LSTM se debe incorporar una ventana histórica real y validar el comportamiento.", CAUTION)
    add_heading(doc, "6.3 IRC y calibración", 2)
    add_figure(doc, "06-ciclo-irc-alertas.png", "Figura 5. Cálculo del IRC y alertas", "Pronóstico, normalización física, pesos por zona, score IRC, clasificación, deduplicación y salida al dashboard o Redis Stream.", "Diagrama derivado de la lógica científica del API/worker y docs/05-datos-calidad-ml.md.")
    add_para(doc, "El IRC combina precipitación, viento, humedad y temperatura normalizados a rangos físicos, con pesos iniciales 0.40, 0.25, 0.20 y 0.15. El score se recorta a 0–1 y se clasifica en cuatro niveles. La configuración por zona puede recalibrarse con eventos confirmados.")
    add_code(doc, "make load-events EVENTS=data/risk_events.csv")
    add_code(doc, "make calibrate-irc MIN_EVENTS=10")
    add_code(doc, "make evaluate-alerts TOLERANCE_HOURS=6")
    add_para(doc, "El CSV mínimo de eventos contiene department, occurred_at, event_type, severity y source; confirmed y variables meteorológicas son campos opcionales. En el entorno documentado no hay eventos confirmados, por lo que la calibración formal aún no se ha ejecutado.")

    add_heading(doc, "7. Referencia de la API", 1)
    add_para(doc, "La API entrega JSON, tiene Swagger en /api/docs, aplica un límite global de 120 solicitudes por minuto y controla CORS con FRONTEND_ORIGIN. Las rutas de lectura actuales no exigen JWT; el login emite un token, pero el middleware de autorización aún no está aplicado a las rutas.")
    add_table(doc, ["Método y ruta", "Uso"], [
        ("GET /api/health", "Comprueba conectividad API–PostgreSQL."),
        ("GET /api/overview", "Resumen por las cinco zonas, observación, predicciones y alerta vigente."),
        ("GET /api/zones", "Lista zonas, centro y geometría GeoJSON."),
        ("GET /api/zones/:department/predictions", "Predicciones recientes de un departamento."),
        ("GET /api/alerts?limit=50", "Alertas recientes; limit se restringe internamente a 100."),
        ("GET /api/metrics", "Conteos, última emisión y versión de modelo por departamento."),
        ("GET /api/data-quality", "Estado de fuentes y conteos de observaciones por calidad."),
        ("GET /api/zones/:department/interpolated", "IDW por variable, latitud, longitud y power."),
        ("POST /api/auth/login", "Valida usuario bootstrap y devuelve JWT."),
    ], [3.25, 3.25])
    add_heading(doc, "7.1 Ejemplos", 2)
    add_code(doc, "curl http://localhost/api/health")
    add_code(doc, "curl http://localhost/api/overview")
    add_code(doc, "curl 'http://localhost/api/zones/Guatemala/interpolated?variable=temperature_c&lat=14.6349&lon=-90.5069&power=2'")
    add_code(doc, "curl -X POST http://localhost/api/auth/login \\")
    add_code(doc, "  -H 'Content-Type: application/json' \\")
    add_code(doc, "  -d '{\"email\":\"admin@example.invalid\",\"password\":\"use-a-local-secret\"}'")
    add_callout(doc, "Seguridad:", "no documentar ni compartir valores reales de ADMIN_PASSWORD, JWT_SECRET, API keys o DATABASE_URL. Los ejemplos usan datos ficticios.", CAUTION)

    add_heading(doc, "8. Desarrollo local con Docker", 1)
    add_para(doc, "El repositorio usa Docker Compose para ejecutar el stack completo. El flujo recomendado es validar el entorno, construir, iniciar, revisar el estado y ejecutar smoke tests.")
    add_code(doc, "cp .env.example .env")
    add_code(doc, "make check-env")
    add_code(doc, "docker compose config --quiet")
    add_code(doc, "make up")
    add_code(doc, "make smoke")
    add_code(doc, "docker compose ps")
    add_heading(doc, "8.1 Comandos frecuentes", 2)
    add_table(doc, ["Comando", "Uso"], [
        ("make logs", "Logs de los servicios."),
        ("make build", "Construcción de imágenes."),
        ("make test", "Pruebas automatizadas del stack."),
        ("make migrate", "Migraciones SQL versionadas."),
        ("make db-shell", "Consola SQL en PostgreSQL."),
        ("make backup", "Backup lógico en backups/."),
        ("make restore-test BACKUP=...", "Prueba de restauración temporal."),
        ("make down", "Detiene el stack; no usar -v en una instalación con datos."),
    ], [2.65, 3.85])
    add_callout(doc, "Precaución:", "docker compose down -v puede eliminar volúmenes y destruir persistencia local. No debe usarse como diagnóstico rutinario.", RED_FILL)

    add_heading(doc, "9. Despliegue en una VPS", 1)
    add_figure(doc, "05-despliegue-vps.png", "Figura 6. Despliegue objetivo en VPS", "Una VPS Linux recibe HTTPS a través de firewall y Nginx; Docker Compose aloja la aplicación, PostgreSQL, Redis, artefactos ML y backups.", "Diagrama derivado de docker-compose.yml, ops/nginx/default.conf y docs/06-despliegue-vps.md.")
    add_heading(doc, "9.1 Precondiciones", 2)
    for item in [
        "VPS Linux con Docker Engine y plugin Docker Compose.",
        "Almacenamiento persistente suficiente para PostgreSQL, históricos y backups.",
        "SSH restringido, firewall con solo los puertos necesarios y dominio para HTTPS.",
        "Canal externo para copiar backups fuera de la VPS.",
        "Secretos reales configurados en .env con permisos 600.",
    ]:
        add_bullet(doc, item, bullet_id)
    add_heading(doc, "9.2 Instalación y primer arranque", 2)
    add_code(doc, "sudo mkdir -p /opt/climasense")
    add_code(doc, "sudo chown \"$USER\":\"$USER\" /opt/climasense")
    add_code(doc, "cd /opt/climasense && cp .env.example .env && chmod 600 .env")
    add_code(doc, "make check-env && docker compose config --quiet")
    add_code(doc, "make up && make migrate && make smoke")
    add_heading(doc, "9.3 Variables mínimas", 2)
    add_table(doc, ["Variable", "Requisito"], [
        ("POSTGRES_PASSWORD", "Contraseña fuerte de PostgreSQL."),
        ("DATABASE_URL", "Debe coincidir con usuario, contraseña, host, puerto y base."),
        ("JWT_SECRET", "Mínimo 32 caracteres aleatorios."),
        ("ADMIN_PASSWORD", "Contraseña bootstrap; no reutilizar credenciales."),
        ("FRONTEND_ORIGIN", "Origen real permitido para CORS."),
        ("NASA/OpenWeather", "Activar solo con credenciales, cuotas y términos verificados."),
    ], [2.1, 4.4])
    add_heading(doc, "9.4 TLS, actualización y modelo", 2)
    add_para(doc, "La configuración actual de Nginx facilita el primer arranque en HTTP. Antes de uso institucional, configurar dominio, certificado con Certbot o terminador TLS, firewall y smoke tests por HTTPS. PostgreSQL y Redis deben continuar sin puertos publicados.")
    add_code(doc, "docker compose pull")
    add_code(doc, "docker compose up -d --build")
    add_code(doc, "docker compose restart edge")
    add_para(doc, "El entrenamiento debe ejecutarse fuera de la VPS o en un runner temporal. Luego se copian climasense.keras, metadata.json y metrics.json a models/, se recrea ml y se valida /health junto con make smoke.")

    add_heading(doc, "10. Operación y recuperación", 1)
    add_heading(doc, "10.1 Comprobación inicial", 2)
    add_code(doc, "docker compose ps")
    add_code(doc, "make smoke")
    add_code(doc, "curl -fsS http://localhost/api/health")
    add_code(doc, "curl -fsS http://localhost/api/overview")
    add_para(doc, "El estado esperado incluye PostgreSQL y Redis healthy, servicios de aplicación en ejecución, status ok, cinco zonas, seis predicciones por zona y conteos positivos de observaciones, predicciones y alertas.")
    add_heading(doc, "10.2 Diagnóstico por síntoma", 2)
    add_table(doc, ["Síntoma", "Secuencia segura"], [
        ("No hay datos actuales", "Revisar ps, logs de ingestion, /api/data-quality, conectividad saliente y límites del proveedor."),
        ("No hay predicciones", "Confirmar observaciones elegibles; revisar worker y ml; validar DATABASE_URL y ML_URL."),
        ("API 502", "Confirmar api; revisar edge/api; si api fue recreado, reiniciar edge; repetir smoke."),
        ("PostgreSQL no saludable", "Revisar logs, espacio y memoria; no eliminar postgres_data; diagnosticar con backup."),
        ("Redis sin elementos", "No implica fallo: solo se publican niveles no green."),
    ], [1.75, 4.75])
    add_heading(doc, "10.3 Backup y restauración", 2)
    add_code(doc, "make backup")
    add_code(doc, "make restore-test BACKUP=backups/climasense-YYYYMMDDTHHMMSSZ.dump")
    add_para(doc, "El dump debe copiarse fuera de la VPS. La frecuencia del backup debe definirse según la tolerancia de pérdida de datos; el repositorio no instala un scheduler externo.")
    add_heading(doc, "10.4 Escalamiento", 2)
    for item in [
        "Tres o más ciclos fallidos consecutivos.",
        "PostgreSQL no alcanza healthy o el almacenamiento está comprometido.",
        "Errores de autenticación o cuota de un proveedor.",
        "Conteos sin crecimiento durante más de un intervalo.",
        "Modelo con valores físicamente imposibles o alertas sistemáticamente contradictorias.",
    ]:
        add_bullet(doc, item, bullet_id)

    add_heading(doc, "11. Configuración y seguridad", 1)
    add_heading(doc, "11.1 Controles presentes", 2)
    for item in [
        "Helmet y CORS controlado por FRONTEND_ORIGIN en API.",
        "Rate limit global de 120 solicitudes por minuto.",
        "Límite de JSON de 1 MB y trust proxy configurado.",
        "Contraseñas bootstrap verificadas con bcryptjs y JWT emitido por login.",
        "PostgreSQL y Redis no publicados al exterior por Compose.",
        "Payload original y estado de fuente conservados para auditoría.",
    ]:
        add_bullet(doc, item, bullet_id)
    add_heading(doc, "11.2 Gaps antes de operación institucional", 2)
    for item in [
        "Aplicar middleware JWT y autorización por roles a rutas protegidas.",
        "Configurar TLS real y cabeceras de producción revisadas.",
        "Rotar y custodiar secretos fuera del repositorio; verificar backups cifrados.",
        "Definir retención de históricos, logs y Redis Streams.",
        "Agregar monitoreo centralizado, alertas de infraestructura y auditoría de acciones.",
        "Formalizar procedimiento de respuesta a incidentes y recuperación ante pérdida de VPS.",
    ]:
        add_bullet(doc, item, bullet_id)

    add_heading(doc, "12. Pruebas y evidencias", 1)
    add_table(doc, ["Verificación", "Resultado documentado"], [
        ("docker compose config --quiet", "Aprobado."),
        ("Construcción API", "Aprobada."),
        ("Construcción frontend", "Aprobada."),
        ("make smoke", "Aprobado: API healthy, cinco zonas y seis predicciones por zona."),
        ("Pruebas Docker", "21 pruebas aprobadas: 15 ingestion, 3 ML y 3 training."),
        ("Datos históricos", "219,120 observaciones de Archive 2021–2025 en el entorno validado, más observaciones actuales."),
        ("Predicciones/alertas", "El ciclo genera predicciones y alertas por horizonte; el nivel puede ser green y no publicar Redis."),
        ("Artefacto LSTM", "No presente en models durante la validación; baseline activo."),
        ("Eventos confirmados", "Conteo 0 durante la validación; calibración no ejecutada."),
    ], [2.45, 4.05])
    add_callout(doc, "Evidencia temporal:", "los conteos y estados anteriores reflejan la validación del entorno disponible al preparar esta documentación; deben repetirse después de cada despliegue.", CALLOUT)

    add_heading(doc, "13. Trazabilidad y pendientes", 1)
    add_para(doc, "La propuesta PDF es el origen de los objetivos académicos. El código y sus pruebas son la fuente de verdad del comportamiento actual. La siguiente secuencia representa el cierre recomendado antes de declarar el sistema completo.")
    add_table(doc, ["Prioridad", "Pendiente", "Criterio de cierre"], [
        ("P0", "Obtener eventos confirmados de INSIVUMEH/CONRED.", "CSV validado, carga, calibración y evaluación con métricas reproducibles."),
        ("P0", "Completar corrida LSTM y activar solo artefacto validado.", "MAE/RMSE/R²/MAPE revisadas y secuencia histórica real en worker."),
        ("P1", "Aplicar autorización y panel institucional.", "Roles, middleware, gestión de usuarios/configuración y auditoría."),
        ("P1", "Cerrar producción VPS.", "HTTPS, firewall, backups externos probados y monitoreo."),
        ("P2", "Notificaciones y visualizaciones avanzadas.", "Web Push/SMTP, históricos, bandas de incertidumbre y exportaciones."),
        ("P2", "Escalabilidad y resiliencia.", "Retención, observabilidad, réplicas o diseño de HA definido con pruebas."),
    ], [0.7, 2.7, 3.1])
    add_heading(doc, "Diferencias importantes frente a la propuesta", 2)
    for item in [
        "La propuesta menciona Kafka, AWS y servicios administrados; el MVP usa Redis Streams y Docker Compose en VPS.",
        "La propuesta plantea WebSocket; el frontend actual usa polling de 60 segundos.",
        "La propuesta contempla Web Push, SMTP, panel institucional, API keys, webhooks y alta disponibilidad; están pendientes.",
        "El contrato actual utiliza siete variables climáticas, aunque una sección de la propuesta menciona ocho.",
    ]:
        add_bullet(doc, item, bullet_id)

    add_heading(doc, "14. Glosario", 1)
    add_table(doc, ["Término", "Definición"], [
        ("API", "Interfaz HTTP que entrega datos del sistema y documenta rutas en Swagger."),
        ("Baseline-persistence", "Fallback que persiste el último vector disponible cuando no existe un LSTM válido."),
        ("Docker Compose", "Orquestación local/mononodo de los servicios del MVP."),
        ("IDW", "Interpolación ponderada por distancia para estimar una variable entre estaciones."),
        ("IRC", "Índice de Riesgo Climático normalizado de 0 a 1 y clasificado por niveles."),
        ("LSTM", "Red recurrente para modelar secuencias temporales y predecir varios horizontes."),
        ("STL", "Descomposición estacional-tendencia-residuo usada para detectar anomalías robustas."),
        ("TimescaleDB", "Extensión de PostgreSQL para series temporales; observations y predictions son hypertables."),
        ("PostGIS", "Extensión geoespacial usada para zonas y estaciones."),
        ("Redis Streams", "Estructura de Redis utilizada para publicar alertas no verdes."),
    ], [2.0, 4.5])

    add_heading(doc, "Apéndice A. Fuentes internas consultadas", 1)
    add_table(doc, ["Fuente", "Uso en esta entrega"], [
        ("ClimaSense - Propuesta de Proyecto de Graduacion.pdf", "Objetivos, alcance académico y requisitos propuestos."),
        ("README.md e IMPLEMENTATION_STATUS.md", "Estado general, comandos y validaciones previas."),
        ("docs/03-arquitectura.md", "Componentes, flujos, límites y diferencias técnicas."),
        ("docs/04-api.md", "Rutas, contratos y ejemplos JSON/cURL."),
        ("docs/05-datos-calidad-ml.md", "Fuentes, rangos, preprocesamiento, LSTM, IRC y calibración."),
        ("docs/06-despliegue-vps.md y docs/07-operacion-runbook.md", "Instalación, TLS, backups, diagnóstico y recuperación."),
        ("db/init, db/migrations, services/*, docker-compose.yml", "Evidencia ejecutable de esquema, servicios y configuración."),
    ], [3.05, 3.45])
    add_callout(doc, "Uso de los diagramas:", "cada diagrama también se entrega como SVG editable y PNG para diapositivas. Los diagramas son conceptuales y derivados del código; no representan una captura de una ejecución en vivo.", CALLOUT)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    configure_document(doc)
    add_cover(doc)
    add_content(doc)
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
