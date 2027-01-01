#!/usr/bin/env python3
"""Une el Excel del PC con la app del móvil a través del núcleo cifrado.

  nucleo.py configurar https://TU-SITIO.netlify.app   crea la clave y ocupa el núcleo
  nucleo.py emparejar                                 muestra el QR para el móvil
  nucleo.py sincronizar                               iguala Excel y núcleo ahora
  nucleo.py automatico [--minutos 10] [--quitar]      lo hace solo, con systemd
  nucleo.py rotar                                     cambia la clave (móvil perdido)
  nucleo.py estado

Todo se cifra aquí con AES-256-GCM antes de salir. Netlify no puede leerlo.

Firma: Aesirx
"""
import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import warnings
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import registro as reg  # noqa: E402

try:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
except ImportError:
    sys.exit("Falta cryptography. Instálalo con: ~/Aesirx/venv/bin/pip install cryptography segno")

LIBRO = Path(os.environ.get("AESIRX_LIBRO") or Path.home() / "Aesirx" / "gestion.xlsx")
ESTADO = LIBRO.with_name("nucleo.json")
UNIDADES = Path.home() / ".config" / "systemd" / "user"


class Fallo(Exception):
    pass


# ------------------------------------------------------------- clave y cifrado

def b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def nueva_clave():
    return "AX1-" + b64(secrets.token_bytes(32))


class Cifra:
    def __init__(self, clave):
        m = base64.urlsafe_b64decode(clave.removeprefix("AX1-") + "=")
        deriva = lambda uso: HKDF(SHA256(), 32, None, f"aesirx-nucleo/{uso}".encode()).derive(m)
        self.token, self.aes = b64(deriva("acceso")), AESGCM(deriva("cifrado"))
        self.hash = hashlib.sha256(self.token.encode()).hexdigest()

    def cerrar(self, uid, obj):
        iv = secrets.token_bytes(12)
        return b64(iv + self.aes.encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), uid.encode()))

    def abrir(self, uid, txt):
        b = base64.urlsafe_b64decode(txt + "=" * (-len(txt) % 4))
        try:
            return json.loads(self.aes.decrypt(b[:12], b[12:], uid.encode()))
        except InvalidTag:
            raise Fallo(f"El registro {uid} no se puede descifrar con esta clave") from None


def leer_estado():
    if not ESTADO.exists():
        raise Fallo("Falta configurar el núcleo: nucleo.py configurar https://TU-SITIO.netlify.app")
    return json.loads(ESTADO.read_text(encoding="utf-8"))


def guardar_estado(st):
    tmp = ESTADO.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, ESTADO)


class SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None  # el acceso no debe viajar a otra dirección


def pedir(url, cifra, **cuerpo):
    q = urllib.request.Request(url + "/api/nucleo", json.dumps(cuerpo).encode(),
                               {"Authorization": "Bearer " + cifra.token, "Content-Type": "application/json", "User-Agent": "aesirx-nucleo"})
    try:
        with urllib.request.build_opener(SinRedireccion).open(q, timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            motivo = json.load(e).get("error")
        except Exception:
            motivo = None
        raise Fallo({"acceso": "El núcleo no acepta esta clave", "ocupado": "Ese núcleo ya tiene otra clave",
                     "sin-configurar": "El núcleo está vacío: ejecuta configurar otra vez",
                     "desfasado": "Ha habido cambios a la vez; repite la orden"}.get(motivo)
                    or f"El núcleo responde con error {e.code}. ¿Se ha publicado bien la app?") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise Fallo(f"No llego al núcleo: {getattr(e, 'reason', e)}") from None


# --------------------------------------------------------------- sincronización

def normal(hoja, d):
    """Fila del Excel → datos como los usa la app: fechas AAAA-MM-DD, horas HH:MM, sin vacíos."""
    out = {}
    for col, (tipo, *_) in reg.HOJAS[hoja].items():
        v = d.get(col)
        if col == "ID" or v in (None, ""):
            continue
        try:
            v = reg.convertir(col, tipo, v)
        except ValueError:
            v = str(v)  # se respeta lo escrito a mano aunque no encaje
        if v is not None:
            out[col] = v.strftime("%H:%M") if isinstance(v, reg.time) else v.isoformat() if hasattr(v, "isoformat") else v
    return out


def fusionar(base, aqui, alla):
    """Mezcla campo a campo. Si ambos cambiaron el mismo, gana el otro dispositivo."""
    base, out = base or {}, {}
    for k in {*base, *aqui, *alla}:
        v = aqui.get(k) if alla.get(k) == base.get(k) else alla.get(k)
        if v is not None:
            out[k] = v
    return out


def a_celdas(hoja, d):
    out = {}
    for k, v in d.items():
        if k in reg.HOJAS[hoja] and k != "ID":
            try:
                out[k] = reg.convertir(k, reg.HOJAS[hoja][k][0], v)
            except ValueError:
                out[k] = str(v)
    return out


def bajar(st, cifra):
    """Lo nuevo del núcleo, sin dar nada por aplicado todavía."""
    rev, remotos = st["rev"], {}
    while True:
        r = pedir(st["url"], cifra, accion="sync", desde=rev)
        for x in r["registros"]:
            remotos[x["uid"]] = (x["r"], None if x.get("b") else cifra.abrir(x["uid"], x["d"]))
        rev = r["rev"]
        if not r["mas"]:
            return rev, remotos


def aplicar(st, rev, remotos, confirmar):
    """Fusiona lo remoto con el Excel. Devuelve lo que hay que subir y un resumen."""
    regs, cuenta = st["registros"], {"nuevos": 0, "cambiados": 0, "borrados": 0}
    with reg.bloqueo(LIBRO):
        wb = reg.cargar(LIBRO)
        tocado, aqui = False, {}
        por_id = {(x["hoja"], x["id"]): uid for uid, x in regs.items() if x.get("id")}
        for hoja in reg.HOJAS:
            ws = wb[hoja]
            datos = list(reg.filas(ws, hoja))
            num, pre = reg.siguiente_id(datos, hoja)
            vistos = set()
            for n, d in datos:
                i = str(d.get("ID") or "").strip()
                if not i or i in vistos:  # fila escrita o copiada a mano
                    i, num, tocado = f"{pre}-{num:04d}", num + 1, True
                    reg.poner(ws, n, hoja, {"ID": i})
                vistos.add(i)
                uid = por_id.get((hoja, i))
                if not uid:
                    uid = secrets.token_hex(12)
                    regs[uid] = {"hoja": hoja, "id": i, "base": None, "rev": 0}
                aqui[uid] = (n, normal(hoja, d))

        borradas = [u for u, x in regs.items() if u not in aqui]
        if len(borradas) > max(10, len(regs) // 5) and not confirmar:
            raise Fallo(f"Al Excel le faltan {len(borradas)} filas que antes estaban. Si las borraste tú, "
                        "repite con --confirmar-borrados. Si no, recupera gestion.anterior.xlsx")

        fuera, altas = {}, {}
        for uid, (r, dato) in remotos.items():
            x = regs.get(uid)
            if dato is None:
                if x and uid in aqui:
                    n, d = aqui[uid]
                    if d == (x["base"] or {}):
                        fuera.setdefault(x["hoja"], []).append(n)
                        del aqui[uid], regs[uid]
                        cuenta["borrados"] += 1
                    else:  # aquí se había editado: se conserva
                        x.update(base=None, rev=r)
                elif x:
                    del regs[uid]
                continue
            hoja, d = dato["hoja"], dato["datos"]
            if hoja not in reg.HOJAS:
                continue
            if x is None or uid not in aqui:
                if x and d == x["base"]:  # borrado aquí y sin cambios allí
                    x["rev"] = r
                    continue
                altas.setdefault(hoja, []).append((uid, r, d))
                continue
            n, local = aqui[uid]
            nuevo = fusionar(x["base"], local, d)
            if nuevo != local:
                reg.poner(wb[hoja], n, hoja, {**{k: None for k in local if k not in nuevo}, **a_celdas(hoja, nuevo)})
                tocado, aqui[uid] = True, (n, nuevo)
                cuenta["cambiados"] += 1
            x.update(base=d, rev=r)

        for hoja, ns in fuera.items():
            for n in sorted(ns, reverse=True):
                wb[hoja].delete_rows(n)
            tocado = True
            reg.ajustar_tabla(wb[hoja], max((n for n, _ in reg.filas(wb[hoja], hoja)), default=1))
        for hoja, lista in altas.items():
            ws = wb[hoja]
            lista.sort(key=lambda t: (t[2].get("Fecha") or "", t[2].get("Hora") or ""))
            hechos = reg.insertar(ws, hoja, list(reg.filas(ws, hoja)), [a_celdas(hoja, d) for _, _, d in lista])
            for (uid, r, d), h in zip(lista, hechos):
                regs[uid] = {"hoja": hoja, "id": json.loads(h)["ID"], "base": d, "rev": r}
                aqui[uid] = (0, d)
            tocado = True
            cuenta["nuevos"] += len(lista)
        if tocado:
            reg.guardar(wb, LIBRO)
        st["rev"] = rev
        guardar_estado(st)
    subir = [(u, aqui[u][1] if u in aqui else None) for u, x in regs.items() if u not in aqui or aqui[u][1] != x["base"]]
    return subir, cuenta


def sincronizar(confirmar=False):
    st = leer_estado()
    cifra = Cifra(st["clave"])
    with reg.bloqueo(LIBRO):  # las sesiones de Claude Code también van al diario
        callado = open(os.devnull, "w")
        antes, sys.stdout = sys.stdout, callado
        try:
            reg.sincronizar(reg.cargar(LIBRO), LIBRO, SimpleNamespace(dias=30))
        finally:
            sys.stdout = antes
            callado.close()
    total, subidos = {"nuevos": 0, "cambiados": 0, "borrados": 0}, 0
    for _ in range(5):
        rev, remotos = bajar(st, cifra)
        subir, c = aplicar(st, rev, remotos, confirmar)
        for k in c:
            total[k] += c[k]
        limpio = True
        for i in range(0, len(subir), 200):
            lote = subir[i:i + 200]
            regs = st["registros"]
            r = pedir(st["url"], cifra, accion="sync", desde=st["rev"], cambios=[
                {"uid": u, "base": regs[u]["rev"], **({"b": True} if d is None else {"d": cifra.cerrar(u, {"hoja": regs[u]["hoja"], "datos": d})})}
                for u, d in lote])
            for u, d in lote:
                if u in r["aceptados"]:
                    subidos += 1
                    if d is None:
                        del regs[u]
                    else:
                        regs[u].update(base=d, rev=r["aceptados"][u])
            limpio = limpio and len(r["aceptados"]) == len(lote) and not r["registros"]
            guardar_estado(st)
        if limpio:
            break
    else:
        raise Fallo("El núcleo está cambiando mucho; se completará en el próximo intento")
    st["ultima"] = datetime.now().isoformat(timespec="seconds")
    guardar_estado(st)
    print(f"Sincronizado. Del móvil: {total['nuevos']} nuevos, {total['cambiados']} cambiados, {total['borrados']} borrados. Subidos: {subidos}.")


# --------------------------------------------------------------------- órdenes

def configurar(url):
    url = url.rstrip("/")
    if not re.fullmatch(r"https://[\w.-]+(:\d+)?|http://(localhost|127\.0\.0\.1):\d+", url):
        raise Fallo("Escribe la dirección completa, por ejemplo https://mi-nucleo.netlify.app")
    if ESTADO.exists():
        st = leer_estado()
        if st["url"] != url:  # otro sitio: se vuelve a subir todo con la misma clave
            st = {"url": url, "clave": st["clave"], "rev": 0, "registros": {}}
    else:
        st = {"url": url, "clave": nueva_clave(), "rev": 0, "registros": {}}
    pedir(url, Cifra(st["clave"]), accion="reclamar")
    guardar_estado(st)
    print(f"Núcleo listo en {url}. La clave está en {ESTADO}: no la compartas ni la subas a GitHub.")


def emparejar():
    st = leer_estado()
    enlace = f"{st['url']}/#clave={st['clave']}"
    try:
        import segno
        segno.make(enlace, error="l").terminal(compact=True)
    except ImportError:
        print("(Instala segno para ver el QR)")
    print("Escanéalo con la cámara del móvil, o copia este enlace solo en tus dispositivos:\n" + enlace)


def rotar():
    st = leer_estado()
    sincronizar()
    st = leer_estado()
    vieja, clave = Cifra(st["clave"]), nueva_clave()
    nueva, rev, datos = Cifra(clave), 0, {}
    while True:
        r = pedir(st["url"], vieja, accion="sync", desde=rev)
        for x in r["registros"]:
            datos[x["uid"]] = {"uid": x["uid"], "b": True} if x.get("b") else {"uid": x["uid"], "d": nueva.cerrar(x["uid"], vieja.abrir(x["uid"], x["d"]))}
        rev = r["rev"]
        if not r["mas"]:
            break
    copia = {**st, "clave": clave, "rev": 0}
    pendiente = ESTADO.with_name("nucleo-clave-nueva.json")  # por si se corta a mitad
    pendiente.write_text(json.dumps({"clave": clave}))
    pendiente.chmod(0o600)
    pedir(st["url"], vieja, accion="rotar", hash=nueva.hash, rev=rev, registros=list(datos.values()))
    guardar_estado(copia)
    pendiente.unlink()
    print("Clave cambiada. Los móviles anteriores ya no entran; empareja de nuevo los tuyos.")


def automatico(minutos, quitar):
    if not shutil.which("systemctl"):
        raise Fallo("Este equipo no usa systemd; programa «nucleo.py sincronizar» con cron")
    sc = lambda *a: subprocess.run(["systemctl", "--user", *a], check=False, capture_output=True, text=True)
    if quitar:
        sc("disable", "--now", "aesirx-nucleo.timer")
        for u in ("service", "timer"):
            (UNIDADES / f"aesirx-nucleo.{u}").unlink(missing_ok=True)
        sc("daemon-reload")
        print("Sincronización automática desactivada")
        return
    leer_estado()
    # Copia fija: la carpeta del plugin cambia con cada actualización.
    bin_ = Path.home() / "Aesirx" / "bin"
    bin_.mkdir(parents=True, exist_ok=True)
    aqui = Path(__file__).resolve().parent
    if aqui != bin_.resolve():
        for f in ("registro.py", "nucleo.py"):
            shutil.copy2(aqui / f, bin_ / f)
    UNIDADES.mkdir(parents=True, exist_ok=True)
    (UNIDADES / "aesirx-nucleo.service").write_text(
        "[Unit]\nDescription=Sincroniza el núcleo de Aesirx\n\n[Service]\nType=oneshot\n"
        f'Environment="AESIRX_LIBRO={LIBRO}"\nExecStart="{sys.executable}" "{bin_ / "nucleo.py"}" sincronizar\n')
    (UNIDADES / "aesirx-nucleo.timer").write_text(
        f"[Unit]\nDescription=Sincroniza el núcleo de Aesirx cada {minutos} minutos\n\n[Timer]\nOnStartupSec=1min\n"
        f"OnUnitActiveSec={minutos}min\n\n[Install]\nWantedBy=timers.target\n")
    sc("daemon-reload")
    r = sc("enable", "--now", "aesirx-nucleo.timer")
    if r.returncode:
        raise Fallo(f"systemd no ha activado la tarea: {r.stderr.strip()}")
    sc("start", "--no-block", "aesirx-nucleo.service")
    print(f"Listo: se sincroniza cada {minutos} minutos y cada vez que un agente anota algo")


def estado():
    st = leer_estado()
    print(f"Núcleo: {st['url']}\nExcel: {LIBRO}\nRegistros enlazados: {len(st['registros'])}\nÚltima sincronización: {st.get('ultima', 'ninguna')}")


def main():
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore", module="openpyxl")
    p = argparse.ArgumentParser(description="Núcleo de Aesirx")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("configurar").add_argument("url")
    s.add_parser("sincronizar").add_argument("--confirmar-borrados", action="store_true")
    x = s.add_parser("automatico")
    x.add_argument("--minutos", type=int, default=10, choices=range(2, 1441), metavar="N")
    x.add_argument("--quitar", action="store_true")
    for o in ("emparejar", "rotar", "estado"):
        s.add_parser(o)
    a = p.parse_args()
    try:
        if a.orden == "configurar":
            configurar(a.url)
        elif a.orden == "sincronizar":
            sincronizar(a.confirmar_borrados)
        elif a.orden == "automatico":
            automatico(a.minutos, a.quitar)
        else:
            {"emparejar": emparejar, "rotar": rotar, "estado": estado}[a.orden]()
    except (Fallo, ValueError) as e:
        sys.exit(f"Error: {e}")


if __name__ == "__main__":
    main()
