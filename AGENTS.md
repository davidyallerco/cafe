# CaféDMC

## 1. Qué es el sistema
Sistema de pedidos para una cafetería: API en FastAPI, pantalla en Streamlit
y base de datos SQLite. Gestionado con Poetry (`package-mode = false`).

## 2. Comandos
- Instalar dependencias: `poetry install --with rag`
  (el grupo `rag` es opcional e instala Chroma, que necesita el servidor `cafe-contexto`;
  sin `--with rag` solo se instala la base).
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Hooks de pre-commit (una vez por clon): `poetry run pre-commit install`
- Crear la base de datos (`data/cafe.db`): `poetry run python scripts/crear_db.py`
  (con `--reset` la borra y la vuelve a crear).
- Arrancar la API (puerto 8000): `poetry run uvicorn app.main:app --port 8000`
- Arrancar la pantalla: `poetry run streamlit run ui/streamlit_app.py`
  (necesita la API corriendo; por defecto la busca en `http://127.0.0.1:8000`).

## 3. Arquitectura
- `app/`       código de la aplicación (API, pantalla, lógica)
- `tests/`     pruebas con pytest
- `scripts/`   utilidades y tareas auxiliares
- `db/`        esquema y migraciones de SQLite
- `docs/adr/`  decisiones de arquitectura (ADR)

## 4. Reglas
- Dependencias solo con `poetry add` (nunca editar a mano ni usar `pip install`).
- SQL siempre parametrizado; nunca concatenar valores en las consultas.
- Cada endpoint nuevo lleva su prueba en `tests/`.
- No leer `.env` ni el contenido de `data/`.
- Antes de dar una tarea por terminada, ejecutar pruebas y ruff.

## 5. Glosario
- pedido
- ítem
- stock
- cliente
- estado del pedido: `pendiente`, `pagado`, `entregado`, `anulado`

## 6. Calidad de código
- Todo código debe pasar `poetry run ruff check .` antes de hacer commit.
- El hook de pre-commit (`.pre-commit-config.yaml`) ejecuta `ruff check --fix` y
  `ruff format` sobre los archivos Python del commit; si ruff reporta errores
  que no corrige, el commit se bloquea.
- No silenciar reglas con `# noqa` sin justificación. Si es inevitable, usar el
  código exacto de la regla (p. ej. `# noqa: F401`) y explicar el motivo en el
  mismo comentario.

## Herramientas MCP
- cafe-archivos: lee archivos del proyecto (solo lectura, sin .env/.git/data).
- Probar sin agente: `poetry run python scripts/probar_mcp.py mcp_servers/fs_server.py`
- Regenerar configuración: `poetry run python scripts/configurar_mcp.py`

- cafe-db: consultas SELECT (máx. 50 filas), esquema en esquema://cafe,
  crear_pedido vía API (requiere uvicorn). Todo queda en logs/auditoria.jsonl.

- cafe-contexto: buscar_codigo(consulta) busca por significado en código y docs.
  Úsalo ANTES de modificar algo que no sabes dónde está.
- Reindexar tras cambios: `poetry run python rag/indexar.py`
  