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
