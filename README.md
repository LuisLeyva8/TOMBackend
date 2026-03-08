# ServiCore — Migración PHP → Laravel

Guía completa de instalación, configuración y pruebas del nuevo backend Laravel.

---

## 📋 Estructura generada

```
Migracion/
├── app/
│   ├── Http/Controllers/
│   │   ├── AuthController.php         ← login_angular.php + logout.php
│   │   ├── DashboardController.php    ← get_dashboard_stats.php
│   │   ├── OrdenController.php        ← get_ordenes.php + mesero.php
│   │   ├── ProductoController.php     ← productos.php
│   │   ├── ReporteController.php      ← generar_reporte.php
│   │   ├── EmpleadoController.php     ← empleados.php
│   │   ├── MesaController.php         ← mesas.php
│   │   ├── ReservacionController.php  ← reservaciones.php
│   │   ├── CocinaController.php       ← cocina.php
│   │   ├── CajaController.php         ← cajero.php + facturacion + qr
│   │   └── InventarioController.php   ← inventario.php
│   └── Models/
│       ├── Usuario.php, Categoria.php, Orden.php, OrdenItem.php
│       ├── Producto.php, Mesa.php, Reservacion.php
│       ├── LoginLog.php
├── database/
│   ├── migrations/                    ← 4 archivos de migración
│   └── seeders/                       ← Roles + Usuarios iniciales
└── routes/
    └── api.php                        ← TODOS los endpoints Laravel
```

---

## 🚀 Instalación (en tu proyecto Laravel existente)

### 1. Copiar archivos al proyecto Laravel

Copia el contenido de esta carpeta a tu proyecto Laravel:
```bash
# Desde C:\Users\...\Migracion\ copiar a tu proyecto Laravel
cp app/ <tu-laravel>/app/
cp database/ <tu-laravel>/database/
cp routes/api.php <tu-laravel>/routes/api.php
```

### 2. Instalar Laravel Sanctum (autenticación por token)

```bash
composer require laravel/sanctum
php artisan vendor:publish --provider="Laravel\Sanctum\SanctumServiceProvider"
```

### 3. Configurar `.env`

```env
APP_NAME=ServiCore
APP_URL=http://localhost:8000

DB_CONNECTION=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_DATABASE=servicore
DB_USERNAME=root
DB_PASSWORD=tu_password
```

### 4. Ejecutar migraciones y seeders

```bash
php artisan migrate
php artisan db:seed
```

### 5. Iniciar el servidor Laravel

```bash
php artisan serve
```

El nuevo backend estará disponible en: `http://localhost:8000/api/`

---

## 🔄 Integración con Angular (sin modificar Angular)

Configura el proxy del frontend Angular en `proxy.conf.json`:

```json
{
  "/api": {
    "target": "http://localhost:8000",
    "secure": false,
    "changeOrigin": true
  }
}
```

O actualiza el `environment.ts` del Angular para apuntar a la nueva URL:

```typescript
// environment.ts — Solo cambias la base URL, NO las rutas individuales
export const environment = {
  apiUrl: 'http://localhost:8000',
  // Resto igual...
};
```

> **Nota:** Las rutas Laravel usan rutas RESTful modernas. Si Angular sigue apuntando a `/api/*.php`, añade alias de compatibilidad en el archivo `routes/api.php` (ver sección abajo).

### Alias de compatibilidad PHP → Laravel

Para una transición sin romper nada, puedes añadir estas rutas alias:

```php
// En routes/api.php - rutas de compatibilidad con nombres PHP
Route::get('/get_dashboard_stats.php', [DashboardController::class, 'stats']);
Route::get('/get_ordenes.php',         [OrdenController::class, 'index']);
Route::get('/generar_reporte.php',     [ReporteController::class, 'generar']);
// etc...
```

---

## 👥 Usuarios Iniciales (FASE 4)

| Usuario    | Rol           | Contraseña | categoria_id |
|------------|---------------|------------|--------------|
| `admin`    | Administrador | `password` | 1            |
| `mesero1`  | Mesero        | `password` | 2            |
| `cocinero1`| Cocinero      | `password` | 3            |
| `cajero1`  | Cajero        | `password` | 4            |

> ⚠️ **Cambia todas las contraseñas antes de ir a producción.**

---

## 🧪 Pruebas Postman por módulo

### MÓDULO 1 — Dashboard

```
GET http://localhost:8000/api/dashboard/stats?filtro=today
Authorization: Bearer <token>
```

**Respuesta esperada:**
```json
{
  "error": false,
  "ordenes_pendientes": [],
  "mesas": { "total_mesas": 10, "mesas_ocupadas": 3, "porcentaje_ocupacion": 30 },
  "ventas": { "total_ventas": 1500.00, "total_ordenes": 25 },
  "timestamp": "2025-03-08 12:00:00"
}
```

---

### MÓDULO 2 — Login / Autenticación

```
POST http://localhost:8000/api/login
Content-Type: application/x-www-form-urlencoded
Body: usuario=admin&password=password
```

**Respuesta esperada:**
```json
{
  "success": true,
  "usuario": "admin",
  "categoria_id": 1,
  "token": "1|abc123..."
}
```

---

### MÓDULO 3 — Ventas / Órdenes

```
GET http://localhost:8000/api/ordenes?fecha=2025-03-08&estado=pendiente
Authorization: Bearer <token>
```

**Crear orden:**
```
POST http://localhost:8000/api/ordenes
Authorization: Bearer <token>
Content-Type: application/json
Body:
{
  "mesa": "1",
  "comentarios": "Sin sal",
  "items": [
    { "producto_id": 1, "cantidad": 2 }
  ]
}
```

---

### MÓDULO 4 — Reportes

```
GET http://localhost:8000/api/reportes?tipo=todos&desde=2025-01-01&hasta=2025-01-31
Authorization: Bearer <token>
```

---

### MÓDULO 5 — Empleados / Usuarios

```
GET  http://localhost:8000/api/empleados
POST http://localhost:8000/api/empleados
Body: { "usuario":"nuevo","nombre":"Nombre","password":"pass","categoria_id":2 }
```

---

### MÓDULO 6 — Cocina

```
GET  http://localhost:8000/api/cocina
POST http://localhost:8000/api/cocina/estado
Body: { "orden_id": 5, "estado": "preparando" }
```

---

### MÓDULO 7 — Caja

```
GET  http://localhost:8000/api/caja
POST http://localhost:8000/api/caja/abrir
Body: { "monto_inicial": 500 }
POST http://localhost:8000/api/caja/corte
Body: { "tipo": "x", "fecha": "2025-03-08", "orden_inicio": 0 }
```

---

### MÓDULO 8 — Mesas

```
GET  http://localhost:8000/api/mesas
POST http://localhost:8000/api/mesas
Body: { "numero": 15, "capacidad": 4 }
```

---

### MÓDULO 9 — Inventario

```
GET   http://localhost:8000/api/inventario?buscar=harina
POST  http://localhost:8000/api/inventario
PUT   http://localhost:8000/api/inventario/{id}
PATCH http://localhost:8000/api/inventario/movimiento
Body: { "inventario_id":1, "tipo_movimiento":"entrada", "cantidad":5, "motivo":"Compra" }
```

---

## 📚 Mapa de equivalencias PHP → Laravel

| Endpoint PHP original           | Nuevo endpoint Laravel         | Método |
|---------------------------------|--------------------------------|--------|
| /api/login_angular.php          | /api/login                     | POST   |
| /logout.php                     | /api/logout                    | GET    |
| /api/get_dashboard_stats.php    | /api/dashboard/stats           | GET    |
| /api/get_ordenes.php            | /api/ordenes                   | GET    |
| /api/mesero.php?action=get_mesas| /api/mesero/mesas              | GET    |
| /api/mesero.php?action=crear_orden | /api/ordenes                | POST   |
| /api/generar_reporte.php        | /api/reportes                  | GET    |
| /api/empleados.php?action=all   | /api/empleados                 | GET    |
| /api/mesas.php                  | /api/mesas                     | GET    |
| /api/reservaciones.php          | /api/reservaciones             | GET    |
| /api/cocina.php?action=get_data | /api/cocina                    | GET    |
| /api/cajero.php?action=get_data | /api/caja                      | GET    |
| /api/inventario.php             | /api/inventario                | GET    |
| /api/productos.php              | /api/productos                 | GET    |

---

## ✅ Reglas de compatibilidad mantenidas

1. ✅ **No se modifica Angular** — Solo cambia la URL base del API
2. ✅ **Misma estructura JSON** — Todos los campos de interfaces Angular respetados
3. ✅ **Autenticación JWT** — Sanctum emite tokens compatibles con el interceptor Angular
4. ✅ **Contraseñas hasheadas** — `Hash::make()` en todos los usuarios
5. ✅ **Estados idénticos** — `error: true/false`, `success: true/false` según módulo
