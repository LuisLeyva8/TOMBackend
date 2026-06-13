from sqlalchemy import select

from app.models import Mesa


async def _estado_mesas(db_session_factory) -> dict[int, Mesa]:
    """Estado real de las mesas leído de la base (el listado HTTP usa una
    colación específica de MySQL que SQLite no soporta)."""
    async with db_session_factory() as session:
        mesas = (await session.execute(select(Mesa))).scalars().all()
        return {m.numero: m for m in mesas}


async def _abrir_mesa(client, headers, mesa_ids: list[int], personas: int = 2) -> int:
    resp = await client.post(
        "/api/mesero/abrir-mesa", json={"mesa_ids": mesa_ids, "personas": personas}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["orden_id"]


async def _agregar_items(client, headers, orden_id: int, items: list[dict]) -> None:
    resp = await client.post(
        f"/api/ordenes/{orden_id}/agregar-items", json={"items": items}, headers=headers
    )
    assert resp.status_code == 200, resp.text


async def test_cambio_simple_con_auditoria(client, db_session_factory, mesero_headers, cocinero_headers):
    orden_id = await _abrir_mesa(client, mesero_headers, [1])
    await _agregar_items(client, mesero_headers, orden_id, [{"producto_id": 1, "cantidad": 2}])

    # Rol cocina no puede cambiar mesas
    resp = await client.post(
        "/api/mesero/cambiar-mesa",
        json={"mesa_actual_id": 1, "nueva_mesa_id": 4},
        headers=cocinero_headers,
    )
    assert resp.status_code == 403

    resp = await client.post(
        "/api/mesero/cambiar-mesa",
        json={"mesa_actual_id": 1, "nueva_mesa_id": 4},
        headers=mesero_headers,
    )
    assert resp.status_code == 200, resp.text

    detalle = await client.get(f"/api/ordenes/{orden_id}", headers=mesero_headers)
    assert detalle.json()["orden"]["mesa"] == "4"

    mesas = await _estado_mesas(db_session_factory)
    assert mesas[1].estado == "libre"
    assert mesas[4].estado == "ocupada"


async def test_cambio_a_mesa_ocupada_falla(client, mesero_headers):
    await _abrir_mesa(client, mesero_headers, [1])
    await _abrir_mesa(client, mesero_headers, [2])

    resp = await client.post(
        "/api/mesero/cambiar-mesa",
        json={"mesa_actual_id": 1, "nueva_mesa_id": 2},
        headers=mesero_headers,
    )
    assert resp.status_code == 400


async def test_fusionar_agrupaciones(client, db_session_factory, mesero_headers):
    orden_a = await _abrir_mesa(client, mesero_headers, [1, 2])
    await _agregar_items(client, mesero_headers, orden_a, [{"producto_id": 1, "cantidad": 1}])
    orden_b = await _abrir_mesa(client, mesero_headers, [3])
    await _agregar_items(client, mesero_headers, orden_b, [{"producto_id": 2, "cantidad": 2}])

    resp = await client.post(
        "/api/mesero/mesas/fusionar",
        json={"mesa_origen_id": 1, "mesa_destino_id": 3},
        headers=mesero_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["orden_destino_id"] == orden_b

    # La orden destino conserva todos los items (1 taco + 2 cocas = 85)
    detalle = await client.get(f"/api/ordenes/{orden_b}", headers=mesero_headers)
    orden = detalle.json()["orden"]
    assert orden["total"] == 85.0
    assert len(orden["items"]) == 2

    # La orden origen queda cancelada y sin monto
    detalle = await client.get(f"/api/ordenes/{orden_a}", headers=mesero_headers)
    assert detalle.json()["orden"]["estado"] == "cancelada"

    # Las mesas 1 y 2 ahora cuelgan de la mesa 3
    mesas = await _estado_mesas(db_session_factory)
    assert mesas[1].mesa_padre_id == mesas[3].id
    assert mesas[2].mesa_padre_id == mesas[3].id


async def test_separar_mesa_de_agrupacion(client, db_session_factory, mesero_headers):
    await _abrir_mesa(client, mesero_headers, [4, 5])

    resp = await client.post(
        "/api/mesero/mesas/separar", json={"mesa_id": 5}, headers=mesero_headers
    )
    assert resp.status_code == 200, resp.text

    mesas = await _estado_mesas(db_session_factory)
    assert mesas[5].estado == "libre"
    assert mesas[5].mesa_padre_id is None
    assert mesas[4].estado == "ocupada"


async def test_separar_mesa_sin_grupo_falla(client, mesero_headers):
    resp = await client.post(
        "/api/mesero/mesas/separar", json={"mesa_id": 1}, headers=mesero_headers
    )
    assert resp.status_code == 400
