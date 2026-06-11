import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.security import create_jwt, hash_password
from app.infrastructure.database import get_db
from app.main import create_app
from app.models import Base, Categoria, Mesa, MetodoPago, Negocio, Producto, Usuario


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_engine():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session_factory(db_engine):
    return async_sessionmaker(db_engine, expire_on_commit=False, autoflush=False)


@pytest_asyncio.fixture
async def seed(db_session_factory):
    async with db_session_factory() as session:
        session.add_all([
            Categoria(id=1, nombre="Administrador"),
            Categoria(id=2, nombre="Mesero"),
            Categoria(id=3, nombre="Cocinero"),
            Categoria(id=4, nombre="Cajero"),
        ])
        await session.flush()
        session.add_all([
            Usuario(id=1, usuario="admin", password=hash_password("password"),
                    nombre="Admin", categoria_id=1),
            Usuario(id=2, usuario="mesero1", password=hash_password("password"),
                    nombre="Mesero", apellido="Uno", categoria_id=2),
            Usuario(id=3, usuario="cocinero1", password=hash_password("password"),
                    nombre="Cocinero", categoria_id=3),
            Usuario(id=4, usuario="cajero1", password=hash_password("password"),
                    nombre="Cajero", categoria_id=4),
        ])
        session.add_all([Mesa(id=n, numero=n, capacidad=4) for n in range(1, 6)])
        session.add_all([
            Producto(id=1, nombre="Taco Pastor", precio=Decimal("25.00"), categoria="tacos"),
            Producto(id=2, nombre="Coca-Cola", precio=Decimal("30.00"), categoria="bebidas"),
            Producto(id=3, nombre="Flan", precio=Decimal("45.00"), categoria="postres",
                     habilitado=0),
        ])
        session.add(Negocio(id=1, nombre="Mi Restaurante", slug="mi-restaurante",
                            tipo_asignacion_mesas="dinamica"))
        session.add_all([
            MetodoPago(id=1, nombre="Efectivo", icono="payments", activo=True, orden=1),
            MetodoPago(id=2, nombre="Tarjeta", icono="credit_card", activo=True, orden=2),
        ])
        await session.commit()


@pytest_asyncio.fixture
async def client(db_session_factory, seed) -> AsyncIterator[AsyncClient]:
    app = create_app()

    async def override_get_db():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def token_for(user_id: int, usuario: str, categoria_id: int) -> str:
    return create_jwt(user_id, usuario, categoria_id)


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(1, 'admin', 1)}"}


@pytest.fixture
def mesero_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(2, 'mesero1', 2)}"}


@pytest.fixture
def cocinero_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(3, 'cocinero1', 3)}"}


@pytest.fixture
def cajero_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {token_for(4, 'cajero1', 4)}"}
