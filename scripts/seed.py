"""Seed inicial: categorias, usuarios por defecto y negocio base.

Uso:
    python scripts/seed.py           # solo categorias + usuarios
    python scripts/seed.py --demo    # + negocio base
"""
import asyncio
import sys
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

sys.path.insert(0, ".")

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.negocio import Negocio
from app.models.usuarios import Categoria, Usuario

CATEGORIAS = [
    {"id": 1, "nombre": "Administrador", "descripcion": "Acceso total al sistema"},
    {"id": 2, "nombre": "Mesero",        "descripcion": "Gestión de mesas y órdenes"},
    {"id": 3, "nombre": "Cocinero",      "descripcion": "Vista de cocina y actualización de órdenes"},
    {"id": 4, "nombre": "Cajero",        "descripcion": "Gestión de caja y pagos"},
]

USUARIOS = [
    {"usuario": "admin",     "nombre": "Administrador Principal", "email": "admin@TOM.com",     "categoria_id": 1},
    {"usuario": "mesero1",   "nombre": "Mesero Uno",              "email": "mesero1@TOM.com",   "categoria_id": 2},
    {"usuario": "cocinero1", "nombre": "Cocinero Uno",            "email": "cocinero1@TOM.com", "categoria_id": 3},
    {"usuario": "cajero1",   "nombre": "Cajero Uno",              "email": "cajero1@TOM.com",   "categoria_id": 4},
]

NEGOCIO = {
    "id": 1,
    "nombre": "Mi Restaurante",
    "slug": "mi-restaurante",
    "direccion": "Av. Principal #123",
    "telefono": "555-0123",
    "email": "contacto@mirestaurante.com",
    "horario": "9:00 AM - 10:00 PM",
    "tipo_asignacion_mesas": "dinamica",
    "redes_sociales": {
        "facebook": "https://facebook.com/mirestaurante",
        "instagram": "https://instagram.com/mirestaurante",
        "twitter": "",
        "whatsapp": "555-9876",
    },
}


async def seed(session: AsyncSession, include_demo: bool = False) -> None:
    now = datetime.now()

    # --- categorias ---
    for data in CATEGORIAS:
        existing = await session.scalar(select(Categoria).where(Categoria.id == data["id"]))
        if not existing:
            session.add(Categoria(**data, created_at=now, updated_at=now))
            print(f"  + categoria: {data['nombre']}")
        else:
            print(f"  = categoria ya existe: {data['nombre']}")

    await session.flush()

    # --- usuarios ---
    pwd = hash_password("password")
    for data in USUARIOS:
        existing = await session.scalar(select(Usuario).where(Usuario.usuario == data["usuario"]))
        if not existing:
            session.add(Usuario(
                **data,
                password=pwd,
                estado="activo",
                tema="sistema",
                pregunta_seguridad="¿Cuál es el nombre de tu mascota favorita?",
                fecha_registro=now,
                created_at=now,
                updated_at=now,
            ))
            print(f"  + usuario: {data['usuario']}")
        else:
            print(f"  = usuario ya existe: {data['usuario']}")

    # --- negocio base ---
    if include_demo:
        existing = await session.scalar(select(Negocio).where(Negocio.id == 1))
        if not existing:
            session.add(Negocio(**NEGOCIO, created_at=now, updated_at=now))
            print("  + negocio base")
        else:
            print("  = negocio ya existe")

    await session.commit()


async def main() -> None:
    include_demo = "--demo" in sys.argv
    settings = get_settings()

    engine = create_async_engine(settings.database_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    print("Seeding database...")
    async with async_session() as session:
        await seed(session, include_demo=include_demo)

    await engine.dispose()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
