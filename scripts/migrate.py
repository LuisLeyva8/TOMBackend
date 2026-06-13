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
    ("productos",       "imagen",      "LONGTEXT"),
    ("chef_suggestions","imagen",      "LONGTEXT"),
    ("usuarios",        "foto_perfil", "LONGTEXT"),
    ("usuarios",        "foto",        "LONGTEXT"),
]

# Columnas que pueden faltar en tablas existentes (ADD COLUMN si no existe).
_MISSING_COLUMNS = [
    ("negocio", "slug", "VARCHAR(255) NULL"),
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
    await engine.dispose()
    print("Tables created via create_all.")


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
    else:
        print("No migration files found, using create_all + stamp base...")
        asyncio.run(create_all())
        alembic("stamp", "base")


if __name__ == "__main__":
    main()
