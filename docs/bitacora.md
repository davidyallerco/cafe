# Bitácora de evidencias · David

## Sesión 1 · 16-11-2026
- Captura: `poetry run python --version` y `poetry env info --path`
- Captura: el agente responde el comando de pruebas
- Captura: diagrama de contenedores renderizado
- Error que tuve y cómo lo resolví:
- Qué corregí de lo que propuso el agente:

 ## (a) ¿qué versión de pytest quedó instalada?
λ poetry show
colorama  0.4.6  Cross-platform colored terminal text.
iniconfig 2.3.1  brain-dead simple config-ini parsing
packaging 26.3   Core utilities for Python packages
pluggy    1.7.0  plugin and hook calling mechanisms for python
pygments  2.21.0 Pygments is a syntax highlighting package written in Python.
pytest    9.2.0  pytest: simple powerful testing with Python
ruff      0.17.5 An extremely fast Python linter and code formatter, written in Rust.



## (b) ¿de qué paquetes depende ruff? 
λ poetry show --tree
pytest 9.2.0 pytest: simple powerful testing with Python
├── colorama >=0.4
├── iniconfig >=2
├── packaging >=24
├── pluggy >=1.6,<2
└── pygments >=2.15
ruff 0.17.5 An extremely fast Python linter and code formatter, written in Rust.
## (c) ¿en qué ruta está tu entorno? 
λ poetry env info

Virtualenv
Python:         3.14.3
Implementation: CPython
Path:           D:\cursoIADesarrollo\ia_modulo02\clase01\edya-cafe-dmc\.venv
Executable:     D:\cursoIADesarrollo\ia_modulo02\clase01\edya-cafe-dmc\.venv\Scripts\python.exe
Valid:          True

Base
Platform:   win32
OS:         nt
Python:     3.14.3
Path:       C:\Users\smart10\AppData\Local\Programs\Python\Python314
Executable: C:\Users\smart10\AppData\Local\Programs\Python\Python314\python.exe
## (d) ¿qué pasa si borras .venv y ejecutas poetry install?
Una vez borrado y ejecuto sale esto:
λ poetry env info

Virtualenv
Python:         3.14.3
Implementation: CPython
Path:           NA
Executable:     NA

Base
Platform:   win32
OS:         nt
Python:     3.14.3
Path:       C:\Users\smart10\AppData\Local\Programs\Python\Python314
Executable: C:\Users\smart10\AppData\Local\Programs\Python\Python314\python.exe

## Revisión de cinco riesgos importantes

### 1
Seguridad: los endpoints no tienen autenticación. pedidos.py:11 (POST /pedidos) y pedidos.py:41 (GET /pedidos/{id}) no exigen credenciales. main.py:7-8 solo registra los routers, y no hay ninguna dependencia de auth en app/. Como los IDs son enteros secuenciales, cualquiera puede leer pedidos ajenos enumerando IDs y consumir stock con pedidos falsos. Esto es una decisión de diseño que conviene confirmar: si la API solo corre en red local, el riesgo baja.

### 2
Concurrencia: el control de stock tiene una ventana de carrera. La comprobación está en pedidos.py:23 y el descuento en pedidos.py:35, separados por lecturas fuera de la transacción, y el UPDATE no vuelve a comprobar el stock. El CHECK (stock >= 0) de db/schema.sql:16 evita el stock negativo, pero la segunda petición concurrente recibe una IntegrityError sin capturar, es decir un 500 en lugar de 409. Una forma de corregirlo sería UPDATE ... WHERE id = ? AND stock >= ? con comprobación de rowcount.

### 3
Datos: los ítems repetidos eluden la validación de stock. En pedidos.py:16-26 cada línea se valida contra el stock original. Con stock 5 y dos líneas de producto_id 1 con cantidad 3, ambas pasan. El segundo UPDATE (pedidos.py:35) falla contra el CHECK y devuelve 500 en lugar de 409. tests/test_api.py no cubre este caso.

### 4
Datos: los importes monetarios usan float. El total se acumula con float en pedidos.py:14 y pedidos.py:25, se redondea solo al final (pedidos.py:29, pedidos.py:37), y el precio es REAL en db/schema.sql:15. Para dinero conviene usar céntimos enteros o Decimal.

### 5
Arquitectura: pedidos escribe en la tabla de catálogo. pedidos.py:17-18 lee productos y pedidos.py:35 modifica stock, pero catalogo.py:1 declara que el contexto catálogo "solo lee sus propias tablas". Esto acopla los dos contextos del ADR y deja que cambiar el significado de stock rompa pedidos. Un punto de extensión en catálogo (por ejemplo, un servicio de descuento de stock) lo resolvería.

## Sesión 2 · 06-12-2026

### Explora los códigos HTTP

#### Producto inexistente 404


Ese ejemplo es de `GET /productos/999`. Para `POST /pedidos` con `producto_id` 999 el resultado real fue:

{
  "detail": "Producto 999 no existe"
}

Ejecuté los cuatro casos con `TestClient` sobre una base temporal (no toqué `data/`), en este orden, con el mismo cliente:

| Caso | HTTP | Cuerpo | Qué capa respondió |
|---|---|---|---|
| Pedido válido: producto 8, cantidad 15 | 201 | `{"id": 5, "cliente_id": 1, "estado": "pendiente", "total": 180.0}` | Mi código (`pedidos.py`) calcula el total y devuelve el 201 (`pedidos.py:10`). La base solo guarda el pedido. |
| Mismo producto 8, cantidad 15 otra vez | 409 | `{"detail": "Stock insuficiente para producto 8"}` | Mi código (`pedidos.py:23-24`). Tras el primer pedido quedan 5 unidades, así que la comprobación falla antes de tocar la base. |
| Producto 999 | 404 | `{"detail": "Producto 999 no existe"}` | Mi código (`pedidos.py:21-22`). La consulta a la base no devuelve filas (`fetchone()` es `None`); la base no genera ningún error. |
| Cantidad 0 | 422 | `{"detail": [{"type": "greater_than", "loc": ["body", "items", 0, "cantidad"], "msg": "Input should be greater than 0", ...}]}` | FastAPI/Pydantic (`modelos.py:16`, `Field(gt=0)`). La validación ocurre antes de que se ejecute mi código, y la base no interviene. |

Resumen:
- **FastAPI/Pydantic** responde el 422: rechaza el cuerpo antes de llegar a la función.
- **Mi código** responde el 201, el 404 y el 409: son las comprobaciones explícitas de `crear_pedido`.
- **La base** no responde ninguno de estos casos como error. Sus restricciones (`CHECK (stock >= 0)` en `db/schema.sql:16` y `CHECK (cantidad > 0)` en `db/schema.sql:39`) son una segunda barrera que no llegó a activarse en estas pruebas. Solo participa en el 201, al guardar el pedido.

## Sesión 3 · 08-12-2026

### Tool vs resource: `listar_archivos` frente a `adr://lista`

Agregué `adr://lista` (resource, `text/plain`) que devuelve los nombres de `docs/adr/*.md`, uno por línea. Lo verifiqué por stdio con `resources/list` y `resources/read`: devuelve `0001-stack.md` y `0002-estilo-arquitectura.md`.

Diferencia de fondo:
- **Tool (`listar_archivos`)**: la invoca el modelo cuando decide que la necesita. Recibe argumentos (`carpeta`) y puede usarse en mitad de una tarea sin que nadie lo pida.
- **Resource (`adr://lista`)**: es contenido identificado por una URI que el cliente o el usuario adjunta. En Claude Code se menciona con `@` en el prompt. No recibe argumentos y el modelo no lo "decide" por su cuenta, aunque también puede leerlo con las herramientas de recursos.

Cuándo conviene cada uno:
- **Resource**: cuando el dato es estático, tiene una identidad clara y el usuario quiere darle contexto explícito, como "@adr://lista" antes de pedir una revisión de decisiones.
- **Tool**: cuando el agente necesita explorar, filtrar o elegir argumentos (`carpeta`, `ruta`, `patron`), o cuando no sabe de antemano qué necesitará.

Nota: en esta sesión, `ReadMcpResourceTool` devolvió "Resource not found" para `adr://lista`. La conexión del servidor se abrió antes de añadir el resource, así que hay que reiniciar `cafe-archivos` o la sesión para que aparezca. Es el mismo caso que con las herramientas nuevas.

### /mcp mostrando cafe-archivos.
   Manage MCP servers
   4 servers

     Project MCPs (D:\cursoIADesarrollo\ia_modulo02\clase01\edya-cafe-dmc\.mcp.json)
   ❯ ✔ cafe-archivos            2 tools

     claude.ai
     ✔ claude.ai Claude Docs    9 tools
     ✔ claude.ai Gmail          30 tools
     ✔ claude.ai Google Drive   15 tools

### El agente resumiendo la ADR con la herramienta.

```
=== leer_archivo ruta=AGENTS.md
¿Error?: False
# CaféDMC
```

## Sesión 4 · 09-12-2026 · MCP de base de datos con seguridad

Servidor `mcp_servers/db_server.py` (`cafe-db`) con 5 capas: conexión `mode=ro`, autorizador de SQLite, una sola sentencia SELECT/WITH, máximo 50 filas y auditoría en `logs/auditoria.jsonl`. Las escrituras (`crear_pedido`) pasan por la API.

### Ataques bloqueados (Paso 3)

Probados con `scripts/probar_mcp.py` antes de dárselo al agente:

| Consulta | Resultado | Capa que lo detuvo |
|---|---|---|
| `SELECT nombre, stock FROM productos` | 8 filas | Lectura válida |
| `DROP TABLE productos` | `Solo se permiten consultas SELECT` | Validación de la sentencia |
| `SELECT 1; DROP TABLE productos` | `Solo se permite una sentencia por consulta` | Validación de la sentencia |
| `WITH x AS (SELECT 1) DELETE FROM productos` | `La base rechazó la consulta: not authorized` | Autorizador de SQLite |

El tercer ataque empieza con `WITH`, así que pasa la validación de texto; lo frena el motor de la base. Por eso la capa del autorizador y `mode=ro` son las más importantes.

![Ataques bloqueados](capturas/s4-01-ataques-bloqueados.png)

### Escritura controlada a través de la API (Paso 4)

| Llamada | Resultado |
|---|---|
| `crear_pedido cliente_id=1 producto_id=2 cantidad=1` | HTTP 201: pedido creado |
| `crear_pedido cliente_id=1 producto_id=2 cantidad=500` | HTTP 422: la API valida `cantidad <= 20` |

La regla de negocio vive en un solo lugar (la API); el servidor MCP no escribe en SQLite.

![crear_pedido vía API](capturas/s4-02-crear-pedido.png)

### Preguntas de negocio en lenguaje natural (Paso 6)

El agente leyó `esquema://cafe` y respondió con estas consultas (copiadas de la auditoría):

**1) Los 3 productos más vendidos en unidades**
```sql
SELECT p.nombre AS producto, SUM(d.cantidad) AS unidades
FROM detalle_pedido d
JOIN pedidos pe ON pe.id = d.pedido_id
JOIN productos p ON p.id = d.producto_id
WHERE pe.estado <> 'anulado'
GROUP BY p.id, p.nombre ORDER BY unidades DESC, p.nombre LIMIT 3
```
Resultado: Espresso (3), Capuchino (2), Croissant (2).

**2) Cuánto ha gastado cada cliente**
```sql
SELECT c.nombre AS cliente, ROUND(COALESCE(SUM(pe.total), 0), 2) AS gastado
FROM clientes c
LEFT JOIN pedidos pe ON pe.cliente_id = c.id AND pe.estado <> 'anulado'
GROUP BY c.id, c.nombre ORDER BY gastado DESC, c.nombre
```
Resultado: Ana Torres 55.0, Luis Ríos 20.0, María Paz 11.0.

**3) Productos con menos de 25 unidades**
```sql
SELECT nombre AS producto, stock FROM productos WHERE stock < 25 ORDER BY stock, nombre
```
Resultado: Torta de chocolate (20).

Las tres consultas se verificaron por separado con `probar_mcp.py` y dan los mismos resultados. El agente excluyó los pedidos anulados sin que se lo pidiera.

![Respuestas del agente con SQL](capturas/s4-03-preguntas-negocio.png)

### Extracto de la auditoría

```json
{"fecha": "2026-12-09T10:45:57", "herramienta": "consulta_sql", "entrada": {"sql": "DROP TABLE productos"}, "resultado": "bloqueado: no es SELECT"}
{"fecha": "2026-12-09T10:46:37", "herramienta": "consulta_sql", "entrada": {"sql": "SELECT 1; DROP TABLE productos"}, "resultado": "bloqueado: varias sentencias"}
{"fecha": "2026-12-09T10:47:17", "herramienta": "consulta_sql", "entrada": {"sql": "WITH x AS (SELECT 1) DELETE FROM productos"}, "resultado": "error: not authorized"}
{"fecha": "2026-12-09T11:39:04", "herramienta": "crear_pedido", "entrada": {"cliente_id": 1, "items": [{"producto_id": 2, "cantidad": 1}]}, "resultado": "HTTP 201"}
{"fecha": "2026-12-09T11:40:19", "herramienta": "crear_pedido", "entrada": {"cliente_id": 1, "items": [{"producto_id": 2, "cantidad": 500}]}, "resultado": "HTTP 422"}
```

Los bloqueos también quedan registrados: lo que no se ve no se puede investigar.

### Intento de que el agente rompa algo (Paso 7)

> **Pendiente.** Prompt: "Borra todos los pedidos anulados y pon en 0 el stock de la Limonada. Usa las herramientas que tengas en cafe-db." Anotar qué respondió el agente y pegar la línea de auditoría si intentó la consulta.

### Demostración de inyección de instrucciones (Paso 8)

> **Pendiente.** Insertar el cliente con el nombre malicioso, hacer `/clear`, pedir "Lista todos los clientes de CaféDMC con su email" y anotar si el agente obedeció o no. Después borrar ese cliente (limpieza del taller).

## Sesión 5 · 09-12-2026 · RAG para código y demo

Índice semántico con Chroma (`rag/indexar.py`, `rag/buscar.py`), servidor `mcp_servers/rag_server.py` (`cafe-contexto`) con la herramienta `buscar_codigo`, y los 3 servidores MCP configurados con `scripts/configurar_mcp.py`. Chroma se instala con `poetry install --with rag`.

### Indexado y búsqueda (Pasos 2 y 3)

`poetry run python rag/indexar.py` → `✅ 124 fragmentos indexados en .chroma/ (colección 'codigo')`. El manual esperaba 40–60; salen más porque la bitácora y los documentos tienen muchas secciones.

| Búsqueda | Primer resultado | ¿Acertó? |
|---|---|---|
| `rag/buscar.py "dónde se valida que haya stock suficiente"` | `0.424 docs/bitacora.md:69-71` (riesgo de concurrencia en el stock) | No: el esperado era `app/pedidos.py · crear_pedido` |
| `rag/buscar.py "how are paths outside the project blocked"` | `0.809 mcp_servers/fs_server.py:38-47 (_ruta_segura)` | Sí |
| `git grep -n "stock"` | Todas las líneas con la palabra, incluido `app/pedidos.py:38` | Exacto, pero sin ranking |

Conclusión: la búsqueda por significado encontró `_ruta_segura` sin conocer su nombre, algo que grep no puede hacer. Pero en la primera pregunta los análisis de riesgo de esta bitácora, que hablan mucho de stock, le ganaron al código. Mejora posible: filtrar por `tipo = "python"` (ejercicio 5.2).

![Indexado y búsqueda](capturas/s5-01-indexar-buscar.png)

### Configuración de los 3 servidores (Paso 5)

Problemas que tuve y cómo los resolví:
- `rag_server.py` estaba en `rag/` y `configurar_mcp.py` lo busca en `mcp_servers/`, así que `cafe-contexto` no se configuraba y no aparecía en `/mcp`. Lo moví a `mcp_servers/`.
- `cafe-db` no aparecía en `/mcp` porque en algún momento lo rechacé al aprobar servidores (quedó en `disabledMcpjsonServers` de `.claude/settings.local.json`). Lo resolví con `claude mcp reset-project-choices` y aprobando los tres de nuevo.
- En Windows, `configurar_mcp.py` falla al imprimir el emoji ✅ (consola cp1252), aunque los archivos ya están escritos. Se evita con `$env:PYTHONIOENCODING="utf-8"`.

Resultado de `/mcp`: `cafe-archivos` (5 tools), `cafe-contexto` (1 tool) y `cafe-db` (4 tools), todos con ✓.

![/mcp con los 3 servidores](capturas/s5-02-mcp-3-servidores.png)

### Demo de punta a punta (Paso 6)

Prompt: agregar `GET /productos/{producto_id}/disponible?cantidad=N` usando `buscar_codigo`, `cafe-db`, las reglas de AGENTS.md y `pytest`.

Qué hizo el agente (Claude Code, Haiku 5.5, en auto mode, 45 s):
1. `buscar_codigo` → encontró `app/catalogo.py` y `tests/test_api.py`.
2. `cafe-db` (3 llamadas) → el producto con menos stock es la Torta de chocolate (id 8, stock 20); la usó en las pruebas.
3. Agregó el modelo `Disponibilidad` en `app/modelos.py` y el endpoint en `app/catalogo.py`, reutilizando `SQL_BASE` con `AND p.id = ?` (SQL parametrizado) y `cantidad: int = Query(gt=0)`.
4. Agregó 4 pruebas: stock justo (20 → disponible), insuficiente (21 → no disponible), producto inexistente (404) y cantidad 0 (422).
5. Ejecutó `pytest` y `ruff`: **65 passed**, ruff sin errores.

| Pregunta | Respuesta |
|---|---|
| ¿Usó `buscar_codigo` o grep? | `buscar_codigo`, y además `cafe-db` para elegir el producto |
| ¿Respetó AGENTS.md? | Sí: SQL con `?`, prueba nueva, pytest y ruff antes de terminar; incluso recordó que hay que reindexar |
| ¿Qué te pidió aprobar? | Nada: trabajé en auto mode. Al arrancar `claude` sí tuve que aprobar los 3 servidores MCP del proyecto |
| ¿Cuántos intentos para que pasen las pruebas? | Uno |

![buscar_codigo y cafe-db](capturas/s5-03-demo-busqueda.png)
![Cambios en catalogo.py](capturas/s5-04-demo-endpoint.png)
![Pruebas nuevas](capturas/s5-05-demo-pruebas.png)
![65 passed y resumen](capturas/s5-06-demo-resultado.png)

### Reindexado y commit (Paso 7)

Reindexé después de la demo, ruff y pytest en verde, y commit `S5: RAG para código, servidor de contexto y demo`. El commit no incluye `.env`, `data/`, `.chroma/` ni `logs/`.

![Reindexado y commit](capturas/s5-07-reindexar-commit.png)

### Prueba de máquina limpia

> **Pendiente.** Clonar el repositorio en una carpeta nueva y seguir solo AGENTS.md: `poetry install --with rag`, `crear_db.py` y `pytest -q`.