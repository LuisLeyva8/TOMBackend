# Plan de migración

## Estrategia

Big-bang controlado por módulos con paridad de contrato: el nuevo backend expone
exactamente las mismas rutas/formas de respuesta, contra la misma base de datos.
El cutover es cambiar el puerto 8000 de Laravel a FastAPI. Los JWT son compatibles,
así que las sesiones activas sobreviven.

## Fases

1. **Fundación** — config, DB async, seguridad JWT, manejo de errores, DI, Docker.
2. **Modelos** — 30 tablas SQLAlchemy espejo del esquema MySQL final. Alembic con
   baseline `stamp` (la DB ya existe; no se recrea).
3. **Auth** — login (bcrypt+MD5), logout+blacklist (ahora validada), refresh,
   WebAuthn, QR-token bypass, `require_roles`.
4. **Núcleo de negocio** — orders (OrderService completo), mesas, cocina, caja.
5. **Catálogos y soporte** — productos, empleados, inventario, promociones,
   reservaciones, configuración, customer requests, chef suggestions, public menu.
6. **Analítica** — dashboard, reportes (14 tipos), rendimiento, export PDF/HTML.
7. **Verificación** — pytest por módulo + script de paridad de rutas contra el
   inventario Laravel.
8. **Cutover** — compose: servicio `backend` PHP → `backend-py`; ai-service intacto.

## Orden por módulo y razón

| # | Módulo | Razón del orden |
|---|--------|----------------|
| 1 | auth/webauthn | Todo lo demás depende de `get_current_user` |
| 2 | orders | Mayor lógica de negocio (OrderService), mayor riesgo |
| 3 | mesas, cocina | Acoplados a estados de orden |
| 4 | caja | Depende de orders + facturación |
| 5 | catálogos | CRUD simple, bajo riesgo |
| 6 | reportes/dashboard | Solo lectura; queries complejas pero sin efectos |

## Reglas de paridad

- Misma ruta, mismo verbo, mismo shape JSON (incl. inconsistencias `error`/`success`
  que el frontend ya consume — corregirlas rompería Angular).
- Estados como strings idénticos ('pendiente', 'por_pagar', 'pago_capturado'…).
- Zona horaria America/Mexico_City para `now()` de negocio (fechas de orden, cortes).
- Tolerancia 0.05 en validación de suma de pagos (paridad exacta).
- Sufijos de mesa al dividir cuenta: `{base}{SUFIJO}` mayúsculas.
- Mensajes de error de negocio en español, texto igual donde el frontend los muestra.

## Rollback

Laravel queda intacto en el repo. Rollback = revertir el cambio de compose.
La DB nunca cambia de esquema durante la migración (Alembic solo `stamp`).
