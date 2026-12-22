"""Comprobaciones estáticas mínimas antes de publicar la web personal."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
# Lo que se publica es lo que está en Git. Lo que solo existe en el ordenador no cuenta.
TRACKED = set(subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True,
                             encoding="utf-8", check=True).stdout.split("\0")) - {""}
PUBLIC_HTML = [ROOT / name for name in sorted(TRACKED) if name.endswith(".html") and "/" not in name]
# Direcciones antiguas: solo redirigen y no van en el sitemap
REDIRECTS = {path.name for path in PUBLIC_HTML if path.is_file() and 'http-equiv="refresh"' in path.read_text(encoding="utf-8")}
# Nombres de clientes que no pueden salir. La lista se queda en el ordenador.
RESERVED = ROOT / "docs" / "privado" / "nombres-reservados.txt"
errors = []


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.h1 = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        identifier = attrs.get("id")
        if identifier:
            if identifier in self.ids:
                errors.append(f"ID duplicado: {identifier}")
            self.ids.add(identifier)
        if tag == "h1":
            self.h1 += 1
        for name in ("href", "src", "poster"):
            if attrs.get(name):
                self.links.append(attrs[name])


for path in PUBLIC_HTML:
    if not path.is_file():
        errors.append(f"Falta {path.name}")
        continue
    source = path.read_text(encoding="utf-8")
    parser = Page()
    parser.feed(source)
    if parser.h1 != 1:
        errors.append(f"{path.name}: se esperan 1 H1, hay {parser.h1}")
    if path.name != "gracias.html" and not re.search(r'<meta\s+name="description"', source):
        errors.append(f"{path.name}: falta meta description")
    if path.name.startswith("caso-") or path.name == "index.html":
        if 'rel="canonical"' not in source:
            errors.append(f"{path.name}: falta canonical")
    for link in parser.links:
        parsed = urlparse(link)
        if parsed.scheme or link.startswith(("//", "mailto:", "tel:", "data:")):
            continue
        if parsed.path and not (ROOT / parsed.path.lstrip("/")).exists():
            errors.append(f"{path.name}: enlace local roto: {link}")
        elif parsed.path.strip("/") and parsed.path.lstrip("/") not in TRACKED:
            errors.append(f"{path.name}: enlaza a un archivo que no está en Git y no se publicará: {link}")
        if parsed.fragment and not parsed.path and parsed.fragment not in parser.ids:
            errors.append(f"{path.name}: ancla inexistente: {link}")

for name in ("app.js", "data.js", "styles.css", "icons.js"):
    if not (ROOT / name).is_file():
        errors.append(f"Falta {name}")

public_code = "\n".join(
    path.read_text(encoding="utf-8") for path in PUBLIC_HTML + [ROOT / "app.js", ROOT / "data.js"]
    if path.is_file()
)
if re.search(r"aldrax|altrax|aldracks", public_code, re.I):
    errors.append("Hay una referencia a una marca ajena en el código público")
if RESERVED.is_file():
    names = [line.strip() for line in RESERVED.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    if re.search("|".join(map(re.escape, names)), public_code, re.I):
        errors.append("El código público nombra a un cliente con identidad reservada")
# Regla de Sergio (2026-12-22): ninguna cifra de proyectos ni de clientes en la web.
# Se miran los textos con signo (+50, -80 %) y los millares; el teléfono y los estilos no cuentan.
texts = re.sub(r"(?s)<(style|script|svg)\b.*?</\1>", " ", "\n".join(
    path.read_text(encoding="utf-8") for path in PUBLIC_HTML if path.is_file()))
texts = re.sub(r"<(?!meta)[^>]+>", " ", texts) + (ROOT / "data.js").read_text(encoding="utf-8")
for found in re.findall(r"(?<![\w.)-])[+\u2212-]\s?\d[\d.]*(?!\d)\s?%?|\b\d{1,3}\.\d{3}\b", texts):
    if not found.startswith("+34"):
        errors.append(f"Posible cifra de proyecto en la web: {found.strip()}")
for name in re.findall(r'\b(?:image|link): "([^":]+)"', (ROOT / "data.js").read_text(encoding="utf-8")):
    if "." in name and " " not in name and name not in TRACKED:
        errors.append(f"data.js: usa un archivo que no está en Git y no se publicará: {name}")
if "https://qrnpvmxfzhyivmvayrha.supabase.co/rest/v1/forms-sergiogp" not in public_code:
    errors.append("Revisar el destino del formulario")
if "sb_publishable_" not in (ROOT / "app.js").read_text(encoding="utf-8"):
    errors.append("El formulario no usa una clave pública de Supabase")
if re.search(r"sb_secret_|service_role|formsubmit\.co", public_code, re.I):
    errors.append("El código público contiene una credencial o proveedor anterior")

try:
    sitemap = ET.parse(ROOT / "sitemap.xml")
    listed = {node.text for node in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    expected = {"https://sergiogp.com/"}
    for path in PUBLIC_HTML:
        if path.name.startswith("caso-") and path.name not in REDIRECTS:
            expected.add(f"https://sergiogp.com/{path.name}")
    if listed != expected:
        errors.append(f"Sitemap no coincide con las páginas canónicas: faltan {expected - listed}, sobran {listed - expected}")
except (OSError, ET.ParseError) as exc:
    errors.append(f"Sitemap inválido: {exc}")

home = (ROOT / "index.html").read_text(encoding="utf-8")
for index, markup in enumerate(re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S), 1):
    try:
        json.loads(markup)
    except json.JSONDecodeError as exc:
        errors.append(f"JSON-LD {index} inválido: {exc}")

try:
    static_check = subprocess.run(
        ["node", str(ROOT / "scripts" / "render_static_home.js"), "--check"],
        capture_output=True, text=True, check=False,
    )
    if static_check.returncode:
        errors.append("HTML estático desactualizado respecto a data.js: ejecuta node scripts/render_static_home.js")
except OSError as exc:
    errors.append(f"No se pudo comprobar el HTML estático: {exc}")

if (ROOT / "CNAME").read_text(encoding="utf-8").strip() != "sergiogp.com":
    errors.append("CNAME no apunta a sergiogp.com")

if errors:
    print("ERROR EN PREPUBLICACIÓN:")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)
print("OK: HTML, rutas locales, identidad personal, formulario, sitemap y dominio")
