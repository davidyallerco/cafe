"""Servidor MCP de ARCHIVOS: el agente puede listar y leer archivos del proyecto.

Seguridad (privilegio mínimo):
  - Solo dentro de la carpeta raíz del proyecto (bloquea ../ y rutas absolutas).
  - Nunca entrega secretos ni carpetas internas (.env, .git, .venv, data/).
  - Lectura con tamaño máximo. La única escritura es guardar_nota: solo crea
    notas nuevas en docs/notas/ y nunca sobrescribe.
IMPORTANTE: en un servidor stdio NO uses print(): stdout es el canal del protocolo.
"""

import logging
import os
import re
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

RAIZ = Path(os.environ.get("FS_RAIZ", Path(__file__).resolve().parent.parent)).resolve()
BLOQUEADOS = {".env", ".git", ".venv", "data", ".chroma", "logs", "__pycache__"}
MAX_BYTES = 100_000
NOTAS_DIR = "docs/notas"
MAX_CARACTERES_NOTA = 5_000
PATRON_NOMBRE_NOTA = re.compile(r"[a-z0-9-]{1,40}")

logging.basicConfig(level=logging.INFO)  # los logs van a stderr, no a stdout
log = logging.getLogger("fs_server")

mcp = MCPServer(
    "cafe-archivos",
    instructions="Lee archivos del proyecto CaféDMC. Puede guardar notas nuevas en docs/notas/.",
)

SOLO_LECTURA = ToolAnnotations(read_only_hint=True)


def _ruta_segura(relativa: str) -> Path:
    """Convierte una ruta relativa en absoluta y verifica que siga dentro de RAIZ."""
    destino = (RAIZ / relativa).resolve()
    if not destino.is_relative_to(RAIZ):
        raise ToolError(f"Acceso denegado: '{relativa}' está fuera del proyecto")
    if BLOQUEADOS & set(destino.relative_to(RAIZ).parts):
        raise ToolError(
            f"Acceso denegado: '{relativa}' es una carpeta o archivo protegido"
        )
    return destino


@mcp.tool(annotations=SOLO_LECTURA)
def listar_archivos(carpeta: str = ".") -> list[str]:
    """Lista archivos y carpetas dentro de una carpeta del proyecto (ruta relativa)."""
    base = _ruta_segura(carpeta)
    if not base.is_dir():
        raise ToolError(f"'{carpeta}' no es una carpeta")
    log.info("listar_archivos %s", carpeta)
    return sorted(
        p.name + ("/" if p.is_dir() else "")
        for p in base.iterdir()
        if p.name not in BLOQUEADOS
    )


@mcp.tool(annotations=SOLO_LECTURA)
def leer_archivo(ruta: str) -> str:
    """Devuelve el contenido de un archivo de texto del proyecto (ruta relativa)."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(
            f"'{ruta}' supera {MAX_BYTES} bytes; pide una parte más pequeña"
        )
    log.info("leer_archivo %s", ruta)
    return archivo.read_text(encoding="utf-8", errors="replace")


@mcp.tool(annotations=SOLO_LECTURA)
def contar_lineas(ruta: str) -> int:
    """Cuenta las líneas de un archivo de texto del proyecto (ruta relativa) y devuelve el número."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(
            f"'{ruta}' supera {MAX_BYTES} bytes; pide una parte más pequeña"
        )
    log.info("contar_lineas %s", ruta)
    return len(archivo.read_text(encoding="utf-8", errors="replace").splitlines())


MAX_COINCIDENCIAS = 30
EXTENSIONES_BUSCABLES = {".py", ".md"}
MAX_CARACTERES_LINEA = 200


@mcp.tool(annotations=SOLO_LECTURA)
def buscar_texto(patron: str) -> list[str]:
    """Busca un texto (sin distinguir mayúsculas) en los .py y .md del proyecto. Devuelve hasta 30 coincidencias como 'ruta:línea: texto'."""
    if not patron:
        raise ToolError("El patrón de búsqueda no puede estar vacío")
    buscado = patron.lower()
    coincidencias: list[str] = []
    log.info("buscar_texto %r", patron)
    # os.walk permite podar BLOQUEADOS antes de entrar: nunca se recorre .venv, .git, data/...
    for actual, carpetas, archivos in os.walk(RAIZ):
        carpetas[:] = sorted(c for c in carpetas if c not in BLOQUEADOS)
        for nombre in sorted(archivos):
            ruta = Path(actual) / nombre
            if ruta.suffix not in EXTENSIONES_BUSCABLES or nombre in BLOQUEADOS:
                continue
            if ruta.stat().st_size > MAX_BYTES:
                continue
            texto = ruta.read_text(encoding="utf-8", errors="replace")
            for num, linea in enumerate(texto.splitlines(), start=1):
                if buscado in linea.lower():
                    relativa = ruta.relative_to(RAIZ).as_posix()
                    coincidencias.append(
                        f"{relativa}:{num}: {linea.strip()[:MAX_CARACTERES_LINEA]}"
                    )
                    if len(coincidencias) == MAX_COINCIDENCIAS:
                        return coincidencias
    return coincidencias


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False))
def guardar_nota(nombre: str, texto: str) -> str:
    """Guarda una nota nueva en docs/notas/<nombre>.md. El nombre solo admite minúsculas, dígitos y guiones (máx. 40). No sobrescribe notas existentes."""
    if not PATRON_NOMBRE_NOTA.fullmatch(nombre):
        raise ToolError(
            "Nombre de nota no válido: usa solo minúsculas, dígitos y guiones (1-40 caracteres)"
        )
    if len(texto) > MAX_CARACTERES_NOTA:
        raise ToolError(
            f"La nota supera {MAX_CARACTERES_NOTA} caracteres; acórtala o divídela"
        )
    carpeta = _ruta_segura(NOTAS_DIR)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = _ruta_segura(f"{NOTAS_DIR}/{nombre}.md")
    log.info("guardar_nota %s", nombre)
    try:
        with destino.open("x", encoding="utf-8") as f:  # "x": falla si ya existe
            f.write(texto)
    except FileExistsError as e:
        raise ToolError(f"Ya existe una nota llamada '{nombre}'") from e
    return destino.relative_to(RAIZ).as_posix()


@mcp.resource("adr://lista", mime_type="text/plain")
def adr_lista() -> str:
    """Nombres de los archivos de decisiones de arquitectura (ADR), uno por línea."""
    carpeta = _ruta_segura("docs/adr")
    log.info("adr://lista")
    return "\n".join(sorted(p.name for p in carpeta.glob("*.md")))


if __name__ == "__main__":
    import sys

    if "--http" in sys.argv:  # modo remoto: http://127.0.0.1:8765/mcp
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run()  # modo local: stdio
