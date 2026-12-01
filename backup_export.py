# ==============================================================================
# 🛡️ BACKUP_EXPORT.PY - COPIAS DE SEGURIDAD (.DB) Y REPORTE EXCEL (.XLSX)
# 100% Python estándar (sin dependencias externas, compatible con PythonAnywhere)
# ==============================================================================

import io
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

import database


def generar_backup_db_bytes():
    """Genera una copia de seguridad consistente de jym.db usando SQLite Backup API."""
    fecha = datetime.now().strftime("%Y-%m-%d_%H%M")
    filename = f"JYM_BACKUP_{fecha}.db"

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    try:
        src = database.get_conn()
        dst = sqlite3.connect(tmp_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

        with open(tmp_path, "rb") as f:
            data = f.read()
        return data, filename
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _col_letter(idx):
    """Convierte índice 1-based a letra de columna Excel (1->A, 27->AA)."""
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res


def _build_sheet_xml(headers, rows):
    """Genera el XML de una hoja de cálculo XLSX con encabezados en negrita y anchos automáticos."""
    all_rows = [headers] + rows
    col_widths = [max(10, len(str(h)) + 4) for h in headers]
    for r in rows:
        for i, val in enumerate(r):
            if i < len(col_widths):
                w = min(45, len(str(val if val is not None else "")) + 3)
                if w > col_widths[i]:
                    col_widths[i] = w

    cols_xml = "".join(
        f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths)
    )

    row_xml_parts = []
    for r_idx, row in enumerate(all_rows, start=1):
        is_header = (r_idx == 1)
        style_attr = ' s="1"' if is_header else ""
        cells = []
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if val is None:
                val = ""
            if not is_header and isinstance(val, (int, float)) and not isinstance(val, bool):
                cells.append(f'<c r="{ref}" t="n"><v>{val}</v></c>')
            else:
                text = escape(str(val))
                cells.append(f'<c r="{ref}" t="inlineStr"{style_attr}><is><t>{text}</t></is></c>')
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        '</worksheet>'
    )


def _crear_xlsx(sheets):
    """Empaqueta una lista de (nombre_hoja, headers, rows) en un archivo .xlsx válido en memoria."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # 1. [Content_Types].xml
        sheet_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f'{sheet_overrides}'
            '</Types>'
        )
        zf.writestr("[Content_Types].xml", content_types)

        # 2. _rels/.rels
        rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            '</Relationships>'
        )
        zf.writestr("_rels/.rels", rels)

        # 3. xl/styles.xml (estilo 0 normal, estilo 1 encabezado azul oscuro con letra blanca negrita)
        styles = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2">'
            '<font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
            '</fonts>'
            '<fills count="3">'
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid"><fgColor rgb="FF101524"/><bgColor indexed="64"/></patternFill></fill>'
            '</fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="2">'
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
            '</cellXfs>'
            '</styleSheet>'
        )
        zf.writestr("xl/styles.xml", styles)

        # 4. xl/workbook.xml y xl/_rels/workbook.xml.rels
        sheet_tags = []
        wb_rels = [
            '<Relationship Id="rIdStyles" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
        ]
        for idx, (name, headers, rows) in enumerate(sheets, start=1):
            safe_name = escape(name[:31])
            sheet_tags.append(f'<sheet name="{safe_name}" sheetId="{idx}" r:id="rId{idx}"/>')
            wb_rels.append(
                f'<Relationship Id="rId{idx}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _build_sheet_xml(headers, rows))

        workbook = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(sheet_tags)}</sheets>'
            '</workbook>'
        )
        zf.writestr("xl/workbook.xml", workbook)

        workbook_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'{"".join(wb_rels)}'
            '</Relationships>'
        )
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)

    return buf.getvalue()


def generar_excel_xlsx_bytes():
    """Genera un archivo Excel (.xlsx) completo con 5 hojas de todo el negocio JYM."""
    fecha = datetime.now().strftime("%Y-%m-%d_%H%M")
    filename = f"JYM_REPORTE_{fecha}.xlsx"

    ubicaciones = database.UBICACIONES
    productos = database.listar_productos()
    proveedores = database.listar_proveedores_china()
    cuentas = database.listar_cuentas_locales()
    entradas = database.listar_entradas_mercancia(5000)
    remisiones = database.listar_remisiones(5000)

    # Hoja 1: Inventario
    inv_headers = [
        "Código", "Producto", "Categoría", "Compatibilidad", "Calidad",
        "Costo Unitario", "Precio Mayorista", "Precio Detal",
        "Stock Total", "Valor Total Costo"
    ] + list(ubicaciones)
    inv_rows = []
    for p in productos:
        costo = int(p.get("costo_importacion") or 0)
        stock_tot = int(p.get("stock_total") or 0)
        stocks = p.get("stocks") or {}
        row = [
            p.get("codigo", ""),
            p.get("nombre", ""),
            p.get("categoria", ""),
            p.get("modelo_compatibilidad", ""),
            p.get("calidad", "Original"),
            costo,
            int(p.get("precio_mayorista") or 0),
            int(p.get("precio_detal") or 0),
            stock_tot,
            costo * stock_tot,
        ] + [int(stocks.get(u, 0)) for u in ubicaciones]
        inv_rows.append(row)

    # Hoja 2: Proveedores
    prov_headers = [
        "Proveedor", "N° Factura", "Fecha Compra", "Vencimiento",
        "Total COP", "Abonado COP", "Saldo Pendiente", "Estado", "Detalle / Observaciones"
    ]
    prov_rows = []
    for pr in proveedores:
        prov_rows.append([
            pr.get("proveedor", ""),
            pr.get("numero_factura", ""),
            pr.get("fecha_compra", ""),
            pr.get("fecha_vencimiento", ""),
            int(pr.get("total_cop") or 0),
            int(pr.get("abonado_cop") or 0),
            int(pr.get("saldo_cop") or 0),
            pr.get("estado", ""),
            pr.get("observaciones", ""),
        ])

    # Hoja 3: Cuentas de Locales
    cta_headers = ["Local", "Total Despachado", "Total Abonado", "Saldo Pendiente", "Última Actualización"]
    cta_rows = []
    for c in cuentas:
        cta_rows.append([
            c.get("local", ""),
            int(c.get("total_despachado") or 0),
            int(c.get("total_abonado") or 0),
            int(c.get("saldo_deuda") or 0),
            c.get("ultima_actualizacion", ""),
        ])

    # Hoja 4: Entradas de Mercancía
    ent_headers = [
        "Fecha", "Código", "Producto", "Calidad", "Cantidad",
        "Costo Unitario", "Costo Total", "Proveedor", "N° Factura",
        "Bodega Destino", "Observaciones"
    ]
    ent_rows = []
    for e in entradas:
        ent_rows.append([
            e.get("fecha", ""),
            e.get("codigo", ""),
            e.get("nombre", ""),
            e.get("calidad", ""),
            int(e.get("cantidad") or 0),
            int(e.get("costo_unitario") or 0),
            int(e.get("costo_total") or 0),
            e.get("proveedor", ""),
            e.get("numero_factura", ""),
            e.get("ubicacion", ""),
            e.get("observaciones", ""),
        ])

    # Hoja 5: Remisiones / Traslados
    rem_headers = [
        "N° Remisión", "Fecha", "Origen", "Destino", "Artículos",
        "Total Valor", "Despachó", "Recibió", "Cédula", "Observaciones"
    ]
    rem_rows = []
    for r in remisiones:
        rem_rows.append([
            r.get("numero_remision", ""),
            r.get("fecha", ""),
            r.get("origen", ""),
            r.get("destino", ""),
            int(r.get("total_articulos") or 0),
            int(r.get("total_valor") or 0),
            r.get("responsable_despacho", ""),
            r.get("recibe_nombre", ""),
            r.get("recibe_cedula", ""),
            r.get("observaciones", ""),
        ])

    sheets = [
        ("Inventario", inv_headers, inv_rows),
        ("Proveedores", prov_headers, prov_rows),
        ("Cuentas Locales", cta_headers, cta_rows),
        ("Entradas", ent_headers, ent_rows),
        ("Remisiones", rem_headers, rem_rows),
    ]
    return _crear_xlsx(sheets), filename
