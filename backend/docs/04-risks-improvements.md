# Riesgos y mejoras

## Riesgos

| Riesgo | Severidad | Mitigación |
|--------|-----------|------------|
| Divergencia de shape JSON vs Angular | Alta | Paridad estricta + tests de contrato por endpoint |
| Diferencias de redondeo decimal (PHP float vs Decimal) | Media | `DECIMAL(10,2)` manejado como `Decimal`, serializado como número con 2 decimales |
| Zona horaria (MariaDB -06:00, PHP America/Mexico_City) | Media | `now()` de negocio centralizado en `core.timeutils` con TZ fija |
| Estados de orden como VARCHAR libre ('preparando' vs 'preparacion', 'cancelado' vs 'cancelada') | Media | Enums de dominio + listas de aliases donde Laravel los acepta |
| Locking pesimista (abrir mesa, dividir cuenta) | Media | `SELECT … FOR UPDATE` en transacciones SQLAlchemy, igual que Laravel |
| Tokens emitidos por Laravel durante cutover | Baja | JWT 100% compatible (mismo secreto/claims) |
| Imágenes de promociones en `storage/` Laravel | Media | Volumen compartido + rutas `/storage/...` servidas por FastAPI StaticFiles |

## Deuda técnica encontrada en Laravel (y decisión)

| Hallazgo | Decisión en Python |
|----------|--------------------|
| Blacklist JWT nunca consultada (logout inefectivo) | **Corregido**: se valida en cada request |
| WebAuthn sin verificación de firma | **Paridad** (corregirlo rompe frontend); documentado como pendiente de seguridad |
| Passwords MD5 legacy | Soportado en login + **re-hash transparente a bcrypt** al autenticar |
| Controllers gordos (Orden 666 líneas, Reporte 30KB) | Lógica movida a services; routers delgados |
| Magic strings de estado dispersos | Enums centralizados en `app/domain/` |
| Respuestas inconsistentes (`error: false` vs `success: true`) | Paridad por endpoint (el frontend las espera); normalización = cambio coordinado futuro |
| `EmpleadoController@loginLogs` ruta sin método (404) | No migrada; documentada |
| Middleware `validar.rol` muerto: no se aplica a ninguna ruta y consulta columna `activo` inexistente (`usuarios` tiene `estado`) — habría dado 500 | **Corregido**: `require_roles` funcional contra `estado='activo'`, aplicado a las rutas que los controllers protegían vía trait |
| Sin rate limiting general | Paridad: `slowapi` en `/caja/revalidar-admin` (5/min) y `/public/request/{token}` (10/min) |
| Token de factura como único identificador público | Paridad; mitigado con token aleatorio de 32 hex |
| Sin paginación en /cocina, /suggestions | Paridad (el frontend asume lista completa) |

## Mejoras aplicadas (sin romper contrato)

- Tipado completo + Pydantic v2 en todas las fronteras.
- Transacciones explícitas por servicio; rollback automático.
- OpenAPI generado (Laravel no tenía documentación de API).
- Re-hash MD5→bcrypt transparente en login.
- Validación de blacklist JWT.
- Tests automatizados (Laravel no tenía ninguno).
- Limpieza de blacklist expirada (script + on-login oportunista).
