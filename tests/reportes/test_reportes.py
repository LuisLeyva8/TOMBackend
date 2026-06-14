"""Tests for the reportes module."""

import pytest
from httpx import AsyncClient

from app.core.security import create_jwt


def _admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {create_jwt(1, 'admin', 1)}"}


ADMIN_HEADERS = _admin_headers()
DESDE = "2024-01-01"
HASTA = "2099-12-31"


@pytest.mark.asyncio
async def test_reportes_ventas_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "ventas", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "ventas_por_dia" in data
    assert "total_ventas" in data
    assert "total_ordenes" in data
    assert "fecha_desde" in data
    assert "fecha_hasta" in data
    assert "por_hora" in data
    assert "por_metodo_pago" in data


@pytest.mark.asyncio
async def test_reportes_productos_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "productos", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "productos_top" in data
    assert isinstance(data["productos_top"], list)


@pytest.mark.asyncio
async def test_reportes_meseros_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "meseros", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "ventas_por_mesero" in data


@pytest.mark.asyncio
async def test_reportes_mesas_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "mesas", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "mesas_utilizacion" in data


@pytest.mark.asyncio
async def test_reportes_mermas_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "mermas", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "mermas_data" in data
    assert "total_perdido_mermas" in data


@pytest.mark.asyncio
async def test_reportes_cogs_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "cogs", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "cogs" in data
    cogs = data["cogs"]
    assert "inventario_inicial" in cogs
    assert "compras" in cogs
    assert "inventario_final" in cogs
    assert "costo_ventas" in cogs


@pytest.mark.asyncio
async def test_reportes_stock_critico_incluye_diferencia(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "stock_critico", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "stock_critico" in data
    for item in data["stock_critico"]:
        assert "diferencia" in item
        assert item["diferencia"] == round(item["cantidad"] - item["stock_minimo"], 2)


@pytest.mark.asyncio
async def test_reportes_cancelaciones_retorna_success(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "cancelaciones", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "cancelaciones" in data
    assert "cortesias" in data


@pytest.mark.asyncio
async def test_reportes_arqueo_caja_campos_correctos(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "arqueo_caja", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "arqueos_caja" in data
    for ar in data["arqueos_caja"]:
        assert "venta_esperada" in ar
        assert "venta_real" in ar
        assert "diferencia" in ar


@pytest.mark.asyncio
async def test_reportes_matriz_bc_campos_correctos(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "matriz_bc", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "matriz_bc" in data
    valid_cats = {"Estrella", "Caballo", "Puzzle", "Perro"}
    for item in data["matriz_bc"]:
        assert "categoria_bc" in item, "campo categoria_bc requerido"
        assert "rentabilidad_total" in item, "campo rentabilidad_total requerido"
        assert "cantidad" in item, "campo cantidad requerido"
        assert item["categoria_bc"] in valid_cats, f"categoria_bc invalida: {item['categoria_bc']}"


@pytest.mark.asyncio
async def test_reportes_ticket_promedio_estructura(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "ticket_promedio", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "ticket_promedio_data" in data
    tp = data["ticket_promedio_data"]
    assert "venta_total" in tp
    assert "total_ordenes" in tp
    assert "ticket_promedio" in tp


@pytest.mark.asyncio
async def test_reportes_mapa_calor_incluye_ordenes(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "mapa_calor", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "mapa_calor" in data
    assert len(data["mapa_calor"]) == 24, "debe haber 24 entradas (una por hora)"
    for h in data["mapa_calor"]:
        assert "hora" in h
        assert "ordenes" in h
        assert "ventas" in h


@pytest.mark.asyncio
async def test_reportes_consumo_interno_estructura(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "consumo_interno", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert "consumo_interno" in data
    ci = data["consumo_interno"]
    assert "detalle" in ci
    assert "total_consumo" in ci
    for item in ci["detalle"]:
        assert "orden_id" in item
        assert "asignado_a" in item
        assert "notas" in item
        assert "total" in item


@pytest.mark.asyncio
async def test_reportes_todos_incluye_fecha_desde_hasta(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "todos", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is True
    assert data.get("fecha_desde") == DESDE, "_todos() debe propagar las fechas"
    assert data.get("fecha_hasta") == HASTA, "_todos() debe propagar las fechas"
    # All sub-reports must also have correct dates
    reportes = data.get("reportes", {})
    for tipo, sub in reportes.items():
        assert sub.get("fecha_desde") == DESDE, f"{tipo}: fecha_desde incorrecta"
        assert sub.get("fecha_hasta") == HASTA, f"{tipo}: fecha_hasta incorrecta"


@pytest.mark.asyncio
async def test_reportes_acepta_params_desde_hasta(client: AsyncClient):
    """Frontend envía desde/hasta; backend debe aceptarlos (no inicio/fin)."""
    r = await client.get(
        "/api/reportes",
        params={"tipo": "ventas", "desde": "2024-01-01", "hasta": "2024-01-31"},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    assert r.json()["success"] is True


@pytest.mark.asyncio
async def test_reportes_tipo_desconocido(client: AsyncClient):
    r = await client.get(
        "/api/reportes",
        params={"tipo": "inexistente", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    data = r.json()
    assert data["success"] is False


@pytest.mark.asyncio
async def test_reportes_pdf_endpoint_existe(client: AsyncClient):
    r = await client.get(
        "/api/reportes/pdf",
        params={"tipo": "ventas", "desde": DESDE, "hasta": HASTA},
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    assert "Ventas" in r.text
