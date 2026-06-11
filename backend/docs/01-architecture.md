# TOM Backend — Arquitectura (Python)

## Resumen

Reimplementación completa del backend Laravel 11 (POS restaurante) en Python, con
FastAPI + SQLAlchemy 2.x async + Pydantic v2. No es una traducción literal: la lógica
de negocio se conserva con exactitud, la estructura se rediseña.

## Stack

| Capa | Tecnología | Justificación |
|------|-----------|---------------|
| HTTP/API | FastAPI | ASGI, OpenAPI automático, DI nativa |
| ORM | SQLAlchemy 2.x (async, `asyncmy`) | Compatibilidad exacta con la DB existente |
| Validación | Pydantic v2 | Schemas request/response tipados |
| Migraciones | Alembic | Baseline = esquema Laravel existente; nuevas migraciones desde aquí |
| Auth | JWT HS256 (hand-rolled compatible) | Tokens intercambiables con Laravel durante cutover |
| Tests | pytest + pytest-asyncio + httpx | |
| Infra | Docker / Docker Compose | Reemplaza el servicio `backend` PHP |

### Decisiones explícitas

1. **MySQL/MariaDB, no PostgreSQL.** Requisito: la DB existente (`pos_restaurante`,
   MariaDB 10.11) debe mantenerse compatible. Los modelos SQLAlchemy son agnósticos
   de motor; cambiar a PostgreSQL = cambiar el DSN + migrar datos. PostgreSQL queda
   como camino futuro documentado, no como ruptura presente.
2. **Sin Celery/RQ/Redis.** El sistema Laravel tiene `QUEUE_CONNECTION=sync`, cero
   jobs, cero eventos, cero tareas programadas. Introducir un broker sin caso de uso
   viola KISS. El día que exista una tarea asíncrona real, `arq` o Celery se integra
   en `app/workers/` (el paquete existe como punto de extensión).
3. **JWT compatible bit-a-bit con Laravel.** Mismo secreto (`JWT_SECRET`), mismos
   claims (`user_id`, `usuario`, `categoria_id`, `iat`, `exp`), HS256, 8 horas.
   Un token emitido por Laravel valida en Python y viceversa → cutover sin re-login.
4. **Blacklist JWT ahora sí se valida.** Laravel la escribía en logout pero nunca la
   consultaba (bug). Python la consulta en cada request (hash SHA-256 del token).
5. **ai-service se conserva tal cual.** Angular lo consume directo; Laravel nunca lo
   llama. Se mantiene como microservicio independiente en el mismo compose.
6. **Paridad de contrato API.** Mismas rutas, mismos verbos, mismas formas de
   respuesta (`error: false` / `success: true` se preservan donde el frontend los
   espera). El frontend Angular no debe requerir cambios.

## Estructura

```
backend/
├── app/
│   ├── main.py              # create_app(), wiring de routers y middleware
│   ├── core/                # config (pydantic-settings), seguridad JWT, errores, logging
│   ├── domain/              # Enums de negocio (OrderStatus, MesaEstado, Roles…), excepciones de dominio
│   ├── models/              # SQLAlchemy ORM — espejo exacto del esquema MySQL
│   ├── schemas/             # Pydantic v2 — request/response por módulo
│   ├── repositories/        # Acceso a datos puro (queries), sin reglas de negocio
│   ├── services/            # Lógica de negocio (OrderService, CajaService, …)
│   ├── api/
│   │   ├── deps.py          # get_db, get_current_user, require_roles
│   │   └── routers/         # Un router por módulo; cero lógica de negocio
│   ├── workers/             # Vacío — punto de extensión para tareas async futuras
│   └── dependencies/        # Contenedor de DI (providers de servicios/repos)
├── tests/                   # pytest; espejo de app/ por módulo
├── alembic/                 # baseline del esquema existente + migraciones nuevas
├── scripts/                 # utilidades (verificación de paridad, seeds)
├── docs/                    # este documento + plan + riesgos
└── docker/                  # Dockerfile, entrypoint
```

### Reglas de capas (dirección de dependencias)

```
api/routers ──► services ──► repositories ──► models
     │              │
     ▼              ▼
  schemas        domain (enums, excepciones)
```

- Routers: parsean request, llaman a UN método de servicio, devuelven schema. Nada más.
- Services: transacciones, reglas de negocio, composición de repositorios.
- Repositories: SQL/ORM. Jamás lanzan errores HTTP ni conocen FastAPI.
- Domain: enums y excepciones puras; sin imports de FastAPI/SQLAlchemy.
- Las excepciones de dominio se traducen a HTTP en un exception handler global.

## Autenticación y autorización

- `POST /api/login` — bcrypt con fallback MD5 legacy (paridad). Registra `login_logs`.
- `JwtMiddleware` Laravel → dependencia `get_current_user`: token por `Authorization:
  Bearer`, `?token=` (links window.open) o header `Api-Token`; valida firma, expiración
  y blacklist; bypass QR para `/api/caja/facturacion?token=<hex32>`.
- `ValidarRolUsuario` → dependencia `require_roles(*ids)`: relee `categoria_id` y
  `activo` desde DB en cada request (anti-staleness, igual que Laravel M-09).
- Roles: 1=Admin, 2=Mesero, 3=Cocina, 4=Caja (ver seeders — fuente de verdad).
- WebAuthn: paridad con la implementación ligera existente (sin verificación de firma).
  **Deuda de seguridad documentada** — corregirla cambia el contrato con el frontend.

## Módulos (mapa Laravel → Python)

| Laravel | Python (router + service + repo) |
|---------|----------------------------------|
| AuthController, JwtMiddleware | auth |
| WebAuthnController | webauthn |
| OrdenController + OrderService | orders |
| MesaController | mesas |
| CocinaController | cocina |
| CajaController | caja |
| ProductoController | productos |
| EmpleadoController | empleados |
| InventarioController | inventario |
| PromocionController | promociones |
| ReservacionController | reservaciones |
| DashboardController | dashboard |
| ReporteController | reportes |
| RendimientoController | rendimiento |
| ConfiguracionController | configuracion |
| CustomerRequestController | customer_requests |
| ChefSuggestionController | chef_suggestions |
| PublicMenuController | public_menu |

## Observabilidad

- `log_actividad` y `login_logs` se conservan (auditoría usada por el frontend).
- Logging estructurado (stdlib `logging`, JSON en producción).
