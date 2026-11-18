# ADR 0001: Stack tecnológico

## Estado
Propuesto

## Fecha
2026-11-17

## Contexto
- El equipo sabe Python.
- Cada alumno ejecuta el sistema en su laptop, sin Docker.
- Los agentes de IA deben poder leer, probar y modificar el sistema, así que
  conviene un stack pequeño, explícito y con pruebas rápidas.

## Decisión
- Lenguaje: Python 3.11+
- Dependencias y entorno: Poetry (`package-mode = false`)
- API: FastAPI + Pydantic
- Base de datos: SQLite
- Pantalla: Streamlit
- Pruebas: pytest
- Estilo: ruff

## Consecuencias

**Positivas (+)**
- Instalación simple en cualquier laptop: `poetry install`, sin servicios externos.
- Un solo lenguaje para API, pantalla y pruebas.
- Pydantic y los tipos dan contratos claros que los agentes leen y validan fácil.
- SQLite es un archivo local: las pruebas son rápidas y reproducibles.

**Negativas (−)**
- SQLite no escala a muchas escrituras concurrentes; no sirve para producción real.
- Streamlit es limitado para interfaces complejas.
- Migrar a otra base de datos más adelante exigirá revisar SQL y esquema.

## Alternativas consideradas
- **Django**: trae ORM, admin y autenticación, pero es más pesado y con más
  convenciones que aprender. Para una API pequeña, FastAPI es más directo y explícito.
- **PostgreSQL**: robusto y concurrente, pero requiere instalar y configurar un
  servidor (o Docker) en cada laptop. No compensa en esta etapa.
- **Flask**: ligero, pero sin validación ni documentación automática de la API;
  FastAPI + Pydantic las da de serie.
