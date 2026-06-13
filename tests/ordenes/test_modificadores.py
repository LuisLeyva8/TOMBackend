import pytest


async def _crear_grupo_con_modificadores(client, admin_headers):
    resp = await client.post(
        "/api/productos/1/modificadores/grupos",
        json={"nombre": "Salsas", "seleccion_multiple": False},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    grupo_id = resp.json()["id"]

    r1 = await client.post(
        f"/api/modificadores/grupos/{grupo_id}/items",
        json={"nombre": "Salsa verde", "por_defecto": True},
        headers=admin_headers,
    )
    r2 = await client.post(
        f"/api/modificadores/grupos/{grupo_id}/items",
        json={"nombre": "Salsa roja"},
        headers=admin_headers,
    )
    r3 = await client.post(
        f"/api/modificadores/grupos/{grupo_id}/items",
        json={"nombre": "Extra queso", "precio_extra": 10},
        headers=admin_headers,
    )
    assert r1.status_code == r2.status_code == r3.status_code == 200
    return grupo_id, r1.json()["id"], r2.json()["id"], r3.json()["id"]


@pytest.mark.asyncio
async def test_admin_crud_modificadores(client, admin_headers):
    grupo_id, verde_id, roja_id, queso_id = await _crear_grupo_con_modificadores(client, admin_headers)

    resp = await client.get("/api/productos/1/modificadores", headers=admin_headers)
    assert resp.status_code == 200
    grupos = resp.json()["grupos"]
    assert len(grupos) == 1
    assert grupos[0]["nombre"] == "Salsas"
    assert grupos[0]["seleccion_multiple"] is False
    assert len(grupos[0]["modificadores"]) == 3

    # Actualizar y desactivar un modificador
    resp = await client.post(
        f"/api/modificadores/{roja_id}", json={"activo": 0}, headers=admin_headers
    )
    assert resp.status_code == 200

    # Eliminar modificador
    resp = await client.delete(f"/api/modificadores/{queso_id}", headers=admin_headers)
    assert resp.status_code == 200

    resp = await client.get("/api/productos/1/modificadores", headers=admin_headers)
    mods = resp.json()["grupos"][0]["modificadores"]
    assert len(mods) == 2


@pytest.mark.asyncio
async def test_mesero_no_puede_administrar_modificadores(client, mesero_headers):
    resp = await client.post(
        "/api/productos/1/modificadores/grupos",
        json={"nombre": "Salsas"},
        headers=mesero_headers,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_productos_mesero_incluyen_modificadores(client, admin_headers, mesero_headers):
    await _crear_grupo_con_modificadores(client, admin_headers)
    resp = await client.get("/api/mesero/productos", headers=mesero_headers)
    assert resp.status_code == 200
    taco = next(p for p in resp.json()["productos"] if p["id"] == 1)
    assert len(taco["grupos_modificadores"]) == 1
    nombres = [m["nombre"] for m in taco["grupos_modificadores"][0]["modificadores"]]
    assert "Salsa verde" in nombres


@pytest.mark.asyncio
async def test_orden_con_modificadores_y_notas(client, admin_headers, mesero_headers):
    _, verde_id, _, queso_id = await _crear_grupo_con_modificadores(client, admin_headers)

    # El grupo "Salsas" es de selección única: elegir dos opciones debe fallar.
    resp = await client.post(
        "/api/ordenes",
        json={
            "mesa": "1",
            "items": [
                {"producto_id": 1, "cantidad": 2, "modificadores": [verde_id, queso_id]},
            ],
        },
        headers=mesero_headers,
    )
    assert resp.status_code == 400

    resp = await client.post(
        "/api/ordenes",
        json={
            "mesa": "1",
            "items": [
                {
                    "producto_id": 1,
                    "cantidad": 2,
                    "modificadores": [queso_id],
                    "notas": "Bien dorados",
                },
                {"producto_id": 2, "cantidad": 1},
            ],
        },
        headers=mesero_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    # 2 x (25 + 10 extra queso) + 1 x 30 = 100
    assert data["total"] == 100.0

    detalle = await client.get(f"/api/ordenes/{data['orden_id']}", headers=mesero_headers)
    items = detalle.json()["orden"]["items"]
    taco = next(i for i in items if i["producto_id"] == 1)
    assert taco["notas"] == "Bien dorados"
    assert [m["nombre"] for m in taco["modificadores"]] == ["Extra queso"]
    assert taco["precio"] == 35.0


@pytest.mark.asyncio
async def test_comanda_cocina_muestra_modificadores_y_notas(client, admin_headers, mesero_headers, cocinero_headers):
    _, verde_id, _, _ = await _crear_grupo_con_modificadores(client, admin_headers)
    resp = await client.post(
        "/api/ordenes",
        json={
            "mesa": "1",
            "items": [
                {"producto_id": 1, "cantidad": 3, "modificadores": [verde_id], "notas": "Sin cebolla"},
            ],
        },
        headers=mesero_headers,
    )
    assert resp.status_code == 200

    resp = await client.get("/api/cocina", headers=cocinero_headers)
    assert resp.status_code == 200
    ordenes = resp.json()["ordenes_pendientes"]
    assert len(ordenes) == 1
    item = ordenes[0]["items"][0]
    assert item["notas"] == "Sin cebolla"
    assert [m["nombre"] for m in item["modificadores"]] == ["Salsa verde"]
