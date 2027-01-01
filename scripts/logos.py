#!/usr/bin/env python3
"""Dibuja los emblemas de los agentes en logos/*.svg. Diseño original.

El anillo de cada emblema lleva su nombre en código: cada grupo de cinco
marcas es una letra (A=1 … Z=26 en binario; marca larga = 1, corta = 0).

Firma: Aesirx
"""
from math import cos, pi, sin
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "logos"


def polar(r, g, cx=256, cy=256):
    a = (g - 90) * pi / 180
    return cx + r * cos(a), cy + r * sin(a)


def pol(pts, relleno, op=1):
    return f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{relleno}" opacity="{op}"/>'


def tra(d, w=12, c="url(#g)", op=1, extra=""):
    return (f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity="{op}" {extra}/>')


def rell(d, c="url(#g)", op=1):
    return f'<path d="{d}" fill="{c}" opacity="{op}"/>'


def cir(x, y, r, c="url(#g)", op=1):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{c}" opacity="{op}"/>'


def espejo(s):
    return s + f'<g transform="matrix(-1 0 0 1 512 0)">{s}</g>'


LUZ, SOMBRA = "#ffffff", "#04101a"


def gaia():
    # Brote que nace de un cuaderno abierto.
    hoja = rell("M256 246C250 196 210 166 156 164C158 216 198 248 256 246Z") + rell("M256 246C226 214 194 188 156 164C158 216 198 248 256 246Z", SOMBRA, .28)
    hoja2 = rell("M256 214C258 160 296 124 354 120C354 178 314 214 256 214Z") + rell("M256 214C286 178 316 150 354 120C354 178 314 214 256 214Z", SOMBRA, .28)
    pag = rell("M256 318C226 292 184 286 140 294V364C184 356 226 362 256 388Z", "url(#g)") + rell("M256 318C246 309 235 303 222 299V369C235 373 246 379 256 388Z", SOMBRA, .3)
    lin = tra("M160 318C178 316 194 318 208 322M160 338C178 336 194 338 208 342", 5, SOMBRA, .55)
    return tra("M256 318V206", 11) + hoja + hoja2 + espejo(pag + lin)


def avad():
    # Documento con sello.
    d = rell("M178 134H292L338 180V366H178Z") + rell("M292 134V180H338Z", LUZ, .55) + pol([(258, 134), (292, 134), (292, 180), (338, 180), (338, 366), (258, 366)], SOMBRA, .2)
    lin = tra("M206 212H310M206 244H310M206 276H262", 9, SOMBRA, .6)
    pts = [polar(48 if i % 2 else 57, i * 15, 320, 334) for i in range(24)]
    return d + lin + pol(pts, "#0b1722") + pol([polar(38 if i % 2 else 46, i * 15, 320, 334) for i in range(24)], "url(#h)") + tra("M301 335L315 349L341 320", 10, "#0b1722")


def aloy():
    # Aguja de brújula sobre una ruta entre dos paradas.
    ruta = tra("M142 226C166 150 232 150 256 256S346 362 370 286", 10, "url(#h)", .85, 'stroke-dasharray="1 20"')
    paradas = "".join(cir(x, y, 17, "url(#h)") + cir(x, y, 7, "#0b1722") for x, y in ((142, 226), (370, 286)))
    n, s, o, e, c = (356, 156), (156, 356), (222, 222), (290, 290), (256, 256)
    aguja = pol([n, o, c], "url(#g)") + pol([n, e, c], "url(#g)") + pol([n, e, c], SOMBRA, .35)
    aguja += pol([s, o, c], "#e8eef2") + pol([s, e, c], "#9fb0bb")
    return ruta + paradas + aguja + cir(256, 256, 17, "#0b1722") + cir(256, 256, 8, LUZ)


def demeter():
    # Tres espigas que crecen como un gráfico.
    def espiga(x, alto, n):
        base, out = 372, tra(f"M{x} 372V{372 - alto}", 7)
        for i in range(n):
            y = base - alto + 26 + i * 31
            g = f"M{x} {y + 20}C{x - 30} {y + 14} {x - 33} {y - 6} {x - 27} {y - 20}C{x - 8} {y - 12} {x} {y} {x} {y + 20}Z"
            out += rell(g) + f'<g transform="matrix(-1 0 0 1 {2 * x} 0)">{rell(g)}{rell(g, SOMBRA, .3)}</g>'
        y = base - alto
        return out + rell(f"M{x} {y - 34}C{x + 15} {y - 14} {x + 13} {y + 2} {x} {y + 14}C{x - 13} {y + 2} {x - 15} {y - 14} {x} {y - 34}Z")
    return espiga(172, 116, 2) + espiga(256, 172, 4) + espiga(340, 222, 5) + tra("M140 384H372", 9)


def apolo():
    # Pluma que escribe sobre la página.
    v = "M360 126C268 130 200 186 190 306C300 296 356 226 360 126Z"
    return (rell(v) + rell("M360 126C300 178 244 236 190 306C300 296 356 226 360 126Z", SOMBRA, .3)
            + tra("M330 160C264 214 208 282 166 368", 9, LUZ, .9) + tra("M232 216L238 268M270 178L276 226M250 296L292 270", 6, "#0b1722", .55)
            + tra("M166 370C196 350 212 388 240 370S290 352 346 370", 10))


def elisabet():
    # Compás de dibujo que traza el plano.
    pata = pol([(246, 172), (256, 172), (256, 206), (186, 358), (176, 366), (178, 352)], "url(#g)")
    pata2 = pol([(266, 172), (256, 172), (256, 206), (326, 358), (336, 366), (334, 352)], "url(#g)") + pol([(266, 172), (256, 172), (256, 206), (326, 358), (336, 366), (334, 352)], SOMBRA, .32)
    return (tra("M146 300C176 330 214 344 256 344S336 330 366 300", 7, "url(#h)", .8, 'stroke-dasharray="2 15"') + pata + pata2
            + tra("M218 276H294", 11) + tra("M256 146V122", 13) + cir(256, 168, 25) + cir(256, 168, 11, "#0b1722")
            + pol([(256, 240), (276, 260), (256, 280 + 28), (236, 260)], "#0b1722") + pol([(256, 248), (268, 260), (256, 294), (244, 260)], LUZ, .9))


def sylens():
    # Ojo que examina entre signos de código.
    ojo = "M156 256C186 206 220 190 256 190S326 206 356 256C326 306 292 322 256 322S186 306 156 256Z"
    return (tra("M172 160L118 256L172 352M340 160L394 256L340 352", 13) + rell(ojo, "url(#g)", .2) + tra(ojo, 10)
            + cir(256, 256, 41) + rell("M256 215A41 41 0 0 1 256 297Z", SOMBRA, .32) + cir(256, 256, 17, "#0b1722") + cir(268, 243, 7, LUZ))


def erend():
    # Escudo facetado con cerradura.
    t, c, b = (256, 124), (256, 262), (256, 396)
    izq = [t, (158, 160), (158, 262), (192, 338), b]
    der = [(512 - x, y) for x, y in izq]
    s = pol(izq, "url(#g)") + pol(der, "url(#g)") + pol(der, SOMBRA, .34)
    s += pol([t, (158, 160), c], LUZ, .2) + pol([c, (192, 338), b], SOMBRA, .2) + pol([c, der[3], b], SOMBRA, .24)
    return s + cir(256, 238, 37, "#0b1722") + pol([(244, 250), (268, 250), (278, 316), (234, 316)], "#0b1722") + cir(256, 238, 12, "url(#h)")


def hefesto():
    # Yunque y chispa.
    y = "M150 246H356V270C330 272 304 284 296 306C292 322 300 338 326 344V370H192V344C216 338 222 322 216 306C206 288 152 288 126 254Z"
    def chispa(x, z, r):
        return rell(f"M{x} {z - r}Q{x + r * .16} {z - r * .16} {x + r} {z}Q{x + r * .16} {z + r * .16} {x} {z + r}Q{x - r * .16} {z + r * .16} {x - r} {z}Q{x - r * .16} {z - r * .16} {x} {z - r}Z", "url(#h)")
    return (rell(y) + rell("M150 246H356V262H138Z", LUZ, .35) + rell("M256 262H356V270C330 272 304 284 296 306C292 322 300 338 326 344V370H256Z", SOMBRA, .28)
            + chispa(256, 172, 56) + chispa(330, 194, 21) + chispa(186, 188, 17) + cir(256, 172, 7, LUZ))


def minerva():
    # Búho formado por una red de nodos.
    lado = tra("M256 178L176 138L158 232L188 322L256 380", 9, "url(#g)", .9) + tra("M256 178L158 232M188 322L256 296", 6, "url(#g)", .5)
    lado += tra("M206 208A40 40 0 1 0 207 208Z", 11) + cir(206, 248, 17) + cir(211, 242, 5, LUZ)
    lado += cir(176, 138, 12, "url(#h)") + cir(158, 232, 10, "url(#h)") + cir(188, 322, 11, "url(#h)")
    return espejo(lado) + pol([(256, 262), (274, 282), (256, 316), (238, 282)], "url(#h)") + pol([(256, 262), (274, 282), (256, 316)], SOMBRA, .3) + cir(256, 178, 11, "url(#h)") + cir(256, 380, 12, "url(#h)")


def eter():
    # Nube con una hoja de cálculo que asciende.
    n = "M170 330C126 330 104 298 112 264C118 236 142 220 166 222C172 174 208 142 254 142C302 142 336 172 346 216C382 214 408 240 406 274C404 308 378 330 344 330Z"
    celdas = "".join(f'<rect x="{x}" y="{y}" width="38" height="28" rx="6" fill="{"url(#h)" if (i + j) % 2 else "url(#g)"}"/>'
                     for i, x in enumerate((191, 237, 283)) for j, y in enumerate((268, 304, 340)))
    return (rell(n) + rell("M254 142C302 142 336 172 346 216C382 214 408 240 406 274C404 308 378 330 344 330H256Z", SOMBRA, .28)
            + '<rect x="177" y="254" width="158" height="128" rx="16" fill="#0b1722"/>' + celdas
            + tra("M256 236V184M234 204L256 182L278 204", 11, "#0b1722", .8))


def poseidon():
    # Gota facetada de datos sobre olas.
    gota = "M256 116C296 172 324 204 324 244A68 68 0 0 1 188 244C188 204 216 172 256 116Z"
    puntos = "".join(cir(x, y, 7, "#0b1722", .8 if (x + y) % 4 else .35) for y in (226, 250, 274) for x in (232, 256, 280))
    olas = "".join(tra(f"M{140 + k * 14} {y}q19 -22 38 0t38 0t38 0t38 0t38 0" + ("t38 0" if not k else ""), 11, c, o)
                   for k, (y, c, o) in enumerate(((344, "url(#g)", 1), (374, "url(#h)", .85))))
    return rell(gota) + rell("M256 116C296 172 324 204 324 244A68 68 0 0 1 256 312Z", SOMBRA, .3) + puntos + olas


def artemisa():
    # Móvil con luna creciente y destellos.
    def estrella(x, y, r):
        return rell(f"M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}Z", "url(#h)")
    return ('<rect x="180" y="118" width="152" height="276" rx="28" fill="url(#g)"/>' + rell("M256 118H304A28 28 0 0 1 332 146V366A28 28 0 0 1 304 394H256Z", SOMBRA, .3)
            + '<rect x="193" y="134" width="126" height="230" rx="16" fill="#0b1722"/>' + tra("M240 379H272", 6, "#0b1722")
            + rell("M276 190A54 54 0 1 0 300 280A60 60 0 0 1 276 190Z", "url(#h)") + estrella(290, 222, 19) + estrella(232, 166, 12) + estrella(286, 334, 11)
            + tra("M150 216C134 242 134 270 150 296M362 216C378 242 378 270 362 296", 9, "url(#g)", .75))


def cadena(y, r, n=4):
    # Cadena de ocho piezas, cuatro a cada lado.
    out = tra(f"M{256 - r} {y}C{256 - r} {y + 190} {256 + r} {y + 190} {256 + r} {y}", 5, "url(#h)", .8)
    for i in range(8):
        t = .07 + i * .86 / 7
        x = (1 - t) ** 3 * (256 - r) + 3 * (1 - t) ** 2 * t * (256 - r) + 3 * (1 - t) * t * t * (256 + r) + t ** 3 * (256 + r)
        z = (1 - t) ** 3 * y + 3 * (1 - t) ** 2 * t * (y + 190) + 3 * (1 - t) * t * t * (y + 190) + t ** 3 * y
        abierta = i in (0, 3, 5, 6)
        out += cir(x, z, 17, "#0b1722") + cir(x, z, 14, "url(#h)" if abierta else "url(#g)") + (cir(x, z, 6, "#0b1722") if abierta else "")
    return out


def alva():
    # Cadena de consulta sobre un libro abierto.
    pag = rell("M256 318C226 292 180 286 132 296V372C180 362 226 368 256 394Z") + tra("M156 320C178 316 200 320 220 330M156 342C178 338 200 342 220 352", 5, SOMBRA, .5)
    return espejo(pag) + rell("M256 318C286 292 332 286 380 296V372C332 362 286 368 256 394Z", SOMBRA, .25) + cadena(128, 96)


def cumbre():
    # Monograma A de Aesirx, facetado.
    a = [(256, 122), (256, 200), (188, 366), (138, 366)]
    b = [(512 - x, y) for x, y in a]
    return pol(a, "url(#g)") + pol(b, "url(#g)") + pol(b, SOMBRA, .34) + pol([(256, 122), (256, 200), (222, 283), (206, 230)], LUZ, .16)


def p_oficina():
    return cumbre() + tra("M212 306L246 338L322 250", 21, "#0b1722") + tra("M212 306L246 338L322 250", 13, "url(#h)")


def p_pdf():
    return cumbre() + rell("M222 254H270L294 278V352H222Z", "#0b1722") + rell("M230 262H266L286 282V344H230Z", "url(#h)") + tra("M242 298H274M242 318H274", 6, "#0b1722")


def p_ifa():
    return cumbre() + "".join(cir(x, y, 15, "#0b1722") + cir(x, y, 11, "url(#h)") for x, y in ((218, 300), (243, 317), (269, 317), (294, 300)))


def p_dev():
    return cumbre() + tra("M236 272L210 304L236 336M276 272L302 304L276 336", 12, "url(#h)")


EMBLEMAS = {  # dibujo, color principal, color final, color de detalle, nombre para el anillo, descripción
    "gaia": (gaia, "#8CF5B4", "#12A68C", "#FFE08A", "GAIA", "Brote sobre un cuaderno abierto"),
    "avad": (avad, "#FFE9B0", "#E0992F", "#FF7A59", "AVAD", "Documento sellado"),
    "aloy": (aloy, "#FFC27A", "#F0533A", "#9BE8E0", "ALOY", "Aguja de brújula y ruta"),
    "demeter": (demeter, "#FFE67A", "#7DB63A", "#FFF3C0", "DEMETER", "Espigas que crecen como un gráfico"),
    "apolo": (apolo, "#A6DCFF", "#3B6FF0", "#FFD98A", "APOLO", "Pluma que escribe"),
    "elisabet": (elisabet, "#FFF0C2", "#D9A441", "#8FD8E8", "ELISABET", "Compás de dibujo"),
    "sylens": (sylens, "#D9B8FF", "#7A4BE0", "#7DE3F0", "SYLENS", "Ojo entre signos de código"),
    "erend": (erend, "#FF9A8A", "#C22A45", "#FFD27A", "EREND", "Escudo con cerradura"),
    "hefesto": (hefesto, "#FFB45C", "#E04E1C", "#FFE9A0", "HEFESTO", "Yunque y chispa"),
    "minerva": (minerva, "#8AF3FF", "#1C8FC9", "#D6FFF0", "MINERVA", "Búho hecho de nodos de red"),
    "eter": (eter, "#E4F6FF", "#5AA9E6", "#7CE0A3", "ETER", "Nube con hoja de cálculo"),
    "poseidon": (poseidon, "#8FE9FF", "#1F63D6", "#B8FFF0", "POSEIDON", "Gota de datos sobre olas"),
    "artemisa": (artemisa, "#C8F58A", "#2FA36B", "#F4F1C9", "ARTEMISA", "Móvil con luna creciente"),
    "alva": (alva, "#9BEBA6", "#1F8A4C", "#FFD94A", "ALVA", "Cadena de consulta sobre un libro"),
    "aesirx-ifa": (p_ifa, "#9BEBA6", "#1F8A4C", "#FFD94A", "IFA", "Monograma A con cuatro piezas"),
    "aesirx-oficina": (p_oficina, "#8CF5B4", "#12A68C", "#FFE08A", "OFICINA", "Monograma A con marca de hecho"),
    "aesirx-pdf": (p_pdf, "#A6DCFF", "#3B6FF0", "#FFD98A", "PDF", "Monograma A con página"),
    "aesirx": (p_dev, "#D9B8FF", "#7A4BE0", "#7DE3F0", "AESIRX", "Monograma A con signos de código"),
}


def anillo(nombre):
    out, paso = "", 360 / len(nombre)
    sep = min(5.2, paso / 7)
    for i, l in enumerate(nombre):
        bits = f"{ord(l) - 64:05b}"
        centro = i * paso
        for k, b in enumerate(bits):
            g = centro + (k - 2) * sep
            (x1, y1), (x2, y2) = polar(214, g), polar(196 if b == "1" else 208, g)
            out += tra(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}", 5.5, "url(#g)", .95 if b == "1" else .5)
        ini, fin = centro + 2 * sep + 5, centro + paso - 2 * sep - 5
        if fin - ini > 3:
            (x1, y1), (x2, y2) = polar(212, ini), polar(212, fin)
            out += tra(f"M{x1:.1f} {y1:.1f}A212 212 0 {int(fin - ini > 180)} 1 {x2:.1f} {y2:.1f}", 2.5, "url(#g)", .45)
    return out


def mezcla(c, k, con=(9, 18, 28)):
    return "#" + "".join(f"{round(int(c[i:i + 2], 16) * k + con[n] * (1 - k)):02x}" for n, i in enumerate((1, 3, 5)))


def svg(clave):
    f, a, b, h, nombre, desc = EMBLEMAS[clave]
    forma = "M256 4C436 4 508 76 508 256S436 508 256 508S4 436 4 256S76 4 256 4Z"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="{desc}">
<!-- {desc}. Aesirx -->
<defs>
<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="150" y1="110" x2="350" y2="400"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>
<linearGradient id="h" gradientUnits="userSpaceOnUse" x1="180" y1="120" x2="340" y2="390"><stop offset="0" stop-color="#ffffff"/><stop offset=".55" stop-color="{h}"/><stop offset="1" stop-color="{h}"/></linearGradient>
<linearGradient id="f" x1="0" y1="0" x2=".7" y2="1"><stop offset="0" stop-color="{mezcla(b, .34)}"/><stop offset="1" stop-color="{mezcla(b, .05)}"/></linearGradient>
<radialGradient id="l"><stop offset="0" stop-color="{b}" stop-opacity=".55"/><stop offset="1" stop-color="{b}" stop-opacity="0"/></radialGradient>
</defs>
<path d="{forma}" fill="url(#f)"/><circle cx="256" cy="256" r="190" fill="url(#l)"/>
<path d="{forma}" fill="none" stroke="{a}" stroke-opacity=".22" stroke-width="3"/>
{anillo(nombre)}
{f()}
</svg>
'''


if __name__ == "__main__":
    DESTINO.mkdir(exist_ok=True)
    for k in EMBLEMAS:
        (DESTINO / f"{k}.svg").write_text(svg(k), encoding="utf-8")
    print(f"{len(EMBLEMAS)} emblemas en {DESTINO}")
