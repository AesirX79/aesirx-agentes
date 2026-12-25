#!/usr/bin/env python3
"""Copia agentes o skills concretos desde una copia local de ECC a este plugin.

Uso:
  python scripts/importar.py RUTA_ECC --listar
  python scripts/importar.py RUTA_ECC --agentes kotlin-reviewer python-reviewer
  python scripts/importar.py RUTA_ECC --skills nombre-del-skill

Firma: Aesirx
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "aesirx"
NOMBRE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


def main():
    p = argparse.ArgumentParser(description="Importa piezas sueltas de ECC")
    p.add_argument("ecc", type=Path, help="carpeta donde tienes clonado ECC")
    p.add_argument("--listar", action="store_true", help="muestra los agentes disponibles")
    p.add_argument("--agentes", nargs="+", default=[], metavar="NOMBRE")
    p.add_argument("--skills", nargs="+", default=[], metavar="NOMBRE")
    a = p.parse_args()

    if not (a.ecc / "agents").is_dir():
        sys.exit(f"No encuentro la carpeta 'agents' en {a.ecc}")
    if a.listar:
        print("\n".join(sorted(f.stem for f in (a.ecc / "agents").glob("*.md"))))
        return
    if not a.agentes and not a.skills:
        p.error("indica --listar, --agentes o --skills")

    # Comprueba todo antes de copiar, para no dejar una importación a medias.
    copias = [(a.ecc / "agents" / f"{n}.md", PLUGIN / "agents" / f"{n}.md", n) for n in a.agentes]
    copias += [(a.ecc / "skills" / n, PLUGIN / "skills" / n, n) for n in a.skills]
    for origen, destino, n in copias:
        if not NOMBRE.fullmatch(n) or not origen.exists():
            sys.exit(f"No existe en ECC: {n}")
        if destino.exists():
            sys.exit(f"Ya lo tienes: {n}")

    for origen, destino, n in copias:
        destino.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if origen.is_dir() else shutil.copy2)(origen, destino)
        print(f"Importado: {n}")
    # La licencia MIT de ECC exige conservar su aviso junto a lo copiado.
    if (a.ecc / "LICENSE").is_file():
        shutil.copy2(a.ecc / "LICENSE", PLUGIN / "LICENSE-ECC")


if __name__ == "__main__":
    main()
