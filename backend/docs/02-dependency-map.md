# Mapa de dependencias

## Sistemas externos

| Dependencia | Usada por | Notas |
|------------|-----------|-------|
| MariaDB 10.11 `pos_restaurante` | Todo | Esquema compartido con Laravel durante cutover |
| api.qrserver.com | customer_requests (QR de mesa) | HTTP GET, devuelve PNG; sin API key |
| Google Gemini (`google-genai`) | ai-service (sin cambios) | `GEMINI_API_KEY` |
| Frontend Angular :4200 | Consumidor de toda la API | Contrato debe preservarse |

## Dependencias entre módulos (Python)

```
auth ──► usuarios, login_logs, jwt_blacklist
webauthn ──► auth (emisión JWT), biometric_credentials
orders ──► mesas (ocupar/liberar), productos, promociones, facturacion,
           historial_ordenes, metodos_pago, reservaciones (liberarMesa)
mesas ──► orders (cancelar al liberar), negocio (tipo_asignacion_mesas)
cocina ──► orders (estados), cancelaciones_items
caja ──► orders, facturacion, cortes_caja/apertura_caja/caja_sesiones/cortes_cajero
dashboard / reportes / rendimiento ──► lectura agregada de casi todo
configuracion ──► negocio, usuarios (perfil), mesas+orders (cambio de modo)
customer_requests ──► mesas, usuarios (qr_token)
chef_suggestions ──► productos (accept crea producto)
public_menu ──► productos, negocio
inventario ──► movimientos_inventario
promociones ──► almacenamiento de imágenes (filesystem local)
```

## Tablas por módulo (escritura)

- orders: ordenes, orden_items, facturacion, historial_ordenes, mesas
- cocina: ordenes, orden_items, cancelaciones_items, mesas
- caja: apertura_caja, caja_sesiones, cortes_caja, cortes_cajero, facturacion
- inventario: inventario, movimientos_inventario
- Tablas solo-lectura o latentes: detalle_orden, eventos, mermas, receta_items,
  historial_ordenes_eliminadas (escritas por reportes/flujos poco frecuentes — se
  modelan igualmente para compatibilidad)
- Tablas Laravel framework NO migradas: sessions, cache, cache_locks,
  personal_access_tokens, migrations (propiedad de Laravel; se ignoran)
