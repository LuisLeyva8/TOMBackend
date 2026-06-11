"""Seed de datos ficticios para pruebas.

Replica DatosDemoSeeder + ReportesSeeder + NegocioSeeder + ChefSuggestionSeeder de Laravel.

Uso:
    python scripts/demo.py           # inserta si no hay datos
    python scripts/demo.py --force   # borra y re-inserta todo
"""
import asyncio
import random
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

sys.path.insert(0, ".")

from app.core.config import get_settings
from app.models.caja import AperturaCaja, CorteCaja
from app.models.inventario import Inventario, Merma, MovimientoInventario
from app.models.mesas import Mesa
from app.models.negocio import Negocio
from app.models.ordenes import CancelacionItem, DetalleOrden, HistorialOrden, Orden, OrdenItem
from app.models.productos import ChefSuggestion, Producto, RecetaItem

random.seed(42)

# ---------------------------------------------------------------------------
# Datos estáticos
# ---------------------------------------------------------------------------

MESAS = [
    {"numero": 1, "capacidad": 2},
    {"numero": 2, "capacidad": 4},
    {"numero": 3, "capacidad": 4},
    {"numero": 4, "capacidad": 6},
    {"numero": 5, "capacidad": 6},
    {"numero": 6, "capacidad": 8},
    {"numero": 7, "capacidad": 2},
    {"numero": 8, "capacidad": 4},
    {"numero": 9, "capacidad": 4},
    {"numero": 10, "capacidad": 8},
]

PRODUCTOS = [
    {"nombre": "Taco de Suadero",          "precio": "25.00", "categoria": "comida"},
    {"nombre": "Taco al Pastor",            "precio": "25.00", "categoria": "comida"},
    {"nombre": "Taco Campechano",           "precio": "28.00", "categoria": "comida"},
    {"nombre": "Taco de Bisteck",           "precio": "30.00", "categoria": "comida"},
    {"nombre": "Taco de Pollo",             "precio": "28.00", "categoria": "comida"},
    {"nombre": "Quesadilla de Queso",       "precio": "35.00", "categoria": "comida"},
    {"nombre": "Quesadilla de Champiñones", "precio": "40.00", "categoria": "comida"},
    {"nombre": "Coca-Cola 355ml",           "precio": "25.00", "categoria": "bebida"},
    {"nombre": "Agua Mineral 355ml",        "precio": "20.00", "categoria": "bebida"},
    {"nombre": "Horchata",                  "precio": "30.00", "categoria": "bebida"},
    {"nombre": "Jamaica",                   "precio": "30.00", "categoria": "bebida"},
    {"nombre": "Jugo de Naranja",           "precio": "35.00", "categoria": "bebida"},
    {"nombre": "Cerveza Corona",            "precio": "45.00", "categoria": "bebida"},
    {"nombre": "Cerveza Modelo",            "precio": "45.00", "categoria": "bebida"},
    {"nombre": "Flan",                      "precio": "35.00", "categoria": "postre"},
    {"nombre": "Churros (3 pzas)",          "precio": "30.00", "categoria": "postre"},
]

INVENTARIO = [
    {"nombre": "Carne de res para tacos", "cantidad": "15.00", "unidad_medida": "kg",     "precio_unitario": "130.00", "categoria": "carnes",    "stock_minimo": "3.00",  "proveedor": "Carnicería El Rancho"},
    {"nombre": "Bistec de res",           "cantidad": "10.00", "unidad_medida": "kg",     "precio_unitario": "160.00", "categoria": "carnes",    "stock_minimo": "2.00",  "proveedor": "Carnicería El Rancho"},
    {"nombre": "Pollo entero",            "cantidad":  "8.00", "unidad_medida": "kg",     "precio_unitario":  "95.00", "categoria": "carnes",    "stock_minimo": "2.00",  "proveedor": "Avícola San José"},
    {"nombre": "Aguacate",                "cantidad": "20.00", "unidad_medida": "kg",     "precio_unitario":  "45.00", "categoria": "verduras",  "stock_minimo": "5.00",  "proveedor": "Distribuidora Verde"},
    {"nombre": "Tomate",                  "cantidad": "15.00", "unidad_medida": "kg",     "precio_unitario":  "22.00", "categoria": "verduras",  "stock_minimo": "3.00",  "proveedor": "Distribuidora Verde"},
    {"nombre": "Cebolla",                 "cantidad": "12.00", "unidad_medida": "kg",     "precio_unitario":  "18.00", "categoria": "verduras",  "stock_minimo": "3.00",  "proveedor": "Distribuidora Verde"},
    {"nombre": "Tortillas de maíz",       "cantidad":"200.00", "unidad_medida": "pieza",  "precio_unitario":   "0.60", "categoria": "granos",    "stock_minimo":"50.00",  "proveedor": "Tortillería La Paloma"},
    {"nombre": "Queso Oaxaca",            "cantidad":  "5.00", "unidad_medida": "kg",     "precio_unitario": "120.00", "categoria": "lacteos",   "stock_minimo": "1.00",  "proveedor": "Lácteos del Sur"},
    {"nombre": "Frijoles",                "cantidad": "15.00", "unidad_medida": "kg",     "precio_unitario":  "32.00", "categoria": "granos",    "stock_minimo": "3.00",  "proveedor": "Granos y Semillas SA"},
    {"nombre": "Arroz",                   "cantidad": "20.00", "unidad_medida": "kg",     "precio_unitario":  "28.00", "categoria": "granos",    "stock_minimo": "5.00",  "proveedor": "Granos y Semillas SA"},
    {"nombre": "Salsa verde",             "cantidad":  "8.00", "unidad_medida": "litro",  "precio_unitario":  "45.00", "categoria": "salsas",    "stock_minimo": "2.00",  "proveedor": "Salsas Artesanales"},
    {"nombre": "Salsa roja",              "cantidad":  "8.00", "unidad_medida": "litro",  "precio_unitario":  "45.00", "categoria": "salsas",    "stock_minimo": "2.00",  "proveedor": "Salsas Artesanales"},
    {"nombre": "Cerveza Corona",          "cantidad": "48.00", "unidad_medida": "botella","precio_unitario":  "18.00", "categoria": "bebidas",   "stock_minimo":"12.00",  "proveedor": "Distribuidora de Bebidas"},
    {"nombre": "Refresco de Cola",        "cantidad": "36.00", "unidad_medida": "lata",   "precio_unitario":  "12.00", "categoria": "bebidas",   "stock_minimo":"12.00",  "proveedor": "Distribuidora de Bebidas"},
    {"nombre": "Servilletas",             "cantidad": "50.00", "unidad_medida": "paquete","precio_unitario":  "15.00", "categoria": "desechables","stock_minimo":"10.00", "proveedor": "Desechables Express"},
]

# producto_idx -> [(inventario_idx, cantidad)]
RECETAS = {
    0:  [(0, "0.12"), (6, "2"), (10, "0.05"), (5, "0.03")],  # Taco Suadero
    1:  [(0, "0.10"), (6, "2"), (11, "0.05")],                # Taco Pastor
    2:  [(0, "0.10"), (6, "2")],                              # Taco Campechano
    3:  [(1, "0.12"), (6, "2"), (11, "0.05")],                # Taco Bisteck
    4:  [(2, "0.12"), (6, "2"), (3, "0.05")],                 # Taco Pollo
    5:  [(7, "0.10"), (6, "2")],                              # Quesadilla Queso
    6:  [(7, "0.08"), (6, "2")],                              # Quesadilla Champiñones
    7:  [(13, "1")],                                          # Coca-Cola
    9:  [(9, "0.05")],                                        # Horchata
    12: [(12, "1")],                                          # Cerveza Corona
    13: [(12, "1")],                                          # Cerveza Modelo
    14: [(9, "0.01")],                                        # Flan
}

CHEF_SUGGESTIONS = [
    {
        "nombre": "Especial IA: Bistec Encebollado 'El Patrón' con Arroz y Frijoles",
        "descripcion": "Tiernas láminas de bistec de res salteadas con cebolla y tomate, servidas con arroz rojo y frijoles refritos.",
        "precio": "155.00",
        "categoria": "comida",
        "status": "pending",
    },
    {
        "nombre": "Sugerencia del Chef: Pasta Penne al Chipotle con Pollo",
        "descripcion": "Pasta penne bañada en una cremosa salsa de chipotle con trozos de pechuga de pollo a la plancha y queso parmesano.",
        "precio": "135.00",
        "categoria": "comida",
        "status": "pending",
    },
]

MOTIVOS_CANCELACION = [
    "Cliente cambió de opinión",
    "Error al tomar la orden",
    "Producto no disponible",
    "Solicitud del gerente",
]

MOTIVOS_MERMA = [
    "Vencimiento",
    "Ruptura de empaque",
    "Contaminación cruzada",
    "Error de preparación",
    "Exceso de cocción",
]

METODOS_PAGO = ["efectivo", "tarjeta", "transferencia"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def days_ago(n: int, hour: int = 12, minute: int = 0) -> datetime:
    base = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    return base - timedelta(days=n)


def rand_time(day_offset: int) -> datetime:
    hour = random.randint(11, 21)
    minute = random.randint(0, 59)
    return days_ago(day_offset, hour, minute)


# ---------------------------------------------------------------------------
# Seed functions
# ---------------------------------------------------------------------------

async def seed_negocio(session: AsyncSession, now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(Negocio))
    if existing:
        print("  = negocio ya existe")
        return
    session.add(Negocio(
        id=1,
        nombre="Mi Restaurante",
        slug="mi-restaurante",
        direccion="Av. Principal #123",
        telefono="555-0123",
        email="contacto@mirestaurante.com",
        horario="9:00 AM - 10:00 PM",
        tipo_asignacion_mesas="dinamica",
        redes_sociales={
            "facebook": "https://facebook.com/mirestaurante",
            "instagram": "https://instagram.com/mirestaurante",
            "twitter": "",
            "whatsapp": "555-9876",
        },
        created_at=now,
        updated_at=now,
    ))
    print("  + negocio")


async def seed_mesas(session: AsyncSession, now: datetime) -> list[Mesa]:
    existing = (await session.execute(select(Mesa))).scalars().all()
    if existing:
        print(f"  = {len(existing)} mesas ya existen")
        return list(existing)
    mesas = []
    for d in MESAS:
        m = Mesa(**d, estado="libre")
        session.add(m)
        mesas.append(m)
    await session.flush()
    print(f"  + {len(mesas)} mesas")
    return mesas


async def seed_productos(session: AsyncSession, now: datetime) -> list[Producto]:
    existing = (await session.execute(select(Producto))).scalars().all()
    if existing:
        print(f"  = {len(existing)} productos ya existen")
        return list(existing)
    productos = []
    for d in PRODUCTOS:
        p = Producto(
            nombre=d["nombre"],
            precio=Decimal(d["precio"]),
            categoria=d["categoria"],
            habilitado=1,
            show_in_menu=True,  # visibles en el menú digital
            fecha_creacion=now,
        )
        session.add(p)
        productos.append(p)
    await session.flush()
    print(f"  + {len(productos)} productos")
    return productos


async def seed_inventario(session: AsyncSession, now: datetime) -> list[Inventario]:
    existing = (await session.execute(select(Inventario))).scalars().all()
    if existing:
        print(f"  = {len(existing)} items de inventario ya existen")
        return list(existing)
    items = []
    for d in INVENTARIO:
        inv = Inventario(
            nombre=d["nombre"],
            cantidad=Decimal(d["cantidad"]),
            unidad_medida=d["unidad_medida"],
            precio_unitario=Decimal(d["precio_unitario"]),
            categoria=d["categoria"],
            stock_minimo=Decimal(d["stock_minimo"]),
            proveedor=d["proveedor"],
            vincular_stock=False,
            fecha_actualizacion=now,
        )
        session.add(inv)
        items.append(inv)
    await session.flush()
    print(f"  + {len(items)} items de inventario")
    return items


async def seed_recetas(session: AsyncSession, productos: list[Producto], inventario: list[Inventario], now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(RecetaItem))
    if existing:
        print(f"  = {existing} receta items ya existen")
        return
    count = 0
    for prod_idx, ingredientes in RECETAS.items():
        for inv_idx, cantidad in ingredientes:
            session.add(RecetaItem(
                producto_id=productos[prod_idx].id,
                inventario_id=inventario[inv_idx].id,
                cantidad_necesaria=Decimal(cantidad),
                created_at=now,
                updated_at=now,
            ))
            count += 1
    print(f"  + {count} receta items")


async def seed_chef_suggestions(session: AsyncSession, now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(ChefSuggestion))
    if existing:
        print(f"  = {existing} chef suggestions ya existen")
        return
    for d in CHEF_SUGGESTIONS:
        session.add(ChefSuggestion(
            nombre=d["nombre"],
            descripcion=d["descripcion"],
            precio=Decimal(d["precio"]),
            categoria=d["categoria"],
            status=d["status"],
            created_at=now,
            updated_at=now,
        ))
    print(f"  + {len(CHEF_SUGGESTIONS)} chef suggestions")


async def seed_ordenes(
    session: AsyncSession,
    productos: list[Producto],
    mesas: list[Mesa],
    now: datetime,
) -> list[Orden]:
    existing = await session.scalar(select(func.count()).select_from(Orden))
    if existing:
        print(f"  = {existing} órdenes ya existen")
        return []

    ordenes = []
    admin_id = 1  # usuario admin
    metodo = "efectivo"

    for day in range(30, 0, -1):
        num_ordenes = random.randint(3, 8)
        for _ in range(num_ordenes):
            mesa = random.choice(mesas)
            fecha = rand_time(day)
            duracion = random.randint(20, 60)
            fecha_completado = fecha + timedelta(minutes=duracion)

            # Seleccionar 2-5 items
            num_items = random.randint(2, 5)
            items_sel = random.choices(productos, k=num_items)
            subtotal = sum(p.precio for p in items_sel)
            total = subtotal

            orden = Orden(
                mesero_id=admin_id,
                mesa=str(mesa.numero),
                mesa_id=mesa.id,
                personas=random.randint(1, mesa.capacidad),
                estado="completada",
                subtotal=subtotal,
                total=total,
                metodo_pago=metodo,
                fecha=fecha,
                fecha_completado=fecha_completado,
            )
            session.add(orden)
            await session.flush()

            for prod in items_sel:
                session.add(OrdenItem(
                    orden_id=orden.id,
                    producto_id=prod.id,
                    cantidad=1,
                    precio_unitario=prod.precio,
                    estado="entregado",
                ))
                session.add(DetalleOrden(
                    orden_id=orden.id,
                    producto_id=prod.id,
                    cantidad=1,
                    precio=prod.precio,
                ))

            session.add(HistorialOrden(
                orden_id=orden.id,
                mesa=str(mesa.numero),
                fecha=fecha,
                fecha_completado=fecha_completado,
                mesero_id=admin_id,
                mesero_nombre="Administrador Principal",
                num_items=num_items,
                total=total,
                subtotal=subtotal,
                propina=Decimal("0.00"),
                metodo_pago=metodo,
                metodos_pago=[{"metodo": metodo, "monto": str(total)}],
                tiempo_preparacion=duracion,
            ))
            ordenes.append(orden)

    await session.flush()
    print(f"  + {len(ordenes)} órdenes históricas (30 días)")
    return ordenes


async def seed_mermas(session: AsyncSession, inventario: list[Inventario], now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(Merma))
    if existing:
        print(f"  = {existing} mermas ya existen")
        return
    for i in range(15):
        inv = inventario[i % len(inventario)]
        cantidad = Decimal(str(round(random.uniform(0.5, 2.5), 2)))
        session.add(Merma(
            inventario_id=inv.id,
            cantidad=cantidad,
            motivo=random.choice(MOTIVOS_MERMA),
            costo_perdido=(cantidad * inv.precio_unitario).quantize(Decimal("0.01")),
            fecha_registro=days_ago(random.randint(0, 29)),
        ))
    print("  + 15 mermas")


async def seed_movimientos(session: AsyncSession, inventario: list[Inventario], now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(MovimientoInventario))
    if existing:
        print(f"  = {existing} movimientos ya existen")
        return
    for inv in inventario:
        session.add(MovimientoInventario(
            inventario_id=inv.id,
            tipo_movimiento="entrada",
            cantidad=Decimal(str(random.randint(10, 50))),
            fecha=days_ago(random.randint(20, 30)),
            usuario_id=1,
            motivo="Compra inicial",
        ))
        session.add(MovimientoInventario(
            inventario_id=inv.id,
            tipo_movimiento="salida",
            cantidad=Decimal(str(random.randint(2, 15))),
            fecha=days_ago(random.randint(0, 15)),
            usuario_id=1,
            motivo="Consumo cocina",
        ))
    print(f"  + {len(inventario) * 2} movimientos de inventario")


async def seed_cancelaciones(session: AsyncSession, ordenes: list[Orden], productos: list[Producto], now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(CancelacionItem))
    if existing:
        print(f"  = {existing} cancelaciones ya existen")
        return
    if not ordenes:
        return
    for _ in range(12):
        orden = random.choice(ordenes)
        prod = random.choice(productos)
        session.add(CancelacionItem(
            orden_id=orden.id,
            producto_id=prod.id,
            mesero_id=1,
            cantidad=random.randint(1, 2),
            motivo=random.choice(MOTIVOS_CANCELACION),
            fecha=orden.fecha,
        ))
    print("  + 12 cancelaciones de items")


async def seed_caja(session: AsyncSession, now: datetime) -> None:
    existing = await session.scalar(select(func.count()).select_from(CorteCaja))
    if existing:
        print(f"  = {existing} cortes de caja ya existen")
        return
    for i in range(8):
        monto = Decimal(str(random.randint(1200, 3500)))
        diferencia = Decimal(str(random.randint(-300, 300)))
        fecha = days_ago(i, 20, 0)
        session.add(AperturaCaja(
            usuario_id=1,
            monto_inicial=Decimal("500.00"),
            orden_inicio=0,
            fecha=days_ago(i, 8, 0),
            created_at=days_ago(i, 8, 0),
        ))
        session.add(CorteCaja(
            usuario_id=1,
            tipo="z",
            fecha=fecha,
            monto_total=monto,
            monto_real=monto + diferencia,
            total_ordenes=random.randint(15, 45),
            created_at=fecha,
        ))
    print("  + 8 cortes y aperturas de caja")


# ---------------------------------------------------------------------------
# Purge
# ---------------------------------------------------------------------------

async def purge(session: AsyncSession) -> None:
    print("  Borrando datos demo existentes...")
    for model in [
        CancelacionItem, DetalleOrden, HistorialOrden, OrdenItem, Orden,
        CorteCaja, AperturaCaja, Merma, MovimientoInventario,
        RecetaItem, ChefSuggestion, Producto, Inventario, Mesa, Negocio,
    ]:
        await session.execute(delete(model))
    await session.commit()
    print("  Limpio.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def main() -> None:
    force = "--force" in sys.argv
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    print("Demo seed...")
    async with async_session() as session:
        if force:
            await purge(session)

        now = datetime.now()

        await seed_negocio(session, now)
        mesas = await seed_mesas(session, now)
        productos = await seed_productos(session, now)
        inventario = await seed_inventario(session, now)
        await seed_recetas(session, productos, inventario, now)
        await seed_chef_suggestions(session, now)
        ordenes = await seed_ordenes(session, productos, mesas, now)
        await seed_mermas(session, inventario, now)
        await seed_movimientos(session, inventario, now)
        await seed_cancelaciones(session, ordenes, productos, now)
        await seed_caja(session, now)

        await session.commit()

    await engine.dispose()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
