#!/usr/bin/env python3
"""Herramientas PDF del agente APOLO. Nunca modifica el archivo original.

Firma: Aesirx
"""
import argparse
import html
import json
import re
import sys
import warnings
from datetime import date
from pathlib import Path

try:
    import pymupdf
except ImportError:
    sys.exit("Falta PyMuPDF. Mira la sección de preparación del README.")

ESTILOS = {(False, False): "helv", (True, False): "hebo", (False, True): "heit", (True, True): "hebi"}
SERIFA = {(False, False): "tiro", (True, False): "tibo", (False, True): "tiit", (True, True): "tibi"}


class Fallo(Exception):
    pass


# ---------------------------------------------------------------- utilidades

def abrir(ruta, editar=False, ignorar_firma=False):
    if not ruta.is_file():
        raise Fallo(f"No existe {ruta}")
    try:
        doc = pymupdf.open(ruta)
    except Exception as e:
        raise Fallo(f"No puedo abrir {ruta}: {e}") from None
    if not doc.is_pdf:
        raise Fallo(f"{ruta} no es un PDF")
    if doc.needs_pass:
        raise Fallo(f"{ruta} pide contraseña. Ábrelo tú y guarda una copia sin ella.")
    if editar and doc.get_sigflags() > 0 and not ignorar_firma:
        raise Fallo("El PDF está firmado digitalmente y editarlo invalida la firma. Usa --ignorar-firma si lo aceptas.")
    return doc


def destino(a, origenes=()):
    s = a.salida
    if any(o.exists() and s.exists() and s.samefile(o) for o in origenes):
        raise Fallo("La salida no puede ser el archivo original")
    if s.exists() and not a.sobrescribir:
        raise Fallo(f"Ya existe {s}. Elige otro nombre o usa --sobrescribir")
    s.parent.mkdir(parents=True, exist_ok=True)
    return s


def guardar(doc, s, **k):
    doc.save(s, garbage=3, deflate=True, **k)
    print(f"Guardado: {s} ({len(doc)} páginas, {s.stat().st_size / 1024:.0f} KB)")


def paginas(txt, total):
    """'1-3,7,-1' → índices desde cero, en ese orden."""
    if not txt:
        return list(range(total))
    out = []
    for p in txt.split(","):
        m = re.fullmatch(r"\s*(-?\d+)(?:-(\d+|fin))?\s*", p)
        if not m:
            raise Fallo(f"Páginas no válidas: {p!r}. Ejemplo: 1-3,7,10-fin")
        a = int(m[1])
        a = total + 1 + a if a < 0 else a
        b = a if m[2] is None else total if m[2] == "fin" else int(m[2])
        if not (1 <= a <= total and 1 <= b <= total):
            raise Fallo(f"El documento tiene {total} páginas; {p.strip()} se sale")
        out += [x - 1 for x in (range(a, b + 1) if a <= b else range(a, b - 1, -1))]
    return out


def leer_json():
    try:
        return json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except ValueError as e:
        raise Fallo(f"JSON no válido: {e}") from None


# ---------------------------------------------------------------- leer

def info(a):
    d = abrir(a.pdf)
    vacias = [i + 1 for i, p in enumerate(d) if not p.get_text().strip()]
    campos = sum(1 for p in d for _ in p.widgets() or [])
    r = {"paginas": len(d), "tamano_mm": [round(x * 0.352778) for x in d[0].rect.br] if len(d) else None,
         "titulo": d.metadata.get("title") or None, "autor": d.metadata.get("author") or None,
         "firmado": d.get_sigflags() > 0, "campos_formulario": campos,
         "imagenes": len({x[0] for p in d for x in p.get_images()}),
         "paginas_sin_texto": vacias[:50], "kb": round(a.pdf.stat().st_size / 1024)}
    if vacias:
        r["nota"] = "Las páginas sin texto pueden ser escaneos: usa ocr"
    print(json.dumps(r, ensure_ascii=False, indent=1))


def texto(a):
    d = abrir(a.pdf)
    pags = paginas(a.paginas, len(d))
    bloques, tamanos = [], {}
    for i in pags:
        for b in d[i].get_text("dict", sort=True)["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    t = round(s["size"], 1)
                    tamanos[t] = tamanos.get(t, 0) + len(s["text"].strip())
    base = max(tamanos, key=tamanos.get, default=10)
    for i in pags:
        bloques.append(f"<!-- página {i + 1} -->")
        tablas = [t for t in d[i].find_tables().tables if t.row_count > 1 and t.col_count > 1]
        puestas = set()
        for b in d[i].get_text("dict", sort=True)["blocks"]:
            lineas = [l for l in b.get("lines", []) if "".join(s["text"] for s in l["spans"]).strip()]
            if not lineas:
                continue
            centro = pymupdf.Rect(b["bbox"])
            centro = pymupdf.Point((centro.x0 + centro.x1) / 2, (centro.y0 + centro.y1) / 2)
            n = next((n for n, t in enumerate(tablas) if centro in pymupdf.Rect(t.bbox)), None)
            if n is not None:
                if n not in puestas:
                    puestas.add(n)
                    filas = [[" ".join((c or "").split()).replace("|", "\\|") for c in f] for f in tablas[n].extract()]
                    filas.insert(1, ["---"] * len(filas[0]))
                    bloques.append("\n".join("| " + " | ".join(f) + " |" for f in filas))
                continue
            t = "\n".join("".join(s["text"] for s in l["spans"]).strip() for l in lineas)
            t = re.sub(r"(?m)^[•▪◦●]\s*", "- ", t)
            t = re.sub(r"(?m)^(-|\d+[.)])\s*\n", r"\1 ", t)
            tam = max(s["size"] for l in lineas for s in l["spans"])
            nivel = 1 if tam > base * 1.6 else 2 if tam > base * 1.25 else 3 if tam > base * 1.1 else 0
            bloques.append("#" * nivel + " " + t.replace("\n", " ") if nivel and len(t) < 200 else t)
    out = "\n\n".join(bloques) + "\n"
    if a.salida:
        destino(a, [a.pdf]).write_text(out, encoding="utf-8")
        print(f"Guardado: {a.salida} ({len(out)} caracteres)")
    else:
        print(out)


def ver(a):
    d = abrir(a.pdf)
    pags = paginas(a.paginas, len(d))
    if len(pags) > 10:
        raise Fallo("Pide como mucho 10 páginas con --paginas")
    a.carpeta.mkdir(parents=True, exist_ok=True)
    for i in pags:
        f = a.carpeta / f"{a.pdf.stem}-p{i + 1}.png"
        d[i].get_pixmap(dpi=a.dpi).save(f)
        print(f.resolve())


# ---------------------------------------------------------------- organizar

def unir(a):
    s, out = destino(a, a.pdfs), pymupdf.open()
    for f in a.pdfs:
        out.insert_pdf(abrir(f))
    guardar(out, s)


def extraer(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s = destino(a, [a.pdf])
    d.select(paginas(a.paginas, len(d)))
    guardar(d, s)


def girar(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s = destino(a, [a.pdf])
    for i in set(paginas(a.paginas, len(d))):
        d[i].set_rotation((d[i].rotation + a.grados) % 360)
    guardar(d, s)


# ---------------------------------------------------------------- editar

def coincidencias(pagina, buscar):
    """Texto exacto dentro de una misma línea, con su posición y estilo."""
    todas, lineas = [], []
    for b in pagina.get_text("rawdict", flags=pymupdf.TEXT_PRESERVE_WHITESPACE)["blocks"]:
        for l in b.get("lines", []):
            cs = [(c, s) for s in l["spans"] for c in s["chars"]]
            lineas.append((l, cs))
            todas += [pymupdf.Rect(c["bbox"]) for c, _ in cs if c["c"].strip()]
    for l, cs in lineas:
        t = "".join(c["c"] for c, _ in cs).replace("\xa0", " ")
        if len(t) != len(cs):
            continue
        i = t.find(buscar)
        while i >= 0:
            trozo = cs[i:i + len(buscar)]
            caja = pymupdf.Rect(trozo[0][0]["bbox"])
            for c, _ in trozo:
                caja |= pymupdf.Rect(c["bbox"])
            yield l, trozo[0], caja, todas
            i = t.find(buscar, i + len(buscar))


def parecida(nombre, f):
    """Fuente incluida más cercana: la original suele traer solo las letras que ya usa el PDF."""
    n = nombre.lower()
    estilo = (bool(f & 16) or "bold" in n, bool(f & 2) or "italic" in n or "oblique" in n)
    if "fira" in n and "mono" not in n:
        try:
            return pymupdf.Font({(0, 0): "figo", (1, 0): "figbo", (0, 1): "figit", (1, 1): "figbi"}[estilo])
        except Exception:
            pass  # falta pymupdf-fonts
    if re.search(r"mono|courier|consol|cascadia|menlo", n):
        return pymupdf.Font("cour")
    # La marca "serif" de muchos PDF es errónea; el nombre es más fiable.
    serifa = re.search(r"times|roman|garamond|georgia|cambria|palatino|bookman|minion|nimbusrom|(?<!sans)serif", n)
    return pymupdf.Font((SERIFA if serifa else ESTILOS)[estilo])


def quitar(pagina, cajas):
    for c in cajas:
        alto = c.height * 0.25  # evita tocar las líneas vecinas
        pagina.add_redact_annot(pymupdf.Rect(c.x0 + .3, c.y0 + alto, c.x1 - .3, c.y1 - alto), fill=False)
    pagina.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)


def reemplazar(a):
    cambios = leer_json()
    if not isinstance(cambios, dict) or not all(k and isinstance(v, str) for k, v in cambios.items()):
        raise Fallo('Escribe un objeto JSON: {"texto actual": "texto nuevo"}')
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, cuenta, avisos = destino(a, [a.pdf]), dict.fromkeys(cambios, 0), []
    for i in paginas(a.paginas, len(d)):
        p, cajas, escribir = d[i], [], []
        for viejo, nuevo in cambios.items():
            for l, (c, sp), caja, todas in coincidencias(p, viejo):
                if abs(l["dir"][0] - 1) > .01 or p.rotation:
                    raise Fallo(f"Página {i + 1}: {viejo!r} está girado; no puedo sustituirlo bien")
                if any(caja.intersects(x + (.5, 2, -.5, -2)) for x in cajas):
                    raise Fallo(f"Página {i + 1}: {viejo!r} se solapa con otro cambio; hazlos por separado")
                fuente = parecida(sp["font"], sp["flags"])
                falta = [x for x in nuevo if not fuente.has_glyph(ord(x))]
                if falta:
                    raise Fallo(f"No puedo escribir estos caracteres: {' '.join(falta)}")
                # Sitio libre hasta el siguiente texto a la derecha o el margen.
                dcha = [r.x0 for r in todas if r.x0 >= caja.x1 - .5 and r.y0 < caja.y1 - 2 and r.y1 > caja.y0 + 2]
                sitio = min(dcha, default=p.rect.width - 20) - caja.x0
                tam, ancho = sp["size"], fuente.text_length(nuevo, sp["size"])
                if ancho > sitio + .5:
                    if sitio < ancho * .85:
                        raise Fallo(f"Página {i + 1}: {nuevo!r} no cabe en el hueco de {viejo!r}. "
                                    "Usa un texto más corto o rehaz el documento con crear")
                    tam *= sitio / ancho
                    avisos.append(f"página {i + 1}: {nuevo!r} algo más pequeño para que quepa")
                cajas.append(caja)
                escribir.append((c["origin"], nuevo, fuente, tam, sp["color"]))
                cuenta[viejo] += 1
        if cajas:
            quitar(p, cajas)
            for origen, nuevo, fuente, tam, color in escribir:
                if nuevo:
                    tw = pymupdf.TextWriter(p.rect)
                    tw.append(origen, nuevo, font=fuente, fontsize=tam)
                    tw.write_text(p, color=pymupdf.sRGB_to_pdf(color))
    faltan = [k for k, n in cuenta.items() if not n]
    if faltan:
        raise Fallo(f"No encuentro {faltan} (mayúsculas exactas, en una sola línea). No se ha guardado nada")
    guardar(d, s)
    print(json.dumps({"cambios": cuenta, "avisos": avisos}, ensure_ascii=False))


def tachar(a):
    """Censura real: borra el texto y lo que haya debajo, no solo lo tapa."""
    lista = leer_json()
    if not isinstance(lista, list) or not lista or not all(isinstance(x, str) and x.strip() for x in lista):
        raise Fallo('Escribe una lista JSON: ["texto a ocultar"]')
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, cuenta = destino(a, [a.pdf]), dict.fromkeys(lista, 0)
    for p in d:
        for t in lista:
            for r in p.search_for(t):
                p.add_redact_annot(r, fill=(0, 0, 0))
                cuenta[t] += 1
        p.apply_redactions()
    faltan = [k for k, n in cuenta.items() if not n]
    if faltan:
        raise Fallo(f"No encuentro {faltan}. No se ha guardado nada")
    d.scrub(redactions=False, hidden_text=False, reset_fields=False, reset_responses=False)
    d.set_toc([])
    guardar(d, s)
    quedan = [t for t in lista if any(p.search_for(t) for p in pymupdf.open(s))]
    if quedan:
        s.unlink()
        raise Fallo(f"Sigue apareciendo {quedan}; he borrado la salida")
    sin = [i + 1 for i, p in enumerate(d) if p.get_images()]
    print(json.dumps({"zonas_tachadas": cuenta, "revisar_imagenes_en_paginas": sin}, ensure_ascii=False))


def marca(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, f = destino(a, [a.pdf]), pymupdf.Font("hebo")
    for i in paginas(a.paginas, len(d)):
        p = d[i]
        if p.rotation:
            p.remove_rotation()
        p.wrap_contents()
        r = p.rect
        c = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
        tam = min(110, 0.72 * (r.width ** 2 + r.height ** 2) ** .5 / f.text_length(a.texto, 1))
        tw = pymupdf.TextWriter(r, opacity=.13)
        tw.append((c.x - f.text_length(a.texto, tam) / 2, c.y + tam * .35), a.texto, font=f, fontsize=tam)
        tw.write_text(p, color=(.2, .25, .3), morph=(c, pymupdf.Matrix(45)))
    guardar(d, s)


def numerar(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, f = destino(a, [a.pdf]), pymupdf.Font("helv")
    for i, p in enumerate(d, 1):
        if p.rotation:
            p.remove_rotation()
        p.wrap_contents()
        t = f"{i} / {len(d)}"
        tw = pymupdf.TextWriter(p.rect)
        tw.append(((p.rect.width - f.text_length(t, 9)) / 2, p.rect.height - 20), t, font=f, fontsize=9)
        tw.write_text(p, color=(.35, .4, .45))
    guardar(d, s)


def campos(a):
    d = abrir(a.pdf)
    r = [{"campo": w.field_name, "tipo": w.field_type_string, "valor": w.field_value, "pagina": p.number + 1,
          **({"opciones": w.choice_values} if w.choice_values else {})} for p in d for w in p.widgets() or []]
    print(json.dumps(r, ensure_ascii=False, indent=1) if r else "No tiene campos de formulario")


def rellenar(a):
    datos = leer_json()
    if not isinstance(datos, dict) or not datos:
        raise Fallo('Escribe un objeto JSON: {"campo": "valor"}')
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, hechos = destino(a, [a.pdf]), set()
    for p in d:
        for w in p.widgets() or []:
            if w.field_name in datos:
                v = datos[w.field_name]
                if w.field_type == pymupdf.PDF_WIDGET_TYPE_SIGNATURE:
                    raise Fallo("La firma la pone la persona, no el programa")
                if w.field_type == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
                    v = v == w.on_state()
                elif w.field_type == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                    v = bool(v)
                else:
                    v = str(v)
                w.field_value = v
                w.update()
                hechos.add(w.field_name)
    if set(datos) - hechos:
        raise Fallo(f"No existen estos campos: {sorted(set(datos) - hechos)}. No se ha guardado nada")
    guardar(d, s)


def comprimir(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s = destino(a, [a.pdf])
    d.rewrite_images(dpi_threshold=a.dpi + 40, dpi_target=a.dpi, quality=a.calidad)
    d.subset_fonts()
    d.save(s, garbage=4, deflate=True, clean=True, use_objstms=1)
    x, y = a.pdf.stat().st_size, s.stat().st_size
    if y >= x:
        s.unlink()
        raise Fallo("Ya estaba optimizado; no he creado otro archivo")
    print(f"Guardado: {s} ({x / 1024:.0f} KB → {y / 1024:.0f} KB)")


def ocr(a):
    d = abrir(a.pdf, True, a.ignorar_firma)
    s, out, n = destino(a, [a.pdf]), pymupdf.open(), 0
    for p in d:
        if p.get_text().strip():
            out.insert_pdf(d, from_page=p.number, to_page=p.number)
            continue
        try:
            b = p.get_pixmap(dpi=300).pdfocr_tobytes(language=a.idioma)
        except Exception as e:
            raise Fallo(f"Falta Tesseract o su idioma {a.idioma!r}: {e}") from None
        out.insert_pdf(pymupdf.open("pdf", b))
        n += 1
    if not n:
        raise Fallo("Todas las páginas tienen ya texto")
    guardar(out, s)
    print(f"{n} páginas reconocidas; revisa cifras y nombres")


# ---------------------------------------------------------------- redactar

def crear(a):
    """Markdown con cabecera opcional (titulo, subtitulo, autor, fecha, color, portada) → PDF maquetado."""
    import io
    try:
        from markdown_it import MarkdownIt
        from reportlab.lib.colors import HexColor, white
        from reportlab.lib.enums import TA_CENTER, TA_RIGHT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle as Estilo
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, HRFlowable, Image, ListFlowable, ListItem,
                                        NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle, XPreformatted)
        import pymupdf_fonts
    except ImportError as e:
        raise Fallo(f"Falta {e.name}. Mira la sección de preparación del README") from None

    md = a.markdown.read_text(encoding="utf-8-sig")
    meta = {}
    m = re.match(r"---\s*\n(.*?)\n---\s*(?:\n|$)", md, re.S)
    if m:
        for l in m[1].splitlines():
            if ":" in l:
                k, v = l.split(":", 1)
                meta[k.strip().lower().replace("í", "i")] = v.strip().strip("\"'")
        md = md[m.end():]
    s = destino(a, [a.markdown])
    color = meta.get("color", "#0F7C8A")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise Fallo(f"Color no válido {color!r}; ejemplo: #0F7C8A")
    acento, tinta, gris = HexColor(color), HexColor("#14283A"), HexColor("#5C6B78")
    rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    suave = HexColor("#" + "".join(f"{round(255 - (255 - c) * .09):02X}" for c in rgb))
    linea = HexColor("#" + "".join(f"{round(255 - (255 - c) * .30):02X}" for c in rgb))

    glifos = {}
    for n, k in {"Tx": "figo", "TxB": "figbo", "TxI": "figit", "TxZ": "figbi", "Mo": "cascadia"}.items():
        f = TTFont(n, io.BytesIO(pymupdf_fonts.fontbuffers[k]()))
        pdfmetrics.registerFont(f)
        glifos[n] = f.face.charToGlyph
    pdfmetrics.registerFontFamily("Tx", normal="Tx", bold="TxB", italic="TxI", boldItalic="TxZ")
    raros = sorted({c for c in md + "".join(meta.values()) if ord(c) > 126 and ord(c) not in glifos["Tx"] and c != "\ufe0f"})

    W, H = A4
    M = 62
    ancho = W - 2 * M
    cuerpo = Estilo("p", fontName="Tx", fontSize=10.5, leading=16, textColor=HexColor("#24323E"), spaceAfter=8)
    titulos = {1: Estilo("h1", fontName="TxB", fontSize=19, leading=24, textColor=tinta, spaceBefore=18, spaceAfter=8, keepWithNext=1),
               2: Estilo("h2", fontName="TxB", fontSize=14, leading=19, textColor=acento, spaceBefore=14, spaceAfter=6, keepWithNext=1),
               3: Estilo("h3", fontName="TxB", fontSize=11.5, leading=16, textColor=tinta, spaceBefore=10, spaceAfter=4, keepWithNext=1)}
    celda = Estilo("td", parent=cuerpo, fontSize=9.3, leading=13, spaceAfter=0)
    cab = Estilo("th", parent=celda, fontName="TxB", textColor=white)
    cita = Estilo("q", parent=cuerpo, spaceAfter=0, textColor=tinta)
    codigo = Estilo("pre", fontName="Mo", fontSize=8.3, leading=12, textColor=tinta)

    def en_linea(tok):
        out = []
        for t in tok.children or []:
            if t.type == "text":
                out.append(html.escape(t.content, quote=False))
            elif t.type == "code_inline":
                out.append(f'<font name="Mo" size="8.8" color="{color}">{html.escape(t.content, quote=False)}</font>')
            elif t.type == "softbreak":
                out.append(" ")
            elif t.type == "hardbreak":
                out.append("<br/>")
            elif t.type == "link_open":
                out.append(f'<a href="{html.escape(t.attrs["href"])}" color="{color}"><u>')
            elif t.type == "link_close":
                out.append("</u></a>")
            elif t.type in ETIQ:
                out.append(ETIQ[t.type])
        return "".join(out)

    ETIQ = {"strong_open": "<b>", "strong_close": "</b>", "em_open": "<i>", "em_close": "</i>",
            "s_open": "<strike>", "s_close": "</strike>"}

    def imagen(tok, disp):
        src = tok.attrs["src"]
        if re.match(r"[a-z]+:", src):
            raise Fallo(f"Usa imágenes locales, no {src}")
        f = (a.markdown.parent / src).resolve()
        if not f.is_file():
            raise Fallo(f"No existe la imagen {src}")
        w, h = ImageReader(str(f)).getSize()
        k = min(disp / w, 380 / h, .75)
        out = [Spacer(1, 4), Image(str(f), w * k, h * k)]
        if tok.content:
            out.append(Paragraph(html.escape(tok.content), Estilo("pie", parent=celda, fontSize=8.5, textColor=gris, alignment=TA_CENTER, spaceBefore=4)))
        return out + [Spacer(1, 10)]

    def bloque(ts, i, fin, disp, est=cuerpo):
        out = []
        while i < fin:
            t = ts[i]
            if t.type == "heading_open":
                n = min(int(t.tag[1]), 3)
                out += [CondPageBreak(80), Paragraph(en_linea(ts[i + 1]), titulos[n])]
                i += 3
            elif t.type == "paragraph_open":
                hijos = ts[i + 1].children or []
                if len(hijos) == 1 and hijos[0].type == "image":
                    out += imagen(hijos[0], disp)
                else:
                    if any(c.type == "image" for c in hijos):
                        raise Fallo("Pon cada imagen en su propio párrafo")
                    x = en_linea(ts[i + 1])
                    if x.strip():
                        out.append(Paragraph(x, est))
                i += 3
            elif t.type in ("bullet_list_open", "ordered_list_open", "blockquote_open", "table_open"):
                j = i + 1
                while not (ts[j].type == t.type.replace("_open", "_close") and ts[j].level == t.level):
                    j += 1
                if t.type == "blockquote_open":
                    x = Table([[bloque(ts, i + 1, j, disp - 30, cita)]], colWidths=[disp])
                    x.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), suave), ("LINEBEFORE", (0, 0), (0, -1), 3, acento),
                                           ("LEFTPADDING", (0, 0), (-1, -1), 15), ("RIGHTPADDING", (0, 0), (-1, -1), 15),
                                           ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
                    out += [Spacer(1, 4), x, Spacer(1, 12)]
                elif t.type == "table_open":
                    out += tabla(ts, i, j, disp)
                else:
                    items, k = [], i + 1
                    while k < j:
                        f = k + 1
                        while not (ts[f].type == "list_item_close" and ts[f].level == ts[k].level):
                            f += 1
                        items.append(ListItem(bloque(ts, k + 1, f, disp - 20, Estilo("li", parent=est, spaceAfter=4)), leftIndent=20))
                        k = f + 1
                    if t.type[0] == "o":
                        o = dict(bulletType="1", start=int(t.attrs.get("start", 1)), bulletFormat="%s.", bulletFontName="TxB", bulletFontSize=10)
                    else:
                        o = dict(bulletType="bullet", start="•", bulletFontName="TxB", bulletFontSize=11)
                    out += [ListFlowable(items, bulletColor=acento, leftIndent=20, **o), Spacer(1, 6)]
                i = j + 1
            elif t.type in ("fence", "code_block"):
                tope = max(20, int((disp - 24) / pdfmetrics.stringWidth("0", "Mo", 8.3)))
                lin = [l[k:k + tope] for l in t.content.rstrip("\n").expandtabs(4).split("\n") for k in range(0, max(len(l), 1), tope)]
                filas = [[XPreformatted(html.escape(l, quote=False) or " ", codigo)] for l in lin]
                x = Table(filas, colWidths=[disp])
                x.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), HexColor("#F3F5F7")), ("LEFTPADDING", (0, 0), (-1, -1), 12),
                                       ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                                       ("TOPPADDING", (0, 0), (-1, 0), 9), ("BOTTOMPADDING", (0, -1), (-1, -1), 9)]))
                out += [x, Spacer(1, 12)]
                i += 1
            elif t.type == "hr":
                out.append(HRFlowable(width="100%", thickness=.8, color=linea, spaceBefore=8, spaceAfter=12))
                i += 1
            elif t.type == "html_block":
                if "salto" in t.content:
                    out.append(PageBreak())
                i += 1
            else:
                raise Fallo(f"Elemento Markdown no admitido: {t.type}")
        return out

    def tabla(ts, i, j, disp):
        filas, planas, alin = [], [], []
        for k in range(i, j):
            t = ts[k]
            if t.type == "tr_open":
                filas.append([])
                planas.append([])
            elif t.type in ("th_open", "td_open"):
                b, dcha = (cab if t.type == "th_open" else celda), "right" in str(t.attrs.get("style", ""))
                centro = "center" in str(t.attrs.get("style", ""))
                e = Estilo("c", parent=b, alignment=TA_RIGHT if dcha else TA_CENTER if centro else 0)
                filas[-1].append(Paragraph(en_linea(ts[k + 1]), e))
                planas[-1].append("".join(c.content for c in ts[k + 1].children or []))
        n = len(filas[0])
        anchos = lambda c, f: max(pdfmetrics.stringWidth(x, "TxB", 9.3) for x in f(c)) + 20
        minimo = [anchos(c, lambda c: [w for r in planas for w in (r[c].split() or [""])]) for c in range(n)]
        ideal = [max(minimo[c], anchos(c, lambda c: [r[c] for r in planas])) for c in range(n)]
        if sum(minimo) >= disp:
            col = [x * disp / sum(minimo) for x in minimo]
        elif sum(ideal) <= disp:
            col = [x * disp / sum(ideal) for x in ideal]
        else:
            k = (disp - sum(minimo)) / (sum(ideal) - sum(minimo))
            col = [a_ + (b_ - a_) * k for a_, b_ in zip(minimo, ideal)]
        x = Table(filas, colWidths=col, repeatRows=1)
        x.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), tinta), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, suave]),
                               ("LINEBELOW", (0, 1), (-1, -1), .5, linea), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        return [Spacer(1, 4), x, Spacer(1, 14)]

    ts = MarkdownIt("commonmark").enable(["table", "strikethrough"]).parse(md)
    titulo = meta.get("titulo")
    if not titulo and ts and ts[0].type == "heading_open" and ts[0].tag == "h1":
        titulo = "".join(c.content for c in ts[1].children)
        ts = ts[3:]
    titulo = titulo or a.markdown.stem
    portada = meta.get("portada", "no").lower() in ("si", "sí", "true")
    pie = " · ".join(x for x in (meta.get("autor"), meta.get("fecha")) if x)

    def hexagonos(c, cx, cy, r, n):  # trama hexagonal original, decorativa
        from math import cos, pi, sin
        for q in range(-n, n + 1):
            for z in range(max(-n, -q - n), min(n, -q + n) + 1):
                x, y = cx + r * 1.5 * q, cy + r * 3 ** .5 * (z + q / 2)
                p = c.beginPath()
                for k in range(6):
                    (p.lineTo if k else p.moveTo)(x + r * .9 * cos(k * pi / 3), y + r * .9 * sin(k * pi / 3))
                p.close()
                c.setFillColor(acento, alpha=.12 + .11 * ((q * 7 + z * 13) % 5))
                c.drawPath(p, stroke=0, fill=1)

    t_est = Estilo("T", fontName="TxB", fontSize=32 if portada else 24, leading=39 if portada else 30, textColor=white if portada else tinta)
    s_est = Estilo("S", fontName="Tx", fontSize=14 if portada else 11.5, leading=20 if portada else 17, textColor=HexColor("#D5E0E8") if portada else gris)
    t_par, s_par = Paragraph(html.escape(titulo), t_est), Paragraph(html.escape(meta.get("subtitulo", "")), s_est)

    def dibuja_portada(c, _):
        c.setFillColor(tinta)
        c.rect(0, 0, W, H, stroke=0, fill=1)
        c.saveState()
        hexagonos(c, W - 60, H - 90, 46, 3)
        c.restoreState()
        _, h = t_par.wrap(ancho, 500)
        y = 330
        t_par.drawOn(c, M, y)
        c.setFillColor(acento)
        c.rect(M, y + h + 20, 54, 4, stroke=0, fill=1)
        if meta.get("subtitulo"):
            _, h2 = s_par.wrap(ancho, 300)
            s_par.drawOn(c, M, y - h2 - 12)
        c.setFillColor(white)
        c.setFont("Tx", 10.5)
        c.drawString(M, 70, pie)

    class Numerado(Canvas):
        def __init__(self, *x, **k):
            super().__init__(*x, **k)
            self.hojas = []

        def showPage(self):
            self.hojas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            for n, h in enumerate(self.hojas, 1):
                self.__dict__.update(h)
                if not (portada and n == 1):
                    self.setStrokeColor(linea)
                    self.setLineWidth(.6)
                    self.line(M, 44, W - M, 44)
                    self.setFont("Tx", 8)
                    self.setFillColor(gris)
                    corto = titulo if len(titulo) <= 75 else titulo[:74] + "…"
                    self.drawString(M, 30, corto)
                    self.setFont("TxB", 8)
                    self.drawRightString(W - M, 30, f"{n} / {len(self.hojas)}")
                super().showPage()
            super().save()

    def franja(c, _):
        c.setFillColor(acento)
        c.rect(0, H - 7, W, 7, stroke=0, fill=1)

    marco = lambda: Frame(M, 58, ancho, H - 58 - 54, 0, 0, 0, 0)
    memoria = io.BytesIO()
    doc = BaseDocTemplate(memoria, pagesize=A4, title=titulo, author=meta.get("autor", ""), lang="es",
                          pageTemplates=([PageTemplate("portada", [marco()], onPage=dibuja_portada)] if portada else [])
                          + [PageTemplate("normal", [marco()], onPage=franja)])
    flujo = [NextPageTemplate("normal"), Spacer(1, 1), PageBreak()] if portada else [
        t_par, *([Spacer(1, 4), s_par] if meta.get("subtitulo") else []),
        *([Spacer(1, 6), Paragraph(html.escape(pie), Estilo("x", parent=celda, textColor=gris))] if pie else []),
        HRFlowable(width=54, thickness=3, color=acento, hAlign="LEFT", spaceBefore=12, spaceAfter=16)]
    flujo += bloque(ts, 0, len(ts), ancho)
    try:
        doc.build(flujo, canvasmaker=Numerado)
    except Exception as e:
        raise Fallo(f"No he podido maquetarlo: {e}") from None
    s.write_bytes(memoria.getvalue())
    print(f"Guardado: {s} ({len(pymupdf.open(s))} páginas)")
    if raros:
        print("Aviso: la fuente no tiene estos caracteres y saldrán vacíos: " + " ".join(raros))


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore")
    pymupdf.TOOLS.mupdf_display_errors(False)
    if hasattr(pymupdf, "no_recommend_layout"):
        pymupdf.no_recommend_layout()
    p = argparse.ArgumentParser(description="Herramientas PDF de Aesirx. Nunca modifica el original.")
    sub = p.add_subparsers(dest="orden", required=True)

    def orden(nombre, f, ayuda, salida=True, pdf=True, pags=False, edita=False):
        x = sub.add_parser(nombre, help=ayuda)
        x.set_defaults(f=f)
        if pdf:
            x.add_argument("pdf", type=Path)
        if salida is not None:
            x.add_argument("-o", "--salida", type=Path, required=salida)
            x.add_argument("--sobrescribir", action="store_true")
        if pags:
            x.add_argument("--paginas", help="ejemplo: 1-3,7,10-fin")
        if edita:
            x.add_argument("--ignorar-firma", action="store_true")
        return x

    orden("info", info, "datos del PDF", None)
    orden("texto", texto, "extrae el texto como Markdown", False, pags=True)
    x = orden("ver", ver, "páginas como imagen para revisarlas", None, pags=True)
    x.add_argument("--carpeta", type=Path, default=Path("vista-pdf"))
    x.add_argument("--dpi", type=int, default=90)
    orden("unir", unir, "junta varios PDF", pdf=False).add_argument("pdfs", type=Path, nargs="+")
    orden("extraer", extraer, "conserva solo --paginas, en ese orden", pags=True, edita=True)
    x = orden("girar", girar, "gira páginas", pags=True, edita=True)
    x.add_argument("--grados", type=int, choices=(90, 180, 270), required=True)
    orden("reemplazar", reemplazar, 'cambia textos; JSON por entrada: {"viejo": "nuevo"}', pags=True, edita=True)
    orden("tachar", tachar, 'borra datos sensibles; JSON por entrada: ["texto"]', edita=True)
    orden("marca", marca, "marca de agua", pags=True, edita=True).add_argument("--texto", required=True)
    orden("numerar", numerar, "números de página", edita=True)
    orden("campos", campos, "lista los campos de un formulario", None)
    orden("rellenar", rellenar, 'rellena un formulario; JSON por entrada: {"campo": "valor"}', edita=True)
    x = orden("comprimir", comprimir, "reduce el tamaño", edita=True)
    x.add_argument("--dpi", type=int, default=150)
    x.add_argument("--calidad", type=int, default=75)
    orden("ocr", ocr, "reconoce el texto de páginas escaneadas", edita=True).add_argument("--idioma", default="spa")
    orden("crear", crear, "maqueta un PDF desde Markdown", pdf=False).add_argument("markdown", type=Path)
    a = p.parse_args()
    try:
        a.f(a)
    except Fallo as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
