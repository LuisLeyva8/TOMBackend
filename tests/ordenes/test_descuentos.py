async def _crear_orden(client, headers, mesa: str = "1") -> int:
    resp = await client.post(
        "/api/ordenes",
        json={
            "mesa": mesa,
            "items": [{"producto_id": 1, "cantidad": 2}, {"producto_id": 2, "cantidad": 1}],
        },
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["orden_id"]  # subtotal: 2x25 + 30 = 80


async def test_descuento_porcentaje(client, mesero_headers, admin_headers, cajero_headers):
    orden_id = await _crear_orden(client, mesero_headers)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "porcentaje", "valor": 10, "motivo": "Cliente frecuente"},
        headers=admin_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["subtotal"] == 80.0
    assert data["descuento"] == 8.0
    assert data["total"] == 72.0

    detalle = await client.get(f"/api/ordenes/{orden_id}", headers=cajero_headers)
    orden = detalle.json()["orden"]
    assert orden["descuento_tipo"] == "porcentaje"
    assert orden["descuento_monto"] == 8.0
    assert orden["total"] == 72.0
    assert orden["subtotal"] == 80.0


async def test_descuento_monto_fijo_y_quitar(client, mesero_headers, admin_headers, cajero_headers):
    orden_id = await _crear_orden(client, mesero_headers)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "monto", "valor": 50},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 30.0

    resp = await client.post(
        f"/api/ordenes/{orden_id}/quitar-descuento", headers=admin_headers
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 80.0

    historial = await client.get(f"/api/ordenes/{orden_id}/descuentos", headers=cajero_headers)
    descuentos = historial.json()["descuentos"]
    assert len(descuentos) == 2
    estados = {d["estado"] for d in descuentos}
    assert estados == {"activo", "cancelado"}
    assert all(d["usuario"] == "admin" for d in descuentos)
    assert all(d["fecha"] for d in descuentos)


async def test_descuento_validaciones(client, mesero_headers, admin_headers, cajero_headers):
    orden_id = await _crear_orden(client, mesero_headers)

    # Mesero no puede aplicar descuentos
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "porcentaje", "valor": 10},
        headers=mesero_headers,
    )
    assert resp.status_code == 403

    # Cajero tampoco puede aplicar descuentos (solo admin)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "porcentaje", "valor": 10},
        headers=cajero_headers,
    )
    assert resp.status_code == 403

    # Negativo
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "monto", "valor": -5},
        headers=admin_headers,
    )
    assert resp.status_code == 400

    # Mayor al subtotal
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "monto", "valor": 1000},
        headers=admin_headers,
    )
    assert resp.status_code == 400

    # Porcentaje > 100
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "porcentaje", "valor": 120},
        headers=admin_headers,
    )
    assert resp.status_code == 400

    # Tipo inválido
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "otro", "valor": 10},
        headers=admin_headers,
    )
    assert resp.status_code == 400


async def test_cobro_respeta_descuento(client, mesero_headers, admin_headers, cajero_headers):
    orden_id = await _crear_orden(client, mesero_headers)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "porcentaje", "valor": 50},
        headers=admin_headers,
    )
    assert resp.status_code == 200

    # El pago debe cuadrar contra el total con descuento (40) + propina (10)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/capturar-pago",
        json={"pagos_detalle": [{"metodo": "Efectivo", "monto": 50.0}], "propina_monto": 10.0},
        headers=cajero_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["total"] == 50.0

    resp = await client.post(
        f"/api/ordenes/{orden_id}/cobrar", json={}, headers=cajero_headers
    )
    assert resp.status_code == 200

    detalle = await client.get(f"/api/ordenes/{orden_id}", headers=cajero_headers)
    assert detalle.json()["orden"]["estado"] == "completada"


async def test_precuenta_muestra_descuento(client, mesero_headers, admin_headers, cajero_headers):
    orden_id = await _crear_orden(client, mesero_headers)
    resp = await client.post(
        f"/api/ordenes/{orden_id}/aplicar-descuento",
        json={"tipo": "monto", "valor": 20},
        headers=admin_headers,
    )
    assert resp.status_code == 200

    resp = await client.post(f"/api/ordenes/{orden_id}/generar-precuenta", headers=cajero_headers)
    assert resp.status_code == 200
    orden = resp.json()["orden"]
    assert orden["subtotal"] == 80.0
    assert orden["descuento"] == 20.0
    assert orden["total"] == 60.0
