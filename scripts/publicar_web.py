"""Publica en el repositorio público solo los archivos que se ven en sergiogp.com.

Dos repositorios:
- origin:  Sergio-GPP.github.io, privado. Todo el trabajo, con su historial.
- publico: sergiogp-web. Solo lo visible, sin historial del privado. Lo sirve GitHub Pages.

La rama local `publicada` guarda lo que se envía al público. Sus commits no cuelgan de `main`, así que
al enviarla no viaja nada del historial privado.

    python scripts/publicar_web.py                   prepara y comprueba, sin enviar nada
    python scripts/publicar_web.py --carpeta RUTA    además, copia el resultado a una carpeta vacía
    python scripts/publicar_web.py --enviar          prepara, comprueba y publica
    ... --enviar --sin-dominio                       para probar el repositorio público antes de darle sergiogp.com

Se publica lo que hay en el último commit de `main`, no los cambios sin guardar.
"""

from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import argparse
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "refs/heads/publicada"
PUBLIC_REPO = "Sergio-GPP/sergiogp-web"
# Clientes que no pueden salir en la web. El archivo no se sube a Git, ni siquiera al repositorio privado.
RESERVED = ROOT / "docs" / "privado" / "nombres-reservados.txt"

# Lo que puede salir. Un archivo que no encaje aquí ni en INTERNAL detiene la publicación.
PUBLIC = [
    r"(index|gracias|cv-print|caso-exito-[a-z0-9-]+)\.html",
    r"[a-z0-9-]+\.(css|js)",
    r"favicon\.svg", r"robots\.txt", r"sitemap\.xml", r"CNAME",
    r"img/[^/]+\.(png|jpe?g|webp|svg)",
    r"video/[^/]+\.(mp4|jpg|vtt)",
]
INTERNAL = [
    r"\.agents/.*", r"docs/.*", r"scripts/.*", r"supabase/.*", r"screenshots/.*",
    r"\.gitignore", r"_config\.yml", r"AGENTS\.md", r"README\.md",
]


def git(*args, env=None, data=None):
    done = subprocess.run(["git", *args], cwd=ROOT, input=data, capture_output=True,
                          env={**os.environ, **(env or {})})
    if done.returncode:
        sys.exit(f"ERROR en git {args[0]}: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def stop(problems):
    print("NO SE PUBLICA:")
    for problem in problems:
        print(f"- {problem}")
    sys.exit(1)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        self.found += [value for name, value in attrs if name in ("href", "src", "poster") and value]


def local_links(source):
    parser = Links()
    parser.feed(source)
    for link in parser.found:
        parsed = urlparse(link)
        if not parsed.scheme and not link.startswith("//") and parsed.path.strip("/"):
            yield parsed.path.lstrip("/")


def visible_files():
    """Devuelve {ruta: blob} de lo que se publica del último commit."""
    tree = {}
    for line in git("ls-tree", "-r", "-z", "HEAD").decode("utf-8").split("\0"):
        if line:
            meta, name = line.split("\t", 1)
            tree[name] = meta.split()[2]
    hidden = []
    if "_config.yml" in tree:
        hidden = re.findall(r"(?m)^\s*-\s+(\S+)", git("show", "HEAD:_config.yml").decode("utf-8"))
    files, unknown = {}, []
    for name, blob in tree.items():
        if any(name == item or (item.endswith("/") and name.startswith(item)) for item in hidden):
            continue
        if any(re.fullmatch(pattern, name) for pattern in INTERNAL):
            continue
        if any(re.fullmatch(pattern, name) for pattern in PUBLIC):
            files[name] = blob
        else:
            unknown.append(f"{name}: no está clasificado como público ni como interno (listas de este script)")
    if unknown:
        stop(unknown)
    # Los estilos y programas que no usa ninguna página publicada se quedan en casa.
    pages = {name: git("cat-file", "blob", blob).decode("utf-8") for name, blob in files.items() if name.endswith(".html")}
    used = {link for source in pages.values() for link in local_links(source)}
    files = {name: blob for name, blob in files.items() if not re.fullmatch(r"[^/]+\.(css|js)", name) or name in used}
    return files, pages, hidden


def check(files, pages, hidden, domain):
    if not RESERVED.is_file():
        stop([f"falta {RESERVED.relative_to(ROOT)}: sin esa lista no se puede comprobar que no salga ningún cliente"])
    names = [line.strip() for line in RESERVED.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    clients = re.compile("|".join(re.escape(name) for name in names), re.I)
    problems = []
    for name in ("index.html", "robots.txt", "sitemap.xml", "app.js", "data.js", "styles.css") + (("CNAME",) if domain else ()):
        if name not in files:
            problems.append(f"falta {name}")
    for page, source in pages.items():
        problems += [f"{page}: enlaza a {link}, que no se publica" for link in local_links(source) if link not in files]
    for name, blob in files.items():
        if re.search(r"\.(html|css|js|svg|xml|txt|vtt)$", name):
            content = git("cat-file", "blob", blob).decode("utf-8")
            if clients.search(content):
                problems.append(f"{name}: nombra a un cliente")
            problems += [f"{name}: menciona un archivo oculto ({item})" for item in hidden if item in content]
    if problems:
        stop(problems)


def build_commit(files):
    """Crea el commit de la rama `publicada` sin tocar la carpeta de trabajo."""
    with tempfile.TemporaryDirectory() as folder:
        env = {"GIT_INDEX_FILE": str(Path(folder) / "index")}
        empty = git("hash-object", "-w", "--stdin", data=b"").decode().strip()
        entries = {**files, ".nojekyll": empty}
        listing = "".join(f"100644 {blob}\t{name}\0" for name, blob in sorted(entries.items()))
        git("update-index", "-z", "--index-info", env=env, data=listing.encode("utf-8"))
        tree = git("write-tree", env=env).decode().strip()
    known = subprocess.run(["git", "rev-parse", "-q", "--verify", BRANCH], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if known and git("rev-parse", f"{known}^{{tree}}").decode().strip() == tree:
        return known, False
    parent = ["-p", known] if known else []
    commit = git("commit-tree", tree, *parent, "-m", f"Publicación {date.today().isoformat()}").decode().strip()
    git("update-ref", BRANCH, commit)
    return commit, True


def readable_by_anyone(repo):
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}", headers={"User-Agent": "publicar-web"})
    try:
        with urllib.request.urlopen(request, timeout=20):
            return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def remote_repo(name):
    done = subprocess.run(["git", "remote", "get-url", name], cwd=ROOT, capture_output=True, text=True)
    found = re.search(r"github\.com[/:]([^/]+/[^/]+?)(?:\.git)?$", done.stdout.strip())
    return found.group(1) if found else None


def send(commit, domain):
    origin, public = remote_repo("origin"), remote_repo("publico")
    problems = []
    if public != PUBLIC_REPO:
        problems.append(f"el remoto `publico` debe ser {PUBLIC_REPO} y es {public}")
    if not origin or origin == PUBLIC_REPO:
        problems.append("el remoto `origin` debe ser el repositorio privado")
    elif domain and readable_by_anyone(origin):
        problems.append(f"{origin} no es privado: cualquiera puede leerlo")
    if problems:
        stop(problems)
    # Sin --force: si el público tiene algo que aquí no está, git lo rechaza y no se pisa nada.
    git("push", "publico", f"{commit}:refs/heads/main")
    print(f"Enviado a {PUBLIC_REPO}. GitHub Pages tarda uno o dos minutos en servirlo.")


def main():
    options = argparse.ArgumentParser(description="Publica solo lo visible de la web")
    options.add_argument("--enviar", action="store_true")
    options.add_argument("--sin-dominio", action="store_true")
    options.add_argument("--carpeta", type=Path)
    args = options.parse_args()

    if git("status", "--porcelain", "--untracked-files=no").strip():
        print("Aviso: hay cambios sin guardar y no se incluyen.")
        if args.enviar:
            stop(["guarda o descarta los cambios antes de publicar"])
    if args.enviar and git("rev-parse", "--abbrev-ref", "HEAD").decode().strip() != "main":
        stop(["la rama abierta no es main"])
    checks = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_site.py")], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if checks.returncode:
        stop([f"check_site.py encuentra errores:\n{checks.stdout}"])

    files, pages, hidden = visible_files()
    domain = not args.sin_dominio
    if not domain:
        files.pop("CNAME", None)
    check(files, pages, hidden, domain)
    commit, new = build_commit(files)
    print(f"{'Preparado' if new else 'Sin cambios'}: {len(files)} archivos en {commit[:7]} (rama publicada)")
    if args.carpeta:
        if args.carpeta.exists() and any(args.carpeta.iterdir()):
            stop([f"la carpeta {args.carpeta} no está vacía"])
        args.carpeta.mkdir(parents=True, exist_ok=True)
        for name, blob in files.items():
            target = args.carpeta / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git("cat-file", "blob", blob))
        print(f"Copia en {args.carpeta}")
    if args.enviar:
        send(commit, domain)


if __name__ == "__main__":
    main()
