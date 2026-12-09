"""Pruebas del servidor MCP de archivos: control de rutas y herramientas."""

import importlib.util
import tempfile
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "fs_server", RAIZ / "mcp_servers" / "fs_server.py"
)
fs_server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs_server)

# Ruta absoluta fuera del proyecto, válida en la unidad donde está el proyecto.
ABSOLUTA_FUERA = str(Path(RAIZ.anchor) / "Windows" / "win.ini")


@pytest.mark.parametrize(
    "ruta",
    [
        "../x",
        "docs/../../x",
        ABSOLUTA_FUERA,
        ".env",
        ".git/config",
        "data/cafe.db",
    ],
)
def test_leer_archivo_bloquea_rutas_peligrosas(ruta):
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs_server.leer_archivo(ruta)


@pytest.mark.parametrize(
    "ruta",
    ["../x", "docs/../../x", ABSOLUTA_FUERA, ".env", ".git/config", "data/cafe.db"],
)
def test_contar_lineas_bloquea_rutas_peligrosas(ruta):
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs_server.contar_lineas(ruta)


def test_agents_md_se_permite():
    contenido = fs_server.leer_archivo("AGENTS.md")
    assert contenido.startswith("# CaféDMC")
    assert fs_server.contar_lineas("AGENTS.md") > 0


def test_contar_lineas_archivo_del_proyecto():
    total = fs_server.contar_lineas("AGENTS.md")
    assert total == len((RAIZ / "AGENTS.md").read_text(encoding="utf-8").splitlines())


def test_contar_lineas_rechaza_carpetas():
    with pytest.raises(ToolError, match="no existe o no es un archivo"):
        fs_server.contar_lineas("docs")


def test_buscar_texto_encuentra_coincidencia_con_formato():
    resultados = fs_server.buscar_texto("def contar_lineas")
    assert any(r.startswith("mcp_servers/fs_server.py:") for r in resultados)
    assert all(r.count(":") >= 2 for r in resultados)


def test_buscar_texto_limita_a_30_coincidencias():
    assert len(fs_server.buscar_texto("def ")) == fs_server.MAX_COINCIDENCIAS


def test_buscar_texto_nunca_devuelve_carpetas_bloqueadas():
    resultados = fs_server.buscar_texto("a")
    for r in resultados:
        partes = Path(r.split(":")[0]).parts
        assert not fs_server.BLOQUEADOS & set(partes)


def test_buscar_texto_solo_py_y_md():
    for r in fs_server.buscar_texto("def "):
        assert r.split(":")[0].endswith((".py", ".md"))


def test_adr_lista_devuelve_nombres_de_adr():
    nombres = fs_server.adr_lista().splitlines()
    assert "0001-stack.md" in nombres
    assert nombres == sorted(nombres)
    assert all(n.endswith(".md") for n in nombres)


@pytest.fixture
def raiz_temporal(monkeypatch):
    """Apunta el servidor a una carpeta temporal para no escribir en docs/notas del proyecto.

    Se usa tempfile en lugar de tmp_path porque la carpeta base de pytest en este
    equipo da acceso denegado al listarla.
    """
    with tempfile.TemporaryDirectory() as carpeta:
        raiz = Path(carpeta).resolve()
        monkeypatch.setattr(fs_server, "RAIZ", raiz)
        yield raiz


def test_guardar_nota_escribe_solo_en_docs_notas(raiz_temporal):
    ruta = fs_server.guardar_nota("reunion-01", "Acuerdos del lunes")
    assert ruta == "docs/notas/reunion-01.md"
    assert (raiz_temporal / "docs" / "notas" / "reunion-01.md").read_text(
        encoding="utf-8"
    ) == "Acuerdos del lunes"
    assert [p.name for p in raiz_temporal.rglob("*") if p.is_file()] == [
        "reunion-01.md"
    ]


@pytest.mark.parametrize(
    "nombre",
    [
        "../x",
        "a/b",
        "a\\b",
        "Mayusculas",
        "con espacio",
        "nota.md",
        "",
        "a" * 41,
        "a\n",
    ],
)
def test_guardar_nota_rechaza_nombres_invalidos(raiz_temporal, nombre):
    with pytest.raises(ToolError, match="Nombre de nota no válido"):
        fs_server.guardar_nota(nombre, "x")
    assert not any(raiz_temporal.rglob("*.md"))


def test_guardar_nota_acepta_40_caracteres(raiz_temporal):
    assert fs_server.guardar_nota("a" * 40, "x") == f"docs/notas/{'a' * 40}.md"


def test_guardar_nota_limita_a_5000_caracteres(raiz_temporal):
    fs_server.guardar_nota("justo", "x" * 5000)
    with pytest.raises(ToolError, match="supera 5000 caracteres"):
        fs_server.guardar_nota("demasiado", "x" * 5001)


def test_guardar_nota_no_sobrescribe(raiz_temporal):
    fs_server.guardar_nota("unica", "primera")
    with pytest.raises(ToolError, match="Ya existe"):
        fs_server.guardar_nota("unica", "segunda")
    assert (raiz_temporal / "docs" / "notas" / "unica.md").read_text(
        encoding="utf-8"
    ) == "primera"


def test_buscar_texto_rechaza_patron_vacio():
    with pytest.raises(ToolError, match="no puede estar vacío"):
        fs_server.buscar_texto("")
