# ADR 0002: Estilo de arquitectura

## Estado
Propuesto

## Fecha
2026-11-17

## Contexto
- CaféDMC tiene dos contextos: catálogo y pedidos.
- Cada alumno lo ejecuta en su laptop, sin Docker (ver [ADR 0001](0001-stack.md)).
- La base es un único archivo SQLite.
- Los agentes de IA deben poder leer, probar y modificar el sistema completo.

## Decisión
Empezamos como **monolito modular**: un solo proceso (la API FastAPI) con un
módulo por contexto dentro de `app/` (`catalogo` y `pedidos`).

Reglas para mantener los límites:
- Un módulo no importa las tablas ni el código interno del otro; usa su interfaz pública.
- Cada módulo es dueño de sus tablas.
- Los módulos se comunican con llamadas de función, no por HTTP.

## Consecuencias

**Positivas (+)**
- Un solo comando para ejecutar y un solo conjunto de pruebas.
- Sin red entre contextos: menos fallos, sin versionado de contratos entre servicios.
- Transacciones simples (un pedido descuenta stock en una sola transacción SQLite).
- Un agente de IA ve todo el código en un repositorio y un proceso.

**Negativas (−)**
- Todo se despliega y escala junto.
- Los límites entre módulos dependen de disciplina; nada impide romperlos.
- Un error grave en un módulo puede tumbar todo el proceso.

## Alternativas consideradas
- **Microservicios (un proceso por contexto)**: permiten escalar y desplegar cada
  contexto por separado, pero exigen una base por servicio (SQLite no se comparte
  bien), comunicación en red, transacciones distribuidas y varios procesos por
  laptop. Es demasiado costo para dos contextos y un equipo pequeño.
- **Monolito sin módulos**: más rápido al inicio, pero mezcla los contextos y
  haría muy caro separarlos después.

## Cuándo cambiaríamos esta decisión
Pasaríamos a extraer un contexto como servicio si ocurre alguna de estas señales:
- Un contexto necesita escalar muy distinto del otro (por ejemplo, el catálogo
  recibe lecturas masivas y pedidos pocas).
- Equipos distintos necesitan desplegar cada contexto con ritmos propios.
- SQLite se queda corto por concurrencia de escrituras y se migra a otra base,
  lo que abre la puerta a una base por contexto.
- Un contexto necesita otra tecnología o requisitos de disponibilidad propios.

Antes de extraer nada, hay que comprobar que los límites entre módulos se han
respetado: si los módulos ya se importan entre sí, primero se corrige eso.
