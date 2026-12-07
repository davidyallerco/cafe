"""Contexto PEDIDOS: consulta de clientes y de sus pedidos (tablas clientes y pedidos)."""

from fastapi import APIRouter, HTTPException

from app.db import Conexion
from app.modelos import Cliente, Pedido

router = APIRouter(prefix="/clientes", tags=["clientes"])


@router.get("/{cliente_id}", response_model=Cliente)
def obtener_cliente(cliente_id: int, con: Conexion):
    fila = con.execute(
        "SELECT id, nombre, email FROM clientes WHERE id = ?", (cliente_id,)
    ).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return dict(fila)


@router.get("/{cliente_id}/pedidos", response_model=list[Pedido])
def listar_pedidos_cliente(cliente_id: int, con: Conexion):
    existe = con.execute(
        "SELECT 1 FROM clientes WHERE id = ?", (cliente_id,)
    ).fetchone()
    if existe is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    filas = con.execute(
        "SELECT id, cliente_id, estado, total FROM pedidos WHERE cliente_id = ? ORDER BY id",
        (cliente_id,),
    ).fetchall()
    return [dict(f) for f in filas]
