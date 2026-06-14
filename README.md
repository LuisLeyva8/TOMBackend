# TOMBackend — Backend FastAPI

Backend del sistema POS de restaurante construido con **FastAPI** + **SQLAlchemy 2.x** + **Pydantic v2** sobre base de datos MariaDB/MySQL (`pos_restaurante`).

**Funcionalidades principales:**

- Autenticación JWT HS256 + WebAuthn (passwordless)
- Gestión de órdenes, mesas y cocina en tiempo real (WebSockets)
- Inventario, mermas y movimientos de stock
- Caja registradora, cortes y reportes
- Editor visual de planta del restaurante (Floor Plan)
- IA integrada (Google Gemini): recomendaciones de inventario, menú, análisis de mermas y procesamiento de imágenes
- RBAC: Administrador, Mesero, Cocinero, Cajero
- Rate limiting, blacklist de tokens, migración MD5 → bcrypt

Documentación técnica en `docs/`:

- `01-architecture.md` — stack, decisiones, estructura de capas
- `02-dependency-map.md` — dependencias externas y entre módulos
- `03-migration-plan.md` — estrategia, fases, reglas de paridad, rollback
- `04-risks-improvements.md` — riesgos y decisiones de diseño
- `05-endpoint-inventory.md` — inventario completo de rutas
- `CONVENTIONS.md` — reglas de código por capa

## Desarrollo local

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt   # Windows
cp .env.example .env                                 # ajustar DATABASE_URL
.venv/Scripts/uvicorn app.main:app --reload --port 8000
```

## Tests y verificación

```bash
.venv/Scripts/python -m pytest tests -q             # suite completa (SQLite en memoria)
.venv/Scripts/python scripts/check_route_parity.py  # paridad de rutas vs Laravel
```

## Docker

```bash
docker compose up --build      # backend :8000, MariaDB :3317, ai-service :8001
```

### Base de datos — arranque automático

Al levantar con `docker compose up --build`, el contenedor ejecuta automáticamente:
1. `python scripts/migrate.py` — crea/actualiza tablas (usa alembic si hay migraciones, `create_all` si no)
2. `python scripts/seed.py` — inserta categorias y usuarios por defecto (si no existen)

**Usuarios por defecto** (password: `password`):

| usuario | nombre | rol |
|---------|--------|-----|
| `admin` | Administrador Principal | Administrador |
| `mesero1` | Mesero Uno | Mesero |
| `cocinero1` | Cocinero Uno | Cocinero |
| `cajero1` | Cajero Uno | Cajero |

### Datos ficticios para pruebas

```bash
# Inserta mesas, productos, inventario, 30 días de órdenes, cortes de caja, etc.
docker exec pos_backend_python python scripts/demo.py

# Borra y re-inserta todo (útil para reiniciar el estado)
docker exec pos_backend_python python scripts/demo.py --force
```

Replica exactamente el `DatosDemoSeeder + ReportesSeeder` de Laravel:
- 10 mesas, 16 productos, 15 items de inventario
- ~150 órdenes históricas (30 días, 3-8 por día)
- Mermas, movimientos de inventario, cancelaciones, cortes de caja

---

### Si la migración/seed no corre automáticamente

```bash
# Crear tablas (solo si no existen)
docker exec pos_backend_python python scripts/migrate.py

# Insertar datos por defecto
docker exec pos_backend_python python scripts/seed.py

# Con negocio base adicional
docker exec pos_backend_python python scripts/seed.py --demo
```

### Opción alternativa: importar dump de Laravel

```bash
# Puerto 3317 expuesto en el host
mysql -h 127.0.0.1 -P 3317 -u pos_user -ppos2024 pos_restaurante < dump.sql

# Marcar alembic al día (sin re-correr nada)
docker exec pos_backend_python alembic stamp head
```

> Cutover desde Laravel: el volumen de MariaDB del compose original se llama
> `pos_db_laravel_data` con prefijo del proyecto raíz. Para reutilizar los datos,
> ejecutar este compose desde la raíz del repo con `-p` igual al proyecto original,
> o declarar el volumen como `external`.

### Migraciones posteriores

```bash
# Después de cambiar modelos SQLAlchemy
docker exec pos_backend_python alembic revision --autogenerate -m "descripcion"
docker exec pos_backend_python alembic upgrade head
```

## Autenticación

JWT HS256 (`JWT_SECRET`, claims estándar, 8 h). Blacklist de tokens validada en cada request. Passwords MD5 legacy se re-hashean a bcrypt en el primer login exitoso. WebAuthn disponible como alternativa passwordless.

## WebSockets

Conexión en `ws://localhost:8000/api/ws/{canal}`. Canales activos:

| Canal | Uso |
|-------|-----|
| `mesas` | Estado de mesas en tiempo real |
| `cocina` | Nuevas órdenes para la pantalla KDS |
| `requests:{id}` | Solicitudes de clientes por mesa |

El frontend consume estos canales vía `WsService` en `src/app/shared/services/`.
