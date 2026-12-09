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

## Explora los códigos HTTP

### Producto inexistente 404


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

## Tool vs resource: `listar_archivos` frente a `adr://lista`

Agregué `adr://lista` (resource, `text/plain`) que devuelve los nombres de `docs/adr/*.md`, uno por línea. Lo verifiqué por stdio con `resources/list` y `resources/read`: devuelve `0001-stack.md` y `0002-estilo-arquitectura.md`.

Diferencia de fondo:
- **Tool (`listar_archivos`)**: la invoca el modelo cuando decide que la necesita. Recibe argumentos (`carpeta`) y puede usarse en mitad de una tarea sin que nadie lo pida.
- **Resource (`adr://lista`)**: es contenido identificado por una URI que el cliente o el usuario adjunta. En Claude Code se menciona con `@` en el prompt. No recibe argumentos y el modelo no lo "decide" por su cuenta, aunque también puede leerlo con las herramientas de recursos.

Cuándo conviene cada uno:
- **Resource**: cuando el dato es estático, tiene una identidad clara y el usuario quiere darle contexto explícito, como "@adr://lista" antes de pedir una revisión de decisiones.
- **Tool**: cuando el agente necesita explorar, filtrar o elegir argumentos (`carpeta`, `ruta`, `patron`), o cuando no sabe de antemano qué necesitará.

Nota: en esta sesión, `ReadMcpResourceTool` devolvió "Resource not found" para `adr://lista`. La conexión del servidor se abrió antes de añadir el resource, así que hay que reiniciar `cafe-archivos` o la sesión para que aparezca. Es el mismo caso que con las herramientas nuevas.

## /mcp mostrando cafe-archivos.
   Manage MCP servers
   4 servers

     Project MCPs (D:\cursoIADesarrollo\ia_modulo02\clase01\edya-cafe-dmc\.mcp.json)
   ❯ ✔ cafe-archivos            2 tools

     claude.ai
     ✔ claude.ai Claude Docs    9 tools
     ✔ claude.ai Gmail          30 tools
     ✔ claude.ai Google Drive   15 tools

## El agente resumiendo la ADR con la herramienta.

=== leer_archivo ruta=AGENTS.md
¿Error?: False
# CaféDMC