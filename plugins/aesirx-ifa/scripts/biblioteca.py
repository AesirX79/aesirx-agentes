#!/usr/bin/env python3
"""Biblioteca local de ALVA. Los libros y el índice no salen de este equipo.

  biblioteca.py indexar CARPETA            lee lo nuevo o cambiado (se puede repetir)
  biblioteca.py ocr [--limite N]           reconoce las páginas escaneadas; se puede parar y seguir
  biblioteca.py estado                     qué hay, qué falta y qué no se pudo leer
  biblioteca.py libros [texto]             lista de documentos con su número
  biblioteca.py odu "Ogbe Ogunda"          dónde se trata un odu, con sus variantes de nombre
  biblioteca.py buscar "texto" [--odu O] [--libro N]
  biblioteca.py leer N PAGINA[-FIN]        texto de un documento

Nombres propios de tu rama: ~/Aesirx/biblioteca/alias.txt, una línea por odu:
  Nombre que usas = Ogbe Ogunda

Firma: Aesirx
"""
import argparse
import hashlib
import html
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

BASE = Path(os.environ.get("AESIRX_BIBLIOTECA") or Path.home() / "Aesirx" / "biblioteca")
TEXTO = {".txt", ".md", ".html", ".htm", ".rtf", ".epub", ".docx", ".odt"}
OFFICE = {".doc", ".wpd", ".pages"}
IMAGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
TROZO = 3000

# Grafías habituales de los 16 odu mayores. Las de cada rama se añaden en alias.txt.
ODU = {
    "ogbe": ["ogbe", "obbe", "eyiogbe", "ejiogbe"], "oyekun": ["oyekun", "oyeku", "oyecun"], "iwori": ["iwori", "iguori"],
    "odi": ["odi", "oddi", "edi"], "irosun": ["irosun", "iroso", "irosso"], "ojuani": ["ojuani", "ojuane", "owonrin", "owani", "ojuoni"],
    "obara": ["obara", "obbara"], "okana": ["okana", "okanran", "ocana"], "ogunda": ["ogunda", "oggunda"], "osa": ["osa", "ossa"],
    "ika": ["ika", "ica"], "otrupon": ["otrupon", "oturupon", "otrupo", "otrumpon"], "otura": ["otura", "otuwa"], "irete": ["irete", "iretee"],
    "oshe": ["oshe", "oche", "ose"], "ofun": ["ofun", "offun", "orangun"],
}
MEJI = ["meji", "melli", "meyi"]


class Fallo(Exception):
    pass


def llano(s):
    s = unicodedata.normalize("NFD", s.lower())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in s if unicodedata.category(c) != "Mn")))


def base(crear=False):
    f = BASE / "indice.db"
    if not f.exists() and not crear:
        raise Fallo("La biblioteca está vacía. Primero: biblioteca.py indexar CARPETA")
    BASE.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(f)
    db.executescript("""
      CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, ruta TEXT UNIQUE, nombre TEXT, huella TEXT, mtime REAL, bytes INT, paginas INT, unidad TEXT, error TEXT);
      CREATE TABLE IF NOT EXISTS pendientes(doc INT, pagina INT, error TEXT, PRIMARY KEY(doc, pagina));
      CREATE VIRTUAL TABLE IF NOT EXISTS textos USING fts5(texto, doc UNINDEXED, pagina UNINDEXED, tokenize="unicode61 remove_diacritics 2");
      CREATE TABLE IF NOT EXISTS mapa(doc INT, pagina INT, fila INT, PRIMARY KEY(doc, pagina));
    """)
    return db


def poner(db, doc, pagina, texto):
    fila = db.execute("INSERT INTO textos(texto, doc, pagina) VALUES(?,?,?)", (texto, doc, pagina)).lastrowid
    db.execute("INSERT OR REPLACE INTO mapa VALUES(?,?,?)", (doc, pagina, fila))


def quitar(db, doc):
    db.execute("DELETE FROM textos WHERE rowid IN (SELECT fila FROM mapa WHERE doc=?)", (doc,))
    for t, c in (("mapa", "doc"), ("pendientes", "doc"), ("docs", "id")):
        db.execute(f"DELETE FROM {t} WHERE {c}=?", (doc,))


# --------------------------------------------------------------------- lectura

def sin_marcas(x):
    x = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", x)
    x = re.sub(r"(?i)</(p|div|h\d|li|tr|text:p|text:h)>|<br\s*/?>", "\n", x)
    return html.unescape(re.sub(r"<[^>]+>", "", x))


def decodificar(b):
    for c in ("utf-8-sig", "cp1252"):
        try:
            return b.decode(c)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def leer_texto(f):
    e = f.suffix.lower()
    if e == ".docx":
        with zipfile.ZipFile(f) as z:
            x = z.read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"<w:tab/>", "\t", re.sub(r"<w:br[^>]*/>", "\n", x))
        return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", x)))
    if e == ".odt":
        with zipfile.ZipFile(f) as z:
            return sin_marcas(z.read("content.xml").decode("utf-8", "replace"))
    if e == ".epub":
        with zipfile.ZipFile(f) as z:
            return "\n\n".join(sin_marcas(decodificar(z.read(n))) for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm")))
    t = decodificar(f.read_bytes())
    if e == ".rtf":
        t = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m[1]).decode("cp1252", "replace"), t)
        t = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m[1]) % 65536), t)
        t = re.sub(r"\{\\(?:\*|fonttbl|colortbl|stylesheet|info|pict)[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", t)
        return re.sub(r"\\[a-z]+-?\d* ?|[{}]", "", re.sub(r"\\(par|line)\b ?", "\n", t))
    return sin_marcas(t) if e in (".html", ".htm") else t


def con_office(f):
    prog = shutil.which("soffice") or shutil.which("libreoffice")
    if not prog:
        raise Fallo("necesita LibreOffice para leerse")
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([prog, f"-env:UserInstallation=file://{d}/perfil", "--headless", "--convert-to", "txt:Text (encoded):UTF8", "--outdir", d, str(f)],
                       capture_output=True, timeout=180)
        s = list(Path(d).glob("*.txt"))
        if not s:
            raise Fallo("LibreOffice no pudo abrirlo")
        return s[0].read_text(encoding="utf-8-sig", errors="replace")


def trozos(t):
    """Parte un texto sin páginas en partes de tamaño parecido, sin cortar párrafos."""
    out, act = [], ""
    for p in re.split(r"\n+", t.replace("\r", "")):
        p = p.strip()
        while len(p) > TROZO * 2:
            out, act, p = out + [act + p[:TROZO]], "", p[TROZO:]
        if act and len(act) + len(p) > TROZO:
            out.append(act)
            act = ""
        act += p + "\n" if p else ""
    return [x for x in out + [act] if x.strip()]


def indexar(carpeta):
    try:
        import pymupdf
    except ImportError:
        raise Fallo("Falta PyMuPDF: ~/Aesirx/venv/bin/pip install \"pymupdf<2\"") from None
    pymupdf.TOOLS.mupdf_display_errors(False)
    carpeta = carpeta.expanduser().resolve()
    if not carpeta.is_dir():
        raise Fallo(f"No existe la carpeta {carpeta}")
    db = base(True)
    todos = [f for f in sorted(carpeta.rglob("*")) if f.is_file() and not any(p.startswith((".", "~$")) for p in f.relative_to(carpeta).parts)]
    validos = TEXTO | OFFICE | IMAGEN | {".pdf"}
    archivos, otros = [f for f in todos if f.suffix.lower() in validos], {}
    for f in todos:
        if f.suffix.lower() not in validos:
            otros[f.suffix.lower() or "sin extensión"] = otros.get(f.suffix.lower() or "sin extensión", 0) + 1
    vivos = {str(f) for f in archivos}
    for i, r in db.execute("SELECT id, ruta FROM docs").fetchall():
        if Path(r).is_relative_to(carpeta) and r not in vivos:
            quitar(db, i)
    nuevos = iguales = repetidos = 0
    for k, f in enumerate(archivos, 1):
        st = f.stat()
        v = db.execute("SELECT id, mtime, bytes, error FROM docs WHERE ruta=?", (str(f),)).fetchone()
        if v and v[1] == st.st_mtime and v[2] == st.st_size and not v[3]:
            iguales += 1
            continue
        with f.open("rb") as h:
            huella = hashlib.file_digest(h, "sha1").hexdigest()
        if v:
            quitar(db, v[0])
        if db.execute("SELECT 1 FROM docs WHERE huella=? AND error IS NULL", (huella,)).fetchone():
            repetidos += 1
            continue
        print(f"[{k}/{len(archivos)}] {f.name}", flush=True)
        doc = db.execute("INSERT INTO docs(ruta,nombre,huella,mtime,bytes,paginas,unidad) VALUES(?,?,?,?,?,0,'página')",
                         (str(f), f.stem, huella, st.st_mtime, st.st_size)).lastrowid
        try:
            e = f.suffix.lower()
            if e == ".pdf":
                with pymupdf.open(f) as d:
                    if d.needs_pass:
                        raise Fallo("tiene contraseña")
                    n = len(d)
                    for i, p in enumerate(d, 1):
                        t = p.get_text(sort=True).strip()
                        if len(llano(t)) < 40 and (p.get_images() or p.get_drawings()):
                            db.execute("INSERT INTO pendientes(doc,pagina) VALUES(?,?)", (doc, i))
                        elif t:
                            poner(db, doc, i, t)
                unidad = "página"
            elif e in IMAGEN:
                n, unidad = 1, "imagen"
                db.execute("INSERT INTO pendientes(doc,pagina) VALUES(?,1)", (doc,))
            else:
                partes = trozos(con_office(f) if e in OFFICE else leer_texto(f))
                if not partes:
                    raise Fallo("no tiene texto")
                n, unidad = len(partes), "parte"
                for i, t in enumerate(partes, 1):
                    poner(db, doc, i, t)
            db.execute("UPDATE docs SET paginas=?, unidad=? WHERE id=?", (n, unidad, doc))
            nuevos += 1
        except Exception as x:
            db.execute("DELETE FROM textos WHERE rowid IN (SELECT fila FROM mapa WHERE doc=?)", (doc,))
            db.execute("DELETE FROM mapa WHERE doc=?", (doc,))
            db.execute("DELETE FROM pendientes WHERE doc=?", (doc,))
            db.execute("UPDATE docs SET error=? WHERE id=?", (str(x)[:200] or type(x).__name__, doc))
        db.commit()
    db.commit()
    print(f"\n{nuevos} documentos nuevos o cambiados, {iguales} sin cambios, {repetidos} repetidos.")
    if otros:
        print("No compatibles: " + ", ".join(f"{v} {k}" for k, v in sorted(otros.items(), key=lambda x: -x[1])))
    estado(db)


def ocr(limite, idioma):
    import pymupdf
    pymupdf.TOOLS.mupdf_display_errors(False)
    prog = shutil.which("tesseract")
    if not prog or idioma not in subprocess.run([prog, "--list-langs"], capture_output=True, text=True).stdout.split():
        raise Fallo("Falta Tesseract en español. En Arch: sudo pacman -S tesseract tesseract-data-spa")
    db = base()
    cola = db.execute("SELECT p.doc, p.pagina, d.ruta FROM pendientes p JOIN docs d ON d.id=p.doc WHERE p.error IS NULL ORDER BY p.doc, p.pagina LIMIT ?",
                      (limite or -1,)).fetchall()
    if not cola:
        print("No quedan páginas por reconocer")
        return
    hilos = max(1, (os.cpu_count() or 2) - 1)
    print(f"{len(cola)} páginas con {hilos} procesos. Puedes pararlo con Ctrl+C y seguir otro día.", flush=True)

    def reconocer(png):
        r = subprocess.run([prog, "stdin", "stdout", "-l", idioma], input=png, capture_output=True, timeout=240, env={**os.environ, "OMP_THREAD_LIMIT": "1"})
        if r.returncode:
            raise Fallo(r.stderr.decode("utf-8", "replace").strip()[:150] or "Tesseract falló")
        return r.stdout.decode("utf-8", "replace").strip()

    abierto, hechas, vivos = (None, None), 0, {}

    def recoger(listos):
        nonlocal hechas
        for h in listos:
            doc, pag = vivos.pop(h)
            try:
                t = h.result()
                db.execute("DELETE FROM pendientes WHERE doc=? AND pagina=?", (doc, pag))
                if t:
                    poner(db, doc, pag, t)
            except Exception as x:
                db.execute("UPDATE pendientes SET error=? WHERE doc=? AND pagina=?", (str(x)[:150], doc, pag))
            db.commit()
            hechas += 1
            if hechas % 25 == 0 or hechas == len(cola):
                print(f"{hechas}/{len(cola)}", flush=True)

    with ThreadPoolExecutor(hilos) as ex:
        try:
            for doc, pag, ruta in cola:
                try:
                    if abierto[0] != doc:
                        abierto = (doc, pymupdf.open(ruta))
                    p = abierto[1][pag - 1]
                    escala = min(300 / 72, 3600 / max(p.rect.width, p.rect.height))
                    png = p.get_pixmap(matrix=pymupdf.Matrix(escala, escala), colorspace=pymupdf.csGRAY).tobytes("png")
                except Exception as x:
                    db.execute("UPDATE pendientes SET error=? WHERE doc=? AND pagina=?", (str(x)[:150], doc, pag))
                    db.commit()
                    continue
                vivos[ex.submit(reconocer, png)] = (doc, pag)
                if len(vivos) >= hilos * 2:
                    recoger(wait(vivos, return_when=FIRST_COMPLETED).done)
            recoger(wait(vivos).done)
        except KeyboardInterrupt:
            for h in list(vivos):
                h.cancel()
            print(f"\nParado. {hechas} páginas guardadas; repite la orden para seguir.")


# -------------------------------------------------------------------- consulta

def alias():
    f, out = BASE / "alias.txt", {}
    if f.exists():
        for l in f.read_text(encoding="utf-8-sig").splitlines():
            if "=" in l and not l.lstrip().startswith("#"):
                a, b = l.split("=", 1)
                if llano(a) and llano(b):
                    out[llano(a)] = llano(b)
    return out


def variantes(nombre):
    """Todas las formas de escribir un odu, en orden: Ogbe Ogunda no es Ogunda Ogbe."""
    n, al = llano(nombre), alias()
    n = al.get(n, n)
    de = {v: k for k, vs in ODU.items() for v in vs}
    p = [x for x in n.split() if x not in ("baba", "odu", "oddun", "odun")]
    if p[:1] == ["eji"] and len(p) == 2 and p[1] in de:  # Eji Ogbe
        p = [p[1], "meji"]
    if len(p) == 1 and p[0] in ("eyiogbe", "ejiogbe"):
        p = ["ogbe", "meji"]
    formas = {n}
    if len(p) == 2 and p[0] in de and (p[1] in de or p[1] in MEJI):
        a, doble = de[p[0]], p[1] in MEJI or de.get(p[1]) == de[p[0]]
        formas |= {f"{x} {y}" for x in ODU[a] for y in (MEJI + ODU[a] if doble else ODU[de[p[1]]])}
        if doble and a == "ogbe":
            formas |= {"eyiogbe", "ejiogbe", "eji ogbe", "eyi ogbe", "baba eyiogbe"}
        clave = f"{a} meji" if doble else f"{a} {de[p[1]]}"
    else:
        clave = n
    def canon(x):
        q = x.split()
        if x in ("eyiogbe", "ejiogbe"):
            return "ogbe meji"
        if len(q) == 2 and q[0] in de:
            return f"{de[q[0]]} {'meji' if q[1] in MEJI or de.get(q[1]) == de[q[0]] else de.get(q[1], q[1])}"
        return x
    formas |= {a for a, b in al.items() if canon(b) == clave}
    return clave, sorted(formas, key=len, reverse=True)


def frase(f):
    return '"' + f.replace('"', "") + '"'


def rangos(ps):
    out = []
    for p in sorted(ps):
        if out and p <= out[-1][1] + 1:
            out[-1][1] = p
        else:
            out.append([p, p])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def odu(nombre):
    db = base()
    clave, formas = variantes(nombre)
    docs = {}
    for doc, pag, t in db.execute("SELECT doc, pagina, texto FROM textos WHERE textos MATCH ?", (" OR ".join(map(frase, formas)),)):
        d = docs.setdefault(doc, {"titulo": set(), "cita": set()})
        es_titulo = False
        for l in t.splitlines():
            x = llano(l)
            # Un título: línea corta que empieza por el nombre, con «baba», «odu» o número delante.
            x = re.sub(r"^(?:(?:\d+|baba|odu|oddun|odun|capitulo|signo) )+", "", x)
            if len(x) <= 60 and any(x == f or x.startswith(f + " ") for f in formas):
                es_titulo = True
                break
        d["titulo" if es_titulo else "cita"].add(pag)
    print(f"Odu: {clave}. También buscado como: {', '.join(formas[:12])}{'…' if len(formas) > 12 else ''}\n")
    if not docs:
        print("No aparece en la biblioteca. Prueba con el nombre de tu rama o añádelo a alias.txt")
        return
    filas = sorted(docs.items(), key=lambda x: (-len(x[1]["titulo"]), -len(x[1]["cita"])))
    for doc, d in filas[:25]:
        nombre_, uni = db.execute("SELECT nombre, unidad FROM docs WHERE id=?", (doc,)).fetchone()
        print(f"[{doc}] {nombre_} ({uni}s)" + (f"\n    Como título: {rangos(d['titulo'])}" if d["titulo"] else "")
              + (f"\n    Mencionado: {rangos(sorted(d['cita'])[:40])}{' …' if len(d['cita']) > 40 else ''}" if d["cita"] else ""))
    if len(filas) > 25:
        print(f"… y {len(filas) - 25} documentos más")


def buscar(texto, nombre, libro, limite):
    db = base()
    p = llano(texto).split()
    if not p:
        raise Fallo("Escribe qué buscar")
    extra = f" AND ({' OR '.join(map(frase, variantes(nombre)[1]))})" if nombre else ""
    donde, arg = (" AND doc=?", [libro]) if libro else ("", [])
    sql = f"SELECT doc, pagina, snippet(textos,0,'«','»',' … ',40) FROM textos WHERE textos MATCH ?{donde} ORDER BY rank LIMIT ?"
    # De lo más exacto a lo más amplio: todas las palabras, sus raíces, alguna de ellas.
    raiz = [f'"{x[:max(4, len(x) - 2)]}"*' if len(x) > 4 else f'"{x}"' for x in p]
    modos = [("todas las palabras", "(" + " AND ".join(f'"{x}"' for x in p) + ")"), ("palabras parecidas", "(" + " AND ".join(raiz) + ")"),
             ("alguna de las palabras", "(" + " OR ".join(raiz) + ")")]
    for modo, q in modos:
        r = db.execute(sql, [q + extra, *arg, limite]).fetchall()
        if r:
            print(f"Coincidencia: {modo}\n")
            for doc, pag, t in r:
                n, u = db.execute("SELECT nombre, unidad FROM docs WHERE id=?", (doc,)).fetchone()
                print(f"[{doc}] {n}, {u} {pag}\n    {' '.join(t.split())}")
            return
    print("Sin resultados en la biblioteca")


def leer(doc, rango):
    db = base()
    m = re.fullmatch(r"(\d+)(?:-(\d+))?", rango)
    d = db.execute("SELECT nombre, unidad, paginas FROM docs WHERE id=?", (doc,)).fetchone()
    if not m or not d:
        raise Fallo("Uso: leer NUMERO_DE_LIBRO PAGINA o PAGINA-FIN")
    a, b = int(m[1]), int(m[2] or m[1])
    b = min(b, d[2])
    print(f"{d[0]} · {d[1]}s {a}-{b} de {d[2]}")
    gastado = 0
    for pag in range(a, b + 1):
        r = db.execute("SELECT texto FROM textos WHERE rowid=(SELECT fila FROM mapa WHERE doc=? AND pagina=?)", (doc, pag)).fetchone()
        t = re.sub(r"[ \t]{2,}", "  ", re.sub(r"\n\s*\n+", "\n\n", r[0])) if r else None
        if t and gastado and gastado + len(t) > 24000:
            print(f"\n[Corte para no gastar de más: sigue en {pag}-{b}]")
            return
        gastado += len(t or "")
        escaneada = not t and db.execute("SELECT 1 FROM pendientes WHERE doc=? AND pagina=?", (doc, pag)).fetchone()
        print(f"\n--- {d[1]} {pag} ---\n{t or ('(escaneada, falta pasar ocr)' if escaneada else '(sin texto)')}")


def libros(filtro):
    for i, n, p, u in base().execute("SELECT id, nombre, paginas, unidad FROM docs WHERE error IS NULL ORDER BY nombre COLLATE NOCASE"):
        if llano(filtro or "") in llano(n):
            print(f"[{i}] {n} ({p} {u if p == 1 else ('imágenes' if u == 'imagen' else u + 's')})")


def estado(db=None):
    db = db or base()
    uno = lambda q: db.execute(q).fetchone()[0] or 0
    pen, mal = uno("SELECT count(*) FROM pendientes WHERE error IS NULL"), db.execute("SELECT nombre, error FROM docs WHERE error IS NOT NULL").fetchall()
    print(f"Documentos: {uno('SELECT count(*) FROM docs WHERE error IS NULL')}. Páginas o partes con texto: {uno('SELECT count(*) FROM mapa')}. "
          f"Escaneadas por reconocer: {pen}.\nÍndice: {BASE / 'indice.db'}")
    if pen:
        print("Para leer las escaneadas: biblioteca.py ocr")
    for n, e in mal[:15]:
        print(f"  No leído: {n} ({e})")
    if len(mal) > 15:
        print(f"  … y {len(mal) - 15} más")


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Biblioteca local de ALVA")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("indexar").add_argument("carpeta", type=Path)
    x = s.add_parser("ocr")
    x.add_argument("--limite", type=int)
    x.add_argument("--idioma", default="spa")
    s.add_parser("estado")
    s.add_parser("libros").add_argument("filtro", nargs="?")
    s.add_parser("odu").add_argument("nombre")
    x = s.add_parser("buscar")
    x.add_argument("texto")
    x.add_argument("--odu")
    x.add_argument("--libro", type=int)
    x.add_argument("--limite", type=int, default=12)
    x = s.add_parser("leer")
    x.add_argument("libro", type=int)
    x.add_argument("paginas")
    a = p.parse_args()
    try:
        {"indexar": lambda: indexar(a.carpeta), "ocr": lambda: ocr(a.limite, a.idioma), "estado": estado, "libros": lambda: libros(a.filtro),
         "odu": lambda: odu(a.nombre), "buscar": lambda: buscar(a.texto, a.odu, a.libro, a.limite), "leer": lambda: leer(a.libro, a.paginas)}[a.orden]()
    except Fallo as e:
        sys.exit(f"Error: {e}")
    except BrokenPipeError:
        pass


if __name__ == "__main__":
    main()
