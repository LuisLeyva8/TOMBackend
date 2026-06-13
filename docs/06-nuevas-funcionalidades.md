# 06 — Nuevas Funcionalidades (Junio 2026)

Implementación de 5 requerimientos: mover platillos entre mesas, cambio/fusión/separación de mesas,
descuentos en ticket, modificadores de productos y comentarios por platillo.

## 1. Esquema de base de datos

### Tablas nuevas (creadas por `scripts/migrate.py` vía `create_all`)

| Tabla | Propósito |
|---|---|
| `grupos_modificadores` | Grupo de opciones por producto (`producto_id`, `nombre`, `seleccion_multiple`, `activo`) |
| `modificadores` | Opción dentro de un grupo (`grupo_id`, `nombre`, `precio_extra`, `por_defecto`, `activo`, `orden`) |
| `orden_item_modificadores` | Snapshot por item de orden (`orden_item_id`, `modificador_id`, `nombre`, `precio_extra`) — inmune a cambios futuros del catálogo |
| `movimientos_items_mesa` | Auditoría de platillos movidos (orden origen/destino, mesas, producto, cantidad, usuario, fecha) |
| `movimientos_mesa` | Auditoría de cambios de mesa (`tipo`: `cambio_simple` / `cambio_grupo` / `fusion` / `separacion`, usuario, fecha, detalles JSON) |
| `descuentos_aplicados` | Historial de descuentos (`tipo`, `valor`, `monto`, `subtotal_previo`, `total_final`, `usuario_id`, `motivo`, `estado`: `activo`/`cancelado`, fecha) |

### Columnas nuevas (agregadas en `_MISSING_COLUMNS` de `scripts/migrate.py` para BD existentes)

- `ordenes.descuento_tipo` VARCHAR(20) NULL (`porcentaje` | `monto`)
- `ordenes.descuento_valor` DECIMAL(10,2) NULL
- `ordenes.descuento_monto` DECIMAL(10,2) NOT NULL DEFAULT 0
- `historial_ordenes.descuento` DECIMAL(10,2) NOT NULL DEFAULT 0

> Nota de migraciones: el proyecto no usa archivos de versión Alembic (carpeta `alembic/versions` vacía).
> `scripts/migrate.py` aplica `Base.metadata.create_all` (crea solo tablas faltantes) + `_MISSING_COLUMNS`
> (ALTER TABLE idempotente). Ambos caminos cubren instalaciones nuevas y existentes.

### Decisión de diseño: precio unitario con extras

`orden_items.precio_unitario` almacena **precio base + extras de modificadores**. Así, precuenta,
división de cuenta, cancelación de items y cortes siguen cuadrando sin tocar su lógica. El desglose
informativo de extras vive en `orden_item_modificadores`.

## 2. Endpoints nuevos / modificados

### Modificadores (admin: `Rol.ADMIN`; lectura: autenticado)
- `GET    /api/productos/{id}/modificadores`
- `POST   /api/productos/{id}/modificadores/grupos`
- `POST   /api/modificadores/grupos/{grupo_id}` (actualizar: nombre, selección, activo)
- `DELETE /api/modificadores/grupos/{grupo_id}`
- `POST   /api/modificadores/grupos/{grupo_id}/items`
- `POST   /api/modificadores/{id}` / `DELETE /api/modificadores/{id}`

### Órdenes
- `GET /api/mesero/productos` — ahora incluye `grupos_modificadores` por producto.
- `POST /api/ordenes` y `POST /api/ordenes/{id}/agregar-items` — cada item acepta
  `modificadores: number[]` y `notas: string`. Se valida que los modificadores pertenezcan al
  producto, estén activos y que los grupos de selección única no tengan más de una opción.
- `GET /api/ordenes/{id}` — items incluyen `modificadores[]` y `notas`; orden incluye
  `descuento_tipo/valor/monto`.
- `POST /api/ordenes/{id}/mover-items` (**Mesero/Admin**) — body
  `{mesa_destino_id, items: [{item_id, cantidad}]}`. Mueve renglones completos o parciales
  (división del renglón conservando estado, notas y modificadores). Si la mesa destino está libre se
  abre una orden nueva; si la orden origen queda vacía se cancela y se libera la mesa. Bloqueado en
  estados `por_pagar/precuenta/pago_capturado/completada/cancelada` y si hay descuento aplicado.
  Auditoría en `movimientos_items_mesa` + `log_actividad`.
- `POST /api/ordenes/{id}/aplicar-descuento` (**Cajero/Admin**) — `{tipo, valor, motivo?}`.
  Valida: valor > 0, % ≤ 100, monto ≤ subtotal, orden no cobrada. Recalcula subtotal desde items.
- `POST /api/ordenes/{id}/quitar-descuento` (**Cajero/Admin**) — restaura total, registra historial
  con `estado='cancelado'`.
- `GET /api/ordenes/{id}/descuentos` — historial con usuario y fecha.
- `capturar-pago` ahora usa `orden.total` (ya con descuento) como base.
- `cobrar` guarda `historial_ordenes.descuento`.
- `generar-precuenta` devuelve y persiste `subtotal`, `descuento` y `total`.

### Mesas
- `POST /api/mesero/cambiar-mesa` — ahora exige rol Mesero/Admin y registra `movimientos_mesa`
  (`cambio_simple`/`cambio_grupo`) + `log_actividad`.
- `POST /api/mesero/mesas/fusionar` (**Mesero/Admin**) — `{mesa_origen_id, mesa_destino_id}`.
  Reasigna los items de la orden origen a la orden destino, suma totales, cancela la orden origen y
  cuelga la agrupación origen de la mesa principal destino. Auditoría `tipo='fusion'`.
- `POST /api/mesero/mesas/separar` (**Mesero/Admin**) — `{mesa_id}`. Libera una mesa hija de su
  agrupación (la cuenta permanece en la principal; los platillos se reparten con mover-items).
  Auditoría `tipo='separacion'`.

### Cocina / Ticket
- `GET /api/cocina` — items incluyen `notas` y `modificadores[]`.
- `GET /api/reporte_directo.php` (ticket) — incluye `subtotal`, `descuento`, `propina`, `total` y
  por item `notas` + `modificadores`.

## 3. Frontend (Angular)

| Área | Cambio |
|---|---|
| `admin/products` | Botón "tune" por producto → modal CRUD de grupos/modificadores (selección única/múltiple, por defecto, precio extra, activar/desactivar). |
| `mesero/nueva-orden` | Modal de personalización al agregar producto con modificadores (defaults preseleccionados, radio/checkbox según grupo), comentario por platillo en el carrito, precio unitario con extras. |
| `mesero/mesas` | Botón "Mover" en detalle de orden (selección de items/cantidades y mesa destino), botones "Fusionar" y "Separar" en tarjeta de mesa, detalle muestra modificadores y notas. |
| `cocina/ordenes` | Comanda muestra modificadores (chips ámbar) y notas (texto resaltado) por platillo. |
| `cajero/caja` | Sección "Descuento" en modal de cobro: % (10/15/20) o monto fijo ($50/$100/$250) + valor personalizado y motivo; desglose Subtotal / Descuento / Propina / Total; precuenta imprime descuento y modificadores. |

## 4. Permisos

| Acción | Rol |
|---|---|
| Administrar modificadores | Admin |
| Mover platillos / cambiar / fusionar / separar mesas | Mesero, Admin |
| Aplicar / quitar descuentos | Cajero, Admin |
| Ordenar con modificadores y notas | Cualquier usuario autenticado con acceso a órdenes |

Validación de propiedad: un mesero solo puede mover platillos de sus propias órdenes (admin sin restricción).

## 5. Riesgos y mitigaciones

- **Totales inconsistentes al mover items con descuento aplicado** → bloqueado: hay que retirar el
  descuento antes de mover/fusionar.
- **Cambios futuros del catálogo de modificadores alterando órdenes históricas** → snapshot en
  `orden_item_modificadores` (nombre y precio al momento de ordenar).
- **Carreras al abrir/mover/fusionar mesas** → `SELECT ... FOR UPDATE` (lock_orden / lock_mesas)
  como en el resto del módulo.
- **Descuentos negativos o mayores al consumo** → validación en servicio (no en frontend solamente).
- **Impuestos**: el sistema no desglosa IVA en `ordenes` (precios con impuesto incluido). El
  descuento se aplica sobre el subtotal con impuestos incluidos, consistente con el resto del flujo.
- **SQLite en tests no soporta la colación `utf8mb4_unicode_ci`** usada por `GET /api/mesas`
  (limitación preexistente); los tests de mesas verifican estado directamente en la sesión de BD.

## 6. Pruebas

`tests/ordenes/test_modificadores.py`, `tests/ordenes/test_mover_items.py`,
`tests/ordenes/test_descuentos.py`, `tests/mesas/test_cambio_mesa.py` — 19 pruebas nuevas
(24 totales, todas en verde). Cubren CRUD de modificadores, permisos por rol, validaciones de
negocio, flujo de cobro con descuento, fusión/separación y auditoría de movimientos.
