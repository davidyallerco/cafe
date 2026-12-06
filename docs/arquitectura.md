# Arquitectura de CaféDMC

## 1. Contexto (C4 nivel 1)

```mermaid
flowchart LR
    cliente["Cliente<br/>(hace pedidos)"]
    dev["Desarrollador"]
    agente["Agente IA"]
    sistema["CaféDMC<br/>(sistema de pedidos)"]

    cliente -->|"pide café"| sistema
    dev -->|"usa y mantiene"| sistema
    dev -->|"delega tareas"| agente
    agente -->|"lee, prueba y modifica"| sistema
```

## 2. Contenedores (C4 nivel 2)

```mermaid
flowchart LR
    cliente["Cliente"]
    agente["Agente IA"]

    subgraph cafe["CaféDMC"]
        pantalla["Pantalla<br/>Streamlit"]
        subgraph api["API FastAPI"]
            catalogo["Catálogo"]
            pedidos["Pedidos"]
        end
        mcp["Servidores MCP"]
        bd[("SQLite")]
    end

    cliente --> pantalla
    pantalla -->|"HTTP"| api
    catalogo -->|"SQL"| bd
    pedidos -->|"SQL"| bd

    agente --> mcp
    mcp -->|"solo lectura"| bd
    mcp -->|"escrituras"| api
```

## 3. Componentes de la API (C4 nivel 3)

Estado: previsto. Hoy `app/` solo contiene `__init__.py`; el diagrama describe
la estructura que vamos a construir (ver [ADR 0002](adr/0002-estilo-arquitectura.md)).

```mermaid
flowchart LR
    pantalla["Pantalla<br/>Streamlit"]
    mcp["Servidores MCP"]
    bd[("SQLite<br/>archivo local")]

    subgraph api["API FastAPI"]
        main["main.py<br/>(app, arranque y routers)"]
        catalogo["catalogo.py<br/>(router de catálogo)"]
        pedidos["pedidos.py<br/>(router de pedidos)"]
        modelos["modelos.py<br/>(modelos Pydantic)"]
        db["db.py<br/>(acceso a datos)"]
    end

    pantalla -->|"HTTP"| main
    main -->|"incluye router"| catalogo
    main -->|"incluye router"| pedidos
    catalogo -->|"valida entrada y salida"| modelos
    pedidos -->|"valida entrada y salida"| modelos
    catalogo -->|"consultas SQL parametrizadas"| db
    pedidos -->|"consultas SQL parametrizadas"| db
    db -->|"SQL"| bd

    mcp -->|"HTTP (escrituras)"| main
    mcp -->|"SQL solo lectura"| bd
```

### Componentes

| Componente | Responsabilidad | Depende de |
|---|---|---|
| `main.py` | Crea la app FastAPI, registra los routers y arranca el servidor. | `catalogo.py`, `pedidos.py` |
| `catalogo.py` | Router de catálogo: endpoints de productos e ítems. | `modelos.py`, `db.py` |
| `pedidos.py` | Router de pedidos: crear pedidos y cambiar su estado (`pendiente`, `pagado`, `entregado`, `anulado`). | `modelos.py`, `db.py` |
| `modelos.py` | Modelos Pydantic de entrada y salida de cada contexto. Sin lógica de negocio ni SQL. | — |
| `db.py` | Conexión a SQLite y funciones de acceso a datos. Única capa que ejecuta SQL de la API. | archivo SQLite |

### Reglas

- `catalogo.py` y `pedidos.py` no se importan entre sí: cada contexto usa solo su
  propio router y sus propias tablas, como indica el [ADR 0002](adr/0002-estilo-arquitectura.md).
- Toda consulta SQL usa parámetros; ningún valor se concatena en el texto SQL.
- El servidor MCP lee la base directamente (solo `SELECT`), como muestra el
  [nivel 2](#2-contenedores-c4-nivel-2), y escribe solo a través de la API. Esa lectura
  directa no pasa por `db.py`.
