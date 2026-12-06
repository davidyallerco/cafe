# CaféDMC

## 1. Qué es el sistema
Sistema de pedidos para una cafetería: API en FastAPI, pantalla en Streamlit
y base de datos SQLite. Gestionado con Poetry (`package-mode = false`).

## 2. Comandos
- Instalar dependencias: `poetry install`
- Pruebas: `poetry run pytest -q`
- Estilo: `poetry run ruff check .`
- Hooks de pre-commit (una vez por clon): `poetry run pre-commit install`

(Solo existen estos comandos. Cuando se agreguen otros, como arrancar la API
o la pantalla, se documentan aquí.)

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