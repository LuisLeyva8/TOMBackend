"""
Ejecuta migraciones de forma segura:
- Si hay archivos en alembic/versions/: corre alembic upgrade head
- Si no hay archivos o la revisión es obsoleta: create_all + stamp base
"""
import asyncio
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import get_settings
from app.models import Base


def has_version_files() -> bool:
    return any(Path("alembic/versions").glob("*.py"))


def alembic(*args: str) -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args], capture_output=True, text=True
    )
    output = (result.stdout + result.stderr).strip()
    if output:
        print(output)
    return result.returncode, output


# Columnas que deben ser LONGTEXT en MySQL (base64 images).
_LONGTEXT_COLUMNS = [
    ("negocio",         "logo",        "LONGTEXT"),
    ("productos",       "imagen",      "LONGTEXT"),
    ("promociones",     "imagen",      "LONGTEXT"),
    ("promociones",     "imagen_ai",   "LONGTEXT"),
    ("chef_suggestions","imagen",      "LONGTEXT"),
    ("usuarios",        "foto_perfil", "LONGTEXT"),
    ("usuarios",        "foto",        "LONGTEXT"),
]

# Columnas que pueden faltar en tablas existentes (ADD COLUMN si no existe).
_MISSING_COLUMNS = [
    ("negocio", "slug", "VARCHAR(255) NULL"),
    ("negocio", "razon_social", "VARCHAR(255) NULL"),
    ("negocio", "rfc", "VARCHAR(13) NULL"),
    ("negocio", "tipo_asignacion_mesas", "VARCHAR(20) NOT NULL DEFAULT 'estatica'"),
    ("productos", "show_in_menu", "TINYINT(1) NOT NULL DEFAULT 0"),
    ("ordenes", "mesa_id", "BIGINT NULL"),
    ("ordenes", "personas", "INT NOT NULL DEFAULT 1"),
    ("ordenes", "subtotal", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("ordenes", "descuento_tipo", "VARCHAR(20) NULL"),
    ("ordenes", "descuento_valor", "DECIMAL(10,2) NULL"),
    ("ordenes", "descuento_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("ordenes", "propina_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("ordenes", "propina_porcentaje", "VARCHAR(20) NULL"),
    ("ordenes", "pagos_detalle", "JSON NULL"),
    ("ordenes", "metodo_pago", "VARCHAR(50) NULL"),
    ("ordenes", "ticket_generado", "TINYINT(1) NOT NULL DEFAULT 0"),
    ("ordenes", "fecha_completado", "DATETIME NULL"),
    ("orden_items", "precio_unitario", "DECIMAL(10,2) NULL"),
    ("orden_items", "nombre_libre", "VARCHAR(200) NULL"),
    ("orden_items", "precio_libre", "DECIMAL(10,2) NULL"),
    ("orden_items", "promo_id", "BIGINT NULL"),
    ("orden_items", "motivo_rechazo", "VARCHAR(255) NULL"),
    ("historial_ordenes", "descuento", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("grupos_modificadores", "promocion_id", "BIGINT NULL"),
    ("orden_items", "fecha_preparado", "DATETIME NULL"),
    ("orden_items", "fecha_entregado", "DATETIME NULL"),
    # Auditoría 2026-06-14: campos de conciliación financiera en cortes_cajero
    ("cortes_cajero", "totales_pago", "JSON NULL"),
    ("cortes_cajero", "ventas_brutas", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("cortes_cajero", "total_descuentos", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("cortes_cajero", "total_propinas", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    ("cortes_cajero", "monto_inicial_sesion", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
    # 2026-06-15: descuentos por item (solo admin puede aplicar)
    ("orden_items", "descuento_tipo", "VARCHAR(20) NULL"),
    ("orden_items", "descuento_valor", "DECIMAL(10,2) NULL"),
    ("orden_items", "descuento_monto", "DECIMAL(10,2) NOT NULL DEFAULT 0.00"),
]

# Columnas que deben aceptar NULL en tablas existentes (MODIFY si son NOT NULL).
_NULLABLE_COLUMNS = [
    ("grupos_modificadores", "producto_id", "BIGINT NULL"),
]


async def create_all() -> None:
    engine = create_async_engine(get_settings().database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _fix_longtext_columns(conn)
        await _add_missing_columns(conn)
        await _fix_nullable_columns(conn)
        await _seed_floor_plan(conn)
    await engine.dispose()
    print("Tables created via create_all.")


async def _seed_floor_plan(conn) -> None:
    """Create default zone and auto-place existing mesas if floor_plan is empty."""
    from sqlalchemy import text as sa_text

    # Check if any zone exists
    row = await conn.execute(sa_text("SELECT COUNT(*) FROM restaurant_zones"))
    zone_count = row.scalar()
    if zone_count > 0:
        # Already seeded; still ensure every unplaced mesa gets a floor_plan_object
        await _place_unplaced_mesas(conn)
        return

    # Create default zone
    await conn.execute(sa_text(
        "INSERT INTO restaurant_zones (nombre, orden, activa) VALUES ('Planta Baja', 0, 1)"
    ))
    row = await conn.execute(sa_text("SELECT LAST_INSERT_ID()"))
    zone_id = row.scalar()

    await _place_unplaced_mesas(conn, default_zone_id=zone_id)


async def _place_unplaced_mesas(conn, default_zone_id: int | None = None) -> None:
    """Create floor_plan_objects for mesas that are not yet on the plan."""
    from sqlalchemy import text as sa_text

    # Get first zone if not provided
    if default_zone_id is None:
        row = await conn.execute(sa_text(
            "SELECT id FROM restaurant_zones ORDER BY orden, id LIMIT 1"
        ))
        r = row.fetchone()
        if not r:
            return
        default_zone_id = r[0]

    # Get mesas without a floor_plan_object
    rows = await conn.execute(sa_text(
        "SELECT m.id, m.numero FROM mesas m "
        "LEFT JOIN floor_plan_objects fp ON fp.mesa_id = m.id "
        "WHERE fp.id IS NULL ORDER BY m.numero"
    ))
    mesas = rows.fetchall()

    # Auto-grid: 160px columns, 160px rows, starting offset 80
    cols_per_row = 8
    grid_x, grid_y = 80.0, 80.0
    spacing = 160.0

    for idx, (mesa_id, _) in enumerate(mesas):
        col = idx % cols_per_row
        row_num = idx // cols_per_row
        px = grid_x + col * spacing
        py = grid_y + row_num * spacing
        await conn.execute(sa_text(
            "INSERT INTO floor_plan_objects "
            "(zone_id, object_type, shape, pos_x, pos_y, width, height, rotation, z_index, mesa_id) "
            "VALUES (:z, 'table', 'circle', :px, :py, 80, 80, 0, 1, :mid)"
        ), {"z": default_zone_id, "px": px, "py": py, "mid": mesa_id})

    if mesas:
        print(f"  Seeded {len(mesas)} mesa(s) onto floor plan zone {default_zone_id}")


async def fix_existing_columns() -> None:
    engine = create_async_engine(get_settings().database_url, echo=False)
    async with engine.begin() as conn:
        await _fix_longtext_columns(conn)
        await _add_missing_columns(conn)
        await _fix_nullable_columns(conn)
    await engine.dispose()


async def _add_missing_columns(conn) -> None:
    from sqlalchemy import text as sa_text
    for table, column, definition in _MISSING_COLUMNS:
        row = await conn.execute(sa_text(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = :t AND COLUMN_NAME = :c"
        ), {"t": table, "c": column})
        exists = row.scalar()
        if not exists:
            await conn.execute(sa_text(
                f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}"
            ))
            print(f"  ADD COLUMN {table}.{column}")


async def _fix_nullable_columns(conn) -> None:
    from sqlalchemy import text as sa_text
    for table, column, definition in _NULLABLE_COLUMNS:
        row = await conn.execute(sa_text(
            "SELECT IS_NULLABLE FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = :t AND COLUMN_NAME = :c"
        ), {"t": table, "c": column})
        result = row.fetchone()
        if result and result[0].upper() == "NO":
            await conn.execute(sa_text(
                f"ALTER TABLE `{table}` MODIFY COLUMN `{column}` {definition}"
            ))
            print(f"  MODIFY {table}.{column} -> NULLABLE")


async def _fix_longtext_columns(conn) -> None:
    from sqlalchemy import text as sa_text
    for table, column, col_type in _LONGTEXT_COLUMNS:
        # Check current type; only ALTER if not already LONGTEXT.
        row = await conn.execute(sa_text(
            "SELECT DATA_TYPE FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME = :t AND COLUMN_NAME = :c"
        ), {"t": table, "c": column})
        result = row.fetchone()
        if result and result[0].upper() != col_type:
            await conn.execute(sa_text(
                f"ALTER TABLE `{table}` MODIFY COLUMN `{column}` {col_type} NULL"
            ))
            print(f"  ALTER {table}.{column} -> {col_type}")


def main() -> None:
    if has_version_files():
        rc, out = alembic("upgrade", "head")
        if rc != 0:
            if "Can't locate revision" in out:
                print("Stale alembic revision detected, resetting...")
                alembic("stamp", "base")
                alembic("upgrade", "head")
            else:
                print(f"Migration failed with exit code {rc}")
                sys.exit(rc)
        asyncio.run(fix_existing_columns())
        asyncio.run(_run_floor_plan_seed())
    else:
        print("No migration files found, using create_all + stamp base...")
        asyncio.run(create_all())
        alembic("stamp", "base")


async def _run_floor_plan_seed() -> None:
    engine = create_async_engine(get_settings().database_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _seed_floor_plan(conn)
    await engine.dispose()


if __name__ == "__main__":
    main()
