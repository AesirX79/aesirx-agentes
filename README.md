# aesirx-agentes

Cuatro plugins para Claude Code con agentes inspirados en el universo de Horizon.
Sin hooks, sin MCP y sin skills: solo gastas lo que usas. Instala los que quieras.

## aesirx-oficina · tu secretaría

<img src="logos/aesirx-oficina.png" width="96" alt="">

| | Agente | Para qué | Modelo |
| --- | --- | --- | --- |
| <img src="logos/gaia.png" width="56" alt=""> | `gaia` | Secretaria: diario de lo que haces, agenda, plan semanal, parte del día | sonnet |
| <img src="logos/avad.png" width="56" alt=""> | `avad` | Facturas, contratos, trámites, vencimientos | haiku |
| <img src="logos/aloy.png" width="56" alt=""> | `aloy` | Rutas, entregas, incidencias, efectividad | sonnet |
| <img src="logos/demeter.png" width="56" alt=""> | `demeter` | Ingresos, gastos, pendientes, previsión | sonnet |

Todo queda en `~/Aesirx/gestion.xlsx`, que se crea solo y se abre con Excel o LibreOffice.
Para otra ruta, define la variable `AESIRX_LIBRO`.

- **Diario:** GAIA anota tus sesiones de Claude Code (proyecto, tiempo activo, archivos cambiados)
  leyendo los historiales de tu propio equipo. Lo que hagas fuera, cuéntaselo.
- Cierra el Excel antes de pedir un registro. La versión previa queda en `gestion.anterior.xlsx`.
- Puedes añadir filas o columnas, pero no renombres las columnas ni las hojas.
- **No subas el Excel a GitHub.** El diario incluye la primera frase de cada sesión; las claves
  reconocibles se ocultan, pero revísalo antes de compartirlo.

Para sincronizar el diario cada noche sin abrir Claude, copia `registro.py` a `~/Aesirx/` y añade con `crontab -e`:

```
50 23 * * * $HOME/Aesirx/venv/bin/python $HOME/Aesirx/registro.py sincronizar
```

## aesirx-pdf · documentos

<img src="logos/aesirx-pdf.png" width="96" alt="">

| | Agente | Para qué | Modelo |
| --- | --- | --- | --- |
| <img src="logos/apolo.png" width="56" alt=""> | `apolo` | Leer, redactar, editar, mejorar, unir, dividir, tachar, comprimir y rellenar PDF | sonnet |

Nunca modifica el original. Para escaneos necesita además Tesseract con el idioma español.

## aesirx-ifa · biblioteca de Ifá

<img src="logos/aesirx-ifa.png" width="96" alt="">

| | Agente | Para qué | Modelo |
| --- | --- | --- | --- |
| <img src="logos/alva.png" width="56" alt=""> | `alva` | Erudita: busca en tus libros, estudia los odu y redacta tus consultas | sonnet |

Los libros **no van en el repositorio**: se quedan en tu PC, y el índice en `~/Aesirx/biblioteca/`.
Cuando ALVA trabaja, solo los pasajes que lee pasan por Claude. Prepáralo una vez:

```bash
cd plugins/aesirx-ifa/scripts
~/Aesirx/venv/bin/python biblioteca.py indexar "/ruta/a/tu/carpeta"
~/Aesirx/venv/bin/python biblioteca.py ocr      # solo si hay páginas escaneadas
```

Repite `indexar` cuando añadas libros: solo lee lo nuevo. Si tu rama usa otros nombres para un odu, escríbelos
en `~/Aesirx/biblioteca/alias.txt`, uno por línea: `Nombre que usas = Ogbe Ogunda`.

## aesirx · desarrollo

<img src="logos/aesirx.png" width="96" alt="">

| | Agente | Para qué | Modelo |
| --- | --- | --- | --- |
| <img src="logos/elisabet.png" width="56" alt=""> | `elisabet` | Planificar cambios grandes | opus |
| <img src="logos/sylens.png" width="56" alt=""> | `sylens` | Revisar el diff antes del commit | sonnet |
| <img src="logos/erend.png" width="56" alt=""> | `erend` | Seguridad: login, datos, APIs, secretos | sonnet |
| <img src="logos/hefesto.png" width="56" alt=""> | `hefesto` | Builds y tests rotos | sonnet |
| <img src="logos/minerva.png" width="56" alt=""> | `minerva` | Linux, Docker, redes, correo | sonnet |
| <img src="logos/eter.png" width="56" alt=""> | `eter` | Google Workspace: Apps Script, Sheets, Drive, apps web | sonnet |
| <img src="logos/poseidon.png" width="56" alt=""> | `poseidon` | Python: scripts, automatización, APIs, datos | sonnet |
| <img src="logos/artemisa.png" width="56" alt=""> | `artemisa` | Kotlin y Android: Compose, Room, corrutinas | sonnet |

## Preparación (una vez)

Para `aesirx-oficina` y `aesirx-pdf`. No toca el Python del sistema:

```bash
python3 -m venv ~/Aesirx/venv
~/Aesirx/venv/bin/pip install openpyxl "pymupdf<2" pymupdf-fonts reportlab markdown-it-py cryptography segno
```

## App móvil · Núcleo Aesirx

La carpeta `app/` es una app instalable en Android y iPhone, publicada en Netlify. Móvil, Excel y agentes
comparten los mismos datos: agenda, finanzas, logística, administración y diario. Funciona sin conexión.

Los datos se cifran en tu PC y en tu móvil (AES-256-GCM). Netlify solo guarda texto ilegible.

1. En Netlify: **Add new project > Import an existing project > GitHub** y elige este repositorio.
   No cambies nada: `netlify.toml` ya lo configura.
2. En tu PC, con la dirección que te dé Netlify:

```bash
cd plugins/aesirx-oficina/scripts
~/Aesirx/venv/bin/python nucleo.py configurar https://TU-SITIO.netlify.app
~/Aesirx/venv/bin/python nucleo.py sincronizar
~/Aesirx/venv/bin/python nucleo.py automatico
~/Aesirx/venv/bin/python nucleo.py emparejar
```

3. Escanea el QR con el móvil e instala la app.

- La clave está en `~/Aesirx/nucleo.json`. Quien la tenga ve tus datos: no la compartas.
- Si pierdes el móvil: `nucleo.py rotar` cambia la clave y lo deja fuera.
- Si actualizas el plugin, repite `nucleo.py automatico`.

## Subirlo a GitHub

Crea un repositorio vacío llamado `aesirx-agentes` y, desde esta carpeta:

```bash
git init -b main
git add .
git commit -m "Primera versión"
git remote add origin https://github.com/TU_USUARIO/aesirx-agentes.git
git push -u origin main
```

## Instalarlo

Dentro de Claude Code:

```
/plugin marketplace add TU_USUARIO/aesirx-agentes
/plugin install aesirx-oficina@aesirx-agentes
/plugin install aesirx-pdf@aesirx-agentes
/plugin install aesirx-ifa@aesirx-agentes
/plugin install aesirx@aesirx-agentes
/reload-plugins
```

Si el repositorio es privado, ejecuta antes `gh auth login` y `gh auth setup-git`.

## Usarlo

> GAIA, hoy llamé al taller 20 minutos y quedé el lunes a las 10

> GAIA, dame el parte de la semana

> DEMÉTER: hoy pagué 62,40 € de gasóleo con tarjeta

> ÉTER, este script de Sheets tarda demasiado: hazlo más rápido

> ARTEMISA, añade una pantalla de ajustes con modo oscuro

> APOLO, mejora la redacción de propuesta.pdf y déjala elegante

## Logos

Están en `logos/`, en SVG y PNG. Son dibujos originales; el anillo lleva el nombre en código binario
(cinco marcas por letra: larga = 1, corta = 0). Para cambiar colores o formas, edita
`scripts/logos.py` y ejecútalo; genera los SVG.

## Cambiarlo

- Quitar un agente: borra su `.md` de `plugins/<plugin>/agents/`.
- Crear uno: copia un `.md` y cambia `name`, `description`, `tools`, `model` y el texto.
- Traer uno de ECC: `python3 scripts/importar.py RUTA_ECC --agentes kotlin-reviewer`
  (léelo antes de subirlo; algunos mencionan skills de ECC que aquí no están).

Después haz commit y push, y actualiza:

```bash
claude plugin marketplace update aesirx-agentes
claude plugin update aesirx@aesirx-agentes
claude plugin update aesirx-oficina@aesirx-agentes
claude plugin update aesirx-pdf@aesirx-agentes
claude plugin update aesirx-ifa@aesirx-agentes
```

Los plugins no fijan `version` a propósito: así cada commit cuenta como versión nueva.

---
Aesirx · Proyecto personal, sin relación con los creadores de Horizon.
