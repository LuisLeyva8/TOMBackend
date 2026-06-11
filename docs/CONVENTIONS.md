# Convenciones de código (obligatorias para todos los módulos)

## Capas

- `app/api/routers/<modulo>.py` — APIRouter. Parsea request, llama UN método de
  servicio, devuelve respuesta. Sin queries, sin reglas de negocio, sin try/except
  de negocio (los handlers globales traducen excepciones de dominio).
- `app/services/<modulo>_service.py` — clase `<Modulo>Service`. Recibe repos por
  constructor. Dueña de transacciones (`async with self._uow()` o session.begin()).
- `app/repositories/<modulo>_repository.py` — queries puras. Devuelven modelos ORM
  o primitivos. Sin HTTPException, sin lógica de negocio.
- `app/schemas/<modulo>.py` — Pydantic v2. Sufijos: `XRequest`, `XResponse`.
- `app/domain/` — enums (`OrderStatus`, `MesaEstado`, `Rol`...) y excepciones.

## Excepciones de dominio → HTTP (handler global ya existente)

- `NotFoundError` → 404 `{"error": true, "mensaje": str}`
- `BusinessRuleError` → 400 (o `status_code` del error)
- `ForbiddenError` → 403
- `UnauthorizedError` → 401
Mensajes de negocio EN ESPAÑOL, texto idéntico al Laravel original cuando el
frontend lo muestra.

## Paridad de respuesta

El shape JSON debe ser idéntico al controller Laravel correspondiente — incluidas
claves como `error: false`, `success: true`, `data`, nombres en español. Leer el
controller PHP antes de implementar. Decimales monetarios: serializar como float
con 2 decimales (helper `money()` en `app/core/serialization.py`).

## Base de datos

- Modelos en `app/models/` ya existen — NO crear ni modificar modelos.
- Sesión: `AsyncSession` inyectada vía `Depends(get_db)` → repos.
- Transacciones multi-paso: `async with session.begin_nested()` no; usar el patrón
  del servicio: `await self._session.commit()` explícito tras operaciones, rollback
  en el handler global. Para locking: `with_for_update()`.
- Fechas de negocio: `from app.core.timeutils import now_mx` (NUNCA datetime.now()).

## Auth

- `CurrentUser = Annotated[Usuario, Depends(get_current_user)]`
- Roles: `Depends(require_roles(Rol.ADMIN, Rol.COCINERO))`
- Helpers de rol del usuario: `user.categoria_id == Rol.X` vía `app/domain/roles.py`.

## Estilo

- Type hints completos. Sin comentarios salvo reglas de negocio no evidentes.
- Imports absolutos (`from app.services...`).
- Nombres de dominio en español (orden, mesa, caja) — coherente con DB y frontend;
  infraestructura en inglés (repository, service, router).
- Sin `# type: ignore`, sin `Any` salvo JSON libre.
- Cada router se registra en `app/api/routers/__init__.py` (lista `ALL_ROUTERS`).

## Tests

- `tests/<modulo>/test_<caso>.py`, pytest-asyncio, httpx AsyncClient contra app real
  con DB sqlite+aiosqlite en memoria (fixtures en `tests/conftest.py`).
- Cubrir: caso feliz, regla de negocio violada, auth/roles.
