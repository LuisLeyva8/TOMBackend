async def _crear_orden(client, headers, mesa: str, items: list[dict]) -> int:
    resp = await client.post("/api/ordenes", json={"mesa": mesa, "items": items}, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["orden_id"]


async def _items_de(client, headers, orden_id: int) -> list[dict]:
    resp = await client.get(f"/api/ordenes/{orden_id}", headers=headers)
    assert resp.status_code == 200
    return resp.json()["orden"]["items"]


async def test_mover_items_parcial_a_mesa_con_orden(client, mesero_headers):
    # Mesa 1: 3 tacos + 2 cocas. Mesa 2: 1 coca.
    origen_id = await _crear_orden(
        client, mesero_headers, "1",
        [{"producto_id": 1, "cantidad": 3}, {"producto_id": 2, "cantidad": 2}],
    )
    destino_id = await _crear_orden(client, mesero_headers, "2", [{"producto_id": 2, "cantidad": 1}])

    items_origen = await _items_de(client, mesero_headers, origen_id)
    taco = next(i for i in items_origen if i["producto_id"] == 1)

    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 2, "items": [{"item_id": taco["id"], "cantidad": 2}]},
        headers=mesero_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["orden_destino_id"] == destino_id
    assert data["orden_destino_creada"] is False
    # Origen: 1 taco (25) + 2 cocas (60) = 85; destino: 1 coca (30) + 2 tacos (50) = 80
    assert data["total_origen"] == 85.0
    assert data["total_destino"] == 80.0

    items_origen = await _items_de(client, mesero_headers, origen_id)
    taco_origen = next(i for i in items_origen if i["producto_id"] == 1)
    assert taco_origen["cantidad"] == 1

    items_destino = await _items_de(client, mesero_headers, destino_id)
    taco_destino = next(i for i in items_destino if i["producto_id"] == 1)
    assert taco_destino["cantidad"] == 2


async def test_mover_todos_los_items_cierra_orden_origen(client, mesero_headers):
    origen_id = await _crear_orden(client, mesero_headers, "1", [{"producto_id": 1, "cantidad": 1}])
    items = await _items_de(client, mesero_headers, origen_id)

    # Mesa 3 está libre: se crea una orden nueva en destino.
    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 3, "items": [{"item_id": items[0]["id"], "cantidad": 1}]},
        headers=mesero_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["orden_destino_creada"] is True
    assert data["orden_origen_cerrada"] is True

    detalle = await client.get(f"/api/ordenes/{origen_id}", headers=mesero_headers)
    assert detalle.json()["orden"]["estado"] == "cancelada"

    detalle = await client.get(f"/api/ordenes/{data['orden_destino_id']}", headers=mesero_headers)
    assert detalle.json()["orden"]["total"] == 25.0


async def test_mover_items_validaciones(client, mesero_headers, cocinero_headers):
    origen_id = await _crear_orden(client, mesero_headers, "1", [{"producto_id": 1, "cantidad": 2}])
    items = await _items_de(client, mesero_headers, origen_id)

    # Rol no autorizado
    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 2, "items": [{"item_id": items[0]["id"], "cantidad": 1}]},
        headers=cocinero_headers,
    )
    assert resp.status_code == 403

    # Cantidad mayor a la disponible
    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 2, "items": [{"item_id": items[0]["id"], "cantidad": 5}]},
        headers=mesero_headers,
    )
    assert resp.status_code == 400

    # Mesa destino igual a la mesa origen
    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 1, "items": [{"item_id": items[0]["id"], "cantidad": 1}]},
        headers=mesero_headers,
    )
    assert resp.status_code == 400


async def test_no_mover_items_de_orden_cobrada(client, mesero_headers, admin_headers):
    origen_id = await _crear_orden(client, mesero_headers, "1", [{"producto_id": 1, "cantidad": 1}])
    resp = await client.post(f"/api/ordenes/{origen_id}/completar", headers=admin_headers)
    assert resp.status_code == 200

    items = await _items_de(client, mesero_headers, origen_id)
    resp = await client.post(
        f"/api/ordenes/{origen_id}/mover-items",
        json={"mesa_destino_id": 2, "items": [{"item_id": items[0]["id"], "cantidad": 1}]},
        headers=mesero_headers,
    )
    assert resp.status_code == 400
