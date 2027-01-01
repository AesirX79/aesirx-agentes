#!/usr/bin/env python3
"""Registro común en Excel para los agentes de oficina.

  registro.py hojas                          columnas y valores admitidos
  registro.py anadir HOJA                    lee JSON (objeto o lista) por la entrada estándar
  registro.py listar HOJA [--desde F] [--hasta F] [--filtro Columna=valor] [--limite N]
  registro.py actualizar HOJA ID             lee JSON con los campos que cambian
  registro.py resumen [--mes AAAA-MM]        totales ya calculados
  registro.py sincronizar [--dias N]         pasa al Diario las sesiones de Claude Code
  registro.py esquema                        hojas y columnas en JSON, para la app
  registro.py ics SALIDA.ics [--desde F]     exporta la agenda pendiente al calendario

El libro es ~/Aesirx/gestion.xlsx salvo que se indique --libro o AESIRX_LIBRO.

Firma: Aesirx
"""
import argparse
import contextlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import warnings
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.formatting.rule import DataBarRule, FormulaRule
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as letra
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.table import Table, TableStyleInfo
except ImportError:
    sys.exit("Falta openpyxl. Instálalo con: ~/Aesirx/venv/bin/pip install openpyxl (mira el README)")

# Columna: (tipo, obligatoria, ancho). Una lista como tipo son los valores admitidos;
# el primero es el valor por defecto cuando la columna no es obligatoria.
HOJAS = {
    "Diario": {
        "ID": ("id", False, 9), "Fecha": ("fecha", True, 13), "Hora": ("hora", False, 9),
        "Actividad": ("texto", True, 50),
        "Área": (["Otro", "Trabajo", "Proyecto", "Estudio", "Trámite", "Personal"], False, 13),
        "Proyecto": ("texto", False, 22), "Minutos": ("numero", False, 10),
        "Estado": (["Hecho", "En curso"], False, 12), "Resultado": ("texto", False, 40),
        "Origen": ("texto", False, 24)},
    "Agenda": {
        "ID": ("id", False, 9), "Fecha": ("fecha", True, 13), "Hora": ("hora", False, 9),
        "Minutos": ("numero", False, 10), "Título": ("texto", True, 38),
        "Tipo": (["Tarea", "Cita", "Recordatorio"], False, 15),
        "Prioridad": (["Media", "Alta", "Baja"], False, 12),
        "Estado": (["Pendiente", "Hecho", "Cancelado"], False, 13), "Notas": ("texto", False, 40)},
    "Administración": {
        "ID": ("id", False, 9), "Fecha": ("fecha", True, 13),
        "Tipo": (["Factura", "Contrato", "Trámite", "Documento", "Otro"], True, 14),
        "Referencia": ("texto", False, 18), "Entidad": ("texto", True, 26),
        "Descripción": ("texto", True, 40), "Vencimiento": ("fecha", False, 14),
        "Estado": (["Pendiente", "En curso", "Cerrado"], False, 13), "Archivo": ("texto", False, 34)},
    "Logística": {
        "ID": ("id", False, 9), "Fecha": ("fecha", True, 13), "Ruta": ("texto", False, 14),
        "Referencia": ("texto", True, 18), "Cliente": ("texto", False, 24),
        "Dirección": ("texto", False, 36), "Bultos": ("numero", False, 10),
        "Peso kg": ("numero", False, 11),
        "Estado": (["Pendiente", "En reparto", "Entregado", "Incidencia"], False, 14),
        "Incidencia": ("texto", False, 36), "Km": ("numero", False, 9)},
    "Finanzas": {
        "ID": ("id", False, 9), "Fecha": ("fecha", True, 13), "Tipo": (["Ingreso", "Gasto"], True, 12),
        "Categoría": ("texto", True, 18), "Concepto": ("texto", True, 36),
        "Importe": ("importe", True, 14), "Vencimiento": ("fecha", False, 14),
        "Estado": (["Pagado", "Pendiente"], True, 13), "Método": ("texto", False, 16),
        "Notas": ("texto", False, 36)},
}
PREFIJO = {"Diario": "DI", "Agenda": "AG", "Administración": "AD", "Logística": "LO", "Finanzas": "FI"}
MESES = "Enero Febrero Marzo Abril Mayo Junio Julio Agosto Septiembre Octubre Noviembre Diciembre".split()
FORMATO = {"fecha": "dd/mm/yyyy", "hora": "hh:mm", "importe": '#,##0.00 "€"', "numero": "General"}
TINTA, ACENTO, SUAVE = "17324D", "0F9D8A", "E6F4F1"


def fuente(**k):
    return Font(name="Calibri", **k)


def llano(s):
    s = unicodedata.normalize("NFD", str(s).strip().lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def buscar(nombre, opciones, que):
    for o in opciones:
        if llano(o) == llano(nombre):
            return o
    raise ValueError(f"{que} no válido: {nombre!r}. Opciones: {', '.join(opciones)}")


def convertir(col, tipo, v):
    if v is None or v == "":
        return None
    if isinstance(tipo, list):
        return buscar(v, tipo, col)
    if tipo == "fecha":
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, date):
            return v
        for f in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(str(v), f).date()
            except ValueError:
                pass
        raise ValueError(f"{col}: fecha no válida {v!r}; usa AAAA-MM-DD")
    if tipo == "hora":
        if isinstance(v, (time, datetime)):
            return time(v.hour, v.minute)
        try:
            return datetime.strptime(str(v), "%H:%M").time()
        except ValueError:
            raise ValueError(f"{col}: hora no válida {v!r}; usa HH:MM") from None
    if tipo in ("numero", "importe"):
        # Solo números JSON: "1.234" es ambiguo entre formato español e inglés.
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f"{col}: escribe un número sin comillas, por ejemplo 1234.56")
        if v < 0 or (tipo == "importe" and v == 0):
            raise ValueError(f"{col}: debe ser positivo; el signo lo da el Tipo")
        return round(v, 2)
    return str(v).strip() or None


def escribir(celda, tipo, valor):
    celda.value = valor
    if isinstance(valor, str):
        celda.data_type = "s"  # un texto que empiece por "=" nunca se ejecuta como fórmula
    if isinstance(tipo, str) and tipo in FORMATO:
        celda.number_format = FORMATO[tipo]
    celda.alignment = Alignment(vertical="center", wrap_text=tipo == "texto")


def nueva_hoja(wb, nombre):
    cols = HOJAS[nombre]
    ws = wb.create_sheet(nombre, 1 + list(HOJAS).index(nombre))
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "B2"
    ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"
    ws.sheet_properties.tabColor = ACENTO
    ws.row_dimensions[1].height = 26
    for i, (col, (tipo, _, ancho)) in enumerate(cols.items(), 1):
        c = ws.cell(1, i, col)
        c.font, c.fill = fuente(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=TINTA)
        c.alignment = Alignment(vertical="center")
        ws.column_dimensions[letra(i)].width = ancho
        if isinstance(tipo, list):
            dv = DataValidation(type="list", formula1='"' + ",".join(tipo) + '"', allow_blank=True)
            dv.add(f"{letra(i)}2:{letra(i)}5000")
            ws.add_data_validation(dv)
    t = Table(displayName="T" + PREFIJO[nombre], ref=f"A1:{letra(len(cols))}2")
    t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws.add_table(t)
    e = letra(list(cols).index("Estado") + 1)
    zona = f"{e}2:{e}5000"
    for textos, fondo, tinta in ((("Hecho", "Cerrado", "Entregado", "Pagado"), "D5F0E3", "11633F"),
                                 (("Pendiente", "En curso", "En reparto"), "FFF0CC", "7A5200"),
                                 (("Incidencia",), "FBD9D7", "8C1D18")):
        cond = "OR(" + ",".join(f'${e}2="{x}"' for x in textos) + ")"
        ws.conditional_formatting.add(zona, FormulaRule(
            formula=[cond], fill=PatternFill("solid", bgColor=fondo), font=Font(color=tinta, bold=True)))


def indicador(r, f, txt, formula, fmt):
    r[f"G{f}"], r[f"H{f}"] = txt, formula
    r[f"H{f}"].number_format, r[f"H{f}"].font = fmt, fuente(bold=True, color=TINTA)
    r[f"H{f}"].alignment = Alignment(horizontal="right")


def indicadores_diario(r):
    zona = 'Diario!$B:$B,">="&DATE($C$3,1,1),Diario!$B:$B,"<"&DATE($C$3+1,1,1)'
    indicador(r, 15, "Actividades en el diario (año)", f"=COUNTIFS({zona})", "0")
    indicador(r, 16, "Horas anotadas (año)", f"=SUMIFS(Diario!$G:$G,{zona})/60", "0.0")


def crear(ruta):
    wb = Workbook()
    r = wb.active
    r.title = "Resumen"
    for nombre in HOJAS:
        nueva_hoja(wb, nombre)

    r.sheet_view.showGridLines = False
    r.sheet_properties.tabColor = TINTA
    for c, a in zip("ABCDEFGHI", (3, 17, 16, 16, 16, 4, 34, 16, 3)):
        r.column_dimensions[c].width = a
    r.row_dimensions[2].height = 32
    r["B2"], r["B2"].font = "Panel de gestión", fuente(size=20, bold=True, color=TINTA)
    r["B3"], r["B3"].font = "Año", fuente(color="5B6B7A")
    r["C3"] = date.today().year
    r["C3"].font, r["C3"].fill = fuente(bold=True, color=TINTA), PatternFill("solid", fgColor=SUAVE)
    r["C3"].alignment = Alignment(horizontal="center")
    r["D3"], r["D3"].font = "← cámbialo para ver otro año", fuente(italic=True, color="5B6B7A")

    def cabecera(fila, celdas):
        r.row_dimensions[fila].height = 24
        for ref, txt in celdas:
            c = r[f"{ref}{fila}"]
            c.value, c.font = txt, fuente(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=TINTA)
            c.alignment = Alignment(vertical="center", horizontal="left" if ref in "BG" else "right")

    cabecera(5, [("B", "Mes"), ("C", "Ingresos"), ("D", "Gastos"), ("E", "Balance"), ("G", "Indicador"), ("H", "Valor")])
    suma = ('=SUMIFS(Finanzas!$F:$F,Finanzas!$C:$C,"{}",Finanzas!$H:$H,"Pagado",'
            'Finanzas!$B:$B,">="&DATE($C$3,{},1),Finanzas!$B:$B,"<"&DATE($C$3,{},1))')
    for m, mes in enumerate(MESES, 1):
        f = 5 + m
        r[f"B{f}"] = mes
        r[f"C{f}"] = suma.format("Ingreso", m, m + 1)
        r[f"D{f}"] = suma.format("Gasto", m, m + 1)
        r[f"E{f}"] = f"=C{f}-D{f}"
    r["B18"] = "Total"
    for c in "CDE":
        r[f"{c}18"] = f"=SUM({c}6:{c}17)"
        for f in range(6, 19):
            r[f"{c}{f}"].number_format = '#,##0.00 "€";[Red]-#,##0.00 "€";"–"'
            r[f"{c}{f}"].alignment = Alignment(horizontal="right")
    for c in "BCDE":
        r[f"{c}18"].font, r[f"{c}18"].fill = fuente(bold=True, color=TINTA), PatternFill("solid", fgColor=SUAVE)
    r.conditional_formatting.add("C6:C17", DataBarRule("num", 0, "max", color="9ADBCB"))
    r.conditional_formatting.add("D6:D17", DataBarRule("num", 0, "max", color="F5C08A"))

    anio = "{0}!$B:$B,\">=\"&DATE($C$3,1,1),{0}!$B:$B,\"<\"&DATE($C$3+1,1,1)"
    lo = anio.format("'Logística'")
    entregado = f"COUNTIFS('Logística'!$I:$I,\"Entregado\",{lo})"
    incid = f"COUNTIFS('Logística'!$I:$I,\"Incidencia\",{lo})"
    indicadores = [
        ("Gastos pendientes de pago", '=SUMIFS(Finanzas!$F:$F,Finanzas!$C:$C,"Gasto",Finanzas!$H:$H,"Pendiente")', FORMATO["importe"]),
        ("Ingresos pendientes de cobro", '=SUMIFS(Finanzas!$F:$F,Finanzas!$C:$C,"Ingreso",Finanzas!$H:$H,"Pendiente")', FORMATO["importe"]),
        ("Agenda pendiente", '=COUNTIFS(Agenda!$H:$H,"Pendiente")', "0"),
        ("Agenda atrasada", '=COUNTIFS(Agenda!$H:$H,"Pendiente",Agenda!$B:$B,"<"&TODAY())', "0"),
        ("Trámites que vencen en 7 días", "=COUNTIFS('Administración'!$H:$H,\"<>Cerrado\",'Administración'!$G:$G,\">=\"&TODAY(),'Administración'!$G:$G,\"<=\"&TODAY()+7)", "0"),
        ("Trámites vencidos", "=COUNTIFS('Administración'!$H:$H,\"<>Cerrado\",'Administración'!$G:$G,\"<\"&TODAY())", "0"),
        ("Entregas completadas (año)", "=" + entregado, "0"),
        ("Incidencias (año)", "=" + incid, "0"),
        ("Efectividad de entrega (año)", f'=IF({entregado}+{incid}=0,"–",{entregado}/({entregado}+{incid}))', "0.0%"),
    ]
    for f, (txt, formula, fmt) in enumerate(indicadores, 6):
        indicador(r, f, txt, formula, fmt)
    indicadores_diario(r)
    r["B20"] = "Los meses cuentan solo lo pagado o cobrado, por su fecha. Lo pendiente está a la derecha."
    r["B20"].font = fuente(italic=True, color="5B6B7A")
    r.page_setup.orientation, r.page_setup.fitToHeight = "landscape", 1
    r.sheet_properties.pageSetUpPr.fitToPage = True
    ruta.parent.mkdir(parents=True, exist_ok=True)
    guardar(wb, ruta)


def guardar(wb, ruta):
    """Guarda sin dejar el libro a medias y conserva la versión anterior."""
    if (ruta.parent / f"~${ruta.name}").exists() or (ruta.parent / f".~lock.{ruta.name}#").exists():
        sys.exit(f"{ruta.name} está abierto. Ciérralo y repite; no se ha guardado nada.")
    wb.calculation.fullCalcOnLoad = True
    tmp = ruta.with_name(ruta.stem + ".tmp.xlsx")
    try:
        wb.save(tmp)
        if ruta.exists():
            shutil.copy2(ruta, ruta.with_name(ruta.stem + ".anterior.xlsx"))
        os.replace(tmp, ruta)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        sys.exit(f"No puedo escribir en {ruta}. Si está abierto en Excel, ciérralo; no se ha guardado nada.")


@contextlib.contextmanager
def bloqueo(ruta):
    """Impide que un agente y el sincronizador escriban el libro a la vez."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:  # Windows
        yield
        return
    with open(ruta.with_name("." + ruta.stem + ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def cargar(ruta):
    if not ruta.exists():
        crear(ruta)
    wb = load_workbook(ruta)
    if "Diario" not in wb.sheetnames:  # libros de la primera versión
        nueva_hoja(wb, "Diario")
        if "Resumen" in wb.sheetnames and not wb["Resumen"]["G15"].value:
            indicadores_diario(wb["Resumen"])
        guardar(wb, ruta)
    faltan = [h for h in HOJAS if h not in wb.sheetnames]
    if faltan:
        raise ValueError(f"A {ruta} le faltan las hojas {', '.join(faltan)}")
    return wb


def avisar_nucleo():
    """Si la sincronización automática está activa, la lanza ya en vez de esperar su turno."""
    if (Path.home() / ".config/systemd/user/aesirx-nucleo.service").exists():
        with contextlib.suppress(OSError):
            subprocess.run(["systemctl", "--user", "start", "--no-block", "aesirx-nucleo.service"], capture_output=True, timeout=5)


def filas(ws, hoja):
    """Filas con datos: (número de fila, {columna: valor})."""
    cab = [c.value for c in ws[1]]
    faltan = [c for c in HOJAS[hoja] if c not in cab]
    if faltan:
        sys.exit(f"En la hoja {hoja} faltan las columnas: {', '.join(faltan)}")
    for n, fila in enumerate(ws.iter_rows(min_row=2, values_only=True), 2):
        d = {c: v for c, v in zip(cab, fila) if c in HOJAS[hoja]}
        if any(v not in (None, "") for v in d.values()):
            yield n, d


def ajustar_tabla(ws, n):
    for t in ws.tables.values():
        ini, fin = t.ref.split(":")
        t.ref = f"{ini}:{''.join(c for c in fin if c.isalpha())}{max(n, 2)}"
        if t.autoFilter:
            t.autoFilter.ref = t.ref


def siguiente_id(datos, hoja):
    nums = [int(str(d["ID"]).split("-")[-1]) for _, d in datos
            if d.get("ID") and str(d["ID"]).split("-")[-1].isdigit()]
    return max(nums, default=0) + 1, PREFIJO[hoja]


def validar(hoja, d, parcial=False):
    cols, out = HOJAS[hoja], {}
    if not isinstance(d, dict) or not d:
        raise ValueError("cada registro debe ser un objeto JSON con datos")
    for k, v in d.items():
        col = buscar(k, cols, "Columna")
        if col == "ID":
            raise ValueError("el ID lo pone el registro")
        out[col] = convertir(col, cols[col][0], v)
    for col, (tipo, oblig, _) in cols.items():
        if oblig and (col in out or not parcial) and out.get(col) is None:
            raise ValueError(f"falta {col}")
        if not parcial and not oblig and isinstance(tipo, list) and out.get(col) is None:
            out[col] = tipo[0]
    return out


def salida(d):
    def f(v):
        if isinstance(v, datetime):
            return v.date().isoformat()
        if isinstance(v, time):
            return v.strftime("%H:%M")
        return v.isoformat() if isinstance(v, date) else v
    return json.dumps({k: f(v) for k, v in d.items() if v is not None}, ensure_ascii=False)


def fecha(v):
    return v.date() if isinstance(v, datetime) else v if isinstance(v, date) else None


def leer_json():
    try:
        return json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except ValueError as e:
        raise ValueError(f"JSON no válido: {e}") from None


def poner(ws, n, hoja, d):
    cab = {c.value: c.column for c in ws[1]}
    for col, v in d.items():
        escribir(ws.cell(n, cab[col]), HOJAS[hoja][col][0], v)


def anadir(wb, ruta, a):
    hoja = buscar(a.hoja, HOJAS, "Hoja")
    ws, datos = wb[hoja], leer_json()
    if hoja == "Diario":
        for d in datos if isinstance(datos, list) else [datos]:
            if isinstance(d, dict):
                d.setdefault("Origen", "Manual")
    datos = datos if isinstance(datos, list) else [datos]
    if not datos:
        raise ValueError("no hay registros que añadir")
    nuevos = []
    for i, d in enumerate(datos, 1):  # valida todo antes de tocar el libro
        try:
            nuevos.append(validar(hoja, d))
        except ValueError as e:
            raise ValueError(f"Registro {i}: {e}. No se ha guardado ninguno") from None
    actuales = list(filas(ws, hoja))

    def clave(d):
        return tuple(str(convertir_seguro(c, d.get(c))) for c in HOJAS[hoja] if HOJAS[hoja][c][1] and c != "Estado")

    def convertir_seguro(c, v):
        v = fecha(v) or v
        return llano(v) if isinstance(v, str) else float(v) if isinstance(v, int) else v

    vistos = {clave(d) for _, d in actuales}
    if not a.permitir_duplicado:
        for i, d in enumerate(nuevos, 1):
            if clave(d) in vistos:
                raise ValueError(f"Registro {i}: parece repetido ({salida(d)}). No se ha guardado ninguno; "
                                 "si es correcto, usa --permitir-duplicado")
            vistos.add(clave(d))
    hechos = insertar(ws, hoja, actuales, nuevos)
    guardar(wb, ruta)
    print("Guardado:", *hechos, sep="\n")


def insertar(ws, hoja, actuales, nuevos):
    num, pre = siguiente_id(actuales, hoja)
    n = max((f for f, _ in actuales), default=1)
    hechos = []
    for d in nuevos:
        n += 1
        d = {"ID": f"{pre}-{num:04d}", **d}
        num += 1
        poner(ws, n, hoja, d)
        hechos.append(salida(d))
    ajustar_tabla(ws, max([n, *(int(re.search(r"\d+$", t.ref)[0]) for t in ws.tables.values())]))
    return hechos


SECRETO = re.compile(r"(?i)((?:contrase\S*|password|passwd|clave|token|secret|api[ _-]?key|pin)\s*(?:es|is|[:=])?\s*)\S+"
                     r"|\b(?=\S*\d)(?=\S*[A-Za-z])[\w+/=-]{24,}|://[^/\s:]+:[^@\s]+@")


def sesiones(desde):
    """Una entrada por sesión y día, leída de los historiales locales de Claude Code. No gasta tokens."""
    raiz = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    for f in sorted(raiz.glob("*/*.jsonl")):
        if date.fromtimestamp(f.stat().st_mtime) < desde:
            continue
        dias, titulo = {}, None
        with f.open(encoding="utf-8", errors="replace") as lineas:
            for linea in lineas:
                try:
                    e = json.loads(linea)
                except ValueError:
                    continue  # la última línea puede estar a medio escribir
                if not isinstance(e, dict):
                    continue
                titulo = e.get("customTitle") or titulo or e.get("aiTitle")
                m = e.get("message")
                if e.get("type") not in ("user", "assistant") or not isinstance(m, dict) or e.get("isSidechain"):
                    continue
                try:
                    t = datetime.fromisoformat(str(e.get("timestamp")).replace("Z", "+00:00")).astimezone()
                except ValueError:
                    continue
                d = dias.setdefault(t.date(), {"horas": [], "cwd": e.get("cwd") or "", "texto": None, "archivos": set()})
                d["horas"].append(t)
                c = m.get("content")
                partes = [{"type": "text", "text": c}] if isinstance(c, str) else c if isinstance(c, list) else []
                for x in partes:
                    if not isinstance(x, dict):
                        continue
                    if e["type"] == "user" and x.get("type") == "text" and not d["texto"] and not e.get("isMeta"):
                        txt = " ".join(str(x.get("text")).split())
                        if txt and not txt.startswith(("<", "/", "[Request")):
                            d["texto"] = txt
                    if x.get("type") == "tool_use" and x.get("name") in ("Edit", "Write", "NotebookEdit"):
                        ent = x.get("input") or {}
                        d["archivos"].add(ent.get("file_path") or ent.get("notebook_path"))
        for dia, d in dias.items():
            if dia < desde or not d["texto"]:
                continue
            h = sorted(d["horas"])
            # Tiempo activo: las pausas de más de 10 minutos no cuentan.
            seg = sum(min((b - a).total_seconds(), 600) if (b - a).total_seconds() <= 600 else 0 for a, b in zip(h, h[1:]))
            txt = SECRETO.sub(lambda x: (x[1] or "") + "[oculto]", titulo or d["texto"])
            yield {"Fecha": dia, "Hora": time(h[0].hour, h[0].minute),
                   "Actividad": txt if len(txt) <= 140 else txt[:139] + "…", "Área": "Proyecto",
                   "Proyecto": Path(d["cwd"]).name or None, "Minutos": max(1, round(seg / 60)), "Estado": "Hecho",
                   "Resultado": f"{len(d['archivos'])} archivo{'s' * (len(d['archivos']) > 1)} modificado{'s' * (len(d['archivos']) > 1)}" if d["archivos"] else None,
                   "Origen": f"Claude Code {f.stem[:8]}"}


def sincronizar(wb, ruta, a):
    ws = wb["Diario"]
    actuales = list(filas(ws, "Diario"))
    previas = {(fecha(d["Fecha"]), d["Origen"]): (n, d) for n, d in actuales if str(d["Origen"] or "").startswith("Claude Code ")}
    nuevos, cambiadas = [], 0
    for s in sesiones(date.today() - timedelta(days=a.dias)):
        n, d = previas.get((s["Fecha"], s["Origen"]), (None, None))
        if n is None:
            nuevos.append(s)
        elif d["Minutos"] != s["Minutos"]:  # respeta lo que se haya corregido en las demás columnas
            poner(ws, n, "Diario", {"Minutos": s["Minutos"]})
            cambiadas += 1
    nuevos.sort(key=lambda s: (s["Fecha"], s["Hora"]))
    hechos = insertar(ws, "Diario", actuales, nuevos) if nuevos else []
    if hechos or cambiadas:
        guardar(wb, ruta)
    print(f"Diario al día: {len(hechos)} sesiones nuevas, {cambiadas} actualizadas", *hechos[-20:], sep="\n")


def actualizar(wb, ruta, a):
    hoja = buscar(a.hoja, HOJAS, "Hoja")
    ws, cambios = wb[hoja], validar(hoja, leer_json(), parcial=True)
    for n, d in filas(ws, hoja):
        if llano(d.get("ID") or "") == llano(a.id):
            poner(ws, n, hoja, cambios)
            guardar(wb, ruta)
            print("Antes:   " + salida(d))
            print("Después: " + salida({**d, **cambios}))
            return
    raise ValueError(f"No existe {a.id} en {hoja}")


def listar(wb, a):
    hoja = buscar(a.hoja, HOJAS, "Hoja")
    filtros = []
    for f in a.filtro:
        if "=" not in f:
            raise ValueError("--filtro se escribe Columna=valor")
        k, v = f.split("=", 1)
        filtros.append((buscar(k, HOJAS[hoja], "Columna"), llano(v)))
    res = []
    for _, d in filas(wb[hoja], hoja):
        f = fecha(d["Fecha"])
        if (a.desde and (not f or f < a.desde)) or (a.hasta and (not f or f > a.hasta)):
            continue
        if all(v in llano(d.get(k) or "") for k, v in filtros):
            res.append((f or date.max, str(d.get("Hora") or "99"), salida(d)))
    res.sort(key=lambda x: x[:2])
    for x in res[:a.limite]:
        print(x[2])
    print(f"{len(res)} registros" + (f"; mostrados {a.limite}" if len(res) > a.limite else ""))


def resumen(wb, a):
    try:
        mes = datetime.strptime(a.mes, "%Y-%m") if a.mes else datetime.now()
    except ValueError:
        raise ValueError("--mes se escribe AAAA-MM") from None
    hoy = date.today()

    def en_mes(d):
        f = fecha(d["Fecha"])
        return f and (f.year, f.month) == (mes.year, mes.month)

    fin = [d for _, d in filas(wb["Finanzas"], "Finanzas")]
    sin_importe = sum(not isinstance(d["Importe"], (int, float)) for d in fin)
    fin = [d for d in fin if isinstance(d["Importe"], (int, float))]
    ag = [d for _, d in filas(wb["Agenda"], "Agenda") if d["Estado"] == "Pendiente"]
    ad = [d for _, d in filas(wb["Administración"], "Administración") if d["Estado"] != "Cerrado"]
    lo = [d for _, d in filas(wb["Logística"], "Logística") if en_mes(d)]

    def suma(tipo, estado, solo_mes=True):
        return round(sum(d["Importe"] for d in fin if d["Tipo"] == tipo and d["Estado"] == estado
                         and (not solo_mes or en_mes(d))), 2)

    cat = {}
    for d in fin:
        if d["Tipo"] == "Gasto" and d["Estado"] == "Pagado" and en_mes(d):
            cat[d["Categoría"]] = round(cat.get(d["Categoría"], 0) + d["Importe"], 2)
    ent, inc = (sum(d["Estado"] == e for d in lo) for e in ("Entregado", "Incidencia"))
    vence = [fecha(d["Vencimiento"]) for d in ad if fecha(d["Vencimiento"])]
    ing, gas = suma("Ingreso", "Pagado"), suma("Gasto", "Pagado")
    proy, diario = {}, [d for _, d in filas(wb["Diario"], "Diario") if en_mes(d)]
    for d in diario:
        if isinstance(d["Minutos"], (int, float)):
            k = d["Proyecto"] or d["Área"] or "Otro"
            proy[k] = proy.get(k, 0) + d["Minutos"]
    r = {"mes": f"{mes:%Y-%m}",
         "diario": {"actividades": len(diario), "minutos_por_proyecto": dict(sorted(proy.items(), key=lambda x: -x[1]))},
         "finanzas": {"ingresos": ing, "gastos": gas, "balance": round(ing - gas, 2),
                      "gastos_por_categoria": dict(sorted(cat.items(), key=lambda x: -x[1])),
                      "pendiente_pagar_total": suma("Gasto", "Pendiente", False),
                      "pendiente_cobrar_total": suma("Ingreso", "Pendiente", False)},
         "agenda": {"pendientes": len(ag), "atrasadas": sum(bool(fecha(d["Fecha"])) and fecha(d["Fecha"]) < hoy for d in ag)},
         "administracion": {"abiertos": len(ad), "vencidos": sum(v < hoy for v in vence),
                            "vencen_en_7_dias": sum(hoy <= v <= hoy + timedelta(7) for v in vence)},
         "logistica": {"registros": len(lo), "entregados": ent, "incidencias": inc,
                       "efectividad_pct": round(100 * ent / (ent + inc), 1) if ent + inc else None}}
    if sin_importe:
        r["aviso"] = f"{sin_importe} filas de Finanzas sin importe numérico, no sumadas"
    print(json.dumps(r, ensure_ascii=False, indent=1))


def ics(wb, a):
    def esc(s):
        return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")

    def plegar(l):  # el formato limita cada línea a 75 bytes
        partes, act = [], ""
        for c in l:
            if len((act + c).encode()) > 73:
                partes.append(act)
                act = ""
            act += c
        return "\r\n ".join(partes + [act])

    sello = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    out, n = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Aesirx//Oficina//ES"], 0
    for _, d in filas(wb["Agenda"], "Agenda"):
        f = fecha(d["Fecha"])
        if d["Estado"] != "Pendiente" or not f or f < (a.desde or date.today()):
            continue
        out += ["BEGIN:VEVENT", f"UID:{d['ID'] or f'{f}-{n}'}@aesirx-oficina", f"DTSTAMP:{sello}Z"]
        h = convertir("Hora", "hora", d["Hora"])
        if h:
            ini = datetime.combine(f, h)
            out += [f"DTSTART:{ini:%Y%m%dT%H%M%S}", f"DTEND:{ini + timedelta(minutes=d['Minutos'] or 60):%Y%m%dT%H%M%S}"]
        else:
            out += [f"DTSTART;VALUE=DATE:{f:%Y%m%d}", f"DTEND;VALUE=DATE:{f + timedelta(1):%Y%m%d}"]
        out.append("SUMMARY:" + esc(d["Título"]))
        if d["Notas"]:
            out.append("DESCRIPTION:" + esc(d["Notas"]))
        out.append("END:VEVENT")
        n += 1
    out.append("END:VCALENDAR")
    a.salida.write_bytes(("\r\n".join(map(plegar, out)) + "\r\n").encode())
    print(f"{n} eventos en {a.salida}")


def main():
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding="utf-8")  # Windows no usa UTF-8 por defecto

    def dia(s):
        return datetime.strptime(s, "%Y-%m-%d").date()

    p = argparse.ArgumentParser(description="Registro en Excel de Aesirx")
    p.add_argument("--libro", type=Path, default=Path(os.environ.get("AESIRX_LIBRO") or Path.home() / "Aesirx" / "gestion.xlsx"))
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("hojas")
    s.add_parser("esquema")
    x = s.add_parser("anadir")
    x.add_argument("hoja")
    x.add_argument("--permitir-duplicado", action="store_true")
    x = s.add_parser("actualizar")
    x.add_argument("hoja")
    x.add_argument("id")
    x = s.add_parser("listar")
    x.add_argument("hoja")
    x.add_argument("--desde", type=dia)
    x.add_argument("--hasta", type=dia)
    x.add_argument("--filtro", action="append", default=[])
    x.add_argument("--limite", type=int, default=50)
    s.add_parser("resumen").add_argument("--mes")
    s.add_parser("sincronizar").add_argument("--dias", type=int, default=30)
    x = s.add_parser("ics")
    x.add_argument("salida", type=Path)
    x.add_argument("--desde", type=dia)
    a = p.parse_args()

    warnings.filterwarnings("ignore", module="openpyxl")  # avisos inocuos de libros guardados con LibreOffice
    ruta = a.libro.expanduser()
    if a.orden == "esquema":
        print(json.dumps({h: [{"n": c, "t": "opcion" if isinstance(t, list) else t, "o": o, **({"v": t} if isinstance(t, list) else {})}
                              for c, (t, o, _) in cols.items() if c != "ID"] for h, cols in HOJAS.items()}, ensure_ascii=False))
        return
    if a.orden == "hojas":
        print("Libro:", ruta)
        for h, cols in HOJAS.items():
            print(f"{h}: " + "; ".join(c + ("*" if o else "") + (f" [{'|'.join(t)}]" if isinstance(t, list) else "")
                                       for c, (t, o, _) in cols.items() if c != "ID"))
        print("* obligatoria")
        return
    try:
        with bloqueo(ruta):
            wb = cargar(ruta)
            if a.orden in ("anadir", "actualizar", "sincronizar"):
                {"anadir": anadir, "actualizar": actualizar, "sincronizar": sincronizar}[a.orden](wb, ruta, a)
            else:
                {"listar": listar, "resumen": resumen, "ics": ics}[a.orden](wb, a)
        if a.orden in ("anadir", "actualizar"):
            avisar_nucleo()
    except ValueError as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
