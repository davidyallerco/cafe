"""Pruebas de la API. Usan una base temporal para no tocar data/cafe.db."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.crear_db import crear


@pytest.fixture()
def cliente(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setenv("CAFE_DB", str(db))
    crear(db)
    return TestClient(app)


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_listar_productos(cliente):
    r = cliente.get("/productos")
    assert r.status_code == 200
    assert len(r.json()) == 8


def test_filtrar_por_categoria(cliente):
    r = cliente.get("/productos", params={"categoria": "Pastelería"})
    assert {p["nombre"] for p in r.json()} == {"Croissant", "Torta de chocolate"}


def test_producto_inexistente(cliente):
    assert cliente.get("/productos/999").status_code == 404


def test_disponibilidad_con_stock_justo(cliente):
    # La torta (id 8) tiene 20 unidades: pedir 20 sí está disponible
    r = cliente.get("/productos/8/disponible", params={"cantidad": 20})
    assert r.status_code == 200
    assert r.json() == {"disponible": True, "stock": 20}


def test_disponibilidad_insuficiente(cliente):
    r = cliente.get("/productos/8/disponible", params={"cantidad": 21})
    assert r.status_code == 200
    assert r.json() == {"disponible": False, "stock": 20}


def test_disponibilidad_producto_inexistente(cliente):
    r = cliente.get("/productos/999/disponible", params={"cantidad": 1})
    assert r.status_code == 404


def test_disponibilidad_cantidad_no_positiva(cliente):
    r = cliente.get("/productos/8/disponible", params={"cantidad": 0})
    assert r.status_code == 422


def test_obtener_cliente(cliente):
    r = cliente.get("/clientes/1")
    assert r.status_code == 200
    datos = r.json()
    assert set(datos) == {"id", "nombre", "email"}
    assert datos["id"] == 1


def test_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999").status_code == 404


def test_crear_pedido_calcula_total(cliente):
    r = cliente.post(
        "/pedidos",
        json={
            "cliente_id": 1,
            "items": [
                {"producto_id": 1, "cantidad": 2},
                {"producto_id": 7, "cantidad": 1},
            ],
        },
    )
    assert r.status_code == 201
    assert r.json()["total"] == 20.5  # 2 x 7.0 + 1 x 6.5


def test_stock_insuficiente(cliente):
    # La torta (id 8) tiene 20 unidades en stock: 2 líneas de 15 superan el stock
    r = cliente.post(
        "/pedidos",
        json={"cliente_id": 1, "items": [{"producto_id": 8, "cantidad": 15}]},
    )
    assert r.status_code == 201
    r = cliente.post(
        "/pedidos",
        json={"cliente_id": 1, "items": [{"producto_id": 8, "cantidad": 15}]},
    )
    assert r.status_code == 409


def test_cantidad_maxima(cliente):
    r = cliente.post(
        "/pedidos",
        json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 21}]},
    )
    assert r.status_code == 422


def _nuevo_pedido(cliente):
    r = cliente.post(
        "/pedidos",
        json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 1}]},
    )
    assert r.status_code == 201
    return r.json()["id"]


def _cambiar_estado(cliente, pedido_id, estado):
    return cliente.patch(f"/pedidos/{pedido_id}/estado", json={"estado": estado})


def _llevar_a(cliente, estado):
    """Crea un pedido pendiente y lo mueve al estado indicado por transiciones válidas."""
    pedido_id = _nuevo_pedido(cliente)
    camino = {
        "pendiente": [],
        "pagado": ["pagado"],
        "entregado": ["pagado", "entregado"],
        "anulado": ["anulado"],
    }[estado]
    for paso in camino:
        assert _cambiar_estado(cliente, pedido_id, paso).status_code == 200
    return pedido_id


@pytest.mark.parametrize(
    "desde, hacia",
    [
        ("pendiente", "pagado"),
        ("pagado", "entregado"),
        ("pendiente", "anulado"),
        ("pagado", "anulado"),
    ],
)
def test_transicion_permitida(cliente, desde, hacia):
    pedido_id = _llevar_a(cliente, desde)
    r = _cambiar_estado(cliente, pedido_id, hacia)
    assert r.status_code == 200
    assert r.json()["estado"] == hacia
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == hacia


@pytest.mark.parametrize(
    "desde, hacia",
    [
        ("pendiente", "entregado"),
        ("pendiente", "pendiente"),
        ("pagado", "pendiente"),
        ("pagado", "pagado"),
        ("entregado", "pagado"),
        ("entregado", "anulado"),
        ("entregado", "entregado"),
        ("anulado", "pagado"),
        ("anulado", "pendiente"),
        ("anulado", "entregado"),
    ],
)
def test_transicion_no_permitida_devuelve_409(cliente, desde, hacia):
    pedido_id = _llevar_a(cliente, desde)
    r = _cambiar_estado(cliente, pedido_id, hacia)
    assert r.status_code == 409
    assert cliente.get(f"/pedidos/{pedido_id}").json()["estado"] == desde


def test_estado_desconocido_devuelve_422(cliente):
    pedido_id = _nuevo_pedido(cliente)
    assert _cambiar_estado(cliente, pedido_id, "cocinando").status_code == 422


def test_cambiar_estado_pedido_inexistente(cliente):
    assert _cambiar_estado(cliente, 999, "pagado").status_code == 404


def test_pedidos_de_cliente(cliente):
    pedido_id = _nuevo_pedido(cliente)  # cliente 1
    r = cliente.get("/clientes/1/pedidos")
    assert r.status_code == 200
    pedidos = r.json()
    assert pedido_id in {p["id"] for p in pedidos}
    assert all(p["cliente_id"] == 1 for p in pedidos)


def test_pedidos_de_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999/pedidos").status_code == 404
