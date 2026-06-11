# Inventario de endpoints (paridad obligatoria)

Fuente de verdad: `routes/api.php` Laravel. Prefijo real: `/api`.

## Públicos (sin JWT)
| Verbo | Ruta | Laravel |
|-------|------|---------|
| POST | /login | AuthController@login |
| GET | /logout | AuthController@logout |
| GET | /menu/{slug} | PublicMenuController@getMenu |
| GET | /public/info/{token} | CustomerRequestController@getPublicTableInfo |
| POST | /public/request/{token} | CustomerRequestController@publicStore (throttle 10/min/IP) |
| GET | /public/tables | inline (mesas != mantenimiento) |
| POST | /webauthn/login-options | WebAuthnController@loginOptions |
| POST | /webauthn/login-confirm | WebAuthnController@loginConfirm |

## Protegidos (JWT)
Auth: POST /refresh-token.
Dashboard: GET /dashboard/stats.
Ordenes: GET /ordenes, GET /ordenes/{id}, POST /ordenes, POST /ordenes/{id}/agregar-items,
/cancelar, /cancelar-item, /cerrar-cuenta, /dividir-cuenta, /completar, /generar-precuenta,
/capturar-pago, /cobrar, /entregar-item, /entregar-todo, /acusar-notificacion;
GET /payment-methods.
Mesero: GET /mesero/mesas, /mesero/productos, /mesero/mis-ordenes, /mesero/activas,
/mesero/mesas/disponibles, /mesero/mesas/{id}/qr, /mesero/promociones, /mesero/requests;
POST /mesero/limpiar-historial, /mesero/mesas/{id}/generar-qr, /mesero/abrir-mesa,
/mesero/cambiar-mesa; PATCH /mesero/requests/{id}.
Productos: GET /productos; POST /productos, /productos/{id}, /productos/{id}/toggle,
/productos/{id}/toggle-menu; DELETE /productos/{id}.
Empleados: GET /empleados; POST /empleados; PUT /empleados/{id}; DELETE /empleados/{id}.
Mesas: GET /mesas; POST /mesas, /mesas/{id}/estado, /mesas/{id}/asignar,
/mesas/{id}/reasignar; DELETE /mesas/{id}.
Reservaciones: GET /reservaciones; POST /reservaciones, /reservaciones/{id}/estado;
PUT /reservaciones/{id}; DELETE /reservaciones/{id}.
Cocina (roles 1,3): GET /cocina; POST /cocina/estado, /cocina/rechazar-item,
/cocina/marcar-items, /cocina/revertir-item.
Caja (roles 1,4): GET /caja, /caja/corte/{id}, /caja/facturacion (QR-token bypass);
POST /caja/abrir, /caja/corte, /caja/facturacion, /caja/toggle-qr,
/caja/revalidar-admin (throttle 5/min).
Configuración: GET/POST /negocio, GET/POST /perfil.
Reportes: GET /reportes (tipos: ventas, productos, meseros, mesas, mermas, cogs,
stock_critico, cancelaciones, arqueo_caja, matriz_bc, ticket_promedio, mapa_calor,
consumo_interno, todos); GET /reporte_directo.php (HTML export).
Inventario: GET /inventario, /inventario/categorias, /inventario/{id},
/inventario/{id}/historial; POST /inventario; PUT /inventario/{id};
DELETE /inventario/{id}; PATCH /inventario/movimiento.
Rendimiento: GET /rendimiento.
Sugerencias: GET /suggestions; POST /suggestions, /suggestions/{id}/accept,
/suggestions/{id}/reject.
Promociones: GET /promociones; POST /promociones, /promociones/{id},
/promociones/{id}/aprobar, /promociones/{id}/toggle-visible; DELETE /promociones/{id}.
QR admin: POST /admin/usuario/{id}/qr-token, POST /admin/mesa/{id}/qr-token,
DELETE /admin/mesa/{id}/qr-token.
WebAuthn: POST /webauthn/register-options, /webauthn/register-confirm.

Nota: GET /empleados/login-logs existe en rutas Laravel pero el método no existe
(404 latente) — intencionalmente no migrado.
